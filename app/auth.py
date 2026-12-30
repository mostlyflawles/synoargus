"""Inloggning: DSM-konto (via DSM:s API) eller SSO via Synology SSO Server (OpenID Connect)."""
import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import time
from urllib.parse import urlencode

import httpx

from . import net
from .tls import is_cert_error

log = logging.getLogger("synoargus.auth")

SESSION_COOKIE = "synoargus_session"
STATE_COOKIE = "synoargus_sso"
DEVICE_COOKIE = "synoargus_device"
SESSION_DAYS = 30
DEVICE_DAYS = 180


def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def sign(secret, payload):
    body = _b64(json.dumps(payload, separators=(",", ":")).encode())
    sig = _b64(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(secret, token):
    try:
        body, sig = token.split(".", 1)
        good = _b64(hmac.new(secret.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, good):
            return None
        p = json.loads(_unb64(body))
        if p.get("exp", 0) < time.time():
            return None
        return p
    except Exception:
        return None


def make_session(secret, user, method, epoch=0):
    now = time.time()
    return sign(secret, {"u": user, "m": method, "e": epoch, "i": secrets.token_urlsafe(9), "t": now,
                         "exp": int(now) + SESSION_DAYS * 86400})


# ---- SYNOARGUS_UNLOCK: gäller bara så länge raden finns. Inställningarna ändras inte.
STARTED = time.time()


def unlocked():
    return os.environ.get("SYNOARGUS_UNLOCK", "").strip().lower() in ("1", "true", "ja", "yes")


def dsm_login_on(cfg):
    return unlocked() or bool(cfg.get("auth", "dsm_login", default=True))


# ---- avslutade inloggningar. sessions = {"revoked": {kontrollsumma: går ut}, "ended": {vad: tid}, "kept": [konton]}
# Det som har avslutats börjar aldrig gälla igen, inte heller när inloggningssättet eller kontot läggs tillbaka.
def _hash(token):
    return hashlib.sha256((token or "").encode()).hexdigest()[:32]


def _names(users):
    return {u.strip().lower() for u in users or [] if u.strip()}


def _issued(p):
    """När inloggningen gjordes. Inloggningar från före 1.3.0 bygge 26 har bara tiden då de går ut."""
    t = p.get("t")
    return float(t) if isinstance(t, (int, float)) else p["exp"] - SESSION_DAYS * 86400


def _ended(cfg, p, token):
    s = cfg.get("sessions") or {}
    if _hash(token) in (s.get("revoked") or {}):
        return True
    ended, user, at = s.get("ended") or {}, p["u"].lower(), _issued(p)
    if at <= max(ended.get(f"m:{p.get('m')}", 0), ended.get("u:" + user, 0)):
        return True
    return at <= ended.get("*", 0) and user not in (s.get("kept") or [])


def revoke(d, secret, token):
    """Utloggning: just den här inloggningen slutar gälla, även om någon har kopierat den. d är inställningarna."""
    p = verify(secret, token)
    if not p:
        return
    s = d["sessions"] = d.get("sessions") or {}
    now = time.time()
    s["revoked"] = {**{k: v for k, v in (s.get("revoked") or {}).items() if v > now}, _hash(token): p["exp"]}


def end_sessions(d, old, new):
    """Ändras inloggningen (old och new är delen auth) avslutas de inloggningar som inte längre får finnas."""
    s = d["sessions"] = d.get("sessions") or {}
    now = time.time()
    ended = {k: v for k, v in (s.get("ended") or {}).items() if v > now - (SESSION_DAYS + 1) * 86400}

    def sso(a):
        x = a.get("sso") or {}
        return bool(x.get("enabled")), (x.get("issuer") or "").rstrip("/"), x.get("client_id") or ""
    if old.get("dsm_login", True) and not new.get("dsm_login", True):
        ended["m:dsm"] = now
    if sso(old)[0] and sso(old) != sso(new):
        ended["m:sso"] = now
    a, b = _names(old.get("allowed_users")), _names(new.get("allowed_users"))
    if b:
        for u in a - b:
            ended["u:" + u] = now
        if not a:                       # alla fick logga in: nu bara de i listan
            ended["*"], s["kept"] = now, sorted(b)
    s["ended"] = ended


def session_user(cfg, token):
    """Användaren i en giltig inloggning, annars None. En inloggning slutar gälla när användaren loggar ut, när någon
    har valt "Logga ut överallt" (epoch) och när inloggningssättet eller kontot har tagits bort."""
    p = verify(cfg.get("secret"), token or "")
    if not isinstance(p, dict) or not isinstance(p.get("u"), str) or not p["u"]:
        return None
    if p.get("e", 0) != (cfg.get("session_epoch") or 0) or _ended(cfg, p, token):
        return None
    if p.get("m") == "sso" and not sso_enabled(cfg):
        return None
    if p.get("m") == "dsm" and not dsm_login_on(cfg):
        return None
    if unlocked() and _issued(p) <= STARTED and not (
            _listed(cfg, p["u"]) and (p.get("m") != "dsm" or cfg.get("auth", "dsm_login", default=True))):
        return None                     # upplåst läge släpper in nya inloggningar, men väcker inte gamla
    return p["u"]


# ---- en webbläsare som har varit inloggad: andras gissningar ska inte stänga ute den
def make_device(secret, user):
    return sign(secret, {"d": secrets.token_urlsafe(9), "u": user, "exp": int(time.time()) + DEVICE_DAYS * 86400})


def known_device(cfg, token):
    p = verify(cfg.get("secret"), token or "")
    return bool(isinstance(p, dict) and p.get("d") and isinstance(p.get("u"), str) and user_allowed(cfg, p["u"]))


def same_host(origin, *hosts):
    """Är Origin (https://namn:port) en av SynoArgus egna adresser? Schemat jämförs inte: bakom en omvänd proxy
    vet SynoArgus inte alltid att det är https."""
    m = re.match(r"^(https?)://([^/?#\s]+)$", (origin or "").strip().lower())
    if not m:
        return False

    def norm(h):
        return re.sub(r":(80|443)$", "", (h or "").strip().lower())
    return norm(m.group(2)) in {norm(h) for h in hosts if h}


# Hemnätets adresser. Pythons is_private räcker inte: den räknar även in tunnlar som vem som helst på internet kan ha
# (6to4 och Teredo).
HOME_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "127.0.0.0/8",
                                               "169.254.0.0/16", "::1/128", "fc00::/7", "fe80::/10")]


def is_private(host):
    try:
        ip = ipaddress.ip_address(str(host).split("%")[0])
    except ValueError:
        return False
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return any(ip.version == n.version and ip in n for n in HOME_NETS)


def gateway():
    """Dockers egen adress i containern. NAS:ens omvända proxy kommer därifrån."""
    try:
        with open("/proc/net/route", encoding="ascii") as f:
            for line in f.readlines()[1:]:
                x = line.split()
                if x[1] == "00000000":
                    return str(ipaddress.IPv4Address(int(x[2], 16).to_bytes(4, "little")))
    except (OSError, ValueError, IndexError):
        pass
    return None


def real_ip(peer, forwarded):
    """Klientens adress. X-Forwarded-For används bara när anropet kommer från en proxy på hemnätet
    (t.ex. DSM:s omvända proxy), och då den adress som proxyn själv lade till (sist i listan)."""
    if forwarded and is_private(peer):
        last = forwarded.split(",")[-1].strip()
        if last.startswith("[") and "]" in last:      # [ipv6]:port
            last = last[1:last.index("]")]
        elif last.count(":") == 1:                    # ipv4:port
            last = last.split(":")[0]
        try:
            ipaddress.ip_address(last)
            return last
        except ValueError:
            return ""      # obegriplig rubrik: lita inte på anropet
    return peer or ""


def _listed(cfg, user):
    allowed = _names(cfg.get("auth", "allowed_users"))
    return not allowed or (user or "").lower() in allowed


def user_allowed(cfg, user):
    return unlocked() or _listed(cfg, user)


# ---------------------------------------------------------------- SSO (OIDC)

_discovery = {}
_used_states = {}           # förbrukade förfrågningar: state -> går ut
pins = None                 # tls.Pins, sätts i main


async def _tls(url, verify_tls):
    return await pins.verify(url, verify_tls) if pins else verify_tls


async def _cert_check(url, e):
    """Nekades servern för sitt certifikat? True = det är förnyat på vanligt sätt, försök igen."""
    return bool(pins and is_cert_error(e) and await pins.recheck(url))


def sso_enabled(cfg):
    sso = cfg.get("auth", "sso") or {}
    return bool(sso.get("enabled") and sso.get("issuer") and sso.get("client_id"))


def sso_verify_tls(cfg):
    """Kontrollera SSO-serverns certifikat? Egen inställning; äldre installationer följer NAS:ens tills den sparas."""
    v = cfg.get("auth", "sso", "verify_tls")
    return bool(cfg.get("synology", "verify_tls")) if v is None else bool(v)


def _https(url):
    if not str(url or "").startswith(("https://", "http://")):
        raise ValueError("SSO-serverns adress är ogiltig")
    return url


async def discover(issuer, verify_tls):
    issuer = issuer.rstrip("/")
    key = (issuer, verify_tls)
    hit = _discovery.get(key)
    if hit and hit[0] > time.time():
        return hit[1]
    await net.check_target(_https(issuer))
    for again in (True, False):
        try:
            async with httpx.AsyncClient(timeout=10, verify=await _tls(issuer, verify_tls)) as c:
                r = await c.get(issuer + "/.well-known/openid-configuration")
            break
        except Exception as e:
            if not (again and await _cert_check(issuer, e)):
                raise
    r.raise_for_status()
    conf = r.json()
    if not isinstance(conf, dict) or not conf.get("authorization_endpoint") or not conf.get("token_endpoint"):
        raise ValueError("SSO-servern svarade inte som väntat")
    # ett svar över https får inte skicka koden och nyckeln vidare okrypterat
    for k in ("authorization_endpoint", "token_endpoint", "userinfo_endpoint"):
        if conf.get(k) and issuer.startswith("https://") and not str(conf[k]).startswith("https://"):
            raise ValueError("SSO-servern anger en okrypterad adress")
        if conf.get(k):
            await net.check_target(conf[k])
    _discovery[key] = (time.time() + 3600, conf)
    return conf


async def sso_start(cfg):
    if not sso_enabled(cfg):
        raise ValueError("SSO är avstängt")
    sso = cfg.get("auth", "sso")
    conf = await discover(sso["issuer"], sso_verify_tls(cfg))
    state, nonce = secrets.token_urlsafe(16), secrets.token_urlsafe(16)
    params = {
        "response_type": "code", "client_id": sso["client_id"], "redirect_uri": sso["redirect_url"],
        "scope": "openid email groups", "state": state, "nonce": nonce,
    }
    url = conf["authorization_endpoint"] + "?" + urlencode(params)
    cookie = sign(cfg.get("secret"), {"s": state, "n": nonce, "exp": int(time.time()) + 600})
    return url, cookie


async def sso_finish(cfg, code, state, state_cookie):
    if not sso_enabled(cfg):
        raise ValueError("SSO är avstängt")
    st = verify(cfg.get("secret"), state_cookie or "")
    if not st or not st.get("n") or not hmac.compare_digest(str(st.get("s") or "").encode(), (state or "").encode()):
        raise ValueError("Ogiltig eller för gammal SSO-förfrågan, försök igen")
    now = time.time()
    for k in [k for k, exp in _used_states.items() if exp < now]:
        del _used_states[k]
    if st["s"] in _used_states:
        raise ValueError("SSO-förfrågan är redan använd, försök igen")
    _used_states[st["s"]] = st["exp"]
    sso = cfg.get("auth", "sso")
    verify_tls = sso_verify_tls(cfg)
    conf = await discover(sso["issuer"], verify_tls)
    token_url = conf["token_endpoint"]
    for again in (True, False):
        try:
            async with httpx.AsyncClient(timeout=10, verify=await _tls(token_url, verify_tls)) as c:
                r = await c.post(token_url, data={
                    "grant_type": "authorization_code", "code": code, "redirect_uri": sso["redirect_url"],
                    "client_id": sso["client_id"], "client_secret": sso["client_secret"]})
            break
        except Exception as e:
            if not (again and await _cert_check(token_url, e)):
                raise
    if r.status_code >= 400:
        raise ValueError(f"SSO-servern godtog inte inloggningen ({r.status_code})")
    tok = r.json()
    # id_token hämtades direkt från SSO-servern i ett eget anrop, där servern har visat rätt certifikat. Innehållet kan
    # därför läsas utan att signaturen kontrolleras. Den måste finnas och höra till den här inloggningen, den här
    # servern och den här appen.
    claims = check_id_token(tok.get("id_token"), sso, conf, st["n"])
    if not claims.get("username") and conf.get("userinfo_endpoint") and tok.get("access_token"):
        try:
            async with httpx.AsyncClient(timeout=10, verify=await _tls(conf["userinfo_endpoint"], verify_tls)) as c:
                ui = await c.get(conf["userinfo_endpoint"],
                                 headers={"Authorization": f"Bearer {tok['access_token']}"})
                info = ui.json() if ui.status_code == 200 else {}
            if info.get("sub") == claims["sub"] and info.get("username"):      # samma konto, annars räknas det inte
                claims["username"] = info["username"]
        except Exception as e:
            log.info("SSO, userinfo: %s", type(e).__name__)
    # Bara DSM-kontots namn eller serverns eget id. Visningsnamn och e-post kan användaren själv ändra.
    return str(claims.get("username") or claims["sub"]).strip()


def check_id_token(token, sso, conf, nonce, now=None):
    """Innehållet i id_token, eller ValueError om det saknas eller inte gäller den här inloggningen."""
    try:
        claims = json.loads(_unb64(str(token).split(".")[1]))
        if not isinstance(claims, dict):
            raise ValueError
    except Exception:
        raise ValueError("SSO-servern skickade ingen giltig identitet (id_token)")
    now = now or time.time()
    if not hmac.compare_digest(str(claims.get("nonce") or "").encode(), nonce.encode()):
        raise ValueError("SSO-svaret hör inte till den här inloggningen")
    good = {str(x).rstrip("/") for x in (conf.get("issuer"), sso.get("issuer")) if x}
    if str(claims.get("iss") or "").rstrip("/") not in good:
        raise ValueError("SSO-svaret kommer från en annan server")
    aud = claims.get("aud")
    if sso["client_id"] not in (aud if isinstance(aud, list) else [aud]):
        raise ValueError("SSO-svaret gäller en annan app")
    try:
        if float(claims["exp"]) < now - 120:
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise ValueError("SSO-svaret har gått ut")
    if not claims.get("sub") or not isinstance(claims["sub"], (str, int)):
        raise ValueError("SSO-servern skickade inget användarnamn")
    return claims
