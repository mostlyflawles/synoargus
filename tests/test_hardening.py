"""Security and reliability fixes in 1.2: secrets follow their address, sessions can be ended, SSO identity,
damaged settings, webhooks to own services, masking, model files, calibration, watch and notifications."""
import asyncio, base64, io, json, os, pickle, sys, time, types, zipfile
import _env; HERE = _env.setup()
os.environ["SYNOARGUS_DATA"] = os.path.join(HERE, "data"); os.environ["SYNOARGUS_MODELS"] = os.path.join(HERE, "models")
import httpx
import numpy as np
from PIL import Image
from app import main, auth, storage, notifiers, net, streams, validate, images, calibration as C, watch as W
from app import config as config_mod
from app.config import config, camera_defaults
run = asyncio.run

class Req:
    def __init__(self, method="dsm", headers=None, host="192.168.1.5", epoch=None):
        e = config.get("session_epoch") if epoch is None else epoch
        self.cookies = {auth.SESSION_COOKIE: auth.make_session(config.get("secret"), "mittkonto", method, e)}
        self.client = types.SimpleNamespace(host=host); self.headers = headers or {}
        self.url = types.SimpleNamespace(scheme="http", netloc="nas:8686")

def fails(coro, code, part=""):
    try: run(coro)
    except main.HTTPException as e:
        assert e.status_code == code and part in str(e.detail), (e.status_code, e.detail); return e.detail
    raise SystemExit(f"accepted, expected {code}")

storage.init(); C.init_db()
hook = {**notifiers.new_notifier("webhook"), "id": "hub1", "name": "Hub", "url": "https://hub.example/a", "auth": "bearer", "token": "HEMLIG1"}
mq = {**notifiers.new_notifier("mqtt"), "id": "mq1", "name": "Mq", "host": "mqtt.example", "username": "u", "password": "HEMLIG2"}
mail = {**notifiers.new_notifier("email"), "id": "em1", "name": "Post", "host": "smtp.example", "password": "HEMLIG3"}
config.update(lambda d: (d.__setitem__("setup_done", True), d["auth"].__setitem__("allowed_users", ["mittkonto"]),
    d["synology"].update(url="https://nas.local:5001", user="svc", password="NASLOSEN"),
    d["auth"]["sso"].update(enabled=True, issuer="https://nas.local:5001/webman/sso", client_id="app", client_secret="SSOHEMLIG"),
    d.__setitem__("cameras", {"Yard": camera_defaults("Yard", 5), "Hall": camera_defaults("Hall", 6)}),
    d.__setitem__("notifiers", [hook, mq, mail])))
R = Req(); M = main.MASK

# ---- a saved password never follows to a new address
def get(nid): return next(n for n in config.get("notifiers") if n["id"] == nid)
fails(main.put_settings(R, {"synology": {"url": "https://evil.example", "password": M}}), 400, "Surveillance Station")
fails(main.put_settings(R, {"synology": {"url": "https://evil.example"}}), 400, "Surveillance Station")
fails(main.put_settings(R, {"auth": {"sso": {"issuer": "https://evil.example", "client_secret": M}}}), 400, "SSO")
for ch in ({"url": "https://evil.example/a", "token": M}, {"url": "http://hub.example/a", "token": M}):
    fails(main.put_notifiers(R, [{**hook, **ch}, mq, mail]), 400, "Hub")
fails(main.put_notifiers(R, [{"id": "hub1", "type": "webhook", "url": "https://evil.example"}, mq, mail]), 400, "Webhook" if 0 else "webhook")
fails(main.put_notifiers(R, [hook, {**mq, "host": "evil", "password": M}, mail]), 400, "Mq")
fails(main.put_notifiers(R, [hook, mq, {**mail, "port": 25, "password": M}]), 400, "Post")
assert config.get("synology", "password") == "NASLOSEN" and get("hub1")["token"] == "HEMLIG1"
run(main.put_notifiers(R, [{**hook, "url": "https://hub.example/b", "token": M}, {**mq, "password": M}, mail]))        # same server: fine
assert get("hub1")["token"] == "HEMLIG1" and get("hub1")["url"].endswith("/b") and get("mq1")["password"] == "HEMLIG2"
run(main.put_notifiers(R, [{**hook, "url": "https://other.example", "token": "NY"}, mq, mail])); assert get("hub1")["token"] == "NY"
run(main.put_notifiers(R, [hook, mq, mail]))
run(main.put_settings(R, {"synology": {"url": "https://nas.local:5001/", "password": M}})); assert config.get("synology", "password") == "NASLOSEN"
# import: the field is left empty and named; the preview saves nothing
exp = json.loads(run(main.export_settings(R, secrets=0)).body)
assert "trigger_token" not in exp and "session_epoch" not in exp and "HEMLIG" not in json.dumps(exp) and "NASLOSEN" not in json.dumps(exp)
evil = json.loads(json.dumps(exp)); evil["synology"]["url"] = "https://evil.example"; evil["auth"]["sso"]["issuer"] = "https://evil.example"
next(n for n in evil["notifiers"] if n["id"] == "mq1")["host"] = "evil"; evil["cameras"].pop("Hall")
before = config.get()
p = run(main.import_settings(R, evil, preview=1))
assert config.get() == before and set(p["missing"]) == {"Surveillance Station", "SSO", "Mq"}, p
assert p["nas"] == {"from": "https://nas.local:5001", "to": "https://evil.example"} and p["cameras"]["remove"] == ["Hall"] and "synology" in p["sections"], p
assert [x["to"] for x in p["notifiers"]["change"]] == ["evil"] and not p["token"]
same = run(main.import_settings(R, exp, preview=1)); assert not same["missing"] and not same["sections"] and not any(same["cameras"].values()), same
assert p["confirm"] == "svc"; fails(main.import_settings(R, evil), 428); fails(main.import_settings(R, {**evil, "_confirm": "gissning"}), 428)
assert config.get() == before
r = run(main.import_settings(R, {**evil, "_confirm": "NASLOSEN"})); assert set(r["missing"]) == set(p["missing"])
assert "NASLOSEN" not in json.dumps(config.get()) and "HEMLIG2" not in json.dumps(config.get()) and "SSOHEMLIG" not in json.dumps(config.get())
assert get("hub1")["token"] == "HEMLIG1"                  # unchanged address: kept
config.update(lambda d: (d.clear(), d.update(before)))
print("A secrets follow their address OK")

# ---- notifier ids end up in the page: only plain ones are accepted
for bad in ("x');alert(1)//", "a b", "", "x" * 41, "a\n"):
    fails(main.put_notifiers(R, [{**hook, "id": bad}]), 400, "id")
fails(main.put_notifiers(R, [hook, hook]), 400, "id")
print("B ids OK")

# ---- sessions: log out everywhere, and a login method that has been turned off
old_session = Req(); assert main.current_user(old_session) == "mittkonto"
run(main.logout_all(R)); assert main.current_user(old_session) is None and main.current_user(Req()) == "mittkonto"
R = Req()
sso = Req("sso"); assert main.current_user(sso) == "mittkonto"
config.update(lambda d: d["auth"]["sso"].update(enabled=False)); assert main.current_user(sso) is None
try: run(auth.sso_start(config)); raise SystemExit("sso off")
except ValueError: pass
try: run(auth.sso_finish(config, "c", "s", None)); raise SystemExit("sso off")
except ValueError: pass
config.update(lambda d: d["auth"]["sso"].update(enabled=True))
state_cookie = auth.sign(config.get("secret"), {"s": "x", "n": "y", "exp": time.time() + 60})
r = Req(); r.cookies = {auth.SESSION_COOKIE: state_cookie}; assert main.current_user(r) is None        # not a session
fails(main.put_settings(R, {"auth": {"dsm_login": False}}), 400, "SSO")                               # would lock everyone out if SSO fails
t0 = config.get("trigger_token")
async def no_rules(): raise main.SynologyError(105)
main.ss.action_rules = no_rules
r = run(main.token_rotate(R)); assert r["changed"] and config.get("trigger_token") != t0 and set(r["failed"]) == {"Yard", "Hall"} and r["error"], r
fails(main.trigger("Yard", token=t0), 403)
async def empty_rules(): return {"actRule": []}
main.ss.action_rules = empty_rules
r = run(main.token_rotate(R)); assert r["changed"] and not r["updated"] and not r["failed"], r      # cameras without a rule: nothing to update
print("C sessions and key OK")

# ---- SSO identity
def tok(**c):
    c = {"iss": "https://nas.local:5001/webman/sso", "aud": "app", "exp": time.time() + 60, "nonce": "N", "sub": "mittkonto", **c}
    return "h." + base64.urlsafe_b64encode(json.dumps({k: v for k, v in c.items() if v is not None}).encode()).decode().rstrip("=") + ".s"
S, conf = config.get("auth", "sso"), {"issuer": "https://nas.local:5001/webman/sso"}
assert auth.check_id_token(tok(), S, conf, "N")["sub"] == "mittkonto" and auth.check_id_token(tok(aud=["x", "app"]), S, conf, "N")
for bad in (None, "", "a.b", tok(nonce="X"), tok(nonce=None), tok(iss="https://evil"), tok(aud="other"), tok(exp=time.time() - 999), tok(exp=None), tok(sub=None)):
    try: auth.check_id_token(bad, S, conf, "N"); raise SystemExit(f"accepted {bad}")
    except ValueError: pass
def finish(id_token, info=None):
    auth._discovery.clear(); auth._used_states.clear()
    d = {**conf, "authorization_endpoint": "https://nas.local/a", "token_endpoint": "https://nas.local/t", "userinfo_endpoint": "https://nas.local/u"}
    httpx.RESPONSES[:] = [httpx.Response(200, d), httpx.Response(200, {"id_token": id_token, "access_token": "A"}), httpx.Response(200, info or {})]
    ck = auth.sign(config.get("secret"), {"s": "st", "n": "N", "exp": time.time() + 60})
    try: return run(auth.sso_finish(config, "code", "st", ck))
    finally: httpx.RESPONSES.clear()
assert finish(tok(username="mittkonto", sub="1")) == "mittkonto"
assert finish(tok(sub="1", name="mittkonto", email="mittkonto", preferred_username="mittkonto"), {"sub": "1", "name": "mittkonto"}) == "1"      # a name the user can edit
assert finish(tok(sub="1"), {"sub": "2", "username": "mittkonto"}) == "1" and finish(tok(sub="1"), {"sub": "1", "username": "mittkonto"}) == "mittkonto"
assert auth.sso_verify_tls(config) is False
config.update(lambda d: d["auth"]["sso"].update(enabled=False)); run(main.put_settings(R, {"auth": {"sso": {"enabled": True}}, "confirm": "NASLOSEN"}))
assert auth.sso_verify_tls(config) is True                 # newly turned on: the certificate is checked
print("D SSO OK")

# ---- changes only from SynoArgus own page
O = lambda h, **k: main.from_own_page(Req(headers=h, **k))
assert O({}) and O({"host": "nas:8686", "origin": "http://nas:8686"}) and O({"sec-fetch-site": "same-origin", "origin": "https://x"})
assert not O({"host": "nas:8686", "origin": "http://nas:5000"}) and not O({"host": "nas:8686", "origin": "null"})
assert not O({"sec-fetch-site": "same-site"}) and not O({"sec-fetch-site": "cross-site"})
config.update(lambda d: d.__setitem__("public_url", "https://argus.example.com"))
assert O({"host": "172.17.0.2:8686", "origin": "https://argus.example.com"}) and not O({"host": "nas:8686", "x-forwarded-host": "evil", "origin": "https://evil"})
assert run(main.get_config(R))["trigger_base"] == run(main.watches_get(R))["base"] == "https://argus.example.com"
assert "frame-ancestors 'none'" in main.csp(R) and "script-src 'self';" in main.csp(R)
print("E origin OK")

# ---- login: many at the same time do not slip past, right passwords do not count
config.update(lambda d: d["auth"].update(dsm_login=True)); CALLS = []
async def slow(url, verify, user, pw, otp=None):
    CALLS.append(user); await asyncio.sleep(0.05)
    if pw != "ok": raise main.SynologyError(400)
main.dsm_login_check = slow; main._fails.clear()
async def burst(): return await asyncio.gather(*(main.login(Req(host=f"93.184.216.{i}"), {"user": "mittkonto", "password": "x"}) for i in range(30)), return_exceptions=True)
res = run(burst()); assert len(CALLS) == 3 and sorted({e.status_code for e in res}) == [401, 429], (len(CALLS), res)
fails(main.login(Req(host="93.184.216.99"), {"user": "mittkonto", "password": "ok"}), 429)
assert run(main.login(Req(host="192.168.1.9"), {"user": "mittkonto", "password": "ok"})).status_code == 200          # home still works
main._fails.clear()
for i in range(12): run(main.login(Req(), {"user": "mittkonto", "password": "ok"}))
assert not main._fails, main._fails
a = fails(main.login(Req(), {"user": "mittkonto", "password": "x"}), 401); b = fails(main.login(Req(), {"user": "x\nb", "password": "x"}), 401); assert a == b
main._fails.clear()
for i in range(22):                                        # a made-up X-Forwarded-For from the home network
    try: run(main.login(Req(host="192.168.1.66", headers={"x-forwarded-for": f"10.0.0.{i}"}), {"user": f"u{i}", "password": "x"}))
    except main.HTTPException as e: last = e.status_code
assert last == 429; main._fails.clear()
print("F login limits OK")

# ---- setup: one at a time, unverified settings are never stored
saved = config.get(); config.update(lambda d: (d.__setitem__("setup_done", False), d["synology"].update(url="", user="", password="")))
SEEN = []
async def cams():
    SEEN.append(main.ss._settings()[0]); assert config.get("synology", "url") == ""; await asyncio.sleep(0.03); return [{"id": 1, "name": "Yard"}]
real_list = main.ss.list_cameras; main.ss.list_cameras = cams
async def two(): return await asyncio.gather(*(main.setup(Req(), {"code": main.setup_code(), "synology": {"url": f"http://n{i}", "user": f"u{i}", "password": "p"}}) for i in (1, 2)), return_exceptions=True)
res = run(two()); assert res[0].status_code == 200 and res[1].status_code == 409 and SEEN == ["http://n1"], (res, SEEN)
assert config.get("synology", "url") == "http://n1" and main.ss.override is None
main.ss.list_cameras = real_list; config.update(lambda d: (d.clear(), d.update(saved))); main._fails.clear()
print("G setup OK")

# ---- damaged settings lock SynoArgus instead of starting a new setup
path = config_mod.CONFIG_PATH
for p_ in (path, path + ".bak"): open(p_, "w").write("[1, 2")
c2 = config_mod.Config(); assert c2.damaged
try: c2.update(lambda d: d.__setitem__("setup_done", True)); raise SystemExit("overwritten")
except config_mod.Damaged: pass
assert open(path).read() == "[1, 2"
config.damaged = True
for co in (main.setup(R, {}), main.login(R, {"user": "mittkonto"}), main.get_config(R), main.trigger("Yard", token=config.get("trigger_token"))): fails(co, 503)
assert run(main.state(R))["config_error"] is True
config.damaged = False; os.remove(path); os.remove(path + ".bak"); config.save()
print("H damaged settings OK")

# ---- addresses, masking and error texts
assert net.is_own("127.0.0.1", 1984) and net.is_own("localhost", 8686) and net.is_own("0.0.0.0", 1984) and not net.is_own("127.0.0.1", 8123)
assert run(notifiers.send({**hook, "url": "http://127.0.0.1:1984/api/streams?src=exec:x"}, main.engine.build_event("Yard", ["person"], []), None))[0] is False
for u, ok in (("rtsp://u:p@cam/1", True), ("exec:sh", False), ("rtsp://cam/1\nstreams:", False), ("ffmpeg:rtsp://x", False), ("http://127.0.0.1:1984/api", False), ("file:///etc", False)):
    assert net.stream_ok(u) is ok, u
fails(main.put_camera("Yard", R, {"stream_url": "http://127.0.0.1:1984/api/exec"}), 400, "stream_url")
m = streams.mask('{"a": "rtsp://user:pa/ss@w0rd@10.0.0.5:554/s", "b": "http://10.0.0.6/s?user=adm&password=hemlig&ch=1"}')
assert "pa/ss" not in m and "w0rd" not in m and "hemlig" not in m and "adm" not in m and "10.0.0.5:554/s" in m and "ch=1" in m and json.loads(m), m
t = notifiers.scrub("Fel för https://user:pw@hub.example/hook/NYCKEL?x=1 med HEMLIG1", hook)
assert "NYCKEL" not in t and "HEMLIG1" not in t and "pw" not in t and "hub.example" in t, t
assert "u:p" not in main.safe_error(RuntimeError("rtsp://u:p@cam/1 failed"))
CAP = {}
import paho.mqtt.client as pmc
class FakeMqtt:
    def __init__(self, *a, **k): CAP["tls"] = None
    def username_pw_set(self, *a): pass
    def tls_set_context(self, ctx): CAP["tls"] = ctx
    def connect(self, *a, **k): pass
    def publish(self, *a, **k): self.on_publish(self, None, 1, None, None)
    def loop(self, t): self.on_connect(self, None, None, types.SimpleNamespace(is_failure=False), None); return 0
    def disconnect(self): pass
_real_mqtt, pmc.Client = pmc.Client, FakeMqtt
notifiers._mqtt_publish({**mq, "tls": True}, "t", "x"); assert CAP["tls"].check_hostname and CAP["tls"].verify_mode == 2
notifiers._mqtt_publish({**mq, "tls": True, "verify_tls": False}, "t", "x"); assert not CAP["tls"].check_hostname
notifiers._mqtt_publish(mq, "t", "x"); assert CAP["tls"] is None
pmc.Client = _real_mqtt
def png(w, h):
    b = io.BytesIO(); Image.new("L", (w, h)).save(b, "PNG"); return b.getvalue()
assert images.open_image(png(640, 480)).size == (640, 480)
for wh in ((4, 400), (100, 9000), (17000, 2000)):
    try: images.open_image(png(*wh)); raise SystemExit(wh)
    except ValueError: pass
print("I addresses, masking, images OK")

# ---- model files are read without being loaded
sys.path.insert(0, os.path.join(_env.ROOT, "tools")); import check_model
class Evil:
    def __reduce__(self): return (os.system, ("echo x",))
def pt(data, extra=()):
    p = os.path.join(HERE, "m.pt")
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("m/data.pkl", data)
        for e in extra: z.writestr(e, b"x")
    return p
import collections
check_model.check(pt(pickle.dumps(collections.OrderedDict(a=1), 2)))
check_model.check(pt(b"\x80\x02cultralytics.nn.tasks\nDetectionModel\nq\x00."))
for bad in (pt(pickle.dumps(Evil(), 2)), pt(pickle.dumps(Evil(), 4)), pt(b"\x80\x02ctorch.storage\n_load_from_bytes\n."), pt(b"\x80\x02cbuiltins\neval\n."),
            pt(b"\x80\x02}.", ["m/code/x.py"]), pt(b"garbage"), __file__):
    try: check_model.check(bad); raise SystemExit("accepted")
    except check_model.Unsafe: pass
# only the parts torch.save writes, a constructor never runs with values from the file, and the new file has the checked parts
import pickletools
for extra in (["m/other.txt"], ["n/version"], ["m/DATA.pkl"], ["m/data/x"], ["m/../version"]):
    try: check_model.check(pt(b"\x80\x02}.", extra)); raise SystemExit(extra)
    except check_model.Unsafe: pass
for bad in (b"\x80\x02cultralytics.nn.tasks\nDetectionModel\nX\x01\x00\x00\x00a\x85R.", b"\x80\x02ctorch.nn.modules.conv\nConv2d\n)R.",
            b"\x80\x02(X\x01\x00\x00\x00aiultralytics.nn.tasks\nDetectionModel\n."):
    try: check_model.check(pt(bad)); raise SystemExit("called")
    except check_model.Unsafe: pass
good = pt(b"\x80\x02ctorch.nn.modules.conv\nConv2d\n)\x81}(X\x01\x00\x00\x00aK\x01ub.", ["m/version", "m/byteorder", "m/data/0", "m/.data/serialization_id"])
check_model.repack(good, good + "2")
with zipfile.ZipFile(good) as a, zipfile.ZipFile(good + "2") as b:
    assert a.namelist() == b.namelist() and all(a.read(n) == b.read(n) for n in a.namelist())
with open(good, "rb") as f: raw = f.read()
with open(good, "wb") as f: f.write(b"junk" + raw)
try: check_model.check(good); raise SystemExit("junk before the zip")
except check_model.Unsafe: pass
print("J model files OK")

# ---- calibration without values is refused, can always be stopped, and ends with its camera
async def md_none(cam): return None, None, 1, 99, None
async def md_ok(cam): return 80, 5, 1, 99, None
main.calib.md_view = md_none
fails(main.calibration_post("Yard", R, {"action": "start", "hours": 12}), 400, "kalibrera")
fails(main.calibration_post("Yard", R, {"action": "start", "hours": "x"}), 400)
with C._db() as con: con.execute("INSERT INTO calib_runs (camera, started, ends, status, before) VALUES ('Yard', 1, 9e9, 'running', '{}')"); rid = con.execute("SELECT MAX(id) FROM calib_runs").fetchone()[0]
for i in range(40): main.calib._add(rid, "pair", levels=[0.5] * 8, target=i % 2, moving=True)
r = run(main.calibration_post("Yard", R, {"action": "stop"})); assert r["active"] is None and r["run"]["status"] == "stopped"
main.calib.md_view = md_ok
config.update(lambda d: d["notifiers"][0].update(cameras=["Yard"]))
run(main.calibration_post("Yard", R, {"action": "start", "hours": 12})); assert main.calib.active() == "Yard"
r = run(main.delete_camera("Yard", R)); assert main.calib.active() is None and r["notifiers"] == ["Hub"], r
assert get("hub1")["cameras"] == ["Yard"]                  # empty would mean every camera
fails(main.delete_camera("Yard", R), 404)
print("K calibration OK")

# ---- pending notifications survive a restart, old events are not sent again
from app.dispatch import Dispatcher
ntf = {**notifiers.new_notifier("ntfy"), "id": "nt", "topic": "t", "deliver": "request", "fallback_min": 1}
config.update(lambda d: d.__setitem__("notifiers", [ntf]))
SENT = []
async def fake_send(n, ev, jpeg): SENT.append(ev["event_id"]); return True, None
notifiers.send = fake_send
eid, _ = storage.save_event("Hall", True, ["person"], [], None, 1)
run(main.dispatcher.send(main.engine.build_event("Hall", ["person"], [], eid), None, [ntf]))
d2 = Dispatcher(config); d2.load(); assert set(d2.pending) == {(eid, "nt")}
d2.pending[(eid, "nt")]["deadline"] = time.time() - 1; run(d2.check()); assert SENT == [eid]
d3 = Dispatcher(config); d3.load(); assert not d3.pending
with storage._db() as con: con.execute("UPDATE events SET ts=ts-90000 WHERE id=?", (eid,))
try: run(d2.request(ntf, eid)); raise SystemExit("old event sent")
except LookupError: pass
storage.save_event("Hall", True, [], [], None, 1); storage.save_event("Hall", True, [], [], None, 1)
assert len(run(main.events(R, limit=-1))["events"]) == 1
print("L pending OK")

# ---- paused for evaluation: at most one image per camera and half minute
GRABS = []
async def grab(cam): GRABS.append(1); return Image.new("RGB", (64, 48))
main.engine.grab = grab; main.engine.paused = "evaluation"
async def many():
    for _ in range(20): await main.engine.trigger("Hall")
    await asyncio.sleep(0.1)
run(many()); main.engine.paused = None; assert len(GRABS) == 1, GRABS
print("M paused OK")

# ---- watch: person beside a car, restart, no picture, slow notifier
wm = main.watch
buf = io.BytesIO(); Image.new("RGB", (640, 360), (90, 90, 90)).save(buf, "JPEG"); JPEG = buf.getvalue()
main.engine.ensure_model = lambda: None
main.engine.detector.detect = lambda img: [{"label": "car", "confidence": 95}, {"label": "person", "confidence": 50}, {"label": "potted plant", "confidence": 99}]
assert wm._classify(JPEG, [0.4, 0.4, 0.6, 0.6]) == "person"
main.engine.detector.detect = lambda img: [{"label": "car", "confidence": 95}]; assert wm._classify(JPEG, [0.4, 0.4, 0.6, 0.6]) == "car"
wcfg = W.clean({"zone": {"x1": .1, "y1": .1, "x2": .4, "y2": .4}, "events": {}, "auto_stop_min": 120})
core = W.WatchCore(wcfg, (270, 480), occupied=True); tr_ = W.Track(0, (1, 1), 5, False); tr_.fired.add("enter"); core.tracks = [tr_]; core.fired_at["enter"] = 5
core.dismiss("enter", 5, tr_.id); assert "enter" not in tr_.fired and "enter" not in core.fired_at and tr_.recheck > 5
config.update(lambda d: d.__setitem__("watches", {"Hall": wcfg}))
N = [0]
async def snap(cid):
    N[0] += 1; return JPEG              # the same picture over and over
main.ss.snapshot = snap; W.BLIND_S = 0.6
async def slow_send(n, ev, jpeg): await asyncio.sleep(1.5); SENT.append(ev["watch_key"]); return True, None
config.update(lambda d: d.__setitem__("notifiers", [{**ntf, "deliver": "direct"}])); notifiers.send = slow_send; SENT.clear()
async def flow():
    await wm.start("Hall", occupied=True); await asyncio.sleep(1.4); n = N[0]
    keys = [l["key"] for l in wm.log]; assert "no_picture" in keys and not SENT, keys
    await asyncio.sleep(0.9); assert N[0] >= n + 2                     # went on while the notifier was slow
    await asyncio.sleep(1); assert SENT == ["no_picture"], SENT
    wm._task.cancel(); await asyncio.sleep(0.05)                       # the container stops
    w2 = W.WatchManager(config, main.engine, main.ss); assert await w2.resume() and w2.running() == "Hall" and w2.active["occupied"]
    assert abs(w2.active["started"] - wm.active["started"]) < 0.01
    await w2.stop(); w3 = W.WatchManager(config, main.engine, main.ss); assert not await w3.resume()
    storage.kv_set("watch", {"camera": "Hall", "started": time.time() - 9000, "occupied": True}); assert not await w3.resume() and w3.log[0]["key"] == "stop"
run(flow())
print("N watch OK")
print("ALL hardening OK")
