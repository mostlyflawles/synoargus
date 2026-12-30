"""Login to Surveillance Station: a wrong password must not lead to many login attempts (DSM blocks the address
after a few), a notification is sent once when it stops working and once when it works again."""
import asyncio, os, time, types
import _env; HERE = _env.setup()
os.environ["SYNOARGUS_DATA"] = os.path.join(HERE, "data"); os.environ["SYNOARGUS_MODELS"] = os.path.join(HERE, "models")
from app import main, auth, synology
from app.config import config
from app.synology import SynologyError
run = asyncio.run


class Req:
    def __init__(self):
        self.cookies = {auth.SESSION_COOKIE: auth.make_session(config.get("secret"), "anna", "dsm")}
        self.client = types.SimpleNamespace(host="192.168.1.5"); self.headers = {}
        self.url = types.SimpleNamespace(scheme="http", netloc="nas:8686")
R = Req()
config.update(lambda d: (d["synology"].update({"url": "http://nas:5000", "user": "synoargus", "password": "old"}),
                         d["auth"].update({"allowed_users": ["anna"]}), d.__setitem__("setup_done", True)))

DSM = {"password": "new", "logins": 0, "calls": 0, "down": False}
class Resp:
    def __init__(self, j): self._j = j; self.headers = {"content-type": "application/json"}; self.status_code = 200
    def json(self): return self._j
class Client:
    async def post(self, url, data=None, **kw):
        if DSM["down"]: raise ConnectionError("down")
        DSM["logins"] += 1
        if data["passwd"] != DSM["password"]:
            return Resp({"success": False, "error": {"code": 400}})
        return Resp({"success": True, "data": {"sid": "S1"}})
    async def get(self, url, params=None, **kw):
        DSM["calls"] += 1
        return Resp({"success": True, "data": {"cameras": []}})
ss = main.ss
async def _client(): return Client()
ss._http = _client

NOTES = []
async def fake_send(n, event, jpeg):
    NOTES.append(event["message"]); return True, None
main.notifiers_mod.send = fake_send
config.update(lambda d: d.__setitem__("notifiers", [{"id": "n1", "type": "webhook", "name": "W", "enabled": True},
                                                    {"id": "n2", "type": "webhook", "name": "Off", "enabled": False}]))

async def many_calls(n):
    errs = 0
    for _ in range(n):
        try:
            await ss.list_cameras()
        except SynologyError:
            errs += 1
    await asyncio.sleep(0.05)       # the notification task
    return errs

# ---- wrong password: one login attempt, then no more until the settings change or the retry time has passed
assert run(many_calls(50)) == 50
assert DSM["logins"] == 1, DSM
st = ss.login_status()
assert st["ok"] is False and st["code"] == 400 and st["stopped"] and st["next"] - time.time() > 800, st
assert "400" in st["error"]
assert len(NOTES) == 1 and "Surveillance Station" in NOTES[0] and "400" in NOTES[0], NOTES   # only enabled notifiers
# concurrent callers do not each try to log in
async def gather():
    return await asyncio.gather(*(ss.list_cameras() for _ in range(20)), return_exceptions=True)
res = run(gather()); assert all(isinstance(r, SynologyError) for r in res) and DSM["logins"] == 1
print("A wrong password: one attempt, one notification OK")

# ---- the status endpoint and /api/status show it
assert run(main.synology_status(R))["ok"] is False

# ---- retry time passed: one more attempt (still wrong), no second notification
ss.login_fail["next"] = time.time() - 1
assert run(many_calls(10)) == 10 and DSM["logins"] == 2 and len(NOTES) == 1
assert ss.login_status()["attempts"] == 2

# ---- new password saved under Settings: tried at once, works, a notification that it works again
async def dsm_check(url, verify, user, password, otp=None):
    if password != DSM["password"]: raise SynologyError(400, auth=True)
    return True
main.dsm_login_check = dsm_check
run(main.put_settings(R, {"synology": {"password": "new"}}))
assert run(many_calls(5)) == 0 and DSM["logins"] == 3
assert ss.login_status() == {"ok": True}
assert len(NOTES) == 2 and "igen" in NOTES[1], NOTES
print("B retry after the wait, saving settings tries at once, recovery notification OK")

# ---- the NAS does not answer: growing waits, notification only after a while
ss.sid = None; DSM["down"] = True
assert run(many_calls(5)) == 5
st = ss.login_status(); assert st["code"] == 0 and not st["stopped"] and 5 < st["next"] - time.time() <= 10, st
assert len(NOTES) == 2
for i in range(3):
    ss.login_fail["next"] = time.time() - 1; run(many_calls(1))
st = ss.login_status(); assert st["attempts"] == 4 and st["next"] - time.time() > 70, st
assert len(NOTES) == 3, NOTES
DSM["down"] = False; ss.login_fail["next"] = time.time() - 1
assert run(many_calls(1)) == 0 and len(NOTES) == 4
print("C network errors: backoff, late notification OK")

# ---- the "try again now" button
DSM["password"] = "newer"; ss.sid = None
run(many_calls(3)); logins = DSM["logins"]
st = run(main.synology_retry(R)); assert st["ok"] is False and DSM["logins"] == logins + 1
DSM["password"] = "new"
assert run(main.synology_retry(R))["ok"] is True
print("D retry now OK")

# ---- notification can be turned off
config.update(lambda d: d["synology"].update({"notify_login": False}))
DSM["password"] = "x"; ss.sid = None; n = len(NOTES)
run(many_calls(2)); assert len(NOTES) == n
DSM["password"] = "new"; ss.reset(); run(many_calls(1)); assert len(NOTES) == n
assert main.validate is not None
print("E notification off OK")

# ---- DSM login to SynoArgus: 401 also tries a Surveillance Station session
SESS = []
class C2:
    async def __aenter__(self): return self
    async def __aexit__(self, *a): pass
    async def post(self, url, data=None):
        SESS.append(data["session"])
        return Resp({"success": data["session"] == "SurveillanceStation", "data": {"sid": "x"}, "error": {"code": 401}})
    async def get(self, *a, **k): return Resp({})
synology._client = lambda verify: C2()
assert run(synology.dsm_login_check("http://nas:5000", False, "synoargus", "pw")) is True
assert SESS == ["SynoArgus", "SurveillanceStation"], SESS
print("F 401 tries Surveillance Station OK")
print("ALL login OK")
