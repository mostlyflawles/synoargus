"""Inloggning: DSM-konto (via DSM:s API) eller SSO via Synology SSO Server (OpenID Connect)."""
import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import re
import secrets
import time
from urllib.parse import urlencode

import httpx

from . import net

log = logging.getLogger("synoargus.auth")

SESSION_COOKIE = "synoargus_session"
STATE_COOKIE = "synoargus_sso"
SESSION_DAYS = 30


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
    return sign(secret, {"u": user, "m": method, "e": epoch, "exp": int(time.time()) + SESSION_DAYS * 86400})


def session_user(cfg, token):
    """Användaren i en giltig inloggning, annars None. En inloggning slutar gälla när någon har valt "Logga ut
    överallt" (epoch) och när inloggningssättet den gjordes med har stängts av."""
    p = verify(cfg.get("secret"), token or "")
    if not isinstance(p, dict) or not isinstance(p.get("u"), str) or not p["u"]:
        return None
    if p.get("e", 0) != (cfg.get("session_epoch") or 0):
        return None
    if p.get("m") == "sso" and not sso_enabled(cfg):
        return None
    if p.get("m") == "dsm" and not cfg.get("auth", "dsm_login", default=True):
        return None
    return p["u"]


def same_host(origin, *hosts):
    """Är Origin (https://namn:port) en av SynoArgus egna adresser? Schemat jämförs inte: bakom en omvänd proxy
    vet SynoArgus inte alltid att det är https."""
    m = re.match(r"^(https?)://([^/?#\s]+)$", (origin or "").strip().lower())
    if not m:
        return False

    def norm(h):
        return re.sub(r":(80|443)$", "", (h or "").strip().lower())
    return norm(m.group(2)) in {norm(h) for h in hosts if h}


def is_private(host):
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except ValueError:
        return False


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


def user_allowed(cfg, user):
    allowed = [u.strip().lower() for u in cfg.get("auth", "allowed_users") or [] if u.strip()]
    return not allowed or (user or "").lower() in allowed


# ---------------------------------------------------------------- SSO (OIDC)

_discovery = {}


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
    async with httpx.AsyncClient(timeout=10, verify=verify_tls) as c:
        r = await c.get(issuer + "/.well-known/openid-configuration")
        r.raise_for_status()
        conf = r.json()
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
    sso = cfg.get("auth", "sso")
    verify_tls = sso_verify_tls(cfg)
    conf = await discover(sso["issuer"], verify_tls)
    async with httpx.AsyncClient(timeout=10, verify=verify_tls) as c:
        r = await c.post(conf["token_endpoint"], data={
            "grant_type": "authorization_code", "code": code, "redirect_uri": sso["redirect_url"],
            "client_id": sso["client_id"], "client_secret": sso["client_secret"]})
        if r.status_code >= 400:
            raise ValueError(f"SSO-servern godtog inte inloggningen ({r.status_code})")
        tok = r.json()
        # id_token hämtades direkt från SSO-servern i ett eget anrop, så innehållet kan läsas utan att signaturen
        # kontrolleras. Den måste finnas och höra till den här inloggningen, den här servern och den här appen.
        claims = check_id_token(tok.get("id_token"), sso, conf, st["n"])
        if not claims.get("username") and conf.get("userinfo_endpoint") and tok.get("access_token"):
            try:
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
