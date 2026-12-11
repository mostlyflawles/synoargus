"""Analysis area (the AI looks only at a part of the image, in full resolution), the timing in the log and the
default image quality."""
import asyncio, os, types
import _env; HERE = _env.setup()
os.environ["SYNOARGUS_DATA"] = os.path.join(HERE, "data"); os.environ["SYNOARGUS_MODELS"] = os.path.join(HERE, "models")
from PIL import Image
from app import main, auth, filters, validate, evaluate as ev_mod
from app.config import config, camera_defaults, DEFAULTS
run = asyncio.run


class FakeDet:
    """Finds a 'person' in the middle of whatever image it gets, and remembers the image sizes."""
    def __init__(self, ms=230):
        self.sizes = []; self.last_ms = ms; self.model = "fake"; self.device = "CPU"
    def detect(self, img):
        self.sizes.append(img.size)
        w, h = img.size
        return [{"label": "person", "confidence": 90.0, "x1": w // 2 - 30, "y1": h // 2 - 60, "x2": w // 2 + 30, "y2": h // 2 + 60}]


img = Image.new("RGB", (1920, 1080), (90, 90, 90))
# ---- area_box
assert filters.area_box(None, 1920, 1080) is None
assert filters.area_box({"x1": 0.5, "y1": 0.5, "x2": 0.75, "y2": 1.0}, 1920, 1080) == (960, 540, 1440, 1080)
assert filters.area_box({"x1": 0.75, "y1": 1.0, "x2": 0.5, "y2": 0.5}, 1920, 1080) == (960, 540, 1440, 1080)   # drawn backwards
assert filters.area_box({"x1": 0.1, "y1": 0.1, "x2": 0.105, "y2": 0.5}, 1920, 1080) is None       # too thin
assert filters.area_box({"x1": 0, "y1": 0, "x2": 1, "y2": 0.99}, 1920, 1080) is None              # practically everything

# ---- detect: the crop is analysed and the boxes are mapped back to the whole image
d = FakeDet()
dets = filters.detect(d, img, {"x1": 0.5, "y1": 0.5, "x2": 0.75, "y2": 1.0})
assert d.sizes == [(480, 540)], d.sizes
assert dets[0]["x1"] == 960 + 210 and dets[0]["y1"] == 540 + 210 and dets[0]["x2"] - dets[0]["x1"] == 60, dets
dets = filters.detect(d, img, None); assert d.sizes[-1] == (1920, 1080) and dets[0]["x1"] == 930
jpeg = filters.draw(img, dets, [], True, {"x1": 0.5, "y1": 0.5, "x2": 0.75, "y2": 1.0}); assert jpeg[:2] == b"\xff\xd8"
print("A area_box, detect mapping, draw OK")

# ---- the engine uses the camera's area; zones and minimum size work in whole-image pixels
eng = main.engine
real = eng.detector
eng.detector = FakeDet()
cam = {**camera_defaults("Yard", 5), "types": ["person"], "area": {"x1": 0.5, "y1": 0.5, "x2": 0.75, "y2": 1.0},
       "zones": [{"x1": 0.5, "y1": 0.5, "x2": 0.7, "y2": 0.85, "mode": "contains"}]}
all_dets, valid = eng.analyse(cam, img)
assert eng.detector.sizes == [(480, 540)] and not valid and all_dets[0]["reason"] == "zon", all_dets   # inside the zone
cam["zones"] = []
all_dets, valid = eng.analyse(cam, img); assert valid and valid[0]["x1"] == 1170
print("B engine with area OK")

# ---- timing text in the log
T = eng._timing
assert T("Inget av intresse", 2, [228, 232], 1650) == "Inget av intresse (2 bilder, AI 230 ms, totalt 1650 ms)"
assert T("Larm: person", 1, [225], 540) == "Larm: person (1 bild, AI 225 ms, totalt 540 ms)"
assert T("Inget av intresse", 1, [], 300) == "Inget av intresse (1 bild, totalt 300 ms)"
from app import i18n
tok = i18n.request_lang.set("en") if hasattr(i18n, "request_lang") else None
try:
    assert T(i18n.tr("Inget av intresse"), 2, [230], 1650) == "Nothing of interest (2 images, AI 230 ms, total 1650 ms)", T(i18n.tr("Inget av intresse"), 2, [230], 1650)
finally:
    if tok is not None: i18n.request_lang.reset(tok)

# a whole check from Surveillance Station's call: two images, the note shows the timing
config.update(lambda dd: (dd.__setitem__("setup_done", True), dd["cameras"].__setitem__("Yard", {**camera_defaults("Yard", 5), "types": ["car"]})))
async def grab(c): return img
eng.grab = grab
eng.ensure_model = lambda: None
async def proc():
    c = config.get("cameras")["Yard"]
    st = eng._st("Yard")
    await eng._process(c, st)
run(proc())
note = eng.recent[0]["text"]
assert note.startswith("Inget av intresse (2 bilder, AI 230 ms, totalt ") and note.endswith(" ms)"), note
print("C timing in the log OK")

# ---- validation and the camera test keep the area, also for a camera saved before the area existed
assert validate.camera({"area": {"x1": 0.8, "y1": 0.1, "x2": 0.2, "y2": 0.9}}, ["person"])["area"] == {"x1": 0.2, "y1": 0.1, "x2": 0.8, "y2": 0.9}
assert validate.camera({"area": None}, ["person"])["area"] is None
try:
    validate.camera({"area": {"x1": 2}}, ["person"]); raise SystemExit("bad area accepted")
except validate.Invalid:
    pass
old = camera_defaults("Old", 6); old.pop("area")
config.update(lambda dd: dd["cameras"].__setitem__("Old", {**old, "types": ["person"]}))
class Req:
    cookies = {auth.SESSION_COOKIE: auth.make_session(config.get("secret"), "anna", "dsm")}
    client = types.SimpleNamespace(host="192.168.1.5"); headers = {}; url = types.SimpleNamespace(scheme="http", netloc="nas")
config.update(lambda dd: dd["auth"].__setitem__("allowed_users", ["anna"]))
eng.detector.sizes.clear()
r = run(main.camera_test("Old", Req(), {"area": {"x1": 0, "y1": 0, "x2": 0.5, "y2": 0.5}}))
assert eng.detector.sizes == [(960, 540)] and r["alarm"], eng.detector.sizes
run(main.put_camera("Old", Req(), {"area": {"x1": 0, "y1": 0, "x2": 0.5, "y2": 0.5}}))
assert config.get("cameras")["Old"]["area"] == {"x1": 0.0, "y1": 0.0, "x2": 0.5, "y2": 0.5}
print("D validation, camera test and save OK")

# ---- model evaluation analyses the same area
evr = ev_mod.ModelEvaluator(config, eng, ("/nonexistent",))
class EvDet(FakeDet):
    def __init__(self, *a): super().__init__(); self.family = "yolox"; self.size = 640; self.meta = {}; self.compiled = None; self.gpu_skipped = False
    def ensure(self, *a, **k): pass
ev_mod.Detector = EvDet
res = evr._one({**cam, "area": {"x1": 0.5, "y1": 0.5, "x2": 0.75, "y2": 1.0}}, img, "fake", "CPU")
assert res["error"] is None and res["alarm"], res
print("E evaluation with area OK")

# ---- image quality: High (main stream) is the default for new installs
assert DEFAULTS["synology"]["quality"] == "high"
assert validate.settings({"synology": {"quality": "nonsense"}})["synology"]["quality"] == "high" if hasattr(validate, "settings") else True
eng.detector = real
print("ALL area OK")
