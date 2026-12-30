"""1.3.0: new attempts for notifications, 24 hours' fallback, the password for sensitive changes, addresses to the own
services, limits in time and size, turned off Action Rules, and settings that cannot be saved."""
import asyncio, io, json, os, socket, sys, threading, time, types
import _env; HERE = _env.setup()
os.environ["SYNOARGUS_DATA"] = os.path.join(HERE, "data"); os.environ["SYNOARGUS_MODELS"] = os.path.join(HERE, "models")
from PIL import Image
import httpx
from app import main, auth, storage, notifiers, dispatch, net, validate, streams, version
from app.config import config, camera_defaults
from app.synology import SynologyError

storage.init(); run = asyncio.run
real_send = notifiers.send
tele = {**notifiers.new_notifier("telegram"), "id": "t1", "name": "Phone", "bot_token": "B", "chat_id": "1", "send_image": False}
slow = {**notifiers.new_notifier("ntfy"), "id": "n1", "name": "Backup", "topic": "x", "deliver": "request", "fallback_min": 1440}
config.update(lambda d: (d.__setitem__("setup_done", True), d["auth"].__setitem__("allowed_users", ["anna"]), d["synology"].update(url="https://nas:5001", user="svc", password="NASLOSEN"),
                         d.__setitem__("cameras", {"Yard": camera_defaults("Yard", 5)}), d.__setitem__("notifiers", [tele, slow])))
class Req:
    cookies = {auth.SESSION_COOKIE: auth.make_session(config.get("secret"), "anna", "dsm")}
    client = types.SimpleNamespace(host="192.168.1.5"); headers = {}; url = types.SimpleNamespace(scheme="http", netloc="nas:8686")
R = Req()
def fails(coro, code, text=""):
    try: run(coro)
    except main.HTTPException as e: assert e.status_code == code and text in str(e.detail), (e.status_code, e.detail); return str(e.detail)
    raise SystemExit(f"no error, expected {code}")
buf = io.BytesIO(); Image.new("RGB", (64, 48)).save(buf, "JPEG"); jpeg = buf.getvalue()
dets = [{"label": "person", "confidence": 91.0, "x1": 1, "y1": 1, "x2": 9, "y2": 9, "valid": True}]
D = main.dispatcher
real_time = time.time

# ---- A: new attempts
SENT, ANSWER = [], [(False, "ConnectError")]
async def fake_send(n, event, jpeg=None):
    SENT.append((n["id"], event["message"])); return ANSWER[0]
notifiers.send = fake_send
def at(sec): time.time = lambda: real_time() + sec
def row(eid, nid): return next(x for x in storage.get_event(eid)["notified"] if x["id"] == nid)
def alarm():
    eid, rel = storage.save_event("Yard", True, ["person"], dets, jpeg, 120)
    run(main.engine.notify("Yard", ["person"], dets, jpeg, eid, rel)); return eid
e = alarm(); r = row(e, "t1")
assert r["ok"] is False and 14 <= r["retry"] - real_time() <= 15.5 and row(e, "n1")["pending"], r
first = SENT[-1][1]
run(D.check()); assert len(SENT) == 1                                   # not yet
at(16); run(D.check()); assert len(SENT) == 2 and SENT[-1][1].startswith(first) and "(hände " in SENT[-1][1], SENT
r = row(e, "t1"); assert 59 <= r["retry"] - time.time() <= 60.5 and r["tried"] == 2, r
# a restart in between: the attempts are still there
D2 = dispatch.Dispatcher(config); D2.load(); assert (e, "t1") in D2.retry and (e, "n1") in D2.pending
at(16 + 61); ANSWER[0] = (True, None); run(D.check()); r = row(e, "t1"); assert r["ok"] and "retry" not in r and r["tried"] == 3, r
assert SENT[-1][1].count("(hände") == 1 and not D.retry and not storage.kv_get("retry")
at(0)
# three attempts, then it stops
ANSWER[0] = (False, "timeout"); SENT.clear(); e = alarm(); t = 0
for w in (16, 61, 301, 400, 4000): t += w; at(t); run(D.check())
assert len(SENT) == 4 and "retry" not in row(e, "t1") and not D.retry, SENT
at(0)
# a permanent fault, or a notification turned off in the meantime: no new attempt
ANSWER[0] = (False, notifiers.Final("Telegram 400: chat not found")); e = alarm(); assert "retry" not in row(e, "t1") and not D.retry
ANSWER[0] = (False, "x"); e = alarm(); assert D.retry; SENT.clear()
config.update(lambda d: d["notifiers"][0].__setitem__("enabled", False)); at(16); run(D.check())
assert not SENT and not D.retry and "retry" not in row(e, "t1"); config.update(lambda d: d["notifiers"][0].__setitem__("enabled", True)); at(0)
print("A attempts OK")

# ---- B: 24 hours' fallback is sent, and also gets new attempts
D.pending.clear(); ANSWER[0] = (True, None); e = alarm(); SENT.clear()
at(86400 - 60); run(D.check()); assert not SENT
at(86400 + 10); ANSWER[0] = (False, "x"); run(D.check()); assert [s[0] for s in SENT] == ["n1"], SENT
assert row(e, "n1")["retry"] and not D.pending
at(86400 + 30); ANSWER[0] = (True, None); run(D.check()); assert row(e, "n1")["ok"] and len(SENT) == 2
at(0)
# two checks at the same time do not send twice
e = alarm(); SENT.clear(); at(86400 + 10)
async def both(): await asyncio.gather(D.check(), D.check())
run(both()); assert len([s for s in SENT if s[0] == "n1"]) == 1, SENT
at(0); time.time = real_time
# a call that arrives while the direct one is still being sent finds the waiting one
async def early():
    gate = asyncio.Event()
    async def s(n, event, jpeg=None):
        if n["id"] == "t1": await gate.wait()
        return True, None
    notifiers.send = s
    eid, rel = storage.save_event("Yard", True, ["person"], dets, jpeg, 120)
    job = asyncio.create_task(main.engine.notify("Yard", ["person"], dets, jpeg, eid, rel)); await asyncio.sleep(0.05)
    assert (eid, "n1") in D.pending; got = await D.request(slow, eid); gate.set(); await job
    assert got[1] and row(eid, "n1")["ok"] and row(eid, "t1")["ok"], storage.get_event(eid)["notified"]
run(early()); notifiers.send = real_send
print("B fallback OK")

# ---- C: what is a permanent fault, limits in time and size
ev = {"message": "m", "camera": "Yard", "time": "2026-01-01T10:00:00", "image_url": ""}
def answer(status, text="", raw=None):
    async def do(self, method, url, **kw): r = httpx.Response(status, text=text); return r
    return do
E = notifiers.HttpError
assert notifiers._final(E(401, "")) and notifiers._final(E(404, "")) and not notifiers._final(E(429, "")) and not notifiers._final(E(502, "")) and not notifiers._final(OSError())
assert not notifiers._final(json.JSONDecodeError("x", "", 0)) and notifiers._final(ValueError("x"))
class Endless:                              # a server that never stops answering
    status_code = 200; n = 0
    async def __aenter__(self): return self
    async def __aexit__(self, *a): return False
    async def aiter_raw(self, size):
        while True: Endless.n += 1; yield b"x" * 8192
class C:
    def stream(self, *a, **k): self.h = k["headers"]; return Endless()
c = C(); rep = run(notifiers._call(c, "GET", "http://x", headers={"A": "1"})); assert len(rep.body) == notifiers.MAX_REPLY and Endless.n <= 9 and c.h == {"A": "1", "Accept-Encoding": "identity"}
async def forever(n, event, jpeg): await asyncio.sleep(60)
old, notifiers.SEND_S = notifiers.SENDERS["telegram"], 0.1; notifiers.SENDERS["telegram"] = forever
ok, msg = run(notifiers.send(tele, ev, None)); assert not ok and "Inget svar" in msg and not isinstance(msg, notifiers.Final), msg
notifiers.SENDERS["telegram"] = old; notifiers.SEND_S = 45
t0 = time.monotonic(); notifiers.scrub("http://" + "a:" * 200000, tele); notifiers.scrub("rtsp://" + "/" * 300000, tele); assert time.monotonic() - t0 < 1
assert "HEMLIG" not in notifiers.scrub("x" * 290 + "HEMLIGNYCKEL", {**tele, "bot_token": "HEMLIGNYCKEL"})
# a mail server that answers one character at a time is cut off
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen()
def drip():
    s, _ = srv.accept()
    try:
        s.sendall(b"220-")
        while True: s.sendall(b"x"); time.sleep(0.05)
    except OSError: pass
threading.Thread(target=drip, daemon=True).start()
notifiers.THREAD_S = 0.5; t0 = time.monotonic()
mail = {**notifiers.new_notifier("email"), "host": "127.0.0.1", "port": srv.getsockname()[1], "security": "none", "from_addr": "a@example.com", "to": "b@example.com"}
try: notifiers._send_email(mail, "s", "b", None); raise SystemExit("mail sent?")
except Exception as x: assert time.monotonic() - t0 < 4, x
try:
    import paho.mqtt.client; real = hasattr(paho.mqtt.client.Client, "username_pw_set")
except ImportError: real = False
if real:                                    # a broker that never answers
    srv2 = socket.socket(); srv2.bind(("127.0.0.1", 0)); srv2.listen(); t0 = time.monotonic()
    try: notifiers._mqtt_publish({**notifiers.new_notifier("mqtt"), "host": "127.0.0.1", "port": srv2.getsockname()[1]}, "t", "x"); raise SystemExit("published?")
    except TimeoutError: assert time.monotonic() - t0 < 4
notifiers.THREAD_S = 40
print("C limits OK" + ("" if real else " (paho not installed: MQTT skipped)"))

# ---- D: the password for the NAS address and for who may log in
async def ok_target(url): return None
real_target = net.check_target; net.check_target = ok_target
async def dsm(url, verify, user, pw, otp=None):
    if pw != "NYTT": raise SynologyError(400, auth=True)
    return True
main.dsm_login_check = dsm
before = config.get()
for body in ({"synology": {"url": "https://evil.example:5001", "password": "GISSAT"}}, {"auth": {"allowed_users": ["anna", "mallory"]}}, {"auth": {"dsm_login": True, "allowed_users": []}},
             {"auth": {"sso": {"enabled": True, "issuer": "https://sso.example", "client_id": "c", "client_secret": "s"}}}):
    fails(main.put_settings(R, body), 428)
assert config.get()["synology"] == before["synology"] and config.get()["auth"] == before["auth"]
main._fails.clear()
run(main.put_settings(R, {"auth": {"allowed_users": ["Anna", "bob"]}, "confirm": "NASLOSEN"})); assert "bob" in config.get("auth", "allowed_users")
run(main.put_settings(R, {"auth": {"allowed_users": ["bob", "anna"]}}))                         # the same people: no question
run(main.put_settings(R, {"language": "sv"}))
run(main.put_settings(R, {"synology": {"url": "https://nas2:5001", "password": "NASLOSEN"}}))   # the saved one typed again is the answer
assert config.get("synology", "url") == "https://nas2:5001" and config.get("synology", "password") == "NASLOSEN"
fails(main.put_settings(R, {"synology": {"password": "FEL"}}), 428, "godtog inte")
run(main.put_settings(R, {"synology": {"password": "NYTT"}})); assert config.get("synology", "password") == "NYTT"
# another account, even a real one, needs the saved password: otherwise it would be a way around the question
fails(main.put_settings(R, {"synology": {"user": "mallory", "password": "NYTT"}}), 428)
# guessing is limited
codes = []
for i in range(12):
    try: run(main.put_settings(R, {"auth": {"allowed_users": ["anna", "x"]}, "confirm": f"g{i}"}))
    except main.HTTPException as x: codes.append(x.status_code)
assert codes[0] == 428 and codes[-1] == 429 and len(codes) == 12 and codes.count(428) <= 5, codes
fails(main.put_settings(R, {"auth": {"allowed_users": ["anna", "x"]}, "confirm": "NYTT"}), 429)
print("D password OK")

# ---- E: addresses to the own services
net.check_target = real_target
for u in ("http://127.0.0.1:1984", "http://[127.0.0.1]:1984", "http://localhost:1_984", "http://127.0.0.1:+1984", "http://127.1:1984", "http://a@127.0.0.1:1984", "http://127.0.0.1:1984#x", "http://127.0.0.1:8686/api",
          "http://[::1]:1984", "http://127.0.0.1:1984", "http://127.0.0.1:０1984", "http:/\\127.0.0.1:1984"):
    try: run(net.check_target(u)); raise SystemExit("let through: " + u)
    except net.Blocked: pass
for u in ("http://nas@evil/", "https://nas:5001/?x", "https://nas:5001/#x", "ftp://nas"): assert not net.plain_base(u), u
assert net.plain_base("https://nas.local:5001/") and net.plain_base("http://192.168.1.2:5000")
for t in ("a/b", "../x", "x?y", "ä", "x" * 65, "a\n"): assert not validate.TOPIC_RE.match(t), t
fails(main.put_settings(R, {"synology": {"url": "https://nas:5001/" + "a" * 5000}}), 400)
fails(main.put_settings(R, {"synology": {"url": "http://127.0.0.1:1984"}}), 400)
assert not streams.API.endswith("1984") and "127.0.0.1:1984" not in streams.CONFIG and "unix_listen" in streams.CONFIG
print("E addresses OK")

# ---- F: a setting that cannot be saved changes nothing; export without secrets; the header
before = config.get()
try: config.update(lambda d: d.__setitem__("language", "\ud800")); raise SystemExit("saved")
except (UnicodeError, ValueError): pass
assert config.get() == before
fails(main.put_settings(R, {"cameras": {"Yard": {"threshold": 50}}, "synology": {"user": "\ud800"}}), 400)
assert json.loads(run(main.export_settings(R)).body)["synology"]["password"] == "********"
assert "fullscreen=(self)" in main.PERMISSIONS and "camera=()" in main.PERMISSIONS and version.APP_BUILD >= 25
print("F save OK")
print("ALL 1.3.0 OK")
