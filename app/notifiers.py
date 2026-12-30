"""Notifierare: Pushbullet, webhook, MQTT, email, Telegram och ntfy."""
import asyncio
import base64
import json
import logging
import re
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import quote

import httpx

from . import net
from .config import type_name
from .i18n import tr
from .validate import TOPIC_RE

log = logging.getLogger("synoargus.notify")

KINDS = ("pushbullet", "webhook", "mqtt", "email", "telegram", "ntfy")
SECRET_FIELDS = ("api_key", "password", "token", "bot_token")


SEND_S = 45                     # så länge får en notifiering ta, allt inräknat
THREAD_S = 40                   # MQTT och e-post, som körs i egna trådar, bryts strax innan
MAX_REPLY = 64 * 1024           # så mycket av ett svar läses; resten behövs inte
# Egna trådar: en trög e-postserver ska inte ta de trådar som AI:n och inställningarna använder
POOL = ThreadPoolExecutor(max_workers=6, thread_name_prefix="notify")


class Final(str):
    """Felmeddelande för ett fel som inte går över av sig självt (fel nyckel, fel adress): inget nytt försök."""


class HttpError(Exception):
    def __init__(self, status, text, prefix="HTTP"):
        self.status = status
        super().__init__(f"{prefix} {status}: {text}")


def _final(e):
    if isinstance(e, HttpError):
        return 300 <= e.status < 500 and e.status not in (408, 425, 429)
    if type(e).__name__ in ("SMTPAuthenticationError", "SMTPRecipientsRefused", "MqttRefused"):
        return True
    return isinstance(e, ValueError) and not isinstance(e, json.JSONDecodeError)


class Reply:
    def __init__(self, status, body):
        self.status_code, self.body = status, body

    @property
    def text(self):
        return self.body.decode("utf-8", "replace")

    def json(self):
        return json.loads(self.body)

    def check(self):
        if not 200 <= self.status_code < 300:
            raise HttpError(self.status_code, self.text)
        return self


async def _call(c, method, url, headers=None, **kw):
    """Ett anrop där bara början av svaret läses, så att en annan server inte kan fylla minnet."""
    body = b""
    async with c.stream(method, url, headers={**(headers or {}), "Accept-Encoding": "identity"}, **kw) as r:
        async for part in r.aiter_raw(8192):
            body += part
            if len(body) >= MAX_REPLY:
                break
        return Reply(r.status_code, body[:MAX_REPLY])


def scrub(text, n):
    """Felmeddelanden visas och sparas: adressens väg och frågor, lösenord och nycklar tas bort."""
    text = str(text or "")[:20000]
    for k in SECRET_FIELDS + ("topic",):
        v = str(n.get(k) or "")
        if len(v) >= 4:
            text = text.replace(v, "***").replace(quote(v, safe=""), "***")
    return re.sub(r"\b([a-z][a-z0-9+]{0,20}://)(?:[^/\s@]*@)?([^/\s?#'\"]+)[^\s'\"]*", r"\1\2/…", text[:2000])[:300]


PLACEHOLDER_RE = re.compile(r"%([A-Za-zÅÄÖåäö_]+)%")


def placeholder_values(event):
    valid = [d for d in event.get("detections", []) if d.get("valid")]
    try:
        dt = datetime.fromisoformat(event["time"])
    except Exception:
        dt = datetime.now()
    lg = event.get("lang") or "sv"
    v = {
        "kamera": event["camera"],
        # bevakningshändelser har inga typer: då är %vad% händelsens text
        "vad": ", ".join(type_name(t, lg) for t in event["types"]) or event.get("watch_event", ""),
        "vad_en": ", ".join(event["types"]) or event.get("watch_key", ""),
        "händelse": event.get("watch_event", ""),
        "händelse_id": event.get("watch_key", ""),
        "antal": str(len(valid)),
        "meddelande": event["message"],
        "säkerhet": str(round(max(d["confidence"] for d in valid))) if valid else "",
        "tid": dt.strftime("%H:%M:%S"),
        "datum": dt.strftime("%Y-%m-%d"),
        "bild": event.get("image_url") or "",
        "händelse_nr": str(event.get("event_id") or ""),     # för /api/notify
    }
    # engelska namn på samma platshållare
    for en, sv in ALIASES.items():
        v[en] = v[sv]
    return v


ALIASES = {"camera": "kamera", "what": "vad", "what_en": "vad_en", "count": "antal", "message": "meddelande",
           "confidence": "säkerhet", "time": "tid", "date": "datum", "image": "bild", "event": "händelse",
           "event_id": "händelse_id", "event_no": "händelse_nr"}


def has_placeholders(text):
    return bool(PLACEHOLDER_RE.search(text or ""))


def render(template, event, url=False):
    """Byter %kamera% m.fl. mot värden. url=True kodar värdena för adresser."""
    vals = placeholder_values(event)

    def rep(m):
        key = m.group(1).lower()
        key = {"sakerhet": "säkerhet", "handelse": "händelse", "handelse_id": "händelse_id",
               "handelse_nr": "händelse_nr"}.get(key, key)
        if key not in vals:
            return m.group(0)
        return quote(vals[key], safe="") if url else vals[key]
    return PLACEHOLDER_RE.sub(rep, template or "")


def new_notifier(kind):
    base = {"id": uuid.uuid4().hex[:8], "type": kind, "name": "", "enabled": True,
            "cameras": [], "types": [], "modes": [],
            "deliver": "direct",    # direct | request (skickas bara när /api/notify anropas)
            "fallback_min": 0}      # request: skicka ändå efter så många minuter (0 = aldrig)
    if kind == "pushbullet":
        base.update({"api_key": "", "device_iden": "", "send_image": True, "title": "", "body": ""})
    elif kind == "webhook":
        base.update({"url": "", "method": "POST", "auth": "none", "username": "", "password": "",
                     "token": "", "send_image": False, "verify_tls": True})
    elif kind == "mqtt":
        base.update({"host": "", "port": 1883, "tls": False, "verify_tls": True, "username": "", "password": "",
                     "base_topic": "synoargus",
                     "send_image": False, "retain": False, "qos": 0})
    elif kind == "email":
        base.update({"host": "", "port": 587, "security": "starttls", "username": "", "password": "",
                     "from_addr": "", "to": "", "subject": "", "body": "", "send_image": True})
    elif kind == "telegram":
        base.update({"bot_token": "", "chat_id": "", "text": "", "send_image": True, "silent": False})
    elif kind == "ntfy":
        base.update({"server": "https://ntfy.sh", "topic": "", "auth": "none", "token": "", "username": "",
                     "password": "", "title": "", "body": "", "priority": 3, "tags": "", "send_image": True})
    return base


def applies(n, camera, types, mode=None):
    if not n.get("enabled", True):
        return False
    if n.get("modes") and mode not in n["modes"]:
        return False
    if n.get("cameras") and camera not in n["cameras"]:
        return False
    if n.get("types") and not set(n["types"]) & set(types):
        return False
    return True


def build_payload(event):
    return {
        "camera": event["camera"],
        "types": event["types"],
        "message": event["message"],
        "time": event["time"],
        "detections": [{k: d[k] for k in ("label", "confidence", "x1", "y1", "x2", "y2")}
                       for d in event["detections"] if d.get("valid")],
        "image_url": event.get("image_url"),
        "event_id": event.get("event_id"),
        "watch_event": event.get("watch_key"),      # bevakning: arrive, quiet, leave_toward ... annars null
    }


async def send_pushbullet(n, event, jpeg):
    headers = {"Access-Token": n["api_key"]}
    title = render(n.get("title") or "SynoArgus: %kamera%", event)
    body = render(n.get("body") or "%meddelande%", event)
    async with httpx.AsyncClient(timeout=20) as c:
        push = {"title": title, "body": body}
        if n.get("device_iden"):
            push["device_iden"] = n["device_iden"]
        if n.get("send_image", True) and jpeg:
            fname = f"synoargus_{event['camera']}.jpg".replace(" ", "_")
            r = await _call(c, "POST", "https://api.pushbullet.com/v2/upload-request", headers=headers,
                            json={"file_name": fname, "file_type": "image/jpeg"})
            up = r.check().json()
            r = await _call(c, "POST", up["upload_url"], data=up.get("data") or {},
                            files={"file": (fname, jpeg, "image/jpeg")})
            r.check()
            push.update({"type": "file", "file_name": fname, "file_type": "image/jpeg",
                         "file_url": up["file_url"]})
        else:
            push["type"] = "note"
        (await _call(c, "POST", "https://api.pushbullet.com/v2/pushes", headers=headers, json=push)).check()


async def send_webhook(n, event, jpeg):
    method = (n.get("method") or "POST").upper()
    headers = {}
    auth = None
    if n.get("auth") == "bearer" and n.get("token"):
        headers["Authorization"] = f"Bearer {n['token']}"
    elif n.get("auth") == "basic":
        auth = (n.get("username", ""), n.get("password", ""))
    payload = build_payload(event)
    templated = has_placeholders(n["url"])
    url = render(n["url"], event, url=True)
    await net.check_target(url)
    async with httpx.AsyncClient(timeout=20, verify=n.get("verify_tls", True)) as c:
        if method == "GET":
            params = None if templated else {"camera": payload["camera"], "types": ",".join(payload["types"]),
                                             "message": payload["message"]}
            r = await _call(c, "GET", url, params=params, headers=headers, auth=auth)
        elif n.get("send_image") and jpeg and method in ("POST", "PUT", "PATCH"):
            r = await _call(c, method, url, headers=headers, auth=auth,
                            data={"payload": json.dumps(payload, ensure_ascii=False)},
                            files={"image": ("capture.jpg", jpeg, "image/jpeg")})
        else:
            r = await _call(c, method, url, headers=headers, auth=auth, json=payload)
        r.check()


async def _in_thread(fn, *args):
    return await asyncio.get_running_loop().run_in_executor(POOL, fn, *args)


class MqttRefused(Exception):
    """Servern nekade: fel användarnamn, lösenord eller behörighet."""


def _mqtt_publish(n, topic, payload):
    """Skickar ett meddelande och väntar tills servern har det, men aldrig längre än THREAD_S."""
    import paho.mqtt.client as mqtt
    end = time.monotonic() + THREAD_S
    tls = None
    if n.get("tls"):
        import ssl
        tls = ssl.create_default_context()
        if not n.get("verify_tls", True):       # egen server med eget certifikat
            tls.check_hostname = False
            tls.verify_mode = ssl.CERT_NONE
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"synoargus-{uuid.uuid4().hex[:6]}")
    if n.get("username"):
        c.username_pw_set(n["username"], n.get("password") or None)
    if tls:
        c.tls_set_context(tls)
    c.connect_timeout = 10
    state = {"sent": False, "refused": None}

    def on_connect(client, _data, _flags, reason, _props):
        if reason.is_failure:
            state["refused"], state["login"] = str(reason), reason.value in (134, 135)
        else:
            client.publish(topic, payload, qos=int(n.get("qos", 0)), retain=bool(n.get("retain")))

    def on_publish(*_):
        state["sent"] = True
    c.on_connect, c.on_publish = on_connect, on_publish
    c.connect(n["host"], int(n.get("port") or (8883 if tls else 1883)), keepalive=30)
    try:
        while not state["sent"] and not state["refused"]:
            left = end - time.monotonic()
            if left <= 0:
                raise TimeoutError(tr("Inget svar inom {s} s", s=THREAD_S))
            rc = c.loop(min(1.0, left))
            if rc != mqtt.MQTT_ERR_SUCCESS and not state["sent"] and not state["refused"]:
                raise ConnectionError(mqtt.error_string(rc))
    finally:
        c.disconnect()
        c.loop(0.1)
    if state["refused"]:
        raise (MqttRefused if state["login"] else ConnectionError)(state["refused"])


async def send_mqtt(n, event, jpeg):
    payload = build_payload(event)
    if n.get("send_image") and jpeg:
        payload["image"] = base64.b64encode(jpeg).decode()
    base = (n.get("base_topic") or "synoargus").strip("/")
    cam = event["camera"].replace("/", "_").replace("+", "_").replace("#", "_")
    topic = f"{base}/{cam}/notification"
    await _in_thread(_mqtt_publish, n, topic, json.dumps(payload, ensure_ascii=False))


def _send_email(n, subject, body, jpeg):
    import smtplib
    import ssl
    from email.message import EmailMessage
    to = [a.strip() for a in (n.get("to") or "").replace(";", ",").split(",") if a.strip()]
    if not to:
        raise ValueError("Ingen mottagare / no recipient")
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = n.get("from_addr") or n.get("username")
    msg["To"] = ", ".join(to)
    msg.set_content(body)
    if jpeg and n.get("send_image", True):
        msg.add_attachment(jpeg, maintype="image", subtype="jpeg", filename="synoargus.jpg")
    sec = n.get("security") or "starttls"
    port = int(n.get("port") or (465 if sec == "ssl" else 587))
    ctx = ssl.create_default_context()
    server = smtplib.SMTP_SSL(context=ctx, timeout=15) if sec == "ssl" else smtplib.SMTP(timeout=15)
    server._host = n["host"]        # namnet som certifikatet kontrolleras mot; sätts annars bara när SMTP() ansluter själv
    done = threading.Event()

    def deadline():                 # timeout gäller varje läsning för sig: en server som svarar droppvis bryts här
        if not done.wait(THREAD_S):
            while not done.wait(0.5):
                try:
                    server.sock.shutdown(2)
                except (OSError, AttributeError):
                    pass
    threading.Thread(target=deadline, daemon=True).start()
    try:
        code, text = server.connect(n["host"], port)
        if code != 220:
            raise ConnectionError(f"SMTP {code}: {text!r}")
        if sec == "starttls":
            server.starttls(context=ctx)
        if n.get("username"):
            server.login(n["username"], n.get("password") or "")
        server.send_message(msg)
        try:
            server.quit()
        except (OSError, smtplib.SMTPException):
            pass                    # meddelandet är redan mottaget
    finally:
        done.set()
        server.close()


async def send_email(n, event, jpeg):
    subject = render(n.get("subject") or "SynoArgus: %kamera%", event)
    body = render(n.get("body") or "%meddelande%\n%datum% %tid%\n%bild%", event).rstrip()
    await _in_thread(_send_email, n, subject, body, jpeg)


async def send_telegram(n, event, jpeg):
    base = f"https://api.telegram.org/bot{n['bot_token']}"
    text = render(n.get("text") or "%meddelande%", event)
    silent = bool(n.get("silent"))
    async with httpx.AsyncClient(timeout=30) as c:
        if n.get("send_image", True) and jpeg:
            r = await _call(c, "POST", base + "/sendPhoto",
                            data={"chat_id": n["chat_id"], "caption": text[:1024],
                                  "disable_notification": str(silent).lower()},
                            files={"photo": ("synoargus.jpg", jpeg, "image/jpeg")})
        else:
            r = await _call(c, "POST", base + "/sendMessage",
                            json={"chat_id": n["chat_id"], "text": text[:4096], "disable_notification": silent})
        if r.status_code >= 400:
            try:
                desc = r.json().get("description")
            except Exception:
                desc = r.text
            raise HttpError(r.status_code, desc, "Telegram")


def _hdr(value):
    """HTTP-huvuden måste vara ASCII; ntfy förstår RFC 2047-kodning."""
    try:
        value.encode("ascii")
        return value
    except UnicodeEncodeError:
        return "=?UTF-8?B?" + base64.b64encode(value.encode()).decode() + "?="


async def send_ntfy(n, event, jpeg):
    server = (n.get("server") or "https://ntfy.sh").rstrip("/")
    topic = (n.get("topic") or "").strip("/")
    if not topic:
        raise ValueError("Inget ämne (topic)")
    if not TOPIC_RE.match(topic) or not net.plain_base(server):
        raise ValueError("Ogiltig adress eller ogiltigt ämne / invalid server address or topic")
    await net.check_target(server)
    headers = {}
    auth = None
    if n.get("auth") == "token" and n.get("token"):
        headers["Authorization"] = f"Bearer {n['token']}"
    elif n.get("auth") == "basic":
        auth = (n.get("username", ""), n.get("password", ""))
    title = render(n.get("title") or "SynoArgus: %kamera%", event)
    body = render(n.get("body") or "%meddelande%", event)
    prio = max(1, min(5, int(n.get("priority") or 3)))
    tags = [t.strip() for t in (n.get("tags") or "").split(",") if t.strip()]
    async with httpx.AsyncClient(timeout=30) as c:
        if n.get("send_image", True) and jpeg:
            headers.update({"Title": _hdr(title), "Message": _hdr(body), "Priority": str(prio),
                            "Filename": "synoargus.jpg"})
            if tags:
                headers["Tags"] = _hdr(",".join(tags))
            if event.get("image_url"):
                headers["Click"] = event["image_url"]
            r = await _call(c, "PUT", f"{server}/{topic}", content=jpeg, headers=headers, auth=auth)
        else:
            payload = {"topic": topic, "title": title, "message": body, "priority": prio}
            if tags:
                payload["tags"] = tags
            if event.get("image_url"):
                payload["click"] = event["image_url"]
            r = await _call(c, "POST", server, json=payload, headers=headers, auth=auth)
        r.check()


SENDERS = {"pushbullet": send_pushbullet, "webhook": send_webhook, "mqtt": send_mqtt,
           "email": send_email, "telegram": send_telegram, "ntfy": send_ntfy}


async def send(n, event, jpeg):
    """Skickar till en notifierare. Returnerar (ok, felmeddelande). Är felet Final hjälper det inte att försöka igen."""
    try:
        await asyncio.wait_for(SENDERS[n["type"]](n, event, jpeg), SEND_S)
        return True, None
    except HttpError as e:
        msg, final = str(e), _final(e)
    except asyncio.TimeoutError as e:
        msg, final = str(e) or tr("Inget svar inom {s} s", s=SEND_S), False
    except Exception as e:
        msg, final = f"{type(e).__name__}: {e}" if str(e) else type(e).__name__, _final(e)
    msg = scrub(msg, n)
    if final:
        msg = Final(msg)
    log.warning("Notifierare %s (%s) misslyckades: %s", n.get("name") or n["id"], n["type"], msg)
    return False, msg
