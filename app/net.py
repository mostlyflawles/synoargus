"""Skydd kring nätverket: storleksgräns för anrop, och adresser som SynoArgus inte får anropa."""
import asyncio
import ipaddress
import re
import socket
from urllib.parse import unquote, urlsplit

from fastapi import HTTPException

# Portar som bara är till för SynoArgus själv inne i containern: webbservern, och porten go2rtc hade före 1.3.
OWN_PORTS = (1984, 8686)
DEFAULT_PORTS = {"http": 80, "https": 443, "rtsp": 554, "rtsps": 322}
MAX_BODY = 1024 * 1024
MAX_IMPORT = 4 * 1024 * 1024


class Blocked(ValueError):
    """Adressen pekar på en tjänst inne i SynoArgus container, eller går inte att tolka."""


def origin(url):
    """(schema, värd, port) för en adress, för att jämföra om två adresser går till samma ställe."""
    url = str(url or "").strip()
    try:
        u = urlsplit(url)
        port = u.port or DEFAULT_PORTS.get(u.scheme.lower())
        return u.scheme.lower(), (u.hostname or "").lower(), port
    except ValueError:
        return "", url.lower(), None


HOST_RE = re.compile(r"[A-Za-z0-9._-]{1,253}\Z")


def parse(url, schemes=("http", "https")):
    """(schema, värd, port) för en adress som alla program läser likadant. Annars Blocked: en adress som SynoArgus
    kontroll läser på ett sätt och programmet som anropar på ett annat skulle kunna gå runt spärren."""
    url = str(url or "")
    bad = Blocked("Ogiltig adress / invalid address")
    if url != url.strip() or re.search(r"[\x00-\x1f\x7f]", url):
        raise bad
    try:
        u = urlsplit(url)
        port = u.port
    except ValueError:
        raise bad
    scheme = u.scheme.lower()
    if scheme not in schemes or re.search(r"[\s\\]", u.netloc):
        raise bad
    where = u.netloc.rpartition("@")[2]
    m = re.match(r"(?:\[([0-9A-Fa-f:.]+)\]|([^:\[\]]+))(?::([0-9]{1,5}))?\Z", where, re.A)
    if not m:
        raise bad
    host = (m.group(1) or m.group(2)).lower()
    if m.group(1):
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            raise bad
    elif not HOST_RE.match(host):           # å, ä och ö i värdnamn skrivs om på olika sätt: skriv xn--…
        raise bad
    if m.group(3) and not 0 < port < 65536:
        raise bad
    return scheme, host, port or DEFAULT_PORTS[scheme]


def plain_base(url):
    """Är adressen bara schema, värd, port och ev. en mapp? Används där SynoArgus själv lägger till resten."""
    try:
        parse(url)
    except Blocked:
        return False
    return not re.search(r"[@?#]", str(url))


def _own_addresses():
    out = set()
    try:
        out.update(i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None))
    except OSError:
        pass
    return out


def is_own(host, port):
    """Går adressen till SynoArgus själv? Går namnet inte att slå upp räknas det som ja på de egna portarna."""
    if port not in OWN_PORTS or not host:
        return False
    try:
        found = {i[4][0].split("%")[0] for i in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        return True
    own = _own_addresses()
    for a in found:
        ip = ipaddress.ip_address(a)
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if ip.is_loopback or ip.is_unspecified or a in own or str(ip) in own:
            return True
    return False


async def check_target(url):
    """Stoppar anrop till SynoArgus egna tjänster och adresser som inte går att tolka säkert."""
    _, host, port = parse(url)
    if port in OWN_PORTS and await asyncio.to_thread(is_own, host, port):
        raise Blocked("Adressen går till en tjänst inne i SynoArgus / the address is a service inside SynoArgus")


def stream_ok(url):
    """Videoadresser får bara vara rtsp eller http. go2rtc kan annars starta program (t.ex. exec:)."""
    url = str(url or "")
    try:
        _, host, port = parse(url, ("rtsp", "rtsps", "http", "https"))
    except Blocked:
        return False
    if " " in url:
        return False
    # go2rtc läser inställningar efter #. transport kan peka strömmen till en annan adress.
    for part in url.split("#")[1:]:
        k, _, v = unquote(part).partition("=")
        if k.strip().lower() == "transport" and v.strip().lower() not in ("tcp", "udp"):
            return False
    return not is_own(host, port)


class BodyLimit:
    """ASGI: avvisar för stora anrop innan de läses in i minnet."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        limit = MAX_IMPORT if scope.get("path") == "/api/import" else MAX_BODY
        size = dict(scope.get("headers") or []).get(b"content-length", b"")
        if size.isdigit() and int(size) > limit:
            body = b'{"detail":"Request too large"}'
            await send({"type": "http.response.start", "status": 413, "headers": [
                (b"content-type", b"application/json"), (b"content-length", str(len(body)).encode()),
                (b"connection", b"close")]})
            await send({"type": "http.response.body", "body": body})
            return
        got = 0

        async def counted():
            nonlocal got
            msg = await receive()
            if msg["type"] == "http.request":
                got += len(msg.get("body") or b"")
                if got > limit:
                    raise HTTPException(413, "Request too large")
            return msg
        await self.app(scope, counted, send)
