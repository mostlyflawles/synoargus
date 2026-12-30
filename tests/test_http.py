"""Runs the real web server (FastAPI, Starlette, uvicorn) against a small stand-in for the NAS: headers, origin
check, size limit, session, live video address and recordings. Skipped if the packages are not installed."""
import http.server, json, os, socket, sys, tempfile, threading, time
from urllib.parse import parse_qs, urlparse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
try:
    import fastapi, httpx, uvicorn, websockets.sync.client as wsc   # noqa: E401
except ImportError as e:
    print("skipped:", e); sys.exit(0)
tmp = tempfile.mkdtemp(prefix="synoargus-http-")
os.environ["SYNOARGUS_DATA"] = os.path.join(tmp, "data"); os.environ["SYNOARGUS_MODELS"] = os.path.join(tmp, "models")
os.environ["TZ"] = "UTC"; os.environ.pop("SYNOARGUS_UNLOCK", None)

REC = os.urandom(700_000)
class Nas(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def reply(self, q):
        api, method = q.get("api", [""])[0], q.get("method", [""])[0]
        if api.endswith("Recording") and method == "Download":
            self.send_response(200); self.send_header("Content-Type", "video/mp4"); self.send_header("Content-Length", str(len(REC))); self.end_headers()
            return self.wfile.write(REC)
        d = {"success": True, "data": {}}
        if method == "login":
            d = {"success": True, "data": {"sid": "S"}} if q.get("passwd") == ["ok"] else {"success": False, "error": {"code": 400}}
        elif method == "List" and api.endswith("Camera"): d["data"] = {"cameras": [{"id": 1, "newName": "Yard"}]}
        elif method == "List": d["data"] = {"recordings": [{"id": 9, "cameraId": 1, "startTime": int(time.time()) - 900, "stopTime": int(time.time()) - 100}]}
        b = json.dumps(d).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self): self.reply(parse_qs(urlparse(self.path).query))
    def do_POST(self): self.reply(parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode()))
nas = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Nas); threading.Thread(target=nas.serve_forever, daemon=True).start()
NAS = f"http://127.0.0.1:{nas.server_port}"

from app import main
from app.config import config
s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=port, log_level="warning", proxy_headers=False, timeout_graceful_shutdown=2))
th = threading.Thread(target=server.run, daemon=True); th.start()
for _ in range(100):
    if server.started: break
    time.sleep(0.1)
assert server.started, "the server did not start"
HOST = f"127.0.0.1:{port}"; U = f"http://{HOST}"
c = httpx.Client(base_url=U, timeout=20)

# ---- headers, page and files
r = c.get("/"); assert r.status_code == 200 and "script-src 'self';" in r.headers["content-security-policy"] and r.headers["x-frame-options"] == "DENY"
import re
assert not re.search(r"<script(?![^>]*\ssrc=)[^>]*>|\son[a-z]+=", r.text), "inline script in index.html would be stopped by the policy"
for f in re.findall(r'(?:src|href)="(/[^"]+)"', r.text): assert c.get(f).status_code == 200, f
for f in ("/manifest.webmanifest", "/sw.js"): assert c.get(f).status_code == 200
st = c.get("/api/state").json(); assert st["setup_allowed"] and st["https"] is False and st["config_error"] is False

# ---- setup: refused from another page, then works
assert c.post("/api/language", json={"language": "en"}).status_code in (401, 409)
body = {"synology": {"url": NAS, "user": "svc", "password": "ok"}, "login_user": "mittkonto", "login_password": "ok", "timezone": "UTC"}
for h in ({"Origin": "http://evil.example"}, {"Sec-Fetch-Site": "same-site"}, {"Origin": "null"}): assert c.post("/api/setup", json=body, headers=h).status_code == 403
r = c.post("/api/setup", json={**body, "code": "AAAA-AAAA"}); assert r.status_code == 403 and main.setup_code() not in r.text
body["code"] = main.setup_code().lower().replace("-", " ")
r = c.post("/api/setup", json=body, headers={"Origin": U}); assert r.status_code == 200 and r.json()["cameras"] == 1, r.text
assert "httponly" in r.headers["set-cookie"].lower() and "samesite=lax" in r.headers["set-cookie"].lower()
assert c.post("/api/setup", json=body).status_code == 409
assert c.get("/api/config").json()["config"]["synology"]["password"] == main.MASK

# ---- webhooks keep working without origin, other changes do not
tok = config.get("trigger_token")
assert c.post(f"/api/mode?token={tok}", headers={"Origin": "http://hub.local"}).status_code == 200 and httpx.get(f"{U}/api/control?token={tok}").status_code == 200
assert c.post("/api/mode/set", json={"mode": "home"}, headers={"Origin": "http://hub.local"}).status_code == 403
assert c.post("/api/mode/set", json={"mode": "home"}, headers={"Origin": U}).status_code == 200

# ---- size limit, with and without Content-Length
big = b'{"a":"' + b"x" * 1_200_000 + b'"}'
assert c.put("/api/settings", content=big, headers={"Content-Type": "application/json"}).status_code == 413
assert c.put("/api/settings", content=iter([big[:600_000], big[600_000:]]), headers={"Content-Type": "application/json"}).status_code == 413
assert c.post("/api/import", content=big, headers={"Content-Type": "application/json"}).status_code == 400      # larger allowed, but not a SynoArgus file

# ---- recording in parts
t = time.time() - 500
r = c.get("/api/overview/recording", params={"cam": "Yard", "t": t, "length": 60}); assert r.status_code == 200 and r.content == REC, (r.status_code, len(r.content))
r = c.get("/api/overview/recording", params={"cam": "Yard", "t": t, "length": 60}, headers={"Range": "bytes=1000-1999"}); assert r.status_code == 206 and r.content == REC[1000:2000]

# ---- live video: only from the own page and only logged in
def ws(origin, cookie=True):
    h = {"Cookie": "; ".join(f"{k}={v}" for k, v in c.cookies.items())} if cookie else {}
    try:
        with wsc.connect(f"ws://{HOST}/api/live/ws?cam=Yard", origin=origin, additional_headers=h): return "open"
    except Exception as e: return type(e).__name__
main.streams.binary = "x"; seen = []
async def ensure(force=False): seen.append(1); return {}
main.streams.ensure = ensure
ws("http://evil.example"); ws(U, cookie=False); assert not seen
ws(U); assert seen

# ---- log out everywhere
other = httpx.Client(base_url=U, cookies=dict(c.cookies)); assert other.get("/api/config").status_code == 200
assert c.post("/api/logout-all").status_code == 200 and other.get("/api/config").status_code == 401
assert c.post("/api/login", json={"user": "mittkonto", "password": "no"}).status_code == 401
assert c.post("/api/login", json={"user": "mittkonto", "password": "ok"}).status_code == 200 and c.get("/api/config").status_code == 200
server.should_exit = True; th.join(10); assert not th.is_alive()
print("ALL http OK", "fastapi", fastapi.__version__, flush=True)
os._exit(0)
