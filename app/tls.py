"""Certifikat på hemnätet. En NAS har oftast ett eget certifikat som ingen utfärdare går i god för, så det går inte att
kontrollera på vanligt sätt. SynoArgus sparar det därför första gången och kräver sedan samma certifikat: då kan ingen
annan på nätet låtsas vara NAS:en och få lösenordet.

Ett certifikat från en vanlig utfärdare (t.ex. Let's Encrypt) byts ut med några månaders mellanrum. Är det nya giltigt
och har samma namn som det gamla godtas det av sig självt. Annars måste bytet godkännas under Inställningar.
"""
import asyncio
import hashlib
import logging
import socket
import ssl
import time

from . import net

log = logging.getLogger("synoargus.tls")

NO_CHECK_TIME = 0x200000        # X509_V_FLAG_NO_CHECK_TIME: NAS:ens eget certifikat har ofta gått ut
TIMEOUT = 5
MAX_PINS = 8


class Changed(Exception):
    """Servern visar ett annat certifikat än det som är sparat."""


def fingerprint(pem):
    h = hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest().upper()
    return ":".join(h[i:i + 2] for i in range(0, len(h), 2))


def origin(url):
    scheme, host, port = net.parse(url)
    return scheme, host, port, f"{scheme}://{'[' + host + ']' if ':' in host else host}:{port}"


def pinned_context(pem):
    """Godtar bara servern som har exakt det här certifikatet. Namn och datum spelar ingen roll då."""
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.verify_flags = ssl.VERIFY_X509_PARTIAL_CHAIN | ssl.VerifyFlags(NO_CHECK_TIME)
    ctx.load_verify_locations(cadata=pem)
    return ctx


def _fetch(host, port):
    return ssl.get_server_certificate((host, port), timeout=TIMEOUT)


def _trusted_names(host, port):
    """(namnen, certifikatet) om en vanlig utfärdare går i god för det, annars ([], None)."""
    try:
        ctx = ssl.create_default_context()
        try:
            import certifi
            ctx.load_verify_locations(certifi.where())
        except ImportError:
            pass
        ctx.check_hostname = False
        with socket.create_connection((host, port), timeout=TIMEOUT) as s:
            with ctx.wrap_socket(s, server_hostname=host) as t:
                names = [v.lower() for k, v in t.getpeercert().get("subjectAltName", ()) if k == "DNS"]
                return names, ssl.DER_cert_to_PEM_cert(t.getpeercert(True))
    except (OSError, ValueError):
        return [], None


def _look(host, port):
    pem = _fetch(host, port)
    names, seen = _trusted_names(host, port)
    if seen and fingerprint(seen) != fingerprint(pem):
        names = []
    return {"pem": pem, "names": names, "since": int(time.time())}


class Pins:
    def __init__(self, cfg):
        self.cfg = cfg
        self.new = {}           # adresser som provas men ännu inte är sparade i inställningarna
        self.changed = {}       # adress -> {"old", "new" (fingeravtryck), "pem", "names", "since"}
        self._ctx = {}
        self._lock = asyncio.Lock()

    def _saved_origins(self):
        out = set()
        for url in (self.cfg.get("synology", "url"), self.cfg.get("auth", "sso", "issuer")):
            try:
                out.add(origin(url)[3])
            except net.Blocked:
                pass
        return out

    def _pin(self, key):
        return (self.cfg.get("pins") or {}).get(key) or self.new.get(key)

    def _save(self, key, pin):
        self.changed.pop(key, None)
        saved = self.cfg.get("pins") or {}
        if key not in self._saved_origins() and key not in saved:
            self.new[key] = pin
            while len(self.new) > MAX_PINS:
                self.new.pop(next(iter(self.new)))
            return
        self.new.pop(key, None)

        def apply(d):
            pins = {k: v for k, v in (d.get("pins") or {}).items() if k != key}
            pins[key] = pin
            d["pins"] = dict(list(pins.items())[-MAX_PINS:])
        self.cfg.update(apply)

    async def verify(self, url, verify):
        """Det som httpx ska ha som verify= för adressen. Vid första kontakten sparas certifikatet."""
        if verify:
            return True
        scheme, host, port, key = origin(url)
        if scheme != "https":
            return False
        async with self._lock:
            pin = self._pin(key)
            if not pin:
                pin = await asyncio.to_thread(_look, host, port)
                log.info("Certifikatet för %s är sparat (SHA-256 %s)", key, fingerprint(pin["pem"]))
                self._save(key, pin)
            elif key in self.new and key in self._saved_origins():
                self._save(key, pin)            # adressen är nu sparad i inställningarna
        hit = self._ctx.get(key)
        if not hit or hit[0] != pin["pem"]:
            hit = self._ctx[key] = (pin["pem"], pinned_context(pin["pem"]))
        return hit[1]

    async def recheck(self, url):
        """Servern godtogs inte. Är certifikatet förnyat på vanligt sätt sparas det nya (True), annars Changed."""
        scheme, host, port, key = origin(url)
        pin = self._pin(key)
        if scheme != "https" or not pin:
            return False
        now = await asyncio.to_thread(_look, host, port)
        if now["pem"] == pin["pem"]:
            self.changed.pop(key, None)
            return False
        if set(now["names"]) & set(pin.get("names") or []):
            log.info("Certifikatet för %s är förnyat (SHA-256 %s)", key, fingerprint(now["pem"]))
            self._save(key, now)
            return True
        self.changed[key] = {**now, "old": fingerprint(pin["pem"]), "new": fingerprint(now["pem"])}
        log.error("%s visar ett annat certifikat än det sparade. Inget lösenord skickas dit förrän bytet är godkänt under "
                  "Inställningar > Anslutning. Går det inte att logga in: se Felsökning i guiden. Sparat: %s Nytt: %s",
                  key, self.changed[key]["old"], self.changed[key]["new"])
        raise Changed(key)

    def trust(self, key, fp):
        """Godkänner det nya certifikatet, om det fortfarande är det som visades."""
        c = self.changed.get(key)
        if not c or c["new"] != fp:
            return False
        self._save(key, {k: c[k] for k in ("pem", "names", "since")})
        return True

    def forget(self):
        """Glöm alla (SYNOARGUS_UNLOCK): nästa kontakt räknas som den första."""
        self.new.clear()
        self.changed.clear()
        if self.cfg.get("pins"):
            self.cfg.update(lambda d: d.__setitem__("pins", {}))

    def pending(self):
        return [{"address": k, "old": c["old"], "new": c["new"], "since": c["since"]} for k, c in self.changed.items()]


def is_cert_error(e):
    """Beror felet på att servern inte har det certifikat som krävs?"""
    seen = set()
    while e is not None and id(e) not in seen:
        seen.add(id(e))
        if isinstance(e, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(e):
            return True
        e = e.__cause__ or e.__context__
    return False
