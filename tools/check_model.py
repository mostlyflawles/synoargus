"""Checks a .pt file before it is loaded.

A .pt file is a Python pickle: loading it can run any program that the author has put in it. This check reads the
file with stand-ins instead of the real functions and classes, so nothing in it runs. Only what an ordinary
Ultralytics model needs is accepted. The converter then loads a new file with the checked parts (repack), never the
original. Usage: python check_model.py file.pt
"""
import io
import pickle
import pickletools
import re
import shutil
import sys
import zipfile

ALLOWED = [re.compile(p + r"\Z") for p in (
    r"collections (OrderedDict|defaultdict)",
    r"(builtins|__builtin__) (set|frozenset|dict|list|tuple|int|float|bool|str|complex|slice|range|bytearray)",
    r"_codecs encode",
    r"torch (Size|device|dtype|float16|float32|float64|bfloat16|int8|int16|int32|int64|uint8|bool|[A-Z][A-Za-z0-9]*Storage)",
    r"torch\._utils _rebuild_(tensor|tensor_v2|tensor_v3|parameter|parameter_with_state)",
    r"torch\.nn\.parameter Parameter",
    r"torch\.nn\.modules\.[a-z_]+ [A-Z][A-Za-z0-9]*",
    r"torch\.storage (Untyped|Typed)Storage",
    r"(numpy|numpy\.core\.multiarray|numpy\._core\.multiarray) (dtype|ndarray|scalar|_reconstruct)",
    r"pathlib (PosixPath|WindowsPath|PurePosixPath|PureWindowsPath)",
    r"ultralytics\.nn\.modules\.[a-z_]+ [A-Z][A-Za-z0-9_]*",
    r"ultralytics\.nn\.tasks [A-Z][A-Za-z0-9]*Model",
    r"ultralytics\.utils IterableSimpleNamespace",
    r"ultralytics\.utils\.(loss|tal) [A-Z][A-Za-z0-9_]*",
)]
# The ones that a model file calls with values of its own. Every other class is only created empty and then filled in,
# so its constructor never runs with values from the file.
CALLED = re.compile(r"(collections (OrderedDict|defaultdict)|_codecs encode|torch (Size|device)"
                    r"|(builtins|__builtin__) (set|frozenset|dict|list|tuple|complex|slice|range|bytearray)"
                    r"|torch\._utils _rebuild_(tensor|tensor_v2|tensor_v3|parameter|parameter_with_state)"
                    r"|(numpy|numpy\.core\.multiarray|numpy\._core\.multiarray) (dtype|scalar|_reconstruct)"
                    r"|pathlib (PosixPath|WindowsPath|PurePosixPath|PureWindowsPath))\Z")
PARTS = re.compile(r"(data\.pkl|version|byteorder|\.format_version|\.storage_alignment|\.data/serialization_id|data/\d{1,6})\Z")
MAX_PICKLE = 64 * 1024 * 1024
MAX_SMALL = 1024            # version, byteorder ...
MAX_TOTAL = 4 * 1024 ** 3


class Unsafe(ValueError):
    pass


class _Thing:
    """Stands in for a function, a class or an object. Takes anything and does nothing."""

    def __init__(self, name):
        self.name = name

    def __setitem__(self, k, v):
        pass

    def append(self, v):
        pass

    add = append

    def extend(self, v):
        pass

    update = extend


class _Reader(pickle._Unpickler):
    """Reads the pickle with stand-ins and notes which functions it would call."""
    dispatch = dict(pickle._Unpickler.dispatch)

    def __init__(self, f):
        super().__init__(f)
        self.called = set()

    def find_class(self, module, name):
        return _Thing(f"{module} {name}")

    def persistent_load(self, pid):
        return _Thing("storage")

    def _make(self, call):
        self.stack.pop()
        f = self.stack[-1]
        if not isinstance(f, _Thing):
            raise pickle.UnpicklingError("call")
        if call and not CALLED.match(f.name):
            self.called.add(f.name)
        self.stack[-1] = _Thing("object")

    def _reduce(self):
        self._make(True)

    def _newobj(self):
        self._make(False)

    def _build(self):
        self.stack.pop()
        if not isinstance(self.stack[-1], _Thing):
            raise pickle.UnpicklingError("build")

    dispatch[pickle.REDUCE[0]] = _reduce
    dispatch[pickle.NEWOBJ[0]] = _newobj
    dispatch[pickle.BUILD[0]] = _build


def called(data):
    """Names that the pickle calls with its own values, and that are not known to be harmless."""
    r = _Reader(io.BytesIO(data))
    try:
        r.load()
    except Exception as e:
        raise Unsafe(f"the file could not be read ({type(e).__name__})")
    return sorted(r.called)


def scan(data):
    """Names in the pickle that are not allowed."""
    bad = set()
    try:
        for op, arg, _ in pickletools.genops(data):
            if op.name == "INST":
                bad.add(op.name)
            elif op.name == "GLOBAL":
                if not any(p.match(arg) for p in ALLOWED):
                    bad.add(arg)
            elif op.name in ("STACK_GLOBAL", "EXT1", "EXT2", "EXT4", "OBJ", "NEWOBJ_EX"):
                bad.add(op.name)        # torch.save never writes these: the name cannot be read reliably
    except Exception as e:
        raise Unsafe(f"the file could not be read ({type(e).__name__})")
    return sorted(bad)


def _parts(z):
    """The files in the zip, checked to be exactly the ones torch.save writes. Programs read a zip file in different
    ways, so anything that could be read in two ways is refused."""
    names = [i for i in z.infolist() if not i.is_dir()]
    if len({i.filename.lower() for i in names}) != len(names):
        raise Unsafe("the same file name twice")
    for i in names:
        top, _, part = i.filename.partition("/")
        if i.filename != i.orig_filename or not top or top != names[0].filename.partition("/")[0] or not PARTS.match(part) \
                or b"\x75\x70" in i.extra[:2] or i.flag_bits & 0x1:
            raise Unsafe("not an ordinary model file")
        if i.file_size > (MAX_PICKLE if part == "data.pkl" else MAX_TOTAL if part.startswith("data/") else MAX_SMALL):
            raise Unsafe("too large")
    if sum(i.file_size for i in names) > MAX_TOTAL:
        raise Unsafe("too large")
    return names


def repack(path, target):
    """Checks path and writes a new file with only the checked parts. That is the one to load."""
    check(path)
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(target, "w", zipfile.ZIP_STORED, allowZip64=True) as out:
        for i in _parts(z):
            if i.filename.endswith("/data.pkl"):
                data = z.read(i)
                _content(data)          # the same bytes that are written
                out.writestr(zipfile.ZipInfo(i.filename), data)
            else:
                with z.open(i) as src, out.open(zipfile.ZipInfo(i.filename), "w", force_zip64=i.file_size > 2 ** 31) as dst:
                    shutil.copyfileobj(src, dst, 1024 * 1024)


def _content(data):
    bad = scan(data) or called(data)
    if bad:
        raise Unsafe("wants to use " + ", ".join(bad[:5]))


def check(path):
    """Raises Unsafe if the file could run something else than a model."""
    if not zipfile.is_zipfile(path):
        raise Unsafe("old or unknown file format")
    with open(path, "rb") as f:
        if f.read(4) != b"PK\x03\x04":
            raise Unsafe("old or unknown file format")
    with zipfile.ZipFile(path) as z:
        names = [i for i in z.infolist() if not i.is_dir()]
        if any("/code/" in "/" + i.filename or i.filename.endswith("constants.pkl") for i in names):
            raise Unsafe("contains program code (TorchScript)")
        pickles = [i for i in names if i.filename.endswith(".pkl")]
        if len(pickles) != 1 or not re.search(r"(^|/)data\.pkl\Z", pickles[0].filename):
            raise Unsafe("not an ordinary model file")
        if pickles[0].file_size > MAX_PICKLE:
            raise Unsafe("too large")
        _parts(z)
        _content(z.read(pickles[0]))


if __name__ == "__main__":
    try:
        check(sys.argv[1])
        print("OK")
    except Unsafe as e:
        print(f"REFUSED: {e}")
        sys.exit(1)
