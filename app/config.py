"""Inställningar: läses och sparas som /data/config.json."""
import json
import logging
import os
import secrets
import threading
from copy import deepcopy

DATA_DIR = os.environ.get("SYNOARGUS_DATA", "/data")
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
CAPTURE_DIR = os.path.join(DATA_DIR, "captures")
DB_PATH = os.path.join(DATA_DIR, "history.db")
MODEL_DIR = os.environ.get("SYNOARGUS_MODELS", "/models")          # inbyggda modeller (i imagen)
USER_MODEL_DIR = os.path.join(DATA_DIR, "models")                   # egna modeller (konverteraren)
DEFAULT_MODEL = "yolox_s"
# Allt SynoArgus sparar (inställningar, bilder, historik) ska bara SynoArgus själv kunna läsa
os.umask(0o077)
GITHUB_REPO = os.environ.get("SYNOARGUS_REPO", "mostlyflawles/synoargus")

# Typer som modellen kan (COCO). Vi visar de vanligaste först i gränssnittet.
COMMON_TYPES = ["person", "car", "truck", "bus", "bicycle", "motorcycle", "cat", "dog", "bird"]

TYPE_NAMES_SV = {
    "person": "Person", "bicycle": "Cykel", "car": "Bil", "motorcycle": "Motorcykel", "airplane": "Flygplan",
    "bus": "Buss", "train": "Tåg", "truck": "Lastbil", "boat": "Båt", "traffic light": "Trafikljus",
    "fire hydrant": "Brandpost", "stop sign": "Stoppskylt", "parking meter": "Parkeringsautomat", "bench": "Bänk",
    "bird": "Fågel", "cat": "Katt", "dog": "Hund", "horse": "Häst", "sheep": "Får", "cow": "Ko",
    "elephant": "Elefant", "bear": "Björn", "zebra": "Zebra", "giraffe": "Giraff", "backpack": "Ryggsäck",
    "umbrella": "Paraply", "handbag": "Handväska", "tie": "Slips", "suitcase": "Resväska", "frisbee": "Frisbee",
    "skis": "Skidor", "snowboard": "Snowboard", "sports ball": "Boll", "kite": "Drake", "baseball bat": "Basebollträ",
    "baseball glove": "Basebollhandske", "skateboard": "Skateboard", "surfboard": "Surfbräda",
    "tennis racket": "Tennisracket", "bottle": "Flaska", "wine glass": "Vinglas", "cup": "Kopp", "fork": "Gaffel",
    "knife": "Kniv", "spoon": "Sked", "bowl": "Skål", "banana": "Banan", "apple": "Äpple", "sandwich": "Smörgås",
    "orange": "Apelsin", "broccoli": "Broccoli", "carrot": "Morot", "hot dog": "Varmkorv", "pizza": "Pizza",
    "donut": "Munk", "cake": "Tårta", "chair": "Stol", "couch": "Soffa", "potted plant": "Krukväxt", "bed": "Säng",
    "dining table": "Matbord", "toilet": "Toalett", "tv": "TV", "laptop": "Bärbar dator", "mouse": "Datormus",
    "remote": "Fjärrkontroll", "keyboard": "Tangentbord", "cell phone": "Mobiltelefon", "microwave": "Mikrovågsugn",
    "oven": "Ugn", "toaster": "Brödrost", "sink": "Diskho", "refrigerator": "Kylskåp", "book": "Bok",
    "clock": "Klocka", "vase": "Vas", "scissors": "Sax", "teddy bear": "Nalle", "hair drier": "Hårtork",
    "toothbrush": "Tandborste",
}

# Grupper i listan "Lägg till annan typ…" (det som inte står här hamnar under Övrigt)
TYPE_GROUPS = [
    ["Fordon", ["airplane", "boat", "train", "bus", "truck", "car", "motorcycle", "bicycle"]],
    ["Djur", ["bird", "cat", "dog", "horse", "sheep", "cow", "elephant", "bear", "zebra", "giraffe"]],
    ["Väskor och bagage", ["backpack", "handbag", "suitcase", "umbrella"]],
]

PLURAL_SV = {
    "person": "personer", "car": "bilar", "truck": "lastbilar", "bus": "bussar", "bicycle": "cyklar",
    "motorcycle": "motorcyklar", "cat": "katter", "dog": "hundar", "bird": "fåglar", "horse": "hästar",
    "sheep": "får", "cow": "kor", "bear": "björnar", "backpack": "ryggsäckar", "handbag": "handväskor",
    "suitcase": "resväskor", "umbrella": "paraplyer", "boat": "båtar",
}
PLURAL_EN = {"person": "people", "bus": "buses", "sheep": "sheep", "knife": "knives"}


def type_name(label, lang="sv"):
    if lang == "en":
        return label[:1].upper() + label[1:]
    return TYPE_NAMES_SV.get(label, label)


def type_count(label, n, lang="sv"):
    """'Person', '2 personer' / 'Person', '2 people'."""
    if n <= 1:
        return type_name(label, lang)
    if lang == "en":
        return f"{n} {PLURAL_EN.get(label, label + 's')}"
    return f"{n} {PLURAL_SV.get(label, type_name(label, lang).lower())}"

DEFAULTS = {
    "setup_done": False,
    "language": "sv",         # sv | en
    "timezone": os.environ.get("TZ") or "UTC",
    "secret": None,           # signerar inloggningscookies
    "trigger_token": None,    # skyddar /api/trigger
    "session_epoch": 0,       # höjs vid "Logga ut överallt": äldre inloggningar slutar gälla
    "sessions": None,         # avslutade inloggningar, se auth.py
    "pins": {},               # sparade certifikat: adress -> {pem, names, since}, se tls.py
    "synology": {
        "url": "",            # t.ex. http://192.168.1.10:5000
        "user": "",
        "password": "",
        "verify_tls": False,
        "quality": "high",      # high | balanced | low (high = huvudströmmen: flest pixlar för AI:n)
        "notify_login": True,   # notis till alla notifieringar när inloggningen slutar/börjar fungera
    },
    "auth": {
        "dsm_login": True,      # logga in med DSM-konto (användarnamn/lösenord)
        "allowed_users": [],    # tom lista = alla DSM-konton som kan logga in
        "sso": {
            "enabled": False,
            "issuer": "",       # t.ex. https://192.168.1.10:5001/webman/sso
            "client_id": "",
            "client_secret": "",
            "redirect_url": "", # t.ex. http://192.168.1.10:8686/auth/sso/callback
            "verify_tls": None, # kontrollera SSO-serverns certifikat (None = som för NAS:en, från före 1.2)
        },
    },
    "detector": {
        "model": DEFAULT_MODEL, # mappnamn under /models eller /data/models
        "device": "AUTO",       # AUTO | CPU | GPU
    },
    "defaults": {
        "threshold": 50,
        "min_width": 40,
        "min_height": 40,
        "cooldown_s": 60,       # tystnad efter skickat larm
        "delay_s": 5,           # minsta tid mellan två analyser
        "max_snapshots": 2,
        "snapshot_interval_ms": 700,
    },
    "storage": {
        "days_to_keep": 14,
        "max_mb": 2000,         # högst så många MB bilder (0 = ingen gräns); det som inträffar först gäller
        "save_empty": False,    # spara även analyser utan träff
    },
    "overview": {
        "sound": True,          # ljud på direkt i helskärm
        "debug": False,         # visa länken till rådata i Översikt
    },
    "public_url": "",           # adress till SynoArgus, används i länkar i larm
    # Lägen: namn "" = standardnamn (Hemma/Natt/Borta) på valt språk
    "modes": [{"id": "home", "name": ""}, {"id": "night", "name": ""}, {"id": "away", "name": ""}],
    "mode": {"current": "away", "source": "default", "since": 0},
    "mode_auto": {
        "homemode": {"enabled": False, "on": "home", "off": "away"},  # följ Home Mode i Surveillance Station
        "schedule": [],             # [{"time": "23:00", "days": [0..6], "mode": "night"}] (0 = måndag)
    },
    "cameras": {},              # namn -> kamerainställningar, se camera_defaults()
    "watches": {},              # kameranamn -> bevakning, se watch.defaults()
    "notifiers": [],            # lista med notifierare
}


def camera_defaults(name, ss_id=None):
    return {
        "name": name,
        "ss_id": ss_id,
        "enabled": True,
        "types": ["person"],
        "threshold": None,      # None = standardvärde
        "min_width": None,
        "min_height": None,
        "cooldown_s": None,
        "delay_s": None,
        "max_snapshots": None,
        "wait_ms": 0,
        "zones": [],            # [{x1,y1,x2,y2 (0-1), mode: contains|intersect}]
        "area": None,           # analysområde {x1,y1,x2,y2 (0-1)}: AI:n tittar bara här, i full upplösning
        "modes": [],            # lägen där kameran larmar, tom = alla
        "stream_url": "",       # Översikt: egen adress till videoströmmen (tom = från Surveillance Station)
    }


def _merge(base, extra):
    out = deepcopy(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict) and k not in ("cameras", "watches"):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


class Damaged(RuntimeError):
    """config.json (och reservkopian) finns men går inte att läsa. Inget skrivs över förrän det är löst."""


class Config:
    def __init__(self):
        self._lock = threading.RLock()
        self.data = deepcopy(DEFAULTS)
        self.damaged = False        # True: filen finns men är skadad. Då är SynoArgus låst, inte nyinstallerad.
        self.load()

    def load(self):
        with self._lock:
            os.makedirs(DATA_DIR, exist_ok=True)
            os.makedirs(CAPTURE_DIR, exist_ok=True)
            os.makedirs(USER_MODEL_DIR, exist_ok=True)
            log = logging.getLogger("synoargus")
            unreadable = []
            for path in (CONFIG_PATH, CONFIG_PATH + ".bak"):
                if not os.path.exists(path):
                    continue
                try:
                    with open(path, encoding="utf-8") as f:
                        raw = json.load(f)
                    if not isinstance(raw, dict):
                        raise ValueError("inte ett objekt")
                    self.data = _merge(DEFAULTS, raw)
                    self.damaged = False
                    if path != CONFIG_PATH:
                        log.warning("config.json gick inte att läsa – använder reservkopian")
                        if unreadable:      # spara den skadade filen, så att den inte blir nästa reservkopia
                            try:
                                os.replace(CONFIG_PATH, CONFIG_PATH + ".damaged")
                            except OSError:
                                pass
                    break
                except (ValueError, OSError) as e:
                    unreadable.append(path)
                    log.error("Kunde inte läsa %s: %s", path, e)
            else:
                self.damaged = bool(unreadable)
            if self.damaged:
                log.error("Inställningarna är skadade. SynoArgus är låst tills config.json har återställts "
                          "(se guiden, Felsökning). Inget skrivs över.")
                self.data["secret"], self.data["trigger_token"] = secrets.token_hex(32), secrets.token_hex(32)
                return
            changed = False
            if not self.data.get("secret"):
                self.data["secret"] = secrets.token_hex(32)
                changed = True
            if not self.data.get("trigger_token"):
                self.data["trigger_token"] = secrets.token_urlsafe(16)
                changed = True
            if changed:
                self.save()

    def save(self, data=None):
        with self._lock:
            if self.damaged:
                raise Damaged("config.json")
            tmp = CONFIG_PATH + ".tmp"
            try:
                os.remove(tmp)      # en gammal rest kan ha andra rättigheter
            except OSError:
                pass
            # filen innehåller lösenord: den skapas läsbar bara för SynoArgus, inte efteråt
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                json.dump(self.data if data is None else data, f, ensure_ascii=False, indent=2)
                f.flush()
                os.fsync(f.fileno())
            try:
                if os.path.exists(CONFIG_PATH):
                    os.replace(CONFIG_PATH, CONFIG_PATH + ".bak")   # föregående version som reserv
            except OSError:
                pass
            os.replace(tmp, CONFIG_PATH)

    def get(self, *path, default=None):
        with self._lock:
            cur = self.data
            for p in path:
                if not isinstance(cur, dict) or p not in cur:
                    return default
                cur = cur[p]
            return deepcopy(cur)

    def update(self, fn):
        """Kör fn(data) under lås och spara. Går det inte att spara gäller de gamla inställningarna fortfarande."""
        with self._lock:
            if self.damaged:
                raise Damaged("config.json")
            new = deepcopy(self.data)
            fn(new)
            self.save(new)
            self.data = new

    def cam_setting(self, cam, key):
        v = cam.get(key)
        if v is None:
            return self.get("defaults", key)
        return v


config = Config()
