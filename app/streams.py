"""Livevideo för Översikt via go2rtc (MIT, https://github.com/AlexxIT/go2rtc).

go2rtc körs som en separat process i containern. Den har ingen nätverksport: SynoArgus pratar med den genom en
socket-fil som bara SynoArgus kan läsa, så att ingen adress (webhook, NAS, video) kan leda till den. Den hämtar kamerornas ström
från Surveillance Station (RTSP) och gör om den till fMP4 som webbläsaren spelar med Media Source Extensions.
Webbläsaren pratar aldrig med go2rtc direkt: SynoArgus släpper bara igenom inloggade användare (se main.live_ws).

Ljud: AAC skickas som det är; PCMA/PCMU (G.711, vanligt i IP-kameror) gör go2rtc själv om till FLAC.
"""
import asyncio
import logging
import os
import re
import shutil
import tempfile
import time

import httpx

from . import net

log = logging.getLogger("synoargus.streams")

API = "http://go2rtc"            # värdnamnet används inte: anropen går genom socket-filen
WS = "ws://go2rtc"
RUN_DIR = tempfile.mkdtemp(prefix="synoargus-go2rtc-")      # läsbar bara för SynoArgus
SOCKET = os.path.join(RUN_DIR, "api.sock")
REFRESH_S = 600                  # läs om strömadresserna från Surveillance Station så här ofta
# Ingen kommentar och inget tomt "streams: {}": go2rtc sparar strömmar som läggs till via API:t i den här filen,
# och dess enkla YAML-uppdatering klarar inte de formerna ("yaml: line 1: did not find expected key").
CONFIG = """api:
  listen: ""
  unix_listen: "%s"
  origin: ""
rtsp:
  listen: ""
webrtc:
  listen: ""
srtp:
  listen: ""
rtmp:
  listen: ""
log:
  level: warn
"""


def client():
    return httpx.AsyncClient(timeout=5, transport=httpx.AsyncHTTPTransport(uds=SOCKET))


def mask(text):
    """Tar bort användarnamn och lösenord ur adresser (rtsp://user:pass@host -> rtsp://***@host)."""
    def address(m):
        # till sista @ i adressen: ett lösenord kan innehålla både / och @
        word = m.group(0)
        i, last = word.find("://"), word.rfind("@")
        return f"{word[:i]}://***{word[last:]}" if 0 < i < last else word
    text = re.sub(r"[^\s\"'<>\\]+", address, str(text or ""))        # ett ord i taget: tiden växer inte med längden
    text = re.sub(r"([?&/_;](?:password|passwd|pwd|pass|psw|user|username|usr|token|key|auth|_sid)=)[^&\s\"'<>\\]+",
                  r"\1***", text, flags=re.I)
    return re.sub(r'(StmKey=(?:\\?"|%22)?)[0-9A-Za-z]+', r"\1***", text)       # Surveillance Stations strömnyckel


def stream_name(cam):
    return f"cam{cam.get('ss_id')}" if cam.get("ss_id") is not None else \
        "cam_" + "".join(ch if ch.isalnum() else "_" for ch in cam["name"])


def _with_credentials(url, user, password):
    """Surveillance Stations RTSP-adress saknar ibland inloggning; lägg till SynoArgus konto."""
    if not url or "@" in url.split("//", 1)[-1].split("/", 1)[0] or not user:
        return url
    from urllib.parse import quote
    scheme, rest = url.split("://", 1)
    return f"{scheme}://{quote(user, safe='')}:{quote(password or '', safe='')}@{rest}"


class Streams:
    def __init__(self, cfg, ss):
        self.cfg = cfg
        self.ss = ss
        self.binary = os.environ.get("SYNOARGUS_GO2RTC") or shutil.which("go2rtc")
        self.proc = None
        self.error = None
        self.sources = {}           # stream name -> {"camera", "url", "from"}
        self.raw = None             # senaste svaret från Surveillance Station (för felsökning)
        self._refreshed = 0
        self._lock = asyncio.Lock()
        self._task = None

    @property
    def available(self):
        return bool(self.binary)

    def status(self):
        return {"available": self.available, "running": bool(self.proc and self.proc.returncode is None),
                "error": self.error,
                "sources": {v["camera"]: {"from": v["from"], "url": mask(v["url"]), "error": v.get("error")}
                            for v in self.sources.values()}}

    # ---------------------------------------------------------------- processen
    async def start(self):
        if not self.available:
            self.error = "go2rtc saknas"
            return
        self._task = asyncio.create_task(self._supervise())

    async def _supervise(self):
        path = os.path.join(RUN_DIR, "go2rtc.yaml")
        with open(path, "w") as f:
            f.write(CONFIG % SOCKET)
        delay = 2
        while True:
            try:
                self.proc = await asyncio.create_subprocess_exec(
                    self.binary, "-config", path, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
                self.error = None
                self.sources = {}           # en ny process känner inte till några strömmar
                self._refreshed = 0
                started = time.time()
                async for line in self.proc.stdout:
                    text = mask(line.decode(errors="replace").strip())
                    if text:
                        log.info("go2rtc: %s", text[:300])
                await self.proc.wait()
                self.error = f"go2rtc avslutades ({self.proc.returncode})"
                log.warning(self.error)
                delay = 2 if time.time() - started > 60 else min(60, delay * 2)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.error = f"go2rtc: {e}"
                log.warning(self.error)
                delay = min(60, delay * 2)
            await asyncio.sleep(delay)

    async def stop(self):
        if self._task:
            self._task.cancel()
        if self.proc and self.proc.returncode is None:
            self.proc.terminate()
        shutil.rmtree(RUN_DIR, ignore_errors=True)

    # ---------------------------------------------------------------- strömmar
    def refresh_soon(self):
        self._refreshed = 0

    async def ensure(self, force=False):
        """Ser till att varje kamera finns som ström i go2rtc. Returnerar {kameranamn: strömnamn}."""
        cams = self.cfg.get("cameras") or {}
        async with self._lock:
            if force or time.time() - self._refreshed > REFRESH_S or not self.sources:
                await self._refresh(cams)
        return {v["camera"]: k for k, v in self.sources.items()}

    @staticmethod
    async def _exists(client, name):
        try:
            r = await client.get(API + "/api/streams")
            data = r.json() if r.status_code < 400 else {}
            return isinstance(data, dict) and name in data
        except Exception:
            return False

    async def _refresh(self, cams):
        syn = self.cfg.get("synology") or {}
        ids = [c["ss_id"] for c in cams.values() if c.get("ss_id") is not None]
        paths = {}
        if ids:
            try:
                paths, self.raw = await self.ss.live_paths(ids)
            except Exception as e:
                self.raw = {"error": str(e)}
                log.warning("Strömadresser från Surveillance Station: %s", e)
        wanted = {}
        for cam in cams.values():
            url, source = (cam.get("stream_url") or "").strip(), "manual"
            if not url:
                p = paths.get(cam.get("ss_id")) or {}
                url, source = p.get("rtspPath") or "", "ss"
                if not isinstance(url, str) or len(url) > 1000:
                    log.warning("Strömadressen för %s från Surveillance Station används inte: för lång", cam["name"])
                    url = ""
                url = _with_credentials(url, syn.get("user"), syn.get("password"))
            url = net.encode_stream(url)
            if url and not await asyncio.to_thread(net.stream_ok, url):
                log.warning("Strömadressen för %s används inte: %s", cam["name"], mask(url)[:200])
                url = ""
            if url:
                wanted[stream_name(cam)] = {"camera": cam["name"], "url": url, "from": source}
        errors = []
        async with client() as c:
            for name, s in wanted.items():
                old = self.sources.get(name, {})
                if old.get("url") == s["url"] and not old.get("error"):
                    continue
                try:
                    r = await c.put(API + "/api/streams", params={"name": name, "src": s["url"]})
                    if r.status_code >= 400:
                        text = (getattr(r, "text", "") or "").strip()[:200]
                        # go2rtc skapar strömmen innan den försöker spara konfigurationen; ett fel i det sista
                        # steget betyder inte att strömmen saknas. Kontrollera innan det räknas som fel.
                        if not await self._exists(c, name):
                            raise RuntimeError(f"HTTP {r.status_code}" + (f" {text}" if text else ""))
                        log.debug("go2rtc, ström %s finns trots HTTP %s: %s", s["camera"], r.status_code, text)
                except Exception as e:
                    s["error"] = f"go2rtc: {mask(e)}"
                    errors.append(f"{s['camera']}: {s['error']}")
                    log.warning("go2rtc, ström %s: %s", s["camera"], mask(e))
                    continue
            for name in set(self.sources) - set(wanted):
                try:
                    await c.delete(API + "/api/streams", params={"src": name})
                except Exception:
                    pass
        self.sources = wanted
        self._refreshed = time.time()
        if self.proc is None or self.proc.returncode is None:
            self.error = "; ".join(errors) or None          # felet gäller bara så länge det finns kvar
