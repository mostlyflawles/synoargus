"""Skydd kring nätverket: storleksgräns för anrop, och adresser som SynoArgus inte får anropa."""
import asyncio
import ipaddress
import re
import socket
from urllib.parse import urlsplit

from fastapi import HTTPException

# Portar som bara är till för SynoArgus själv inne i containern: go2rtc (som kan starta program) och webbservern.
OWN_PORTS = (1984, 8686)
MAX_BODY = 1024 * 1024
MAX_IMPORT = 4 * 1024 * 1024


class Blocked(ValueError):
    """Adressen pekar på en tjänst inne i SynoArgus container."""


def origin(url):
    """(schema, värd, port) för en adress, för att jämföra om två adresser går till samma ställe."""
    url = str(url or "").strip()
    try:
        u = urlsplit(url)
        port = u.port or {"http": 80, "https": 443, "rtsp": 554, "rtsps": 322}.get(u.scheme.lower())
        return u.scheme.lower(), (u.hostname or "").lower(), port
    except ValueError:
        return "", url.lower(), None


def _own_addresses():
    out = set()
    try:
        out.update(i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None))
    except OSError:
        pass
    return out


def is_own(host, port):
    if port not in OWN_PORTS or not host:
        return False
    try:
        found = {i[4][0].split("%")[0] for i in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        return False                    # går inte att slå upp: anropet misslyckas av sig självt
    own = _own_addresses()
    for a in found:
        ip = ipaddress.ip_address(a)
        ip = getattr(ip, "ipv4_mapped", None) or ip
        if ip.is_loopback or ip.is_unspecified or a in own or str(ip) in own:
            return True
    return False


async def check_target(url):
    """Stoppar anrop till SynoArgus egna tjänster (en webhook till go2rtc skulle kunna styra den)."""
    _, host, port = origin(url)
    if port in OWN_PORTS and await asyncio.to_thread(is_own, host, port):
        raise Blocked("Adressen går till en tjänst inne i SynoArgus / the address is a service inside SynoArgus")


STREAM_RE = re.compile(r"^(rtsps?|https?)://[^\x00-\x20\x7f]+\Z", re.I)


def stream_ok(url):
    """Videoadresser får bara vara rtsp eller http. go2rtc kan annars starta program (t.ex. exec:)."""
    if not STREAM_RE.match(str(url or "")):
        return False
    _, host, port = origin(url)
    return bool(host) and not is_own(host, port)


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
