"""Build 26: one-time setup code, ending a login, certificates, login limits, webhooks, stream addresses, disk and sizes."""
import asyncio, json, os, re, sqlite3, stat, time, types
import _env; HERE = _env.setup()
os.environ["SYNOARGUS_DATA"] = os.path.join(HERE, "data"); os.environ["SYNOARGUS_MODELS"] = os.path.join(HERE, "models")
from app import main, auth, storage, notifiers, net, tls, synology, calibration as C
from app.config import config, camera_defaults
run = asyncio.run
WEB = "93.184.216.9"


class Req:
    def __init__(self, user="anna", method="dsm", host="192.168.1.5", headers=None, token=None, device=None):
        self.cookies = {auth.SESSION_COOKIE: token or auth.make_session(config.get("secret"), user, method, config.get("session_epoch"))} if user else {}
        if device: self.cookies[auth.DEVICE_COOKIE] = device
        self.client = types.SimpleNamespace(host=host); self.headers = headers or {}
        self.url = types.SimpleNamespace(scheme="http", netloc="nas:8686")


def code_of(coro):
    try: run(coro); return 200
    except main.HTTPException as e: return e.status_code


storage.init(); C.init_db()

# ---- setup: only with the code from the log, and guessing it is limited
code = main.setup_code()
assert re.fullmatch(r"[A-HJKMNP-Z2-9]{4}-[A-HJKMNP-Z2-9]{4}", code) and main.setup_code() == code
assert main.setup_code_ok(code.lower().replace("-", "")) and not main.setup_code_ok("") and not main.setup_code_ok(None) and not main.setup_code_ok(code[:-1])
assert [code_of(main.setup(Req(None), {"code": "AAAA-AAAA"})) for _ in range(7)] == [403] * 5 + [429] * 2
main._fails.clear()
lang = config.get("language"); code_of(main.set_language(Req(None), {"language": "en"})); assert config.get("language") == lang
print("A setup code OK")

config.update(lambda d: (d.__setitem__("setup_done", True), d.__setitem__("sessions", {}), d["auth"].update(allowed_users=["anna", "bo"]),
                         d["synology"].update(url="https://nas.example:5001", user="svc", password="pw"),
                         d.__setitem__("cameras", {"Yard": camera_defaults("Yard", 5), "Door": camera_defaults("Door", 6)})))

# ---- logging out ends the login on the server, only that one
a, b = Req(), Req()
assert main.current_user(a) and main.current_user(b) and a.cookies != b.cookies
run(main.logout(a)); assert main.current_user(a) is None and main.current_user(b) == "anna"
# taken off the list and put back: the old login does not come back
bo = Req("bo"); assert main.current_user(bo) == "bo"
main.confirm_password = lambda *x, **k: None
def allow(*names): run(main.put_settings(b, {"auth": {"allowed_users": list(names)}}))
allow("anna"); assert main.current_user(bo) is None
allow("anna", "bo"); assert main.current_user(bo) is None and main.current_user(b) == "anna"
time.sleep(1.1); assert main.current_user(Req("bo")) == "bo"
# an empty list means everyone; when it is filled in again, the others are out
config.update(lambda d: d["auth"].update(allowed_users=[])); guest = Req("guest"); assert main.current_user(guest)
allow("anna"); config.update(lambda d: d["auth"].update(allowed_users=[])); assert main.current_user(guest) is None and main.current_user(b)
config.update(lambda d: d["auth"].update(allowed_users=["anna"]))
print("B logins end OK")

# ---- live video stops when the login ends
class WS:
    def __init__(self, r): self.cookies = r.cookies; self.code = None
    async def close(self, code=None): self.code = code
r1, r2 = Req(), Req(); w1, w2 = WS(r1), WS(r2); main.LIVE_SOCKETS.update((w1, w2))
run(main.logout(r1)); assert w1.code == 4401 and w2.code is None
run(main.logout_all(r2, {})); assert w2.code == 4401; main.LIVE_SOCKETS.clear()
assert main.current_user(b) is None
print("C live video OK")

# ---- a new key for webhooks together with log out everywhere
old = config.get("trigger_token")
async def no_rules(*x, **k): return []
main.ss.list_rules = no_rules
run(main.logout_all(Req(), {"new_key": False})); assert config.get("trigger_token") == old
run(main.logout_all(Req(), {"new_key": True})); assert config.get("trigger_token") != old

# ---- login limits: guesses from outside, from the home network and known browsers have their own shares
calls = []
async def wrong(url, verify, user, pw, otp=None): calls.append(user); raise synology.SynologyError(400)
async def answers(url, verify): return None
main.dsm_login_check, main.reachable = wrong, answers
main._login_time["s"] = 0.0; main._fails.clear()
def tries(n, user="anna", **k): return [code_of(main.login(Req(None, **{**k, "host": k.get("host", WEB)}), {"user": user, "password": "x"})) for _ in range(n)]
assert tries(5) == [401] * 3 + [429] * 2 and tries(6, host="192.168.1.9") == [401] * 4 + [429] * 2
dev = auth.make_device(config.get("secret"), "anna")
assert tries(3, device=dev) == [401] * 2 + [429] and tries(1, device="x.y") == [429] and len(calls) == 9
assert auth.known_device(config, dev) and not auth.known_device(config, auth.make_device(config.get("secret"), "stranger"))
assert auth.verify(config.get("secret"), dev) and auth.session_user(config, dev) is None         # does not log anyone in
# the same answers for an account that may not log in
main._fails.clear(); calls.clear()
assert tries(5, user="nobody") == [401] * 3 + [429] * 2 and calls == []
main._fails.clear()
async def down(*x, **k): raise synology.SynologyError(0)
main.dsm_login_check = main.reachable = down
assert tries(9, user="nobody") == tries(9) == [502] * 9 and not main._fails       # nothing counts when the NAS is down
async def cert(*x, **k): raise synology.SynologyError(synology.CERT)
main.dsm_login_check = main.reachable = cert; assert tries(6) == [502] * 6
# many addresses cannot push out a limit that applies
main._fails.clear(); main.dsm_login_check, main.reachable = wrong, answers
tries(3); now = time.time(); main._fails.update({f"ip:{i}": [now] for i in range(6000)})
assert tries(1, host="192.168.1.9") == [401] and len(main._fails) < 6000 and tries(1, host="93.184.216.77") == [429]
main._fails.clear()
print("D login limits OK")

# ---- the address of a video stream: password hidden, kept when nothing changes, never sent somewhere else
S = "rtsp://user:hemligt@10.0.0.9:554/ch1?token=abc&w=1"
R = Req(); config.update(lambda d: d["cameras"]["Yard"].update(stream_url=S))
shown = run(main.get_config(R))["config"]["cameras"]["Yard"]["stream_url"]
assert "hemligt" not in shown and "abc" not in shown and "10.0.0.9:554/ch1" in shown and "user" in shown
assert main.shown_stream("rtsp://u:p/w@d@10.0.0.9/x") == main.MASK or "w@d" not in main.shown_stream("rtsp://u:p/w@d@10.0.0.9/x")
assert "s3" not in main.shown_stream("rtsp://10.0.0.9/user=admin_password=s3_channel=1")
run(main.put_camera("Yard", R, {"stream_url": shown, "threshold": 55})); assert config.get("cameras")["Yard"]["stream_url"] == S
assert code_of(main.put_camera("Yard", R, {"stream_url": shown.replace("10.0.0.9", "10.0.0.66")})) == 400 and config.get("cameras")["Yard"]["stream_url"] == S
run(main.put_camera("Yard", R, {"stream_url": "rtsp://user:ny@10.0.0.9/ch1"})); assert "ny@" in config.get("cameras")["Yard"]["stream_url"]
full = json.dumps(run(main.get_config(R))); assert '"pins"' not in full and '"sessions"' not in full and config.get("secret") not in full
print("E stream address OK")

# ---- /api/notify: only notifications sent on request, only for their own cameras, no technical error in the answer
key = config.get("trigger_token")
hook = {**notifiers.new_notifier("webhook"), "id": "h1", "name": "Hub", "url": "https://hub.example/a", "enabled": True}
config.update(lambda d: d.__setitem__("notifiers", [hook, {**hook, "id": "h2", "name": "Ask", "deliver": "request", "cameras": ["Yard"]}]))
yard, door = (storage.save_event(c, True, ["person"], [], None, 5)[0] for c in ("Yard", "Door"))
sent = []
async def attempt(*x, **k): sent.append(1); return False, "connect to 10.0.0.5:99 failed"
main.notifiers.send = attempt
def ask(**k):
    return main.notify_on_request(**{"token": key, "notifier": "Ask", "event": "", "text": "", **k})
assert code_of(ask(notifier="")) == 404 and code_of(ask(notifier="Hub")) == 409 and code_of(ask(token="x")) == 403
assert code_of(ask(event=str(door))) == 404 and not sent                # the other camera
r = run(ask()); assert r["event"] == yard and not r["ok"] and "10.0.0.5" not in json.dumps(r), r
print("F notify OK")

# ---- certificates
P = tls.Pins(config); url = "https://nas.example:5001"
ctx = run(P.verify(url, False)); assert ctx is run(P.verify(url, False)) and "https://nas.example:5001" in config.get("pins")
assert run(P.verify(url, True)) is True and run(P.verify("http://nas.example", False)) is False and run(P.recheck(url)) is False
other = {"pem": "other", "names": [], "since": 1}
look, fp = tls._look, tls.fingerprint
tls._look = lambda h, p: dict(other); tls.fingerprint = lambda pem: "NY" if pem == "other" else fp(pem)
try: run(P.recheck(url)); raise SystemExit("changed")
except tls.Changed: pass
assert P.pending()[0]["new"] == "NY" and not P.trust(url, "fel") and config.get("pins")[url]["pem"] != "other"
main.pins = P
assert code_of(main.certificate_trust(Req(None), {"address": url, "fingerprint": "NY"})) == 401
assert code_of(main.certificate_trust(Req(), {"address": url, "fingerprint": "X"})) == 409
async def cams(): return []
main.ss.list_cameras = cams
assert run(main.certificate_trust(Req(), {"address": url, "fingerprint": "NY", "confirm": "pw"}))["certificates"] == [] and config.get("pins")[url]["pem"] == "other"
# renewed by an ordinary issuer for the same name: nothing to approve
config.update(lambda d: d["pins"].__setitem__(url, {"pem": "first", "names": ["nas.example"], "since": 1}))
tls._look = lambda h, p: {"pem": "other", "names": ["nas.example"], "since": 2}
assert run(P.recheck(url)) is True and P.pending() == []
tls._look, tls.fingerprint = look, fp
print("G certificates OK")

# ---- sizes: without a login only small requests are read
async def through(size, cookie=b"", path="/api/settings"):
    got = []
    async def app(scope, receive, send): await receive(); got.append("read")
    async def receive(): return {"type": "http.request", "body": b"x" * size, "more_body": False}
    async def out(m): got.append(m.get("status"))
    await net.BodyLimit(app, logged_in=main._cookie_logged_in)({"type": "http", "path": path, "headers": [(b"content-length", str(size).encode()), (b"cookie", cookie)]}, receive, out)
    return got[0]
good = f"a=1; {auth.SESSION_COOKIE}={Req().cookies[auth.SESSION_COOKIE]}".encode()
assert run(through(1000)) == "read" and run(through(net.MAX_ANONYMOUS + 1)) == 413 and run(through(net.MAX_ANONYMOUS + 1, good)) == "read"
print("H sizes OK")

# ---- long texts are handled quickly, files are private, one reaction a second
t0 = time.time()
for s in ("a" * 200000, "a:" * 100000, "://" * 60000, "http" * 50000): main.safe_error(RuntimeError(s))
assert time.time() - t0 < 1, time.time() - t0
if os.name == "posix":
    storage.protect(); assert not os.stat(os.path.join(os.environ["SYNOARGUS_DATA"], "config.json")).st_mode & 0o077
assert main._num("<b>") is None and main._num(5) == 5 and main._num(True) is None
assert code_of(main.camera_snapshot("Yard", Req(headers={"sec-fetch-site": "cross-site"}))) == 403
async def values(cam): return 80, 5, 1, 99, None
main.calib.md_view = values
run(main.calibration_post("Yard", Req(), {"action": "start", "hours": 12}))
async def react():
    main.engine.grab = lambda cam: (_ for _ in ()).throw(RuntimeError("no picture"))
    for _ in range(20): await main.calib.on_reaction("Yard", config.get("cameras")["Yard"])
run(react())
with sqlite3.connect(os.path.join(os.environ["SYNOARGUS_DATA"], "history.db")) as con:
    assert con.execute("SELECT count(*) FROM calib_samples").fetchone()[0] == 1
print("I limits OK")

# ---- after UNLOCK the settings are as before
os.environ["SYNOARGUS_UNLOCK"] = "1"
assert code_of(main.get_config(Req("stranger"))) == 200 and auth.dsm_login_on(config); os.environ.pop("SYNOARGUS_UNLOCK")
assert config.get("auth", "allowed_users") == ["anna"] and code_of(main.get_config(Req("stranger"))) == 401 and code_of(main.get_config(Req())) == 200
print("ALL build 26 OK")
