"""Klient för Synology Surveillance Station och DSM-inloggning."""
import asyncio
import os
import re
import time
import json
import logging

import httpx

from . import net
from .i18n import tr
from .tls import Changed, is_cert_error

log = logging.getLogger("synoargus.synology")

pins = None         # tls.Pins, sätts i main
CERT = -2           # felkod: NAS:en visar ett annat certifikat än det som är sparat
PROFILE = {"high": 0, "balanced": 1, "low": 2}

AUTH_ERRORS = {
    400: "Fel användarnamn eller lösenord",
    401: "Kontot är inaktiverat eller ett gästkonto",
    402: "Kontot saknar behörighet",
    403: "Engångskod (tvåstegsverifiering) krävs",
    404: "Engångskoden stämmer inte",
    406: "Tvåstegsverifiering måste aktiveras för kontot",
    407: "För många försök, IP-adressen är spärrad",
    408: "Lösenordet har gått ut",
    409: "Lösenordet har gått ut",
    410: "Lösenordet måste bytas",
    411: "Kontot är låst",
}

API_ERRORS = {
    100: "Okänt fel",
    101: "Ogiltiga parametrar",
    102: "API:t finns inte",
    103: "Metoden finns inte",
    104: "API-versionen stöds inte",
    105: "Behörighet saknas (har kontot rätt till Surveillance Station?)",
    106: "Sessionen har gått ut",
    107: "Inloggad från flera ställen",
    119: "Sessionen är ogiltig",
}


class SynologyError(Exception):
    def __init__(self, code, msg=None, auth=False):
        code = code if isinstance(code, int) and not isinstance(code, bool) else 100     # svaret kan innehålla vad som helst
        self.code = code
        if not msg:
            text = (AUTH_ERRORS.get(code) if auth else None) or API_ERRORS.get(code) or AUTH_ERRORS.get(code) \
                or "Okänt fel"
            msg = tr("{text} (DSM-kod {code})", text=tr(text), code=code)
        super().__init__(msg)


def _client(verify):
    return httpx.AsyncClient(verify=verify, timeout=httpx.Timeout(15.0, connect=5.0))


async def _check_url(url):
    try:
        await net.check_target(url)
    except net.Blocked as e:
        raise SynologyError(0, tr("Kunde inte nå DSM på {url}: {e}", url=url, e=e))


def cert_error():
    return SynologyError(CERT, tr("NAS:en visar ett annat certifikat än det som är sparat. Lösenordet skickades därför "
                                  "inte. Har du bytt certifikat: godkänn det under Inställningar > Anslutning."))


async def _verify(url, verify):
    """Det som httpx ska ha som verify=. Går NAS:en inte att nå blir det samma fel som vid ett vanligt anrop."""
    if not pins:
        return verify
    try:
        return await pins.verify(url, verify)
    except Exception as e:
        raise _unreachable(url, e)


async def _renewed(url, e):
    """Nekades NAS:en för sitt certifikat? True = det är förnyat på vanligt sätt, försök igen."""
    if not pins or not is_cert_error(e):
        return False
    try:
        return await pins.recheck(url)
    except Changed:
        raise cert_error()
    except Exception:
        return False


def _unreachable(url, e):
    return SynologyError(0, tr("Kunde inte nå DSM på {url}: {e}", url=url, e=type(e).__name__))


def _answer(r):
    """Svaret som ett objekt, eller ett fel som går att förstå om det är något annat än NAS:en som svarar."""
    try:
        j = r.json()
    except Exception:
        j = None
    if not isinstance(j, dict):
        raise SynologyError(100, tr("Oväntat svar från Synology ({code}, {ctype})", code=getattr(r, "status_code", "?"),
                                    ctype=str(r.headers.get("content-type", ""))[:80]))
    return j


def _code(j):
    e = j.get("error")
    return e.get("code", 100) if isinstance(e, dict) else 100


def _sid(j):
    sid = j["data"].get("sid") if isinstance(j.get("data"), dict) else None
    if not isinstance(sid, str) or not sid:
        raise SynologyError(100, tr("Synology skickade ett svar som SynoArgus inte förstår"))
    return sid


async def reachable(url, verify):
    """Svarar NAS:en? Annars samma fel som vid en inloggning."""
    await _check_url(url)
    for again in (True, False):
        try:
            async with _client(await _verify(url, verify)) as c:
                await c.get(url.rstrip("/") + "/webapi/entry.cgi", params={
                    "api": "SYNO.API.Info", "version": "1", "method": "query", "query": "SYNO.API.Auth"})
            return
        except SynologyError:
            raise
        except Exception as e:
            if not (again and await _renewed(url, e)):
                raise _unreachable(url, e)


async def dsm_login_check(url, verify, user, password, otp=None, _retried=False):
    """Kontrollerar ett DSM-konto (för inloggning i SynoArgus). Loggar ut direkt efteråt.

    Prövar först en vanlig DSM-session. Saknar kontot behörighet till DSM (t.ex. ett konto
    som bara får använda Surveillance Station) prövas en Surveillance Station-session.
    """
    await _check_url(url)
    entry = url.rstrip("/") + "/webapi/entry.cgi"
    last = 100
    async with _client(await _verify(url, verify)) as c:
        for session in ("SynoArgus", "SurveillanceStation"):
            params = {"api": "SYNO.API.Auth", "version": "6", "method": "login",
                      "account": user, "passwd": password, "session": session, "format": "sid"}
            if otp:
                params["otp_code"] = otp
            try:
                r = await c.post(entry, data=params)   # i kroppen, så att lösenordet inte hamnar i någon logg
            except Exception as e:
                if not _retried and await _renewed(url, e):
                    return await dsm_login_check(url, verify, user, password, otp, _retried=True)
                raise _unreachable(url, e)
            try:
                j = _answer(r)
            except SynologyError as e:
                raise SynologyError(0, str(e))      # något annat än NAS:en svarar: säger inget om lösenordet
            if j.get("success") is True:
                try:
                    await c.get(entry, params={"api": "SYNO.API.Auth", "version": "6", "method": "logout",
                                               "session": session, "_sid": _sid(j)})
                except Exception:
                    pass
                return True
            last = _code(j)
            log.info("DSM-inloggning för %s med session %s gav kod %s", user, session, last)
            if last not in (401, 402):   # konto som bara får använda Surveillance Station: pröva den sessionen
                break
    raise SynologyError(last, auth=True)


# Inloggningsfel som inte går över av sig själva. Vid dem slutar SynoArgus försöka (DSM spärrar annars adressen
# efter några misslyckade inloggningar) och provar igen när inställningarna sparas eller testas, annars högst
# en gång per LOGIN_RETRY_S.
LOGIN_STOP = (400, 401, 402, 403, 404, 406, 407, 408, 409, 410, 411)
LOGIN_RETRY_S = 900
NET_BACKOFF = (10, 20, 40, 80, 160, 300)     # sekunder vid nätverksfel


_tasks = set()


class SurveillanceStation:
    def __init__(self, cfg):
        self.cfg = cfg
        self.sid = None
        self._lock = asyncio.Lock()
        self._client = None
        self._client_key = None
        self._url = ""              # adressen som sid gäller
        self.login_fail = None      # {"code", "error", "since", "next", "attempts", "stop"} när inloggningen inte fungerar
        self.override = None        # obekräftade uppgifter medan installationen provar dem
        self.on_login_change = None  # anropas (fail-dict eller None) när inloggningen slutar/börjar fungera

    def _settings(self):
        s = self.override or self.cfg.get("synology")
        return s["url"].rstrip("/"), s["user"], s["password"], bool(s.get("verify_tls"))

    async def _http(self):
        url, user, _, verify = self._settings()
        ctx = await _verify(url, verify)
        key = (url, user, ctx)
        if self._client is None or self._client_key != key:
            old, sid = self._client, self.sid
            self._client = _client(ctx)
            self._client_key = key
            self.sid = None
            if old is not None:
                self._background(self._leave(old, self._url, sid, close=True))
            self._url = url
        return self._client

    @staticmethod
    def _background(coro):
        try:
            t = asyncio.get_running_loop().create_task(coro)
            _tasks.add(t)
            t.add_done_callback(_tasks.discard)
        except RuntimeError:            # ingen loop igång
            coro.close()

    async def _leave(self, client, url, sid, close=False):
        """Loggar ut från NAS:en, så att gamla inloggningar inte ligger kvar där."""
        try:
            if sid:
                await client.get(url + "/webapi/entry.cgi", params={
                    "api": "SYNO.API.Auth", "version": "6", "method": "logout", "session": "SurveillanceStation",
                    "_sid": sid})
        except Exception as e:
            log.debug("Utloggning från Surveillance Station: %s", type(e).__name__)
        finally:
            if close:
                try:
                    await client.aclose()
                except Exception:
                    pass

    async def logout(self):
        """När SynoArgus stängs av."""
        sid, self.sid = self.sid, None
        if self._client and sid:
            await self._leave(self._client, self._url, sid)

    def reset(self):
        """Nya inställningar eller ett test: logga in på nytt och pröva direkt även efter ett inloggningsfel."""
        sid, self.sid = self.sid, None
        if self._client and sid:
            self._background(self._leave(self._client, self._url, sid))
        if self.login_fail:
            self.login_fail = {**self.login_fail, "next": 0}

    def login_status(self):
        f = self.login_fail
        if not f:
            return {"ok": True}
        return {"ok": False, "code": f["code"], "error": f["error"], "since": f["since"],
                "next": f["next"] or None, "attempts": f["attempts"], "stopped": f["stop"]}

    def _fail(self, code, error, stop):
        now = time.time()
        prev = self.login_fail
        attempts = (prev["attempts"] + 1) if prev else 1
        wait = LOGIN_RETRY_S if stop else NET_BACKOFF[min(attempts, len(NET_BACKOFF)) - 1]
        notified = bool(prev and prev.get("notified"))
        self.login_fail = {"code": code, "error": error, "since": prev["since"] if prev else now,
                           "next": now + wait, "attempts": attempts, "stop": stop, "notified": notified}
        log.warning("Inloggning i Surveillance Station misslyckades: %s. Nytt försök om %d s eller när "
                    "inställningarna sparas.", error, wait)
        # notis: direkt vid fel som inte går över av sig själva, vid nätverksfel först när det har hållit på en stund
        if not notified and (stop or attempts >= 4) and self.on_login_change:
            self.login_fail["notified"] = True
            self._notify(self.login_fail)

    def _notify(self, fail):
        try:
            res = self.on_login_change(fail)
            if asyncio.iscoroutine(res):
                asyncio.ensure_future(res)
        except Exception as e:
            log.warning("Notis om inloggningen: %s", e)

    async def _login(self, retried=False):
        url, user, password, _ = self._settings()
        if not url or not user:
            raise SynologyError(0, tr("Synology-anslutningen är inte inställd"))
        f = self.login_fail
        if f and time.time() < f["next"]:      # vänta: varje misslyckat försök räknas av DSM:s spärr
            raise SynologyError(f["code"], f["error"])
        await _check_url(url)
        try:
            client = await self._http()
            try:
                r = await client.post(url + "/webapi/entry.cgi", data={
                    "api": "SYNO.API.Auth", "version": "6", "method": "login",
                    "account": user, "passwd": password, "session": "SurveillanceStation", "format": "sid"})
            except Exception as e:
                if not retried and await _renewed(url, e):
                    return await self._login(retried=True)
                raise _unreachable(url, e)
            j = _answer(r)
            sid = _sid(j) if j.get("success") is True else None
        except SynologyError as err:
            self._fail(err.code, str(err), err.code == CERT)
            raise
        if not sid:
            err = SynologyError(_code(j), auth=True)
            self._fail(err.code, str(err), err.code in LOGIN_STOP)
            raise err
        self.sid = sid
        log.info("Inloggad i Surveillance Station som %s", user)
        if self.login_fail:
            was = self.login_fail
            self.login_fail = None
            if was.get("notified") and self.on_login_change:
                self._notify(None)

    async def _call(self, params, raw=False, retry=True):
        async with self._lock:
            if not self.sid:
                await self._login()
            sid = self.sid
        url, *_ = self._settings()
        client = await self._http()
        try:
            r = await client.get(url + "/webapi/entry.cgi", params={**params, "_sid": sid})
        except Exception as e:
            if is_cert_error(e) and retry:          # inloggningen avgör om det nya certifikatet godtas
                self.sid = None
                return await self._call(params, raw=raw, retry=False)
            raise
        ctype = str(r.headers.get("content-type", ""))
        if raw and ctype.startswith("image/"):
            return r.content
        j = _answer(r)
        if j.get("success") is not True:
            code = SynologyError(_code(j)).code
            if retry and code in (105, 106, 107, 119):
                await self._expired(sid)
                return await self._call(params, raw=raw, retry=False)
            raise SynologyError(code)
        if raw:
            raise SynologyError(100, tr("Oväntat svar från Synology ({code}, {ctype})", code=r.status_code, ctype=ctype[:80]))
        return j.get("data")

    async def _expired(self, sid):
        """Inloggningen gäller inte längre. Har någon annan redan loggat in på nytt används den."""
        if self.sid == sid:
            self.sid = None
            if self._client:
                self._background(self._leave(self._client, self._url, sid))

    async def list_cameras(self):
        data = await self._call({
            "api": "SYNO.SurveillanceStation.Camera", "version": "9", "method": "List",
            "basic": "true", "streamInfo": "true"})
        cams = []
        found = data.get("cameras") if isinstance(data, dict) else None
        if not isinstance(found, list):
            raise SynologyError(100, tr("Synology skickade ett svar som SynoArgus inte förstår"))
        for c in found:
            if not isinstance(c, dict) or not isinstance(c.get("newName") or c.get("name"), str):
                continue
            cams.append({
                "id": c.get("id"),
                "name": c.get("newName") or c.get("name"),
                "enabled": c.get("enabled", True),
                "status": c.get("status"),
            })
        return cams

    async def snapshot(self, cam_id):
        quality = self.cfg.get("synology", "quality") or "high"
        return await self._call({
            "api": "SYNO.SurveillanceStation.Camera", "version": "9", "method": "GetSnapshot",
            "id": str(cam_id), "profileType": str(PROFILE.get(quality, 1))}, raw=True)

    async def resolve_id(self, name):
        for c in await self.list_cameras():
            if c["name"] == name:
                return c["id"]
        raise SynologyError(0, tr("Kameran \"{name}\" finns inte i Surveillance Station", name=name))

    # -------------------------------------------------------- rörelsedetektering
    # Surveillance Station Web API: SYNO.SurveillanceStation.Camera.Event (MotionEnum / MDParamSave).
    # Dokumentationen är knapphändig, så svaret tolkas tolerant.

    async def motion_get(self, cam_id):
        last = None
        for version in ("1", "2"):
            try:
                return await self._call({"api": "SYNO.SurveillanceStation.Camera.Event", "version": version,
                                         "method": "MotionEnum", "camId": str(cam_id)})
            except SynologyError as e:
                last = e
                if e.code not in (102, 103, 104):
                    raise
        raise last

    async def motion_save(self, cam_id, params):
        p = {"api": "SYNO.SurveillanceStation.Camera.Event", "version": "1", "method": "MDParamSave",
             "camId": str(cam_id)}
        p.update(_flat(params))
        return await self._call(p)

    # -------------------------------------------------------- action rules
    async def _try_versions(self, api, method, versions, params):
        last = None
        for v in versions:
            try:
                return await self._call({"api": api, "version": v, "method": method, **params})
            except SynologyError as e:
                last = e
                if e.code not in (102, 103, 104):
                    raise
        raise last

    # -------------------------------------------------------- video (Översikt)
    async def live_paths(self, cam_ids):
        """Adresser till kamerornas liveström (RTSP m.m.) från Surveillance Station: {id: {...}}."""
        data = await self._try_versions("SYNO.SurveillanceStation.Camera", "GetLiveViewPath", ("9", "8", "7"),
                                        {"idList": ",".join(str(i) for i in cam_ids)})
        d = data if isinstance(data, dict) else {}
        items = data if isinstance(data, list) else d.get("pathInfos") or d.get("cameras") or []
        out = {}
        for it in items if isinstance(items, list) else []:
            if isinstance(it, dict) and str(it.get("id")).isdigit():
                out[int(it["id"])] = it
        return out, data

    async def recordings(self, cam_ids, start, end, limit=1000):
        """Inspelningar mellan start och end (unix-sekunder): [{id, cam, start, stop, reason}], rådata."""
        data = await self._try_versions("SYNO.SurveillanceStation.Recording", "List", ("6", "5", "4"), {
            "offset": "0", "limit": str(limit), "cameraIds": ",".join(str(i) for i in cam_ids),
            "fromTime": str(int(start)), "toTime": str(int(end))})
        d = data if isinstance(data, dict) else {}
        items = d.get("recordings") or d.get("events") or []
        return parse_recordings(items), data

    async def open_recording(self, rec_id, offset_ms=None, play_ms=None):
        """Öppnar en del av en inspelning som ström (mp4). Returnerar httpx-svaret – stäng det efteråt.
        Utan offset_ms/play_ms skickas parametern inte alls (hela inspelningen / resten av den)."""
        async with self._lock:
            if not self.sid:
                await self._login()
            sid = self.sid
        url, *_ = self._settings()
        client = await self._http()
        last = None
        for v in ("6", "5", "4"):
            params = {"api": "SYNO.SurveillanceStation.Recording", "version": v, "method": "Download",
                      "id": str(rec_id), "_sid": sid}
            if offset_ms is not None:
                params["offsetTimeMs"] = str(int(offset_ms))
            if play_ms is not None:
                params["playTimeMs"] = str(int(play_ms))
            req = client.build_request("GET", url + "/webapi/entry.cgi", params=params,
                                       timeout=httpx.Timeout(60.0, connect=5.0))
            r = await client.send(req, stream=True)
            ctype = r.headers.get("content-type", "")
            if "json" not in ctype and "text" not in ctype:
                return r
            body = await r.aread()
            await r.aclose()
            try:
                code = SynologyError(_code(json.loads(body))).code
            except Exception:
                code = 100
            last = SynologyError(code)
            if code in (105, 106, 107, 119):
                await self._expired(sid)
            if code not in (102, 103, 104):
                break
        raise last or SynologyError(100)

    async def action_rules(self):
        return await self._try_versions("SYNO.SurveillanceStation.ActionRule", "List", ("3", "2", "1"),
                                        {"start": "0", "limit": "1000"})

    async def homemode_get(self):
        return await self._try_versions("SYNO.SurveillanceStation.HomeMode", "GetInfo", ("1",), {})

    async def action_rule_save(self, params):
        return await self._try_versions("SYNO.SurveillanceStation.ActionRule", "Save", ("3", "2", "1"),
                                        _flat(params))


def _flat(params):
    """Parametrar till Synologys webb-API: bool -> true/false, listor/objekt -> JSON."""
    import json
    out = {}
    for k, v in params.items():
        if isinstance(v, bool):
            out[k] = str(v).lower()
        elif isinstance(v, (dict, list)):
            out[k] = json.dumps(v, separators=(",", ":"))
        elif v is None:
            continue
        else:
            out[k] = str(v)
    return out


def find_homemode(data):
    """Home Mode på/av ur svaret från HomeMode.GetInfo (None om okänt)."""
    if isinstance(data, dict):
        for k in ("on", "homeModeOn", "home_mode_on", "isOn"):
            if isinstance(data.get(k), bool):
                return data[k]
        for v in data.values():
            hit = find_homemode(v)
            if hit is not None:
                return hit
    return None


def find_rules(data):
    """Letar upp listan med action rules i svaret (fältnamnet varierar mellan versioner)."""
    if isinstance(data, list) and data and all(isinstance(x, dict) for x in data) \
            and any("name" in x for x in data):
        return data
    if isinstance(data, dict):
        for v in data.values():
            hit = find_rules(v)
            if hit is not None:
                return hit
    return None


def find_md_params(data):
    """Letar upp den del av svaret som innehåller sensitivity och threshold."""
    if isinstance(data, dict):
        if "sensitivity" in data and "threshold" in data:
            return data
        for v in data.values():
            hit = find_md_params(v)
            if hit is not None:
                return hit
    elif isinstance(data, list):
        for v in data:
            hit = find_md_params(v)
            if hit is not None:
                return hit
    return None


# ---------------------------------------------------------------- inspelningar
_FILE_MS = re.compile(r"-(\d{8})-(\d{6})-(\d{12,13})(?:-|\.|$)")
_FILE_DT = re.compile(r"(\d{8})-(\d{6})")
DEFAULT_REC_S = 1800          # om inget annat går att räkna ut: Surveillance Station delar inspelningar i 30 min


def _rec_start_from_path(path):
    """Starttiden ur filnamnet, t.ex. OutDoor1-Public-20261111-105152-1794390712421-7.mp4.
    Vissa versioner av Surveillance Station skickar inte startTime/stopTime i listan."""
    path = os.path.basename(str(path or ""))
    m = _FILE_MS.search(path)
    if m:
        return int(m.group(3)) / 1000
    m = _FILE_DT.search(path)
    if m:
        try:
            return time.mktime(time.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S"))   # NAS:ens lokala tid
        except ValueError:
            return None
    return None


def parse_recordings(items, now=None):
    """[{id, cam, start, stop, reason}] ur Recording.List, oavsett om svaret har tider eller bara filnamn.
    Saknas sluttid används nästa inspelnings start för samma kamera (högst en normal inspelningslängd),
    och för den senaste: nu."""
    now = now or time.time()
    out = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        g = lambda *keys: next((it[k] for k in keys if it.get(k) not in (None, "")), None)
        rid, cam = g("id", "recordingId", "eventId"), g("cameraId", "camera_id", "camId")
        st, sp = g("startTime", "start_time", "startTm"), g("stopTime", "stop_time", "stopTm", "endTime")
        if st is None:
            st = _rec_start_from_path(g("filePath", "path", "fileName", "name"))
        if rid is None or cam is None or st is None:
            continue
        st = float(st)
        sp = float(sp) if sp else None
        if st > 1e11:                               # millisekunder
            st = st / 1000
        if sp and sp > 1e11:
            sp = sp / 1000
        out.append({"id": rid, "cam": int(cam), "start": st, "stop": sp,
                    "reason": g("reason", "eventType", "recType")})
    out.sort(key=lambda r: (r["cam"], r["start"]))
    by_cam = {}
    for r in out:
        by_cam.setdefault(r["cam"], []).append(r)
    for recs in by_cam.values():
        gaps = sorted(b["start"] - a["start"] for a, b in zip(recs, recs[1:]) if b["start"] > a["start"])
        usual = min(3600.0, gaps[len(gaps) // 2]) if len(gaps) >= 2 else DEFAULT_REC_S
        for i, r in enumerate(recs):
            if r["stop"] is not None:
                r["stop"] = max(r["start"], r["stop"])
                continue
            nxt = recs[i + 1]["start"] if i + 1 < len(recs) else None
            limit = r["start"] + max(usual, 60) * 1.05
            r["stop"] = min(nxt, limit) if nxt else min(now, limit)
            r["stop"] = max(r["start"], r["stop"])
            r["estimated"] = True
    out.sort(key=lambda r: r["start"])
    return out
