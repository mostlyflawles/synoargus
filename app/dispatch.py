"""Utskick av notifieringar: direkt eller på begäran.

En notifiering med "Skicka: bara när den anropas" skickas inte när händelsen inträffar. Den väntar tills något
annat system (en hemautomation, ett skript …) anropar /api/notify med händelsens nummer. Det systemet får i
sin tur veta om händelsen genom en vanlig notifiering, t.ex. en webhook med %event_no%.

Med en reservtid skickas den väntande notifieringen ändå om ingen har anropat inom så många minuter.

Går en notifiering inte att skicka görs tre nya försök (RETRY_S), även efter en omstart. Texten säger då när det hände.
"""
import asyncio
import logging
import os
import time

from . import notifiers, storage
from .config import CAPTURE_DIR
from .i18n import tr

log = logging.getLogger("synoargus.dispatch")

# Så länge kan en händelse begäras via /api/notify: ett dygn, och lite till, så att den längsta reservtiden (24 timmar)
# och de nya försöken efter den hinner med.
PENDING_MAX_AGE = 24 * 3600 + 1800
RETRY_S = (15, 60, 300)           # väntan före varje nytt försök


def on_request(n):
    return n.get("deliver") == "request"


class Dispatcher:
    def __init__(self, cfg):
        self.cfg = cfg
        self.pending = {}           # (event_id, notifier_id) -> {"deadline": ts | None, "created": ts}
        self.retry = {}             # (event_id, notifier_id) -> {"at", "tries", "text", "extra"}
        self._saved = {}

    # ---------------------------------------------------------------- överlever en omstart
    def _save(self):
        for key, rows in (("pending", [[e, n, p["deadline"], p["created"]] for (e, n), p in self.pending.items()]),
                          ("retry", [[e, n, r["at"], r["tries"], r["text"], r["extra"]]
                                     for (e, n), r in self.retry.items()])):
            if rows != self._saved.get(key):
                try:
                    storage.kv_set(key, rows or None)
                    self._saved[key] = rows
                except Exception as e:
                    log.warning("Väntande notifieringar kunde inte sparas: %s", e)

    def load(self):
        """Väntande notifieringar från före omstarten. Reservtider som gick ut under tiden skickas vid nästa kontroll."""
        for row in storage.kv_get("pending") or []:
            try:
                e, n, deadline, created = row
                self.pending.setdefault((int(e), str(n)), {"deadline": deadline, "created": float(created)})
            except (TypeError, ValueError):
                continue
        for row in storage.kv_get("retry") or []:
            try:
                e, n, at, tries, text, extra = row
                self.retry.setdefault((int(e), str(n)), {"at": float(at), "tries": int(tries), "text": text,
                                                         "extra": dict(extra)})
            except (TypeError, ValueError):
                continue
        if self.pending or self.retry:
            log.info("%d notifieringar väntar sedan före omstarten", len(self.pending) + len(self.retry))

    # ---------------------------------------------------------------- resultatet av ett försök
    def _result(self, event_id, n, ok, err, tries=0, text=None, **extra):
        """Raden som visas under Händelser. Misslyckades det bestäms också tiden för nästa försök."""
        entry = {"id": n["id"], "name": n.get("name") or n["type"], "ok": ok, "error": err, **extra}
        self.retry.pop((event_id, n["id"]), None)
        if not ok and event_id and tries < len(RETRY_S) and not isinstance(err, notifiers.Final):
            entry["retry"] = time.time() + RETRY_S[tries]
            self.retry[(event_id, n["id"])] = {"at": entry["retry"], "tries": tries + 1, "text": text, "extra": extra}
        return entry

    @staticmethod
    def _store(event_id, entry):
        """Byter en notifierings rad. Läser om händelsen först: en annan notifiering kan ha blivit klar under tiden."""
        row = storage.get_event(event_id)
        if row:
            rest = [entry if x.get("id") == entry["id"] else x for x in row["notified"]]
            storage.set_notified(event_id, rest if entry in rest else rest + [entry])

    # ---------------------------------------------------------------- när en händelse inträffar
    async def send(self, event, jpeg, targets):
        """Skickar till de notifieringar som ska ha det direkt; övriga väntar på anrop.
        Returnerar listan som sparas med händelsen (visas under Händelser)."""
        event_id = event.get("event_id")
        direct = [n for n in targets if not on_request(n)]
        later = [n for n in targets if on_request(n)] if event_id else []
        if event_id:
            storage.set_meta(event_id, {k: v for k, v in event.items() if k != "detections"})
        # de som väntar på anrop läggs in först: anropet kan komma innan de andra är skickade
        now, waiting = time.time(), []
        for n in later:
            mins = n.get("fallback_min") or 0
            self.pending[(event_id, n["id"])] = {"deadline": now + mins * 60 if mins else None, "created": now}
            waiting.append({"id": n["id"], "name": n.get("name") or n["type"], "ok": None, "pending": True})
        if waiting:
            self._save()
            storage.set_notified(event_id, waiting)
        results = await asyncio.gather(*(notifiers.send(n, event, jpeg) for n in direct))
        out = [self._result(event_id, n, ok, err) for n, (ok, err) in zip(direct, results)]
        if event_id:
            have = {x.get("id"): x for x in (storage.get_event(event_id) or {}).get("notified") or []}
            out += [have.get(w["id"], w) for w in waiting]
            storage.set_notified(event_id, out)
            self._save()
        return out

    # ---------------------------------------------------------------- på begäran
    def find_notifier(self, key):
        key = (key or "").strip()
        if not key:
            return None
        lst = self.cfg.get("notifiers") or []
        for n in lst:
            if n["id"] == key:
                return n
        hits = [n for n in lst if (n.get("name") or "").strip().lower() == key.lower()]
        return hits[0] if len(hits) == 1 else None

    def latest_pending(self, notifier_id):
        ids = [e for (e, nid) in self.pending if nid == notifier_id]
        return max(ids) if ids else None

    def _covers(self, notifier, row):
        """Gäller notifieringen händelsen? Den som väntar gör det, annars avgör kameror och typer."""
        if (row["id"], notifier["id"]) in self.pending:
            return True
        n = notifier if row["types"] else {**notifier, "types": []}         # bevakningens händelser har inga typer
        return notifiers.applies({**n, "modes": []}, row["camera"], (row.get("meta") or {}).get("types", row["types"]))

    async def request(self, notifier, event_id=None, text=None, reason=None, checked=False):
        """Skickar notifier för händelsen event_id (eller den senaste som väntar på den / senaste larmet).
        checked: anropet kommer utifrån. Då gäller notifieringens val av kameror och typer."""
        if event_id is None:
            event_id = self.latest_pending(notifier["id"])
        if event_id is None:
            ev = [e for e in storage.list_events(50, only_alarms=True) if not checked or self._covers(notifier, e)]
            event_id = ev[0]["id"] if ev else None
        row = storage.get_event(event_id) if event_id is not None else None
        if row and checked and not self._covers(notifier, row):
            raise LookupError("event")
        if not row or time.time() - row["ts"] > PENDING_MAX_AGE:      # gamla händelser skickas inte om
            raise LookupError("event")
        event, jpeg = self._rebuild(row)
        if text:
            event["message"] = str(text)[:1000]
        if reason:
            event["message"] = f"{event['message']} ({reason})"
        self.retry.pop((row["id"], notifier["id"]), None)       # ett nytt anrop ersätter ett försök som väntar
        ok, err = await notifiers.send(notifier, event, jpeg)
        self.pending.pop((row["id"], notifier["id"]), None)
        self._store(row["id"], self._result(row["id"], notifier, ok, err, text=event["message"],
                                            requested=not reason, at=time.time()))
        self._save()
        return row["id"], ok, err

    async def _again(self, key, r, n):
        """Ett nytt försök. Texten får klockslaget då det hände, eftersom den kommer fram senare än vanligt."""
        row = storage.get_event(key[0])
        if not row:
            self.retry.pop(key, None)
            return
        event, jpeg = self._rebuild(row)
        clock = str(event["time"])[11:16] or time.strftime("%H:%M", time.localtime(row["ts"]))
        event["message"] = f"{r['text'] or event['message']} ({tr('hände {t}', t=clock)})"
        try:
            ok, err = await notifiers.send(n, event, jpeg)
            if self.retry.get(key) is r:            # annars begärd på nytt under tiden: det svaret gäller
                extra = {**r["extra"], "at": time.time(), "tried": r["tries"] + 1}
                self._store(key[0], self._result(key[0], n, ok, err, tries=r["tries"], text=r["text"], **extra))
        finally:
            if self.retry.get(key) is r:
                self.retry.pop(key, None)

    async def _reserve(self, key, n):
        try:
            await self.request(n, key[0], reason=tr("skickad utan bekräftelse"))
        finally:
            self.pending.pop(key, None)

    def _rebuild(self, row):
        meta = row.get("meta") or {}
        base = (self.cfg.get("public_url") or "").rstrip("/")
        event = {
            "camera": row["camera"], "types": meta.get("types", row["types"]), "detections": row["detections"],
            "event_id": row["id"], "lang": meta.get("lang"),
            "message": meta.get("message") or f"{row['camera']}: " + ", ".join(row["types"]),
            "time": meta.get("time") or "", "image_url": f"{base}/captures/{row['image']}" if base and row["image"] else None,
        }
        for k in ("watch_key", "watch_event"):
            if meta.get(k):
                event[k] = meta[k]
        jpeg = None
        if row["image"]:
            try:
                with open(os.path.join(CAPTURE_DIR, row["image"]), "rb") as f:
                    jpeg = f.read()
            except OSError:
                pass
        return event, jpeg

    # ---------------------------------------------------------------- reserv
    async def check(self):
        """Skickar det som är dags. Raderna ligger kvar (och sparade) tills de är skickade, så att en omstart mitt i
        inte tappar dem; busy gör att nästa kontroll inte skickar dem en gång till."""
        now = time.time()
        lst = {n["id"]: n for n in self.cfg.get("notifiers") or []}
        jobs = []
        for key, p in list(self.pending.items()):
            if p.get("busy"):
                continue
            n = lst.get(key[1])
            if not n or now - p["created"] > PENDING_MAX_AGE:
                self.pending.pop(key, None)
            elif p["deadline"] and now >= p["deadline"]:
                p["busy"] = True
                jobs.append((n, self._reserve(key, n)))
        for key, r in list(self.retry.items()):
            if r.get("busy") or now < r["at"]:
                continue
            n = lst.get(key[1])
            if not n or not n.get("enabled", True):         # borttagen eller avstängd: inget mer försök
                self.retry.pop(key, None)
                row = storage.get_event(key[0])
                for x in (row or {}).get("notified") or []:
                    if x.get("id") == key[1] and x.pop("retry", None):
                        self._store(key[0], x)
                continue
            r["busy"] = True
            jobs.append((n, self._again(key, r, n)))
        self._save()
        for (n, _), res in zip(jobs, await asyncio.gather(*(j for _, j in jobs), return_exceptions=True)):
            if isinstance(res, Exception):
                log.warning("Notifiering %s: %s", n.get("name") or n["id"], res)
        if jobs:
            self._save()

    async def _check(self):
        try:
            await self.check()
        except Exception as e:
            log.warning("Notifieringar: %s", e)

    async def loop(self):
        tasks = set()
        while True:
            await asyncio.sleep(5)
            t = asyncio.create_task(self._check())          # väntar inte: en trög notifiering ska inte fördröja andra
            tasks.add(t)
            t.add_done_callback(tasks.discard)
