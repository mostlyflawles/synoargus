"""SynoArgus – AI-larm för Synology Surveillance Station."""
import asyncio
import contextvars
import base64
import collections
import contextlib
import hmac
import io
import json
import logging
import os
import random
import re
import secrets
import shutil
import time
from copy import deepcopy
from datetime import datetime
from urllib.parse import urlsplit, urlunsplit

import httpx
from fastapi import Body, FastAPI, HTTPException, Request, WebSocket
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from . import auth, i18n, net, notifiers, storage, validate
from .config import (CAPTURE_DIR, COMMON_TYPES, DEFAULT_MODEL, GITHUB_REPO, MODEL_DIR, TYPE_GROUPS, TYPE_NAMES_SV,
                     USER_MODEL_DIR, camera_defaults, config)
from .detector import COCO as COCO_TYPES
from .detector import Detector
from .engine import Engine
from .evaluate import ModelEvaluator
from .filters import draw
from .i18n import lang, tr
from .modes import ModeManager, SPECIAL as SPECIAL_MODES
from .calibration import BusyError, CalibrationManager
from . import calibration as calibration_mod
from . import dispatch
from . import mp4info
from . import notifiers as notifiers_mod
from . import streams as streams_mod
from . import synology as synology_mod
from . import tls
from . import watch as watch_mod
from .synology import (CERT, SurveillanceStation, SynologyError, cert_error, dsm_login_check, find_md_params, find_rules,
                       reachable)
from .version import APP_BUILD, APP_BUILD_DATE, APP_NAME, APP_VERSION

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
# httpx loggar annars varje anrop med hela adressen (sessions-id, bot-nycklar, webhook-adresser)
for _name in ("httpx", "httpcore"):
    logging.getLogger(_name).setLevel(logging.WARNING)
log = logging.getLogger("synoargus")

HERE = os.path.dirname(__file__)
MASK = "********"


@contextlib.asynccontextmanager
async def lifespan(_app):
    await startup()
    yield
    await shutdown()


app = FastAPI(title=APP_NAME, docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)


def _cookie_logged_in(header):
    """Gäller inloggningen i rubriken Cookie? Avgör hur stora anrop som tas emot."""
    m = re.search(r"(?:^|;\s*)" + auth.SESSION_COOKIE + r"=([^;\s]+)", header or "")
    user = auth.session_user(config, m.group(1)) if m else None
    return bool(user and config.get("setup_done") and auth.user_allowed(config, user))


app.add_middleware(net.BodyLimit, logged_in=_cookie_logged_in)
pins = auth.pins = synology_mod.pins = tls.Pins(config)
ss = SurveillanceStation(config)
detector = Detector(MODEL_DIR, USER_MODEL_DIR)
engine = Engine(config, ss, detector)
modes = ModeManager(config, ss, engine._note)
engine.modes = modes
_fails = {}  # nyckel (adress, konto …) -> [tidpunkter för misslyckade inloggningar]
_setup_lock = asyncio.Lock()
_update = {"checked": 0, "data": None}


def err(code, text, **kw):
    return HTTPException(code, tr(text, **kw))


unlocked = auth.unlocked

# ---- engångskod för installationen: visas bara i containerns logg, så att ingen annan hinner före
CODE_CHARS = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
_setup_code = None


def setup_code():
    global _setup_code
    if not _setup_code:
        c = "".join(secrets.choice(CODE_CHARS) for _ in range(8))
        _setup_code = f"{c[:4]}-{c[4:]}"
    return _setup_code


def setup_code_ok(given):
    def plain(s):
        return re.sub(r"[^A-Z0-9]", "", str(s or "").upper()[:40])
    return hmac.compare_digest(plain(given), plain(setup_code()))


# ------------------------------------------------------------------ tidszon

def apply_timezone(tz):
    from zoneinfo import ZoneInfo
    ZoneInfo(tz)  # kastar fel om okänd
    os.environ["TZ"] = tz
    try:
        time.tzset()
    except AttributeError:
        pass


# ------------------------------------------------------------------ hjälpare

def client_ip(request):
    peer = request.client.host if request.client else ""
    return auth.real_ip(peer, request.headers.get("x-forwarded-for"))


def _via_proxy(request):
    """Anropet kommer från en omvänd proxy på hemnätet (t.ex. DSM) som har satt X-Forwarded-rubriker."""
    peer = request.client.host if request.client else ""
    return bool(request.headers.get("x-forwarded-for")) and auth.is_private(peer)


def is_https(request):
    if _via_proxy(request):
        proto = (request.headers.get("x-forwarded-proto") or "").split(",")[0].strip().lower()
        if proto in ("http", "https"):
            return proto == "https"
    return request.url.scheme == "https"


def base_url(request):
    """Adressen som webbläsaren använde (https bakom en omvänd proxy)."""
    host = request.headers.get("host") or request.url.netloc
    if _via_proxy(request):
        host = (request.headers.get("x-forwarded-host") or host).split(",")[0].strip()
    if not re.match(r"^[A-Za-z0-9.\-:\[\]]+$", host or ""):
        host = request.url.netloc
    return f"{'https' if is_https(request) else 'http'}://{host}"


def app_base(request):
    """Adressen till SynoArgus i länkar och webhooks: den som är sparad, annars den som används just nu."""
    return (config.get("public_url") or base_url(request)).rstrip("/")


def own_hosts(request):
    hosts = [request.headers.get("host"), net_host(config.get("public_url"))]
    if _via_proxy(request):
        hosts.append((request.headers.get("x-forwarded-host") or "").split(",")[0])
    return [h for h in hosts if h]


def net_host(url):
    m = re.match(r"^https?://([^/?#]+)", url or "")
    return m.group(1) if m else ""


def from_own_page(request):
    """Kommer anropet från SynoArgus egen sida? Webbläsaren talar om det, och en annan sida kan inte ändra det.
    Program utan webbläsare skickar ingen av rubrikerna; de har inte heller användarens inloggning."""
    site = (request.headers.get("sec-fetch-site") or "").lower()
    if site:
        return site in ("same-origin", "none")
    origin = request.headers.get("origin")
    return origin is None or auth.same_host(origin, *own_hosts(request))


# Anrop från andra system: de skyddas av nyckeln i adressen i stället för av inloggningen
WEBHOOK_PATHS = ("/api/control", "/api/mode", "/api/notify", "/api/watch")


def is_webhook(path):
    return path in WEBHOOK_PATHS or path.startswith("/api/trigger/")


def current_user(request):
    return auth.session_user(config, request.cookies.get(auth.SESSION_COOKIE, ""))


def session_method(request):
    return (auth.verify(config.get("secret"), request.cookies.get(auth.SESSION_COOKIE, "")) or {}).get("m")


def check_config():
    if config.damaged:
        raise err(503, "Inställningsfilen är skadad. Återställ config.json (se Felsökning i guiden) och starta om.")


def require(request):
    check_config()
    if not config.get("setup_done"):
        raise err(409, "Installationen är inte klar")
    user = current_user(request)
    if not user or not auth.user_allowed(config, user):
        raise err(401, "Inte inloggad")
    return user


def set_session(resp, request, user, method):
    resp.set_cookie(auth.SESSION_COOKIE, auth.make_session(config.get("secret"), user, method, config.get("session_epoch") or 0),
                    max_age=auth.SESSION_DAYS * 86400, httponly=True, samesite="lax",
                    secure=is_https(request))
    resp.set_cookie(auth.DEVICE_COOKIE, auth.make_device(config.get("secret"), user),
                    max_age=auth.DEVICE_DAYS * 86400, httponly=True, samesite="lax", secure=is_https(request))


# Så många fel på 5 minuter. "dsm" och "known" räknar det som når DSM: DSM spärrar SynoArgus adress efter (normalt) 10
# fel, och då slutar även larmen att fungera. Utifrån, hemnätet och webbläsare som har varit inloggade förut ("known")
# har var sin andel, tillsammans 9, så att andras gissningar inte stänger ute er.
LIMITS = {"ip": 5, "user": 10, "peer": 20, "dsm:outside": 3, "dsm:home": 4, "known": 2, "confirm": 5, "sso": 10}


def limit(key):
    return LIMITS.get(key) or LIMITS[key.split(":", 1)[0]]


def too_many(*keys):
    """Spärr mot gissningar."""
    now = time.time()
    for k in [k for k, v in _fails.items() if not v or now - v[-1] > 300]:
        del _fails[k]
    for k in keys:
        lst = [t for t in _fails.get(k, []) if now - t < 300]
        if lst:
            _fails[k] = lst
        if len(lst) >= limit(k):
            return True
    return False


def failed(*keys):
    """Räknar ett försök. Görs innan svaret är känt, så att många samtidiga försök inte slinker förbi.
    Returnerar tiden, som forgive() tar bort om försöket lyckades."""
    now = time.time()
    for k in keys:
        _fails.setdefault(k, []).append(now)
    if len(_fails) > 5000:      # håll minnet begränsat vid en attack, men glöm aldrig en spärr som gäller
        loose = [k for k, v in _fails.items() if k not in keys and k not in LIMITS and len(v) < limit(k)]
        for k in sorted(loose, key=lambda k: (len(_fails[k]), _fails[k][-1]))[:2500]:
            del _fails[k]
    return now


def forgive(stamp, *keys):
    for k in keys:
        lst = _fails.get(k)
        if lst and stamp in lst:
            lst.remove(stamp)
            if not lst:
                del _fails[k]


def login_keys(request, user=None):
    ip = client_ip(request)
    keys = ["ip:" + ip]
    if user:
        keys.append("user:" + user.lower()[:100])
    if _via_proxy(request):         # X-Forwarded-For kan vara påhittad av någon på hemnätet
        # NAS:ens egen proxy kommer från Dockers adress och får fler försök. Alla andra räknas även som sig själva.
        peer = request.client.host
        keys.append(("peer:" if peer == auth.gateway() or peer.startswith("127.") else "ip:") + peer)
    return list(dict.fromkeys(keys)), "dsm:" + ("home" if auth.is_private(ip) else "outside")


def login_allowed(request, *keys):
    """Räknar ett inloggningsförsök. Returnerar (tid, nycklar) till forgive(), eller 429. En webbläsare som har varit
    inloggad förut har egna försök kvar när de andra är slut."""
    if too_many(*keys):
        if not auth.known_device(config, request.cookies.get(auth.DEVICE_COOKIE, "")) or too_many("known"):
            raise err(429, "För många försök, vänta 5 minuter")
        keys = ("known",)
    return failed(*keys), keys


def invalid(e):
    return err(400, "Ogiltigt värde: {field}", field=e.args[0] if e.args else "?")


SECRET_PATHS = [("synology", "password"), ("auth", "sso", "client_secret")]


EXPORT_SECRET_FIELDS = ("url", "topic")     # webhook-adresser och ntfy-ämnen kan innehålla nycklar


INTERNAL = ("secret", "session_epoch", "sessions", "pins")      # lämnar aldrig servern


def shown_stream(url):
    """Kamerans adress som den visas för den som är inloggad: med lösenord och nycklar dolda."""
    try:
        u = urlsplit(url)
        where = u.netloc
        if "@" in where:
            login, _, host = where.rpartition("@")
            where = f"{login.split(':')[0]}:{MASK}@{host}" if ":" in login else where
        hide = re.sub(r"(?i)((?:^|[&;])[^=&;]*(?:pass|pwd|psw|token|key|auth|secret|sid)[^=&;]*=)[^&;]+",
                      lambda m: m.group(1) + MASK, u.query)
        path = re.sub(r"(?i)((?:pass(?:word|wd)?|pwd|psw|token|key)=)[^&;/_]+", lambda m: m.group(1) + MASK, u.path)
        out = urlunsplit((u.scheme, where, path, hide, u.fragment))
        return MASK if "@" in u.path + u.fragment else out          # ett lösenord med / i: visa inget
    except ValueError:
        return MASK


def real_stream(url, old):
    """Adressen som ska sparas. Är den oförändrad behålls det dolda lösenordet, annars måste det skrivas igen."""
    if MASK not in url:
        return url
    if old and url in (MASK, shown_stream(old)):
        return old
    raise err(400, "Videoadressen är ändrad. Skriv lösenordet i den igen, så att det sparade inte skickas till fel ställe.")


def masked(d, export=False):
    d = deepcopy(d)
    for path in SECRET_PATHS:
        cur = d
        for p in path[:-1]:
            cur = cur.get(p, {})
        if cur.get(path[-1]):
            cur[path[-1]] = MASK
    for c in (d.get("cameras") or {}).values():
        if c.get("stream_url"):             # kan innehålla kamerans lösenord
            c["stream_url"] = MASK if export else shown_stream(c["stream_url"])
    for n in d.get("notifiers", []):
        for k in notifiers.SECRET_FIELDS + (EXPORT_SECRET_FIELDS if export else ()):
            if n.get(k):
                n[k] = MASK
    for k in INTERNAL:
        d.pop(k, None)
    if export:
        d.pop("trigger_token", None)        # nyckeln till webhooks är också hemlig
    return d


def masked_config():
    return masked(config.get())


# ---- sparade lösenord hör ihop med adressen de skickas till
def _notifier_home(n):
    """Vart notifieringens lösenord skickas."""
    kind = n.get("type")
    if kind == "webhook":
        return kind, net.origin(n.get("url"))
    if kind in ("mqtt", "email"):
        return kind, str(n.get("host") or "").strip().lower(), str(n.get("port") or "")
    if kind == "ntfy":
        return kind, net.origin(n.get("server") or "https://ntfy.sh")
    return (kind,)


def guard_secrets(new, old, fields, home, what, missing=None):
    """Går lösenordet till en ny adress ska det skrivas igen: ett sparat (dolt) lösenord får aldrig följa med dit.
    Med missing (import) töms fältet och what läggs till i listan, annars blir det ett fel."""
    if not isinstance(new, dict) or not old:
        return
    seen = {**old, **{k: v for k, v in new.items() if v != MASK}}
    if home(seen) == home(old):
        return
    lost = [f for f in fields if old.get(f) and new.get(f, MASK) == MASK]
    if not lost:
        return
    if missing is None:
        raise err(400, "Adressen för {what} är ändrad. Skriv lösenordet eller nyckeln igen, så att det sparade inte "
                       "skickas till fel ställe.", what=what)
    for f in lost:
        new[f] = ""
    missing.append(what)


def guard_settings(new, old, missing=None):
    guard_secrets(new.get("synology"), old.get("synology"), ("password",), lambda d: net.origin(d.get("url")),
                  "Surveillance Station", missing)
    a = new.get("auth")
    guard_secrets(a.get("sso") if isinstance(a, dict) else None, (old.get("auth") or {}).get("sso"),
                  ("client_secret",), lambda d: net.origin(d.get("issuer")), "SSO", missing)


# ---- NAS-adressen och vem som får logga in: där räcker det inte att vara inloggad
def _sign_in(a):
    """Det i inloggningen som avgör vem som kommer in."""
    sso = a.get("sso") or {}
    out = {"dsm": bool(a.get("dsm_login", True)),
           "users": sorted({u.strip().lower() for u in a.get("allowed_users") or [] if u.strip()}),
           "sso": bool(sso.get("enabled")), "issuer": (sso.get("issuer") or "").rstrip("/"),
           "client": sso.get("client_id") or ""}
    if out["sso"]:
        out.update(secret=sso.get("client_secret") or "", redirect=sso.get("redirect_url") or "",
                   tls=sso.get("verify_tls"))
    return out


def sensitive_change(old, new):
    """Vad i new som kräver lösenordet: "nas" (adressen eller kontot), "login" (vem som får logga in) eller ingenting."""
    a, b = old["synology"], {**old["synology"], **(new.get("synology") or {})}
    if a.get("url") and net.origin(a["url"]) + (a["url"].rstrip("/"),) != net.origin(b["url"]) + (b["url"].rstrip("/"),):
        return "nas"
    na = new.get("auth") or {}
    auth_new = {**old["auth"], **na, "sso": {**(old["auth"].get("sso") or {}), **(na.get("sso") or {})}}
    if _sign_in(old["auth"]) != _sign_in(auth_new):
        return "login"
    if (a.get("user"), a.get("password")) != (b.get("user"), b.get("password")):
        return "account"
    return None


def confirm_password(old, given):
    """Lösenordet till NAS-kontot, jämfört med det sparade. Då fungerar det även när NAS:en inte svarar."""
    saved = old["synology"].get("password") or ""
    if not saved:               # inget att jämföra med (t.ex. efter en import utan lösenord)
        return
    ask = err(428, "Skriv lösenordet som är sparat för {u} i Surveillance Station för att bekräfta ändringen.",
              u=old["synology"].get("user") or "?")
    if not given:
        raise ask
    if too_many("confirm"):
        raise err(429, "För många försök, vänta 5 minuter")
    stamp = failed("confirm")
    if not hmac.compare_digest(str(given).encode("utf-8", "replace"), saved.encode("utf-8", "replace")):
        raise err(428, "Fel lösenord. Skriv det som är sparat för {u} i Surveillance Station.",
                  u=old["synology"].get("user") or "?")
    forgive(stamp, "confirm")


async def confirm_change(old, new, given):
    what = sensitive_change(old, new)
    if not what:
        return
    same = (old["synology"].get("user") or "").lower() == ((new.get("synology") or {}).get("user") or old["synology"].get("user") or "").lower()
    if what == "account" and same and not given:
        # Nytt lösenord för samma konto: godtas om NAS:en godtar det. Ett annat konto räcker inte, då skulle den som är
        # inloggad kunna byta till sitt eget och sedan svara med dess lösenord.
        s = {**old["synology"], **new["synology"]}
        if too_many("confirm"):
            raise err(429, "För många försök, vänta 5 minuter")
        stamp = failed("confirm")
        try:
            await dsm_login_check(s["url"], bool(s.get("verify_tls")), s.get("user") or "", s.get("password") or "")
            forgive(stamp, "confirm")
            return
        except SynologyError as e:
            if e.code not in (0, 403):
                raise err(428, "NAS:en godtog inte det nya lösenordet: {e} Vill du spara det ändå, skriv det gamla "
                               "lösenordet för {u}.", e=str(e).rstrip(".") + ".", u=old["synology"].get("user") or "?")
            forgive(stamp, "confirm")
    confirm_password(old, given)


def guard_notifiers(items, old_list, missing=None):
    old = {n.get("id"): n for n in old_list or []}
    for n in items:
        o = old.get(n.get("id"))
        fields = notifiers.SECRET_FIELDS + tuple(f for f in EXPORT_SECRET_FIELDS if n.get(f) == MASK)
        guard_secrets(n, o, fields, _notifier_home, n.get("name") or n.get("type"), missing)


def unmask(new, old):
    """Ersätter MASK med befintligt värde."""
    if not isinstance(new, dict):
        return new
    old = old if isinstance(old, dict) else {}
    out = {}
    for k, v in new.items():
        if v == MASK:
            out[k] = old.get(k, "")
        else:
            out[k] = unmask(v, old.get(k))
    return out


def unmask_notifiers(new_list, old_list):
    old = {n.get("id"): n for n in old_list or []}
    return [unmask(n, old.get(n.get("id"), {})) for n in new_list or []]


def safe_error(e):
    """Felmeddelande utan adresser (de kan innehålla nycklar)."""
    text = (str(e) or type(e).__name__)[:2000]
    return re.sub(r"\b[a-z][a-z0-9+]{0,20}://\S+", "<url>", text)[:500]


def cam_or_404(name):
    cam = (config.get("cameras") or {}).get(name)
    if not cam:
        raise err(404, "Okänd kamera")
    return cam


# ------------------------------------------------------------------ uppdateringskoll

def _ver(s):
    return tuple(int(x) for x in re.findall(r"\d+", s or "")[:4]) or (0,)


async def check_update(force=False):
    if not force and _update["data"] and time.time() - _update["checked"] < 3600:
        return _update["data"]
    data = {"current": APP_VERSION, "latest": None, "newer": False, "url": None, "notes": None,
            "repo": GITHUB_REPO, "error": None}
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "SynoArgus"}
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest", headers=headers)
            if r.status_code == 200:
                j = r.json()
                data.update(latest=j.get("tag_name"), url=j.get("html_url"), notes=(j.get("body") or "")[:3000])
            else:
                r = await c.get(f"https://api.github.com/repos/{GITHUB_REPO}/tags", headers=headers)
                r.raise_for_status()
                tags = [t["name"] for t in r.json() if re.match(r"v?\d", t.get("name", "")) and "-" not in t["name"]]   # inte testversioner
                if tags:
                    latest = max(tags, key=_ver)
                    data.update(latest=latest, url=f"https://github.com/{GITHUB_REPO}/releases")
        if data["latest"]:
            data["newer"] = _ver(data["latest"]) > _ver(APP_VERSION)
    except Exception as e:
        data["error"] = safe_error(e)
    _update.update(checked=time.time(), data=data)
    return data


# ------------------------------------------------------------------ start

async def startup():
    storage.init()
    calibration_mod.init_db()
    log.info("%s %s (bygge %s) startar", APP_NAME, APP_VERSION, APP_BUILD)
    try:
        apply_timezone(config.get("timezone") or "UTC")
    except Exception as e:
        log.warning("Ogiltig tidszon %s: %s", config.get("timezone"), e)
    dispatcher.load()
    if config.damaged:
        return          # låst: inget får köra med eller skriva över inställningarna
    asyncio.create_task(asyncio.to_thread(storage.protect))
    if not config.get("setup_done"):
        log.warning("Engångskod för installationen: %s  (one-time setup code). Skriv den i webbläsaren.", setup_code())
    elif config.get("sessions") is None:
        # första starten av bygge 26: det som redan är avstängt eller borttaget ska inte kunna börja gälla igen
        a = config.get("auth")
        before = {"dsm_login": True, "allowed_users": [], "sso": {**a["sso"], "enabled": True}}
        config.update(lambda d: auth.end_sessions(d, before, a))
    if unlocked():
        pins.forget()
        log.warning("SYNOARGUS_UNLOCK är satt: alla DSM-konton kan logga in så länge raden finns, och NAS:ens certifikat "
                    "sparas på nytt. Inställningarna för inloggning är oförändrade. Ta bort raden när du är klar.")

    async def load():
        try:
            await asyncio.to_thread(engine.ensure_model)
        except Exception as e:
            log.error("Modellen kunde inte laddas: %s", e)

    async def housekeeping():
        while True:
            try:
                n = await asyncio.to_thread(storage.cleanup, config.get("storage", "days_to_keep"))
                n += await asyncio.to_thread(storage.enforce_size, config.get("storage", "max_mb"))
                if n:
                    log.info("Rensade %d gamla händelser", n)
                await asyncio.to_thread(_rec_cache_clean)
            except Exception as e:
                log.warning("Rensning misslyckades: %s", e)
            await asyncio.sleep(600)

    async def update_loop():
        await asyncio.sleep(60)
        while True:
            await check_update(force=True)
            await asyncio.sleep(86400)

    asyncio.create_task(load())
    asyncio.create_task(housekeeping())
    asyncio.create_task(modes.loop())
    asyncio.create_task(calib.loop())
    asyncio.create_task(dispatcher.loop())
    await streams.start()
    asyncio.create_task(update_loop())
    await watch.resume()


LIVE_SOCKETS = set()            # öppna liveströmmar, stängs vid avstängning
LIVE_CHECK_S = 30               # så ofta kontrolleras att den som tittar fortfarande är inloggad
PLAYBACKS = collections.deque(maxlen=10)   # senaste uppspelningarna, för rådata
SHUTTING_DOWN = False


async def shutdown():
    """Stänger liveströmmar och go2rtc så att containern stoppar direkt (uvicorn väntar annars på öppna anslutningar)."""
    global SHUTTING_DOWN
    SHUTTING_DOWN = True
    for ws in list(LIVE_SOCKETS):
        try:
            await ws.close(code=1001)
        except Exception:
            pass
    for stop in (streams.stop, ss.logout):
        try:
            await asyncio.wait_for(stop(), 3)
        except Exception:
            pass


def csp(request):
    """Bara SynoArgus egna filer får köras, och ingen annan sida får visa SynoArgus i en ram."""
    host = net_host(base_url(request))
    return ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            f"media-src 'self' blob:; connect-src 'self' ws://{host} wss://{host}; object-src 'none'; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


# Det enda sidan behöver är helskärm och ljud (Översikt); allt annat som webbläsaren kan ge ut är avstängt
PERMISSIONS = "fullscreen=(self), autoplay=(self), picture-in-picture=(self), clipboard-write=(self), " + ", ".join(f"{x}=()" for x in (
    "camera", "microphone", "geolocation", "display-capture", "payment", "usb", "serial", "hid", "bluetooth", "midi",
    "accelerometer", "gyroscope", "magnetometer", "browsing-topics"))


@app.middleware("http")
async def headers(request, call_next):
    lg = request.headers.get("x-lang")
    token = i18n.request_lang.set(lg if lg in ("sv", "en") else None)
    path = request.url.path
    try:
        if request.method not in ("GET", "HEAD", "OPTIONS") and not is_webhook(path) and not from_own_page(request):
            log.info("Stoppade %s %s från en annan sida", request.method, path)
            resp = JSONResponse({"detail": tr("Ändringen kom från en annan sida än SynoArgus och stoppades. Använder du "
                                              "en egen adress? Skriv den som adress till SynoArgus under Inställningar.")},
                                status_code=403)
        else:
            resp = await call_next(request)
    finally:
        i18n.request_lang.reset(token)
    resp.headers["X-Robots-Tag"] = "noindex"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Cross-Origin-Resource-Policy"] = "same-origin"
    resp.headers["Content-Security-Policy"] = csp(request)
    resp.headers["Permissions-Policy"] = PERMISSIONS
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    elif request.url.path.startswith("/static/") and "cache-control" not in resp.headers:
        resp.headers["Cache-Control"] = "no-cache"     # fråga alltid servern (304 om filen är oförändrad)
    return resp


# ------------------------------------------------------------------ anrop från Surveillance Station / Homey

def check_token(token):
    check_config()
    if not config.get("setup_done"):
        raise err(409, "Installationen är inte klar")
    if not hmac.compare_digest(str(token).encode(), str(config.get("trigger_token")).encode()):
        raise err(403, "Fel token")


@app.api_route("/api/trigger/{camera}", methods=["GET", "POST"])
async def trigger(camera: str, token: str = ""):
    check_token(token)
    result = await engine.trigger(camera)
    return {"camera": camera, "result": result}


@app.api_route("/api/control", methods=["GET", "POST"])
async def control(token: str = "", camera: str = "all", action: str = "status"):
    """Slå på/av analys per kamera: ?camera=all|<namn>&action=on|off|toggle|status"""
    check_token(token)
    action = action.lower()
    if action not in ("on", "off", "toggle", "status"):
        raise err(400, "Okänd åtgärd (on, off, toggle eller status)")
    cams = config.get("cameras") or {}
    targets = list(cams) if camera.lower() == "all" else [camera]
    for t in targets:
        if t not in cams:
            raise err(404, "Okänd kamera")
    if action != "status":
        def apply(d):
            for t in targets:
                c = d["cameras"][t]
                c["enabled"] = (action == "on") or (action == "toggle" and not c.get("enabled", True))
        config.update(apply)
    cams = config.get("cameras") or {}
    return {"cameras": {n: bool(c.get("enabled", True)) for n, c in cams.items() if n in targets}}


@app.api_route("/api/mode", methods=["GET", "POST"])
async def mode_webhook(token: str = "", mode: str = "status"):
    """Byt läge från t.ex. Homey: ?mode=<id eller namn>|status"""
    check_token(token)
    if mode.lower() != "status":
        target = modes.resolve(mode)
        if not target:
            raise err(404, "Okänt läge")
        modes.set(target, "webhook")
    i = modes.info()
    return {"mode": i["current"], "name": i["name"], "modes": [{"id": m["id"], "name": modes.name(m["id"])}
                                                              for m in modes.modes()]}


# ------------------------------------------------------------------ installation och inloggning

@app.get("/api/state")
async def state(request: Request):
    user = current_user(request)
    ok = bool(user) and auth.user_allowed(config, user) and config.get("setup_done")
    a = config.get("auth")
    return {
        "app": APP_NAME, "version": APP_VERSION, "build": APP_BUILD, "build_date": APP_BUILD_DATE,
        "language": config.get("language") or "sv",
        "setup_done": config.get("setup_done"),
        "setup_allowed": not config.get("setup_done") and auth.is_private(client_ip(request)),
        "logged_in": bool(ok), "user": user if ok else None,
        "mode": modes.info() if ok else None,
        "priority": _priority() if ok else None,
        "evaluating": evaluator.running if ok else False,
        "watch": watch.running() if ok else None,
        "dsm_login": auth.dsm_login_on(config), "unlocked": unlocked(),
        "sso": auth.sso_enabled(config), "https": is_https(request), "config_error": config.damaged,
    }


@app.post("/api/language")
async def set_language(request: Request, body: dict = Body(...)):
    """Språket för larm och texter. Under installationen följer det med i /api/setup i stället."""
    lg = body.get("language")
    if lg not in ("sv", "en"):
        raise HTTPException(400, "sv | en")
    check_config()
    require(request)
    config.update(lambda d: d.__setitem__("language", lg))
    return {"ok": True}


@app.post("/api/setup")
async def setup(request: Request, body: dict = Body(...)):
    """Bara en installation i taget: den andra väntar och får sedan veta att det redan är klart."""
    async with _setup_lock:
        return await _setup(request, body)


async def _setup(request, body):
    check_config()
    if config.get("setup_done"):
        raise err(409, "Redan installerad")
    if not auth.is_private(client_ip(request)):
        raise err(403, "Installationen kan bara göras från hemnätet")
    keys, dsm = login_keys(request)
    if too_many(*keys):
        raise err(429, "För många försök, vänta 5 minuter")
    if not setup_code_ok(body.get("code")):
        failed(*keys)
        raise err(403, "Fel engångskod. Den står i loggen för containern synoargus i Container Manager.")
    syn = body.get("synology") if isinstance(body.get("synology"), dict) else {}
    text = [syn.get("url"), syn.get("user"), syn.get("password"), body.get("login_user"), body.get("login_password"),
            body.get("login_otp"), body.get("timezone")]
    if any(x is not None and (not isinstance(x, str) or len(x) > 500 or not validate.storable(x)) for x in text):
        raise invalid(validate.Invalid("synology"))
    url = (syn.get("url") or "").strip().rstrip("/")
    if not url.startswith(("http://", "https://")):
        raise err(400, "Adressen måste börja med http:// eller https://")
    if not net.plain_base(url):
        raise invalid(validate.Invalid("url"))
    await check_nas({"url": url})
    s = {"url": url, "user": (syn.get("user") or "").strip(), "password": syn.get("password") or "",
         "verify_tls": bool(syn.get("verify_tls")),
         "quality": syn.get("quality") if syn.get("quality") in ("high", "balanced", "low") else "high"}
    if too_many(dsm):           # varje försök räknas av DSM:s spärr, precis som en inloggning
        raise err(429, "För många försök, vänta 5 minuter")
    stamp = failed(*keys, dsm)
    ss.override = {**config.get("synology"), **s}       # sparas först när allt fungerar
    ss.reset()
    try:
        try:
            cams = await ss.list_cameras()
        except SynologyError as e:
            if e.code == 0:             # NAS:en svarade inte: inget försök hos DSM
                forgive(stamp, *keys, dsm)
            raise err(400, "Kunde inte ansluta till Surveillance Station: {e}", e=e)
        except Exception as e:
            raise err(400, "Kunde inte nå NAS:en: {e}", e=type(e).__name__)
        login_user = (body.get("login_user") or "").strip()
        if login_user:
            try:
                await dsm_login_check(url, s["verify_tls"], login_user, body.get("login_password") or "",
                                      body.get("login_otp") or None)
            except SynologyError as e:
                raise err(400, "Ditt DSM-konto: {e}", e=e)
        else:
            login_user = s["user"]
    except BaseException:
        ss.override = None
        ss.reset()
        raise
    forgive(stamp, *keys, dsm)
    tz = (body.get("timezone") or "").strip()

    def finish(d):
        d["synology"].update(s)
        d["setup_done"] = True
        d["sessions"] = {}
        if body.get("language") in ("sv", "en"):
            d["language"] = body["language"]
        d["auth"]["allowed_users"] = [login_user]
        d["public_url"] = d.get("public_url") or base_url(request)
        if tz:
            d["timezone"] = tz
        for c in cams:
            if c["name"] not in d["cameras"]:
                d["cameras"][c["name"]] = camera_defaults(c["name"], c["id"])
    if tz:
        try:
            apply_timezone(tz)
        except Exception:
            tz = ""
    config.update(finish)
    ss.override = None
    resp = JSONResponse({"ok": True, "cameras": len(cams), "user": login_user})
    set_session(resp, request, login_user, "dsm")
    return resp


_login_time = {"s": 0.5}       # hur länge ett nekat försök brukar ta hos DSM


@app.post("/api/login")
async def login(request: Request, body: dict = Body(...)):
    check_config()
    user = str(body.get("user") or "").strip()[:200]
    if not auth.dsm_login_on(config):
        raise err(400, "Inloggning med DSM-konto är avstängd, använd SSO")
    keys, dsm = login_keys(request, user)
    stamp, keys = login_allowed(request, *keys, dsm)
    # Samma svar, och ungefär samma väntan, vare sig kontot finns, är tillåtet eller har fel lösenord
    wrong = err(401, "Fel användarnamn eller lösenord. Stämmer uppgifterna kan kontot sakna behörighet eller vara "
                     "spärrat: orsaken står i loggen.")
    password, otp = str(body.get("password") or ""), str(body.get("otp") or "")
    if len(password) > 500 or len(otp) > 100 or not validate.storable(password + otp):
        raise wrong
    syn = config.get("synology")
    t0 = time.time()
    try:
        if not user or not user.isprintable() or not auth.user_allowed(config, user):
            await reachable(syn["url"], bool(syn.get("verify_tls")))        # svarar NAS:en inte är svaret det samma för alla
            log.info("Inloggning nekad: %r finns inte bland tillåtna konton", user)
            await asyncio.sleep(max(0.0, _login_time["s"] * random.uniform(0.8, 1.2) - (time.time() - t0)))
            raise wrong
        await dsm_login_check(syn["url"], bool(syn.get("verify_tls")), user, password, otp or None)
    except SynologyError as e:
        if e.code in (0, 403, CERT):          # NAS:en svarar inte, eller rätt lösenord men engångskod behövs
            forgive(stamp, *keys)
            if e.code == 403:
                raise HTTPException(428, str(e))
            log.warning("Inloggning: %s", e)
            raise err(502, "NAS:en visar ett annat certifikat än det som är sparat. Lösenordet skickades därför inte. Vad du "
                           "gör åt det står i guiden, under Felsökning.") if e.code == CERT \
                else err(502, "NAS:en svarar inte. Vänta en stund och försök igen. Orsaken står i loggen.")
        _login_time["s"] = min(3.0, 0.5 * _login_time["s"] + 0.5 * (time.time() - t0)) or 0.0
        log.warning("Inloggning nekad för %s: %s", user, e)
        if e.code == 404:
            raise HTTPException(401, str(e))
        raise wrong
    except HTTPException:
        raise
    except BaseException:
        forgive(stamp, *keys)
        raise
    forgive(stamp, *keys)
    resp = JSONResponse({"ok": True, "user": user})
    set_session(resp, request, user, "dsm")
    return resp


@app.get("/auth/sso")
async def sso_login(request: Request):
    try:
        url, cookie = await auth.sso_start(config)
    except Exception as e:
        log.warning("SSO kunde inte startas: %s", safe_error(e))
        return RedirectResponse("/?fel=sso", status_code=302)
    resp = RedirectResponse(url, status_code=302)
    resp.set_cookie(auth.STATE_COOKIE, cookie, max_age=600, httponly=True, samesite="lax", secure=is_https(request))
    return resp


@app.get("/auth/sso/callback")
async def sso_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    if error or not code:
        return RedirectResponse("/?fel=sso", status_code=302)
    keys, _ = login_keys(request)
    keys = ["sso:" + k for k in keys]
    if too_many(*keys):         # varje försök ger ett anrop till SSO-servern
        return RedirectResponse("/?fel=forsok", status_code=302)
    stamp = failed(*keys)
    try:
        user = await auth.sso_finish(config, code, state, request.cookies.get(auth.STATE_COOKIE))
        forgive(stamp, *keys)
    except Exception as e:
        log.warning("SSO misslyckades: %s", safe_error(e))
        return RedirectResponse("/?fel=sso", status_code=302)
    if not user.isprintable() or not auth.user_allowed(config, user):
        log.info("SSO nekad: %r finns inte bland tillåtna konton", user)
        return RedirectResponse("/?fel=behorighet", status_code=302)
    resp = RedirectResponse("/", status_code=302)
    resp.delete_cookie(auth.STATE_COOKIE)
    set_session(resp, request, user, "sso")
    return resp


@app.post("/api/logout")
async def logout(request: Request):
    """Inloggningen slutar gälla på servern, inte bara i webbläsaren."""
    if current_user(request) and not config.damaged:
        token = request.cookies.get(auth.SESSION_COOKIE, "")
        config.update(lambda d: auth.revoke(d, d["secret"], token))
        await close_ended()
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(auth.SESSION_COOKIE)
    return resp


@app.post("/api/logout-all")
async def logout_all(request: Request, body: dict = Body(default={})):
    """Loggar ut alla enheter, även den här. Pågående livebilder stängs. Med new_key byts även nyckeln till webhooks:
    den har alla som har varit inloggade kunnat se."""
    user = require(request)
    rotated = await token_rotate(request) if (body or {}).get("new_key") else None
    config.update(lambda d: d.update(session_epoch=int(d.get("session_epoch") or 0) + 1, sessions={}))
    log.info("%s loggade ut alla enheter", user)
    await close_ended()
    resp = JSONResponse({"ok": True, "key": rotated})
    resp.delete_cookie(auth.SESSION_COOKIE)
    return resp


async def close_ended():
    """Stänger livebilder vars inloggning inte längre gäller."""
    for ws in list(LIVE_SOCKETS):
        if not ws_allowed(ws):
            try:
                await ws.close(code=4401)
            except Exception:
                pass


def ws_allowed(ws):
    user = auth.session_user(config, (getattr(ws, "cookies", None) or {}).get(auth.SESSION_COOKIE, ""))
    return bool(user and not config.damaged and config.get("setup_done") and auth.user_allowed(config, user))


async def sign_in_changed(request, method):
    """Efter en ändring av vem som får logga in: stäng det som inte längre gäller. Den som gjorde ändringen är kvar."""
    await close_ended()
    user = (auth.verify(config.get("secret"), request.cookies.get(auth.SESSION_COOKIE, "")) or {}).get("u")
    if current_user(request) or not user or not auth.user_allowed(config, user):
        return None
    if (method == "sso" and auth.sso_enabled(config)) or (method == "dsm" and auth.dsm_login_on(config)):
        def apply(resp):
            set_session(resp, request, user, method)
            return resp
        return apply
    return None


@app.post("/api/token/rotate")
async def token_rotate(request: Request):
    """Ny nyckel till alla webhooks. Reglerna i Surveillance Station uppdateras om kontot får göra det."""
    user = require(request)
    old_token = config.get("trigger_token")
    config.update(lambda d: d.__setitem__("trigger_token", secrets.token_urlsafe(24)))
    log.info("%s bytte nyckeln till webhooks", user)
    updated, failed_rules, error = [], [], None
    for name in config.get("cameras") or {}:
        try:
            r = await actionrule_post(name, request, {"action": "update"})
            if r.get("updated"):
                updated.append(name)
        except Exception as e:
            failed_rules.append(name)
            error = error or (e.detail if isinstance(e, HTTPException) else safe_error(e))
            if isinstance(e, HTTPException) and e.status_code == 403:       # kontot får inte: samma för alla
                failed_rules = list(config.get("cameras") or {})
                break
    return {"ok": True, "changed": config.get("trigger_token") != old_token, "updated": updated,
            "failed": failed_rules, "error": error}


# ------------------------------------------------------------------ inställningar

@app.get("/api/config")
async def get_config(request: Request):
    require(request)
    return {
        "config": masked_config(),
        "types": {"common": COMMON_TYPES, "all": COCO_TYPES, "names": TYPE_NAMES_SV, "groups": TYPE_GROUPS},
        "models": detector.status()["available"],
        "mode": modes.info(),
        "trigger_base": app_base(request),
        "sso_verify_tls": auth.sso_verify_tls(config),
    }


def validate_auth(request, a):
    me = current_user(request)
    if a.get("allowed_users") and me.lower() not in [u.lower() for u in a["allowed_users"]]:
        raise err(400, "Du ({me}) måste finnas med bland tillåtna konton", me=me)
    if not a.get("dsm_login") and not (a.get("sso") or {}).get("enabled"):
        raise err(400, "Minst ett inloggningssätt måste vara på")
    if not a.get("dsm_login") and config.get("auth", "dsm_login") and session_method(request) != "sso":
        raise err(400, "Logga in med SSO först. Då vet du att det fungerar innan DSM-inloggningen stängs av.")


@app.put("/api/settings")
async def put_settings(request: Request, body: dict = Body(...)):
    require(request)
    old = config.get()
    allowed = ("synology", "auth", "detector", "defaults", "storage", "overview", "public_url", "language", "timezone",
               "modes", "mode_auto")
    new = deepcopy({k: v for k, v in body.items() if k in allowed})
    try:
        validate.settings(new, {m["name"] for m in detector.status()["available"]})
    except validate.Invalid as e:
        raise invalid(e)
    guard_settings(new, old)            # efter kontrollen: det är de värdena som sparas
    new = unmask(new, old)
    await check_nas(new.get("synology"))
    if "auth" in new:
        was, sso = old["auth"].get("sso", {}), new["auth"].get("sso")
        if sso:
            sso = new["auth"]["sso"] = {**was, **sso}
            if sso["issuer"] and not sso["issuer"].startswith("https://") \
                    and (sso["issuer"] != was.get("issuer") or (sso["enabled"] and not was.get("enabled"))):
                raise err(400, "Adressen till SSO-servern måste börja med https://")
            if sso["enabled"] and not was.get("enabled") and sso.get("verify_tls") is None:
                sso["verify_tls"] = True
        validate_auth(request, {**old["auth"], **new["auth"]})
    # Byts NAS-adressen måste lösenordet ändå skrivas: är det samma som det sparade räcker det som bekräftelse
    typed = body["synology"].get("password") if isinstance(body.get("synology"), dict) else None
    await confirm_change(old, new, body.get("confirm") or (typed if typed != MASK and sensitive_change(old, new) == "nas" else None))
    if "timezone" in new:
        try:
            apply_timezone(new["timezone"])
        except Exception:
            raise err(400, "Ogiltig tidszon: {tz}", tz=new["timezone"])
    if new.get("language") not in (None, "sv", "en"):
        new.pop("language")
    def apply(d):
        for k, v in new.items():
            if k == "auth" and isinstance(v.get("sso"), dict):
                v = {**v, "sso": {**d["auth"].get("sso", {}), **v["sso"]}}
            if isinstance(v, dict) and isinstance(d.get(k), dict):
                d[k] = {**d[k], **v}
            else:
                d[k] = v
    method = session_method(request)

    def save(d):
        was = deepcopy(d["auth"])
        apply(d)
        if "auth" in new:
            auth.end_sessions(d, was, d["auth"])
    config.update(save)
    renew = await sign_in_changed(request, method) if "auth" in new else None
    if "modes" in new:
        ids = {m["id"] for m in new["modes"]}

        def cleanup(d):  # ta bort borttagna lägen från kameror, notifierare och automatik
            for c in d["cameras"].values():
                c["modes"] = [x for x in c.get("modes") or [] if x in ids]
            for n in d["notifiers"]:
                n["modes"] = [x for x in n.get("modes") or [] if x in ids]
            hm = d["mode_auto"]["homemode"]
            for k in ("on", "off"):
                if hm.get(k) not in ids:
                    hm[k] = ""
            d["mode_auto"]["schedule"] = [e for e in d["mode_auto"].get("schedule") or [] if e.get("mode") in ids or e.get("mode") in SPECIAL_MODES]
            if d["mode"].get("current") not in ids:
                d["mode"]["current"] = new["modes"][0]["id"]
        config.update(cleanup)
    if "mode_auto" in new and (new["mode_auto"].get("homemode") or old["mode_auto"]["homemode"]) != old["mode_auto"]["homemode"]:
        modes.homemode = None  # ändrad koppling: läs om Home Mode direkt
        asyncio.create_task(modes.poll_homemode(), context=contextvars.Context())
    if "synology" in new:
        ss.reset()
        streams.refresh_soon()
    if "detector" in new:
        try:
            await asyncio.to_thread(engine.ensure_model)
        except Exception as e:
            raise err(400, "Sparat, men modellen kunde inte laddas: {e}", e=e)
    return renew(JSONResponse({"ok": True})) if renew else {"ok": True}


@app.get("/api/export")
async def export_settings(request: Request, secrets: int = 0):
    require(request)
    d = config.get()
    for k in INTERNAL:
        d.pop(k, None)
    if not secrets:
        d = masked(d, export=True)
    d["_synoargus"] = {"version": APP_VERSION, "exported": datetime.now().astimezone().isoformat(timespec="seconds"),
                       "secrets": bool(secrets)}
    name = f"synoargus-settings-{datetime.now().strftime('%Y%m%d-%H%M')}.json"
    return JSONResponse(d, headers={"Content-Disposition": f'attachment; filename="{name}"'})


async def check_nas(syn):
    """NAS-adressen får inte gå till SynoArgus egna tjänster."""
    if syn and syn.get("url"):
        try:
            await net.check_target(syn["url"])
        except net.Blocked:
            raise invalid(validate.Invalid("url"))


def _import_plan(request, body):
    """Läser en exporterad fil. Returnerar (det som ska sparas, namn på det som saknar lösenord). Sparar inget."""
    body = deepcopy(body)
    if "_synoargus" not in body or not isinstance(body.get("cameras"), dict):
        raise err(400, "Filen är inte en SynoArgus-export")
    old = config.get()
    missing = []
    keep = ("language", "timezone", "synology", "auth", "detector", "defaults", "storage", "overview", "public_url",
            "modes", "mode_auto", "trigger_token")
    try:
        notis = validate.notifier_list(body.get("notifiers") or [], notifiers.KINDS)
        guard_notifiers(notis, old.get("notifiers"), missing)
        notis = unmask_notifiers(notis, old.get("notifiers"))
        notis = [{**notifiers.new_notifier(n["type"]), **n} for n in notis]
        new = {k: v for k, v in body.items() if k in keep}
        validate.settings(new)
        guard_settings(new, old, missing)
        new = unmask(new, old)
        if new.get("language") not in ("sv", "en"):
            new.pop("language", None)
        if not isinstance(new.get("trigger_token"), str) or len(new.get("trigger_token") or "") < 8:
            new.pop("trigger_token", None)
        cams = {}
        for cname, c in body["cameras"].items():
            if not isinstance(cname, str) or not cname.strip() or len(cname) > 200:
                raise validate.Invalid("cameras")
            cams[cname] = {**camera_defaults(cname), **validate.camera(c, COCO_TYPES), "name": cname}
            if MASK in (cams[cname].get("stream_url") or ""):
                was = ((old.get("cameras") or {}).get(cname) or {}).get("stream_url", "")
                cams[cname]["stream_url"] = was if cams[cname]["stream_url"] in (MASK, shown_stream(was) if was else "") else ""
            if cams[cname].get("stream_url") and not net.stream_ok(cams[cname]["stream_url"]):
                raise validate.Invalid("stream_url")
        new["cameras"] = cams
        new["notifiers"] = notis
        if isinstance(body.get("watches"), dict):
            new["watches"] = {k: watch_mod.clean(v) for k, v in body["watches"].items() if k in cams}
    except validate.Invalid as e:
        raise invalid(e)
    if "timezone" in new:
        try:
            from zoneinfo import ZoneInfo
            ZoneInfo(new["timezone"])
        except Exception:
            new.pop("timezone")
    a = new.setdefault("auth", {})
    a = {**old["auth"], **a, "sso": {**old["auth"].get("sso", {}), **(a.get("sso") or {})}}
    new["auth"] = a
    if (a["sso"].get("issuer") or "").startswith("http://") and a["sso"]["issuer"] != old["auth"].get("sso", {}).get("issuer"):
        a["sso"].update(issuer="", enabled=False)       # okrypterad: måste skrivas in igen
        if "SSO" not in missing:
            missing.append("SSO")
    me = current_user(request)
    if a.get("allowed_users") and me.lower() not in [u.lower() for u in a["allowed_users"]]:
        a["allowed_users"].append(me)  # lås inte ute den som importerar
    if not a.get("dsm_login") and (not a["sso"].get("enabled") or session_method(request) != "sso"):
        a["dsm_login"] = True
    return new, missing


def _shown_sign_in(d):
    a, sso = d["auth"], d["auth"].get("sso") or {}
    tls_on = sso.get("verify_tls")
    return {"dsm": bool(a.get("dsm_login", True)), "sso": bool(sso.get("enabled")), "issuer": sso.get("issuer") or "",
            "client": sso.get("client_id") or "", "redirect": sso.get("redirect_url") or "",
            "tls": bool(d["synology"].get("verify_tls")) if tls_on is None else bool(tls_on)}


def _import_summary(old, new, missing):
    """Vad en import ändrar, så att det går att se innan det sparas."""
    sections = []
    for k in ("synology", "auth", "detector", "defaults", "storage", "overview", "public_url", "language", "timezone",
              "modes", "mode_auto"):
        if k in new and ({**old[k], **new[k]} if isinstance(new[k], dict) else new[k]) != old[k]:
            sections.append(k)

    def diff(a, b):
        return {"add": [x for x in b if x not in a], "remove": [x for x in a if x not in b],
                "change": [x for x in b if x in a and a[x] != b[x]]}
    na = {n["id"]: n for n in old.get("notifiers") or []}
    nb = {n["id"]: n for n in new["notifiers"]}
    names = {**na, **nb}

    def target(n):
        """Vart notisen går. Ämnet hos ntfy är som ett lösenord: bara början visas."""
        kind = n["type"]
        if kind == "webhook":
            return net.origin(n.get("url"))[1]
        if kind == "ntfy":
            topic = str(n.get("topic") or "")
            return f"{net.origin(n.get('server') or 'https://ntfy.sh')[1]}/{topic[:4]}{'…' if len(topic) > 4 else ''}"
        who = {"email": n.get("to"), "telegram": n.get("chat_id"), "mqtt": n.get("topic"),
               "pushbullet": n.get("device_iden")}.get(kind)
        return " → ".join(str(x)[:200] for x in (n.get("host"), who) if x)
    nd = {k: [{"name": names[i].get("name") or names[i]["type"], "type": names[i]["type"], "to": target(names[i])}
              for i in v] for k, v in diff(na, nb).items()}
    nas = {**old["synology"], **new.get("synology", {})}
    return {"preview": True, "sections": sections, "cameras": diff(old.get("cameras") or {}, new["cameras"]),
            "watches": diff(old.get("watches") or {}, new.get("watches", old.get("watches") or {})), "notifiers": nd,
            "missing": missing, "nas": {"from": old["synology"]["url"], "to": nas["url"]},
            "users": {"from": old["auth"]["allowed_users"], "to": new["auth"]["allowed_users"]},
            "sign_in": {"from": _shown_sign_in(old), "to": _shown_sign_in({**old, **new, "synology": nas})},
            "nas_tls": {"from": bool(old["synology"].get("verify_tls")), "to": bool(nas.get("verify_tls"))},
            "token": "trigger_token" in new and new["trigger_token"] != old["trigger_token"]}


@app.post("/api/import")
async def import_settings(request: Request, body: dict = Body(...), preview: int = 0):
    """Med preview=1 sparas inget: svaret berättar vad som skulle ändras."""
    require(request)
    new, missing = _import_plan(request, body)
    await check_nas(new.get("synology"))
    old = config.get()
    confirm = bool(sensitive_change(old, new) and old["synology"].get("password"))
    if preview:
        return {**_import_summary(old, new, missing), "confirm": old["synology"].get("user") if confirm else None}
    if confirm:
        confirm_password(old, body.get("_confirm"))

    def apply(d):
        for k, v in new.items():
            if isinstance(v, dict) and isinstance(d.get(k), dict) and k not in ("cameras", "watches"):
                d[k] = {**d[k], **v}
            else:
                d[k] = v
        ids = {m["id"] for m in d["modes"]}
        if d["mode"].get("current") not in ids:
            d["mode"]["current"] = d["modes"][0]["id"]
    method = session_method(request)

    def save(d):
        was = deepcopy(d["auth"])
        apply(d)
        auth.end_sessions(d, was, d["auth"])
    config.update(save)
    renew = await sign_in_changed(request, method)
    ss.reset()
    streams.refresh_soon()
    try:
        apply_timezone(config.get("timezone") or "UTC")
    except Exception:
        pass
    asyncio.create_task(asyncio.to_thread(engine.ensure_model))
    done = {"ok": True, "cameras": len(new.get("cameras") or {}), "notifiers": len(new["notifiers"]), "missing": missing}
    return renew(JSONResponse(done)) if renew else done


@app.get("/api/ss/cameras")
async def ss_cameras(request: Request):
    require(request)
    try:
        return {"cameras": await ss.list_cameras()}
    except Exception as e:
        raise HTTPException(502, safe_error(e))


@app.put("/api/cameras/{name}")
async def put_camera(name: str, request: Request, body: dict = Body(...)):
    require(request)
    if not name.strip() or len(name) > 200:
        raise err(400, "Okänd kamera")
    try:
        clean = validate.camera(body, COCO_TYPES)
    except validate.Invalid as e:
        raise invalid(e)
    clean.pop("action_rule", None)
    if clean.get("stream_url"):
        clean["stream_url"] = real_stream(clean["stream_url"], ((config.get("cameras") or {}).get(name) or {}).get("stream_url"))
    if clean.get("stream_url") and not await asyncio.to_thread(net.stream_ok, clean["stream_url"]):
        raise invalid(validate.Invalid("stream_url"))

    def apply(d):
        cam = d["cameras"].get(name) or camera_defaults(name, clean.get("ss_id"))
        cam.update(clean)
        cam["name"] = name
        d["cameras"][name] = cam
    config.update(apply)
    if "stream_url" in clean:
        streams.refresh_soon()
    return {"ok": True}


@app.delete("/api/cameras/{name}")
async def delete_camera(name: str, request: Request):
    require(request)
    cam = cam_or_404(name)
    if watch.running() == name:
        await watch.stop("manuellt")
    await calib.remove(name)
    # notifieringar som bara gäller kameran ändras inte: utan kamera skulle de gälla alla kameror
    only = [n.get("name") or n["type"] for n in config.get("notifiers") or [] if name in (n.get("cameras") or [])]
    config.update(lambda d: (d["cameras"].pop(name, None), d.setdefault("watches", {}).pop(name, None)))
    engine.state.pop(name, None)
    _md_cache.pop(name, None)
    streams.refresh_soon()
    try:
        evaluator.delete(name)          # kamerans sparade utvärdering
    except RuntimeError:
        pass
    return {"ok": True, "notifiers": only, "rule": bool(cam.get("action_rule"))}


def _jpeg(img, q=85):
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=q)
    return buf.getvalue()


@app.get("/api/cameras/{name}/snapshot")
async def camera_snapshot(name: str, request: Request):
    require(request)
    own_page(request)
    cam = cam_or_404(name)
    try:
        img = await engine.grab(cam)
    except Exception as e:
        raise HTTPException(502, safe_error(e))
    return Response(_jpeg(img), media_type="image/jpeg")


def own_page(request):
    """Bilder som får kameran och AI:n att arbeta ska inte kunna startas från en annan sida."""
    if not from_own_page(request):
        raise err(403, "Anropet kom från en annan sida än SynoArgus")


LIVE_AI_MAX = 2                 # så många livebilder med AI samtidigt: larmen använder samma AI
_live_ai = {"n": 0}


@app.get("/api/cameras/{name}/live")
async def camera_live(name: str, request: Request, ai: int = 0):
    """En bild till livebilden, med AI-rutor om ai=1. Webbläsaren hämtar bild efter bild."""
    require(request)
    own_page(request)
    cam = cam_or_404(name)
    if ai and _live_ai["n"] >= LIVE_AI_MAX:
        raise err(429, "AI:n visar redan livebilder i andra fönster. Stäng dem först.")
    _live_ai["n"] += bool(ai)
    try:
        img = await engine.grab(cam)
        if ai:
            await asyncio.to_thread(engine.ensure_model)
            dets, _ = await asyncio.to_thread(engine.analyse, cam, img)
            jpeg = await asyncio.to_thread(draw, img, dets, cam.get("zones"), True, cam.get("area"))
        else:
            jpeg = await asyncio.to_thread(_jpeg, img, 80)
    except Exception as e:
        raise HTTPException(502, safe_error(e))
    finally:
        _live_ai["n"] -= bool(ai)
    return Response(jpeg, media_type="image/jpeg", headers={"X-AI-ms": str(detector.last_ms or "")})


@app.post("/api/cameras/{name}/test")
async def camera_test(name: str, request: Request, body: dict = Body(default={})):
    """Tar en bild och kör AI:n utan att larma. Visar alla träffar och varför de godtas eller inte."""
    require(request)
    cam = deepcopy(cam_or_404(name))
    try:
        cam.update({k: v for k, v in validate.camera(body or {}, COCO_TYPES).items() if k in cam or k == "area"})
    except validate.Invalid as e:
        raise invalid(e)
    try:
        await asyncio.to_thread(engine.ensure_model)
        img = await engine.grab(cam)
        t = time.time()
        dets, valid = await asyncio.to_thread(engine.analyse, cam, img)
        ms = round((time.time() - t) * 1000)
        jpeg = await asyncio.to_thread(draw, img, dets, cam.get("zones"), True, cam.get("area"))
    except Exception as e:
        raise HTTPException(502, safe_error(e))
    return {"ms": ms, "width": img.size[0], "height": img.size[1], "detections": dets,
            "alarm": bool(valid), "image": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}


# ------------------------------------------------------------------ utvärdera modeller

evaluator = ModelEvaluator(config, engine, (MODEL_DIR, USER_MODEL_DIR))


@app.post("/api/models/evaluate")
async def models_evaluate(request: Request, body: dict = Body(default={})):
    """Tar en bild från kameran och låter varje installerad modell analysera den (i bakgrunden)."""
    require(request)
    cam = deepcopy(cam_or_404(str(body.get("camera") or "")))
    # det som är valt under Beräkning just nu, även om det inte är sparat
    device = str(body.get("device") or config.get("detector", "device") or "AUTO").upper()
    if device not in ("AUTO", "CPU", "GPU"):
        raise err(400, "Ogiltigt värde: {field}", field="device")
    devices = ["CPU", "GPU"] if body.get("compare_devices") else [device]
    if evaluator.running:
        raise HTTPException(409, tr("En utvärdering pågår redan"))
    try:
        job = await evaluator.start(cam, devices)
    except Exception as e:
        raise HTTPException(502, safe_error(e))
    return {k: v for k, v in job.items() if k != "results"}


@app.get("/api/models/evaluate")
async def models_evaluate_status(request: Request, since: int = 0, camera: str = ""):
    """Status och resultat för kameran (pågående eller sparad). since = antal resultat klienten redan har."""
    require(request)
    job = dict(evaluator.status(camera or None))
    job["busy"] = evaluator.running
    job["busy_camera"] = evaluator.job.get("camera") if evaluator.running and evaluator.job else None
    if "results" in job:
        job["results"] = job["results"][max(0, since):]
        job["since"] = max(0, since)
        if since:
            job.pop("image", None)
    return job


@app.post("/api/models/evaluate/cancel")
async def models_evaluate_cancel(request: Request):
    require(request)
    return {"cancelling": evaluator.cancel()}


@app.delete("/api/models/evaluate")
async def models_evaluate_delete(request: Request, camera: str):
    require(request)
    try:
        evaluator.delete(camera)
    except RuntimeError:
        raise HTTPException(409, tr("En utvärdering pågår redan"))
    return {"ok": True}


# ------------------------------------------------------------------ rörelsedetektering i Surveillance Station

async def _ss_id(cam):
    if cam.get("ss_id") is None:
        cam["ss_id"] = await ss.resolve_id(cam["name"])
    return cam["ss_id"]


def _val(v):
    """Surveillance Station skickar värden som {"value": 95, "minValue": 1, "maxValue": 99, ...}."""
    return v.get("value") if isinstance(v, dict) else v


def _num(v, default=None):
    """Bara tal släpps vidare till sidan."""
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else default


def _md_view(p):
    s, t = p.get("sensitivity"), p.get("threshold")
    lim = lambda v, k, d: _num(v.get(k), d) if isinstance(v, dict) else d  # noqa: E731
    ss_cap = all(not isinstance(v, dict) or v.get("ssCap", True) for v in (s, t))
    return {"supported": True, "sensitivity": _num(_val(s)), "threshold": _num(_val(t)),
            "min": max(lim(s, "minValue", 1), lim(t, "minValue", 1)),
            "max": min(lim(s, "maxValue", 99), lim(t, "maxValue", 99)),
            "ss_cap": ss_cap, "source": _val(p.get("source"))}


@app.get("/api/cameras/{name}/motion")
async def motion_get(name: str, request: Request):
    require(request)
    cam = cam_or_404(name)
    try:
        raw = await ss.motion_get(await _ss_id(cam))
    except Exception as e:
        raise _ss_err(e, "motion")
    p = find_md_params(raw)
    if p is None:
        return {"supported": False, "raw": raw}
    return {**_md_view(p), "raw": p}


MD_SKIP = ("sensitivity", "threshold", "relatedEvents", "camRoi")
MD_MINIMAL = ("source", "mode", "keep", "history", "objectSize", "percentage", "region", "shortLiveSecond")


async def save_motion(cam, sens, thr):
    """Sparar känslighet och tröskel. Allt annat (t.ex. detekteringsområdet) skickas tillbaka oförändrat."""
    try:
        cam_id = await _ss_id(cam)
        current = find_md_params(await ss.motion_get(cam_id))
        if current is None:
            raise err(400, "Hittade inga värden för rörelsedetektering")
        view = _md_view(current)
        if not view["ss_cap"]:
            raise err(400, "Rörelsedetekteringen sköts av kameran, inte av Surveillance Station")
        params = {}
        for k, v in current.items():
            if k in MD_SKIP or isinstance(v, list):
                continue
            if isinstance(v, dict):
                if "value" in v:
                    params[k] = v["value"]
                continue
            params[k] = v
        params["sensitivity"] = max(view["min"], min(view["max"], int(sens)))
        params["threshold"] = max(view["min"], min(view["max"], int(thr)))
        try:
            await ss.motion_save(cam_id, params)
        except SynologyError as e:
            if e.code != 101:
                raise
            await ss.motion_save(cam_id, {k: params[k] for k in (*MD_MINIMAL, "sensitivity", "threshold")
                                          if k in params})
        after = find_md_params(await ss.motion_get(cam_id)) or {}
    except HTTPException:
        raise
    except Exception as e:
        raise _ss_err(e, "motion")
    _md_cache.pop(cam["name"], None)
    got_s, got_t = _val(after.get("sensitivity")), _val(after.get("threshold"))
    if got_s != params["sensitivity"] or got_t != params["threshold"]:
        raise err(502, "Surveillance Station sparade inte värdena (har nu {s}/{t})", s=got_s, t=got_t)
    return got_s, got_t


@app.put("/api/cameras/{name}/motion")
async def motion_put(name: str, request: Request, body: dict = Body(...)):
    require(request)
    cam = cam_or_404(name)
    try:
        sens, thr = int(body.get("sensitivity")), int(body.get("threshold"))
    except (TypeError, ValueError):
        raise err(400, "Ogiltiga värden")
    got_s, got_t = await save_motion(cam, sens, thr)
    return {"ok": True, "sensitivity": got_s, "threshold": got_t}


# ------------------------------------------------------------------ kalibrering

_md_cache = {}  # kamera -> (tid, värden) så att kalibreringen inte frågar Surveillance Station hela tiden


async def md_view_for(camera):
    hit = _md_cache.get(camera)
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    cam = cam_or_404(camera)
    raw = find_md_params(await ss.motion_get(await _ss_id(cam))) or {}
    v = _md_view(raw) if raw else {"sensitivity": None, "threshold": None, "min": 1, "max": 99}
    out = (v["sensitivity"], v["threshold"], v["min"], v["max"], raw.get("region"))
    _md_cache[camera] = (time.time(), out)
    return out


calib = CalibrationManager(config, engine, md_view_for)


dispatcher = dispatch.Dispatcher(config)
streams = streams_mod.Streams(config, ss)


# ------------------------------------------------------------------ inloggningen i Surveillance Station
async def _login_notice(fail):
    """Notis till alla aktiva notifieringar när SynoArgus inte kan logga in i Surveillance Station (och när det
    fungerar igen). Larm och bevakning slutar annars fungera utan att någon märker det."""
    if not config.get("synology", "notify_login"):
        return
    if fail:
        why = tr("NAS:en svarar inte") if not fail["code"] else tr("NAS:en visar ett annat certifikat än det som är sparat") \
            if fail["code"] == CERT else str(SynologyError(fail["code"], auth=True))
        text = tr("SynoArgus kan inte logga in i Surveillance Station: {why}. Larm och bevakning fungerar inte "
                  "förrän det är löst. Kontrollera användare och lösenord under Inställningar > Anslutning.", why=why)
    else:
        text = tr("SynoArgus är inloggad i Surveillance Station igen.")
    event = {"camera": "Surveillance Station", "types": [], "detections": [], "event_id": None, "lang": lang(),
             "message": text, "watch_event": text, "watch_key": "login_failed" if fail else "login_ok",
             "time": datetime.now().astimezone().isoformat(timespec="seconds"), "image_url": None}
    targets = [n for n in config.get("notifiers") or [] if n.get("enabled", True)]
    results = await asyncio.gather(*(notifiers_mod.send(n, event, None) for n in targets))
    log.info("Notis om inloggningen skickad till %d av %d notifieringar", sum(1 for ok, _ in results if ok), len(targets))


def _on_login_change(fail):
    asyncio.get_running_loop().create_task(_login_notice(fail), context=contextvars.Context())


ss.on_login_change = _on_login_change


@app.get("/api/synology/status")
async def synology_status(request: Request):
    require(request)
    return {**ss.login_status(), "certificates": pins.pending()}


@app.post("/api/certificate/trust")
async def certificate_trust(request: Request, body: dict = Body(...)):
    """Godkänner ett nytt certifikat. Kräver lösenordet, eftersom lösenord sedan skickas dit."""
    require(request)
    key, fp = str(body.get("address") or ""), str(body.get("fingerprint") or "")
    if not any(c["address"] == key and c["new"] == fp for c in pins.pending()):
        raise err(409, "Certifikatet har ändrats igen eller är redan godkänt. Ladda om sidan.")
    confirm_password(config.get(), body.get("confirm"))
    pins.trust(key, fp)
    log.info("Certifikatet för %s godkändes av %s (SHA-256 %s)", key, current_user(request), fp)
    ss.reset()
    streams.refresh_soon()
    try:
        await ss.list_cameras()
    except Exception as e:
        log.info("Efter bytet av certifikat: %s", safe_error(e))
    return {**ss.login_status(), "certificates": pins.pending()}


@app.post("/api/synology/retry")
async def synology_retry(request: Request):
    """Försök logga in nu (i stället för att vänta på nästa försök)."""
    require(request)
    ss.reset()
    try:
        await ss.list_cameras()
    except Exception:
        pass
    streams.refresh_soon()
    return {**ss.login_status(), "certificates": pins.pending()}



# ------------------------------------------------------------------ översikt (livebild och inspelningar)
OVERVIEW_PRESTART = 3          # "senaste händelsen" spelas från några sekunder före larmet


@app.get("/api/overview")
async def overview(request: Request):
    require(request)
    cams = [{"name": c["name"], "ss_id": c.get("ss_id"), "enabled": c.get("enabled", True)}
            for c in (config.get("cameras") or {}).values()]
    last = storage.list_events(1, only_alarms=True)
    return {"cameras": cams, "live": streams.status(),
            "last_event": {"ts": last[0]["ts"], "camera": last[0]["camera"], "id": last[0]["id"]} if last else None}


@app.websocket("/api/live/ws")
async def live_ws(ws: WebSocket, cam: str = ""):
    """Liveström (fMP4 över WebSocket) från go2rtc, bara för inloggade."""
    if not ws_allowed(ws) or not from_own_page(ws):       # en annan sida får inte visa kamerorna med din inloggning
        await ws.close(code=4401)
        return
    if not streams.available:
        await ws.close(code=4503)
        return
    names = await streams.ensure()
    name = names.get(cam)
    if not name:
        await ws.close(code=4404)
        return
    import websockets
    if SHUTTING_DOWN:
        await ws.close(code=1001)
        return
    await ws.accept()
    LIVE_SOCKETS.add(ws)
    if not ws_allowed(ws):          # utloggad medan strömmen gjordes i ordning
        LIVE_SOCKETS.discard(ws)
        await ws.close(code=4401)
        return
    try:
        async with websockets.unix_connect(streams_mod.SOCKET, uri=f"{streams_mod.WS}/api/ws?src={name}",
                                           max_size=None, open_timeout=10, ping_interval=None) as up:
            # Webbläsaren eller go2rtc kan stänga när som helst (byte av flik, layout …). Det är normalt och
            # ska inte ge felutskrifter: båda riktningarna avslutas tyst och den andra stoppas.
            async def down():
                try:
                    async for msg in up:
                        if isinstance(msg, bytes):
                            await ws.send_bytes(msg)
                        else:
                            await ws.send_text(msg)
                except Exception:
                    pass

            async def upstream():
                try:
                    while True:
                        m = await ws.receive()
                        if m.get("type") == "websocket.disconnect":
                            return
                        if m.get("text") is not None:
                            await up.send(m["text"])
                        elif m.get("bytes") is not None:
                            await up.send(m["bytes"])
                except Exception:
                    pass

            async def guard():
                """Bryter bilden när inloggningen inte längre gäller, t.ex. för att den har gått ut."""
                while ws_allowed(ws):
                    await asyncio.sleep(LIVE_CHECK_S)
                await ws.close(code=4401)
            tasks = [asyncio.create_task(down()), asyncio.create_task(upstream()), asyncio.create_task(guard())]
            _, pending = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
            for t in pending:
                t.cancel()
            await asyncio.gather(*pending, return_exceptions=True)   # vänta tills inget mer skickas
    except Exception as e:
        log.debug("Liveström %s: %s", cam, streams_mod.mask(e))
    LIVE_SOCKETS.discard(ws)
    try:
        await ws.close()
    except Exception:
        pass


def _cam_ids():
    return {c["ss_id"]: c["name"] for c in (config.get("cameras") or {}).values() if c.get("ss_id") is not None}


@app.get("/api/overview/timeline")
async def overview_timeline(request: Request, start: float = 0, end: float = 0, cam: str = ""):
    """Inspelningar (från Surveillance Station) och SynoArgus händelser mellan start och end."""
    require(request)
    end = end or time.time()
    start = start or end - 6 * 3600
    if end - start > 7 * 86400:
        start = end - 7 * 86400
    ids = _cam_ids()
    if cam:
        ids = {i: n for i, n in ids.items() if n == cam}
    recs, error = [], None
    if ids:
        try:
            items, _ = await ss.recordings(list(ids), start, end)
            recs = [{"camera": ids.get(r["cam"]), "start": r["start"], "stop": r["stop"], "reason": r["reason"]}
                    for r in items if r["cam"] in ids and r["stop"] >= start and r["start"] <= end]
        except SynologyError as e:
            error = _ss_err(e, "recordings").detail if e.code == 105 else str(e)
        except Exception as e:
            error = safe_error(e)
    evs = [{"ts": e["ts"], "camera": e["camera"], "types": e["types"], "id": e["id"], "alarm": e["alarm"],
            "image": e["image"]}
           for e in storage.events_between(start, end, cam or None)]
    return {"start": start, "end": end, "recordings": recs, "events": evs, "error": error}


@app.get("/api/overview/recording")
async def overview_recording(request: Request, cam: str, t: float, length: int = 120, check: int = 0):
    """En bit av inspelningen som täcker tiden t (mp4). Rubriken X-Start anger var biten börjar."""
    require(request)
    c = cam_or_404(cam)
    if c.get("ss_id") is None:
        raise err(404, "Ingen inspelning")
    length = max(10, min(600, int(length)))
    try:
        items, _ = await ss.recordings([c["ss_id"]], t - 6 * 3600, t + length)
    except SynologyError as e:
        raise _ss_err(e, "recordings") if e.code == 105 else HTTPException(502, str(e))
    cover = [r for r in items if r["cam"] == c["ss_id"] and r["start"] <= t < r["stop"]]
    if not cover:
        nxt = [r["start"] for r in items if r["cam"] == c["ss_id"] and r["start"] > t]
        body = {"found": False, "detail": tr("Ingen inspelning"), "next": min(nxt) if nxt else None}
        return body if check else JSONResponse(body, status_code=404)
    r = cover[-1]
    offset = max(0.0, t - r["start"])
    nxt = [x["start"] for x in items if x["cam"] == c["ss_id"] and x["start"] >= r["stop"]]
    if check:
        return {"found": True, "start": r["start"] + offset, "stop": r["stop"], "next": min(nxt) if nxt else None,
                "ongoing": bool(r.get("estimated")) and r["stop"] >= time.time() - 5}
    log_entry = {"at": _iso(time.time()), "camera": cam, "time": _iso(t), "recording": r["id"],
                 "offset_s": round(offset, 1), "length_s": length, "bytes": 0, "status": "start",
                 "range": request.headers.get("range")}
    PLAYBACKS.append(log_entry)
    try:
        path = await _rec_fetch(r["id"], offset, length, log_entry, expected=min(length, max(0.0, r["stop"] - t)))
    except SynologyError as e:
        log_entry.update(status="error", error=str(e))
        raise HTTPException(502, str(e))
    except Exception as e:
        log_entry.update(status="error", error=safe_error(e))
        raise HTTPException(502, safe_error(e))
    return _range_response(path, request.headers.get("range"),
                           {"X-Start": str(r["start"] + offset), "X-Stop": str(r["stop"]), "Cache-Control": "no-store"},
                           log_entry)


# ------------------------------------------------------------------ inspelningsbitar via tillfällig fil
# Filerna från Surveillance Station har sin innehållsförteckning (moov) sist. Webbläsaren måste då kunna hoppa i
# filen, annars hämtar den om hela biten gång på gång. Biten hämtas därför till en tillfällig fil på NAS:en (snabbt,
# lokalt) och skickas därifrån med stöd för Range. Filerna rensas efter en stund.
REC_CACHE_DIR = os.path.join(os.path.dirname(CAPTURE_DIR), "cache", "recordings")
REC_CACHE_MAX_AGE = 600         # sekunder
REC_CACHE_MAX_MB = 500
_rec_locks = {}


def _rec_cache_clean():
    try:
        files = []
        for name in os.listdir(REC_CACHE_DIR):
            p = os.path.join(REC_CACHE_DIR, name)
            try:
                st = os.stat(p)
            except OSError:
                continue
            files.append((st.st_mtime, st.st_size, p))
    except OSError:
        return
    now, total = time.time(), 0
    for mtime, size, p in sorted(files, reverse=True):            # nyast först
        too_old = now - mtime > (REC_CACHE_MAX_AGE if not p.endswith(".part") else 3600)
        if too_old or total + size > REC_CACHE_MAX_MB * 1e6:
            try:
                os.remove(p)
            except OSError:
                pass
        else:
            total += size
    for p in [p for p in _REC_INFO if not os.path.exists(p)]:
        _REC_INFO.pop(p, None)


# Hur Surveillance Station tolkar playTimeMs. Den normala tolkningen är längd ("relative"). Visar det sig att en
# bit mitt i en inspelning blir nästan tom, men blir hel när playTimeMs i stället är slutpunkten ("absolute"),
# används det sättet sedan. "broken": ingen av tolkningarna gav en hel bit, så vi försöker inte igen.
REC_MODE = {"mode": None}
REC_TRY_CAP = 40e6              # byte: så mycket får en provhämtning med den andra tolkningen vara


class _TooBig(Exception):
    pass


REC_MAX = 1500e6                # byte: en enda bit blir aldrig så här stor
REC_MAX_S = 300                 # sekunder för en hämtning
REC_MIN_FREE = 500e6            # så mycket ledigt utrymme lämnas alltid


async def _download(rec_id, offset_ms, play_ms, path, log_entry=None, cap=None):
    """Hämtar från Surveillance Station till path. Returnerar content-type."""
    resp = await ss.open_recording(rec_id, offset_ms, play_ms)
    ctype = resp.headers.get("content-type")
    if log_entry is not None:
        log_entry.update(status="fetching", content_type=ctype)
    n = checked = 0
    end = time.monotonic() + REC_MAX_S
    try:
        with open(path, "wb") as f:
            async for chunk in resp.aiter_bytes():
                f.write(chunk)
                n += len(chunk)
                if log_entry is not None:
                    log_entry["bytes"] += len(chunk)
                if cap and n > cap:
                    raise _TooBig()
                if n > REC_MAX or time.monotonic() > end:
                    raise RuntimeError(tr("Inspelningen är för stor eller tar för lång tid att hämta"))
                if n - checked > 20e6:
                    checked = n
                    if shutil.disk_usage(os.path.dirname(path)).free < REC_MIN_FREE:
                        raise RuntimeError(tr("Det finns för lite ledigt utrymme för att hämta inspelningen"))
    finally:
        await resp.aclose()
    return ctype


async def _rec_fetch(rec_id, offset, length, log_entry, expected=None):
    """Hämtar biten till en tillfällig fil (en gång, även om webbläsaren frågar flera gånger samtidigt).
    Är biten mycket kortare än väntat (Surveillance Station skickade bara början och fyllde ut med nollor) provas
    den andra tolkningen av playTimeMs en gång. Nollorna skärs alltid bort."""
    os.makedirs(REC_CACHE_DIR, exist_ok=True)
    expected = length if expected is None else expected
    key = f"{int(rec_id)}_{int(round(offset * 10))}_{int(length)}"
    path = os.path.join(REC_CACHE_DIR, key + ".mp4")
    lock, users = _rec_locks.get(key) or (asyncio.Lock(), [0])
    _rec_locks[key] = (lock, users)
    users[0] += 1
    try:
        async with lock:
            return await _rec_fetch_locked(rec_id, offset, length, log_entry, expected, path)
    finally:
        users[0] -= 1
        if not users[0]:
            _rec_locks.pop(key, None)
        if os.path.exists(path + ".part") and not lock.locked():       # avbruten hämtning
            try:
                os.remove(path + ".part")
            except OSError:
                pass


async def _rec_fetch_locked(rec_id, offset, length, log_entry, expected, path):
    if os.path.exists(path):
        os.utime(path)
        info = _REC_INFO.get(path)
        log_entry.update(status="cached", bytes=os.path.getsize(path))
        if info:
            log_entry.update(duration_s=info.get("duration_s"), short=info.get("short", False))
        return path
    _rec_cache_clean()
    absolute = REC_MODE["mode"] == "absolute"
    play_ms = (offset + length) * 1000 if absolute else length * 1000
    tmp = path + ".part"
    await _download(rec_id, offset * 1000, play_ms, tmp, log_entry)
    if not log_entry["bytes"]:
        os.remove(tmp)
        raise RuntimeError(tr("Ingen inspelning"))
    info = mp4info.inspect(tmp)
    short = mp4info.is_short(info, expected)
    if short and offset >= 5 and REC_MODE["mode"] is None:
        alt = path + ".alt"
        try:
            await _download(rec_id, offset * 1000, (offset + length) * 1000, alt, cap=REC_TRY_CAP)
            ainfo = mp4info.inspect(alt)
            if not mp4info.is_short(ainfo, expected):
                os.replace(alt, tmp)
                info, short = ainfo, False
                REC_MODE["mode"] = "absolute"
                log.info("Surveillance Station tolkar playTimeMs som slutpunkt – används från och med nu")
            else:
                REC_MODE["mode"] = "broken"
        except _TooBig:
            REC_MODE["mode"] = "broken"
        except Exception as e:
            log.warning("Provhämtning av inspelning: %s", e)
        finally:
            if os.path.exists(alt):
                os.remove(alt)
        if REC_MODE["mode"] == "broken":
            log.warning("Surveillance Station skickar bara %s s av inspelningsbitar mitt i inspelningar",
                        info.get("duration_s"))
    elif not short and offset > length and info.get("duration_s") and REC_MODE["mode"] is None:
        REC_MODE["mode"] = "relative"
    trimmed = mp4info.trim(tmp, info)
    os.replace(tmp, path)
    info = {**info, "short": short}
    _REC_INFO[path] = info
    log_entry.update(status="fetched", duration_s=info.get("duration_s"), short=short,
                     mode=REC_MODE["mode"] or "relative", bytes=os.path.getsize(path))
    if trimmed:
        log_entry["trimmed"] = trimmed
    return path


_REC_INFO = {}


def _range_response(path, range_header, headers, log_entry=None):
    """Skickar filen, hela eller den del webbläsaren ber om (Range: bytes=a-b)."""
    size = os.path.getsize(path)
    start, end = 0, size - 1
    status = 200
    m = re.match(r"\s*bytes=(\d*)-(\d*)\s*$", range_header or "")
    if m and (m.group(1) or m.group(2)):
        if m.group(1):
            start = int(m.group(1))
            end = min(int(m.group(2)), size - 1) if m.group(2) else size - 1
        else:                                     # bytes=-N: de sista N
            start = max(0, size - int(m.group(2)))
        if start > end or start >= size:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{size}"})
        status = 206
    f = open(path, "rb")        # öppnas direkt: filen kan rensas medan den skickas
    f.seek(start)
    length = end - start + 1
    h = {**headers, "Accept-Ranges": "bytes", "Content-Length": str(length)}
    if status == 206:
        h["Content-Range"] = f"bytes {start}-{end}/{size}"
    if log_entry is not None:
        log_entry["sent"] = log_entry.get("sent", 0) + length

    def chunks(left=length):
        with f:
            while left > 0:
                data = f.read(min(left, 256 * 1024))
                if not data:
                    return
                left -= len(data)
                yield data
    return StreamingResponse(chunks(), status_code=status, headers=h, media_type="video/mp4")


# ------------------------------------------------------------------ test av hämtningsvarianter (Rådata)
REC_VARIANTS = {}       # senaste testet


async def _variant(rec_id, label, offset_s, play_ms, expected, cap):
    """Hämtar en variant till en tillfällig fil och beskriver vad som kom."""
    os.makedirs(REC_CACHE_DIR, exist_ok=True)
    path = os.path.join(REC_CACHE_DIR, f"test_{rec_id}_{abs(hash(label)) % 10**8}.part")
    res = {"variant": label, "offsetTimeMs": None if offset_s is None else int(offset_s * 1000),
           "playTimeMs": play_ms, "expected_s": expected}
    t0 = time.time()
    try:
        try:
            await _download(rec_id, None if offset_s is None else offset_s * 1000, play_ms, path, cap=cap)
            res["stopped_early"] = False
        except _TooBig:
            res["stopped_early"] = True             # vi läste bara början
        info = mp4info.inspect(path, partial=res["stopped_early"])
        res.update(bytes=info["size"], video_bytes=info["mdat_bytes"], padding_bytes=info["trailing"],
                   duration_s=info["duration_s"], index=info["moov_at"])
        if info["duration_s"] is None:
            res["ok"] = None if res["stopped_early"] else False
        else:
            res["ok"] = not mp4info.is_short(info, expected)
    except Exception as e:
        res.update(ok=False, error=safe_error(e))
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    res["ms"] = round((time.time() - t0) * 1000)
    return res


@app.post("/api/overview/recording-test")
async def recording_test(request: Request, cam: str = ""):
    """Provar olika sätt att hämta en bit mitt i en inspelning och visar hur lång video varje sätt gav."""
    require(request)
    ids = _cam_ids()
    if cam:
        ids = {k: v for k, v in ids.items() if v == cam}
    if not ids:
        raise err(404, "Ingen inspelning")
    now = time.time()
    try:
        items, _ = await ss.recordings(list(ids), now - 24 * 3600, now, limit=100)
    except SynologyError as e:
        raise HTTPException(502, str(e))
    done = [r for r in items if not (r.get("estimated") and r["stop"] >= now - 60)]
    if not done:
        raise err(404, "Ingen inspelning")
    r = max(done, key=lambda x: x["stop"] - x["start"])
    dur = r["stop"] - r["start"]
    mid = round(max(0.0, min(dur / 2, dur - 70)), 1)
    plan = [("start, 60 s", 0, 60000, 60),
            ("10 s in, 60 s", 10, 60000, 60)]
    if dur > 200:
        plan.append(("120 s in, 60 s", 120, 60000, 60))
    if mid > 130:
        plan += [(f"{int(mid)} s in, 60 s", mid, 60000, 60),
                 (f"{int(mid)} s in, playTimeMs = slutpunkt", mid, int((mid + 60) * 1000), 60),
                 (f"{int(mid)} s in, 10 s", mid, 10000, 10),
                 (f"{int(mid)} s in, utan playTimeMs", mid, None, 60)]
    plan.append(("hela filen (början)", None, None, round(dur)))
    results = []
    for label, off, play, exp in plan:
        cap = 8e6 if off is None else 60e6
        results.append(await _variant(r["id"], label, off, play, exp, cap))
    REC_VARIANTS.clear()
    REC_VARIANTS.update({"at": _iso(now), "camera": ids.get(r["cam"]), "recording": r["id"],
                         "recording_start": _iso(r["start"]), "recording_length_s": round(dur),
                         "mode": REC_MODE["mode"] or "relative", "results": results})
    return REC_VARIANTS


@app.get("/api/overview/raw")
async def overview_raw(request: Request):
    """Rådata för felsökning (adresser utan lösenord)."""
    require(request)
    await streams.ensure(force=True)
    ids = _cam_ids()
    rec_raw, parsed, play = None, [], None
    if ids:
        try:
            items, rec_raw = await ss.recordings(list(ids), time.time() - 24 * 3600, time.time(), limit=20)   # senaste dygnet
            parsed = [{"camera": ids.get(r["cam"]), "id": r["id"], "start": _iso(r["start"]), "stop": _iso(r["stop"]),
                       "estimated": bool(r.get("estimated"))} for r in items]
            if items:                                   # provspela 2 s av den senaste inspelningen
                r = items[-1]
                try:
                    resp = await ss.open_recording(r["id"], 0, 2000)
                    n = 0
                    async for chunk in resp.aiter_bytes():
                        n += len(chunk)
                        if n > 65536:
                            break
                    await resp.aclose()
                    play = {"id": r["id"], "ok": n > 0, "content_type": resp.headers.get("content-type"), "bytes": n}
                except Exception as e:
                    play = {"id": r["id"], "ok": False, "error": str(e)}
        except Exception as e:
            rec_raw = {"error": str(e)}
    return {"live": streams.status(), "live_paths": json.loads(streams_mod.mask(json.dumps(streams.raw))),
            "recordings_parsed": parsed, "recording_test": play, "playbacks": list(PLAYBACKS)[::-1],
            "playback_mode": REC_MODE["mode"] or "relative", "recording_variants": REC_VARIANTS or None,
            "recordings": json.loads(streams_mod.mask(json.dumps(_mask_rules(rec_raw))))}


def _iso(ts):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(ts)) if ts else None
engine.dispatcher = dispatcher
watch = watch_mod.WatchManager(config, engine, ss)


def _evaluation_pause(on):
    engine.paused = "evaluation" if on else None
    watch.paused = "evaluation" if on else None
    log.info("Utvärdering av modeller: larm och bevakning %s", "pausade" if on else "igång igen")


evaluator.on_pause = _evaluation_pause


@app.api_route("/api/notify", methods=["GET", "POST"])
async def notify_on_request(token: str = "", notifier: str = "", event: str = "", text: str = ""):
    """Skickar en notifiering som väntar på anrop: ?notifier=<id eller namn>[&event=<nr>][&text=…]"""
    check_token(token)
    n = dispatcher.find_notifier(notifier)
    if not n:
        raise err(404, "Okänd notifiering")
    if not n.get("enabled", True):
        raise err(409, "Notifieringen är avstängd")
    if not dispatch.on_request(n):
        raise err(409, "Notifieringen är inte inställd på att skickas när den anropas")
    ev = None
    if str(event).strip():
        try:
            ev = int(str(event).strip())
        except ValueError:
            raise err(400, "Ogiltigt värde: {field}", field="event")
    try:
        event_id, ok, e = await dispatcher.request(n, ev, text or None, checked=True)
    except LookupError:
        raise err(404, "Händelsen finns inte (längre)")
    if not ok:                  # orsaken kan innehålla adresser på hemnätet: den står under Händelser och i loggen
        log.warning("Notifiering på begäran, %s: %s", n.get("name") or n["type"], e)
    return {"ok": ok, "event": event_id, "notifier": n.get("name") or n["type"],
            "error": None if ok else tr("Notifieringen kunde inte skickas. Orsaken står under Händelser.")}
watch.calib_active = calib.active
calib.watch_active = watch.running


def _busy_err(e):
    what, cam = e.args
    if what == "calibration":
        return err(409, "En kalibrering pågår på {cam}. Bevakning och kalibrering kan inte köras samtidigt.", cam=cam)
    return err(409, "En bevakning pågår redan på {cam}. Stoppa den först.", cam=cam)


async def _watch_start(camera, occupied, source):
    try:
        return await watch.start(camera, occupied=occupied, source=source)
    except watch_mod.Busy as e:
        raise _busy_err(e)
    except ValueError as e:
        if e.args and e.args[0] == "zone":
            raise err(400, "Rita en zon och spara bevakningen först")
        raise err(404, "Okänd kamera")


@app.api_route("/api/watch", methods=["GET", "POST"])
async def watch_webhook(token: str = "", camera: str = "", action: str = "status", occupied: int = 0):
    """Starta/stoppa bevakning från t.ex. Homey: ?camera=<namn>&action=start|stop|status[&occupied=1]"""
    check_token(token)
    action = action.lower()
    if action not in ("start", "stop", "status"):
        raise err(400, "Okänd åtgärd (start, stop eller status)")
    names = [c for c, w in (config.get("watches") or {}).items() if w.get("zone")]
    if action == "start":
        if not camera and len(names) == 1:
            camera = names[0]
        await _watch_start(camera, bool(occupied), "webhook")
    elif action == "stop":
        if not camera or watch.running() == camera:
            await watch.stop("webhook")
    st = watch.status()
    return {"active": st["active"], "elapsed": st.get("elapsed"), "state": st.get("state"), "configured": names}


@app.get("/api/watches")
async def watches_get(request: Request):
    require(request)
    return {"watches": config.get("watches") or {}, "defaults": watch_mod.defaults(), "status": watch.status(),
            "calibration": calib.active(), "base": app_base(request),
            "token": config.get("trigger_token")}


@app.get("/api/watches/{name}/debug.jpg")
async def watch_debug(name: str, request: Request):
    """Det bevakningen ser just nu: zonen, rörelsen och spåren inritade."""
    require(request)
    jpeg = await asyncio.to_thread(watch.debug, name)
    if not jpeg:
        raise err(404, "Bevakningen är inte igång")
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/watches/status")
async def watches_status(request: Request):
    require(request)
    return watch.status()


@app.put("/api/watches/{name}")
async def watch_put(name: str, request: Request, body: dict = Body(...)):
    require(request)
    cam_or_404(name)
    try:
        w = watch_mod.clean(body)
    except validate.Invalid as e:
        raise invalid(e)
    known = {n["id"] for n in config.get("notifiers") or []}
    for e in w["events"].values():
        e["notifiers"] = [i for i in e["notifiers"] if i in known]
    config.update(lambda d: d.setdefault("watches", {}).__setitem__(name, w))
    watch.reload(name)
    return {"ok": True, "watch": w}


@app.delete("/api/watches/{name}")
async def watch_delete(name: str, request: Request):
    require(request)
    if watch.running() == name:
        await watch.stop("manuellt")
    config.update(lambda d: d.setdefault("watches", {}).pop(name, None))
    return {"ok": True}


@app.post("/api/watches/{name}/action")
async def watch_action(name: str, request: Request, body: dict = Body(...)):
    require(request)
    cam_or_404(name)
    action = (body or {}).get("action")
    if action == "start":
        await _watch_start(name, bool(body.get("occupied")), "manuellt")
    elif action == "stop":
        if watch.running() == name:
            await watch.stop("manuellt")
    else:
        raise err(400, "Okänd åtgärd")
    return watch.status()


async def _on_trigger(name, cam):
    try:
        await calib.on_reaction(name, cam)
    except Exception as e:
        log.debug("Kalibrering: %s", e)
engine.on_trigger = _on_trigger


@app.get("/api/cameras/{name}/calibration")
async def calibration_get(name: str, request: Request):
    require(request)
    cam_or_404(name)
    return {"run": await calib.report(name), "active": calib.active()}


@app.post("/api/cameras/{name}/calibration")
async def calibration_post(name: str, request: Request, body: dict = Body(...)):
    require(request)
    cam = cam_or_404(name)
    action = (body or {}).get("action")
    try:
        if action == "start":
            await calib.start(name, body.get("hours", 24))
        elif action == "stop":
            await calib.stop(name)
        elif action == "walk":
            if not calib.running(name):
                raise err(400, "Ingen kalibrering pågår")
            calib.walk(name)
        elif action == "clear":
            calib.clear(name)
        elif action in ("apply", "undo"):
            run = await calib.report(name)
            if not run or run["status"] == "running":
                raise err(400, "Ingen färdig kalibrering")
            if action == "apply":
                p = (run["report"] or {}).get("proposal")
                if not p:
                    raise err(400, "Inget förslag")
                await save_motion(cam, p["sensitivity"], p["threshold"])
                calib.set_applied(name, {"sensitivity": p["sensitivity"], "threshold": p["threshold"],
                                         "ts": time.time()})
            else:
                b = run["before"] or {}
                if b.get("sensitivity") is None or b.get("threshold") is None:
                    raise err(400, "Ogiltiga värden")
                await save_motion(cam, b["sensitivity"], b["threshold"])
                calib.set_applied(name, None)
        else:
            raise err(400, "Okänd åtgärd")
    except BusyError as e:
        if str(e.args[0]).startswith("watch:"):
            raise err(409, "En bevakning pågår på {cam}. Bevakning och kalibrering kan inte köras samtidigt.",
                      cam=e.args[0][6:])
        raise err(409, "En kalibrering pågår redan på {cam}. Stoppa den eller vänta tills den är klar.", cam=e.args[0])
    except calibration_mod.NoValues:
        raise err(400, "Surveillance Station lämnade ingen känslighet och tröskel för kameran, så det finns inget att "
                       "kalibrera. Kontrollera att rörelsedetekteringen sköts av Surveillance Station.")
    except (TypeError, ValueError):
        raise err(400, "Ogiltiga värden")
    except HTTPException:
        raise
    except Exception as e:
        raise _ss_err(e, "motion")
    return {"run": await calib.report(name), "active": calib.active()}


# ------------------------------------------------------------------ action rules i Surveillance Station

def _walk_strings(obj, fn):
    """Går igenom ett JSON-objekt (även JSON inbäddat som text) och byter strängar med fn."""
    if isinstance(obj, dict):
        return {k: _walk_strings(v, fn) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_walk_strings(v, fn) for v in obj]
    if isinstance(obj, str):
        st = obj.strip()
        if st[:1] in "[{":
            try:
                inner = json.loads(st)
                return json.dumps(_walk_strings(inner, fn), separators=(",", ":"))
            except ValueError:
                pass
        return fn(obj)
    return obj


def _strings(obj):
    found = []
    _walk_strings(obj, lambda s: found.append(s) or s)
    return found


def _set_keys(obj, keys, value):
    if isinstance(obj, dict):
        return {k: (value if k in keys and not isinstance(v, (dict, list)) else _set_keys(v, keys, value))
                for k, v in obj.items()}
    if isinstance(obj, list):
        return [_set_keys(v, keys, value) for v in obj]
    if isinstance(obj, str) and obj.strip()[:1] in "[{":
        try:
            return json.dumps(_set_keys(json.loads(obj), keys, value), separators=(",", ":"))
        except ValueError:
            return obj
    return obj


SENSITIVE_KEYS = ("password", "passwd", "iftttkey", "evtwebhooktoken", "headers", "httpbody", "username")


def _mask_rules(obj):
    """Rådata för felsökning: lösenord, nycklar och andra reglers adresser visas inte."""
    def url(sv):
        if not isinstance(sv, str) or not sv.startswith(("http://", "https://")):
            return sv
        m = re.match(r"^(https?://)([^/?#]+)([^\s]*)", sv)
        where = m.group(1) + m.group(2).rpartition("@")[2] if m else ""       # utan användare och lösenord
        if m and m.group(3).startswith("/api/trigger/"):
            return where + re.sub(r"token=[^&\s]+", "token=***", m.group(3))
        return where + "/***"

    def walk(o):
        if isinstance(o, dict):
            return {k: (MASK if k.lower() in SENSITIVE_KEYS and v not in ("", None) and not isinstance(v, (dict, list))
                        else walk(v)) for k, v in o.items()}
        if isinstance(o, list):
            return [walk(v) for v in o]
        if isinstance(o, str):
            st = o.strip()
            if st[:1] in "[{":
                try:
                    return json.dumps(walk(json.loads(st)), separators=(",", ":"))
                except ValueError:
                    pass
            return url(o)
        return o
    return walk(obj)


def _trigger_url(request, name):
    from urllib.parse import quote
    base = app_base(request)
    return f"{base}/api/trigger/{quote(name, safe='')}?token={quote(config.get('trigger_token'), safe='')}"


MOTION_EVENT = {"evtSrc": 0, "evtId": 5}  # källa kamera, händelse "rörelse upptäckt"
ID_KEYS = ("ruleId", "multiRuleId", "id")


def _rule_events(rule):
    ev = rule.get("events") or []
    if isinstance(ev, str):
        try:
            ev = json.loads(ev)
        except ValueError:
            ev = []
    return ev if isinstance(ev, list) else []


def _rule_summary(rule, name, url, cam_id=None):
    from urllib.parse import quote
    urls = [s for s in _strings(rule) if s.startswith("http") and "/api/trigger/" in s]
    marker = [f"/api/trigger/{quote(name, safe='')}?", f"/api/trigger/{name}?"]
    mine = [u for u in urls if any(m in u for m in marker)]
    if not mine:
        return None
    event_ok = any(e.get("evtSrc") == 0 and e.get("evtId") == 5 and
                   (cam_id is None or str(e.get("evtDevId")) == str(cam_id)) for e in _rule_events(rule))
    return {"id": rule.get("ruleId", rule.get("id")), "name": rule.get("name"), "enabled": rule.get("enabled"),
            "urls": mine, "current": url in mine, "event_ok": event_ok,
            "on": rule.get("enabled") not in (False, 0, "0", "false")}


def _motion_events(name, cam_id):
    return [{"evtAttribute": 0, "evtDevEnable": True, "evtDevId": cam_id, "evtDevIds": str(cam_id),
             "evtDevName": name, "evtDevices": [{"devEnable": True, "devId": cam_id}], "evtDsId": 0,
             "evtId": 5, "evtItem": -1, "evtSrc": 0, "evtStatus": 1, "evtTrig": 1,
             "evtWebhookMethod": 1, "evtWebhookToken": ""}]


def _new_rule(name, cam_id, url):
    """Ny regel i det format Surveillance Station själv använder (utan id-fält = ny regel)."""
    action = {"actDevEnable": False, "actDevId": -1, "actDevIds": "0", "actDevName": "", "actDevices": {},
              "actDsId": 0, "actId": -1, "actItem": {"id": -1, "name": ""}, "actItemList": None,
              "actRetItem": {"id": -2, "name": ""}, "actRetPos": -2, "actSrc": 1, "actTimeDur": 10,
              "actTimeUnit": 1, "actTimes": 1, "blCondition": False, "bmkComment": "", "bmkLock": False,
              "bmkName": "", "bmkShowOsd": False, "conditionUnit": 0, "conditionValue": "", "enabled": True,
              "extUrl": url, "headers": "", "hostAccessUrl": "", "httpBody": "", "httpContentType": 0,
              "iftttEvent": "", "iftttKey": "", "param1": "", "param2": "", "param3": "", "password": "",
              "userName": "", "webhookReqMethod": 0}
    return {"name": f"SynoArgus - {name}", "ruleType": 0, "actType": 0, "evtMinIntvl": 10,
            "multiEvtSetting": 0, "activeInHomeMode": True, "enabled": True, "urlSplit": False,
            "actSchedule": "1" * 336, "events": _motion_events(name, cam_id), "actions": [action]}


def _rule_ids(rules):
    return {r.get("ruleId", r.get("id")) for r in rules}


def _ss_err(e, what):
    if isinstance(e, SynologyError) and e.code == 105:
        if what == "rules":
            return err(403, "Kontot behöver profilen Administrator i Surveillance Station för att läsa och skapa "
                            "regler. Du kan slå på det tillfälligt, skapa eller uppdatera reglerna och sedan byta "
                            "tillbaka – reglerna fortsätter att fungera.")
        if what == "recordings":
            return err(403, "Kontot saknar behörighet att läsa inspelningar i Surveillance Station. Ge kontot rätt "
                            "att visa inspelningar (t.ex. profilen All-Object Manager).")
        return err(403, "Kontot behöver profilen All-Object Manager (eller Administrator) i Surveillance Station "
                        "för att läsa och ändra rörelsedetekteringen.")
    if isinstance(e, HTTPException):
        return e
    return HTTPException(502, safe_error(e))


async def _rules():
    raw = await ss.action_rules()
    return raw, find_rules(raw) or []


def _remember_rule(name, info):
    def apply(d):
        if name in d["cameras"]:
            d["cameras"][name]["action_rule"] = info
    config.update(apply)


@app.get("/api/cameras/{name}/actionrule")
async def actionrule_get(name: str, request: Request):
    require(request)
    cam = cam_or_404(name)
    url = _trigger_url(request, name)
    stored = cam.get("action_rule")
    try:
        cam_id = await _ss_id(cam)
        raw, rules = await _rules()
    except Exception as e:
        return {"url": url, "rules": [], "stored": stored, "error": _ss_err(e, "rules").detail, "raw": None}
    mine = [r for r in (_rule_summary(x, name, url, cam_id) for x in rules) if r]
    if stored and not stored.get("confirmed") and any(r["current"] for r in mine):
        stored["confirmed"] = True
        _remember_rule(name, stored)
    return {"url": url, "rules": mine, "stored": stored, "count": len(rules), "raw": _mask_rules(raw)}


@app.post("/api/cameras/{name}/actionrule")
async def actionrule_post(name: str, request: Request, body: dict = Body(default={})):
    """create: ny regel (rörelse -> webhook till SynoArgus).
    update: byt adress i befintliga SynoArgus-regler för kameran.
    fix:    som update, och sätt händelsen till rörelse för rätt kamera.
    enable: slå på kamerans avstängda regler.
    Om regeln ska gälla i Home Mode står i Surveillance Stations egna inställningar för Home Mode, inte i regeln:
    fältet activeInHomeMode i svaret stämmer inte med dem och används därför inte."""
    require(request)
    cam = cam_or_404(name)
    url = _trigger_url(request, name)
    action = (body or {}).get("action", "create")
    created = False
    try:
        cam_id = await _ss_id(cam)
        _, rules = await _rules()
        before = _rule_ids(rules)
        if action in ("update", "fix", "enable"):
            changed = 0
            for rule in rules:
                sm = _rule_summary(rule, name, url, cam_id)
                if not sm or (not (sm["current"] and sm["event_ok"] and not sm["on"]) if action == "enable" else
                              sm["current"] and (sm["event_ok"] or action == "update")):
                    continue
                new = _walk_strings(rule, lambda x: url if x in sm["urls"] else x)
                if action == "enable":
                    new["enabled"] = True
                if action == "fix":
                    if not sm["event_ok"]:
                        new["events"] = _motion_events(name, cam_id)
                        if not str(new.get("actSchedule", "1")).strip("1") == "":
                            new["actSchedule"] = "1" * 336
                await ss.action_rule_save(new)
                changed += 1
            result = {"updated": changed}
        else:
            if any(_rule_summary(r, name, url, cam_id) for r in rules):
                raise err(409, "Det finns redan en SynoArgus-regel för kameran")
            await ss.action_rule_save(_new_rule(name, cam_id, url))
            created = True
            _remember_rule(name, {"name": f"SynoArgus - {name}", "created": time.time(), "confirmed": False})
            result = {"created": True}
        try:
            _, rules = await _rules()
        except Exception:
            return {"ok": True, **result, "confirmed": False}
        after = _rule_ids(rules)
        if not before <= after:
            raise err(502, "Varning: en befintlig regel försvann efter ändringen. Kontrollera Action Rules "
                           "i Surveillance Station.")
        if created and len(after - before) != 1:
            raise err(502, "Regeln skapades inte som en ny regel. Kontrollera Action Rules i Surveillance Station.")
        found = [r for r in (_rule_summary(x, name, url, cam_id) for x in rules) if r and r["current"]]
        if not found and action == "update" and not result["updated"]:
            return {"ok": True, **result, "confirmed": True, "rules": []}       # kameran har ingen regel att uppdatera
        if not found:
            raise err(502, "Surveillance Station tog emot anropet men regeln syns inte. Skapa den manuellt.")
        if action == "enable" and not any(r["on"] and r["event_ok"] for r in found):
            raise err(502, "Surveillance Station slog inte på regeln. Slå på den i Action Rules i Surveillance Station.")
        if created:
            _remember_rule(name, {"name": f"SynoArgus - {name}", "created": time.time(), "confirmed": True})
    except HTTPException:
        raise
    except Exception as e:
        raise _ss_err(e, "rules")
    return {"ok": True, **result, "confirmed": True, "rules": found}


@app.get("/api/cameras/{name}/triggers")
async def camera_triggers(name: str, request: Request, since: float = 0):
    require(request)
    return {"now": time.time(), "triggers": engine.triggers(name, since)}


# ------------------------------------------------------------------ notifierare

@app.put("/api/notifiers")
async def put_notifiers(request: Request, body: list = Body(...)):
    require(request)
    old = {n["id"]: n for n in config.get("notifiers") or []}
    out = []
    body = deepcopy(body)
    try:
        validate.notifier_list(body, notifiers.KINDS)
    except validate.Invalid as e:
        raise invalid(e) if e.args[0] != "notifiers" else err(400, "Okänd typ av notifiering")
    guard_notifiers(body, list(old.values()))
    for n in body:
        base = notifiers.new_notifier(n["type"])
        if n.get("id") in old and old[n["id"]]["type"] == n["type"]:
            base = old[n["id"]]
        merged = {**base, **unmask(n, old.get(n.get("id"), {}))}
        out.append(merged)
    config.update(lambda d: d.__setitem__("notifiers", out))
    return {"ok": True, "notifiers": masked_config()["notifiers"]}


@app.post("/api/notifiers/{nid}/test")
async def test_notifier(nid: str, request: Request):
    require(request)
    n = next((n for n in config.get("notifiers") or [] if n["id"] == nid), None)
    if not n:
        raise err(404, "Spara notifieringen först")
    img = Image.new("RGB", (640, 360), (40, 44, 52))
    dets = [{"label": "person", "confidence": 99.0, "x1": 260, "y1": 80, "x2": 380, "y2": 320, "valid": True}]
    jpeg = draw(img, dets)
    res = await engine.notify(tr("Testkamera"), ["person"], dets, jpeg, only=nid)
    r = res[0] if res else {"ok": False, "error": tr("Inget skickades")}
    if not r["ok"]:
        raise HTTPException(502, r["error"])
    return {"ok": True}



# ------------------------------------------------------------------ historik och status

@app.get("/api/events")
async def events(request: Request, before: int = 0, camera: str = "", alarms: int = 1, limit: int = 40):
    require(request)
    return {"events": storage.list_events(max(1, min(limit, 200)), before or None, camera or None, bool(alarms))}


@app.delete("/api/events")
async def delete_events(request: Request):
    require(request)
    n = await asyncio.to_thread(storage.clear_all)
    _usage_cache["t"] = 0
    return {"ok": True, "deleted": n}


@app.get("/captures/{path:path}")
async def capture(path: str, request: Request):
    require(request)
    full = os.path.realpath(os.path.join(CAPTURE_DIR, path))
    if not full.startswith(os.path.realpath(CAPTURE_DIR) + os.sep) or not os.path.isfile(full):
        raise err(404, "Bilden finns inte")
    return FileResponse(full, media_type="image/jpeg", headers={"Cache-Control": "private, no-store"})    # inget sparas i webbläsaren


@app.get("/api/status")
async def status(request: Request):
    require(request)
    cams = {}
    for name in (config.get("cameras") or {}):
        st = engine.state.get(name)
        cams[name] = {"busy": st.busy, "last": st.last_result, "last_alarm": st.last_alarm or None} if st else {}
    return {"detector": detector.status(), "cameras": cams, "recent": engine.recent[:30], "paused": engine.paused,
            "synology": ss.login_status(),
            "update": _update["data"], "mode": modes.info(), "priority": _priority(),
            "watch": {k: v for k, v in watch.status().items() if k != "log"}, "storage": await _usage(),
            **storage.stats()}


_usage_cache = {"t": 0, "data": None}


async def _usage(force=False):
    """Använt utrymme (räknas om högst en gång per minut – det kan vara många filer)."""
    if force or not _usage_cache["data"] or time.time() - _usage_cache["t"] > 60:
        _usage_cache["data"] = await asyncio.to_thread(storage.usage)
        _usage_cache["t"] = time.time()
    return {**_usage_cache["data"], "max_mb": config.get("storage", "max_mb") or 0,
            "days_to_keep": config.get("storage", "days_to_keep") or 0}


@app.get("/api/storage")
async def storage_usage(request: Request):
    require(request)
    return await _usage(force=True)


def _priority():
    """Pågående "Jag går förbi nu" (larm fördröjs) för headern."""
    if not engine.priority_active():
        return None
    return {"camera": (calib.walk_info or {}).get("camera"), "until": engine.priority_until,
            "left": max(0, round(engine.priority_until - time.time()))}


@app.post("/api/mode/set")
async def mode_set(request: Request, body: dict = Body(...)):
    require(request)
    target = modes.resolve(str(body.get("mode") or ""))
    if not target:
        raise err(404, "Okänt läge")
    modes.set(target, "manual")
    return modes.info()


@app.get("/api/update")
async def update(request: Request, force: int = 0):
    require(request)
    return await check_update(force=bool(force))


# ------------------------------------------------------------------ webbgränssnitt

app.mount("/static", StaticFiles(directory=os.path.join(HERE, "static")), name="static")


@app.get("/manifest.webmanifest")
async def manifest():
    """Gör att SynoArgus kan installeras som app (kräver https)."""
    return JSONResponse({
        "name": "SynoArgus", "short_name": "SynoArgus", "id": "/", "start_url": "/", "scope": "/",
        "display": "standalone", "background_color": "#14324a", "theme_color": "#14324a",
        "icons": [
            {"src": "/static/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "/static/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "/static/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ]}, media_type="application/manifest+json", headers={"Cache-Control": "no-cache"})


@app.get("/sw.js")
async def service_worker():
    return FileResponse(os.path.join(HERE, "static", "sw.js"), media_type="text/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})


_index_html = {}


@app.get("/")
async def index():
    """index.html med versionsnummer i filadresserna, så att webbläsaren hämtar nya filer efter en uppdatering."""
    if "html" not in _index_html:
        with open(os.path.join(HERE, "static", "index.html"), encoding="utf-8") as f:
            html = f.read()
        v = f"{APP_VERSION}-{APP_BUILD}"
        _index_html["html"] = re.sub(r'(/static/[\w./-]+\.(?:js|css))(?=")', rf"\1?v={v}", html)
    return Response(_index_html["html"], media_type="text/html; charset=utf-8", headers={"Cache-Control": "no-cache"})
