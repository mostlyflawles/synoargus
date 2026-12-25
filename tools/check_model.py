"""Checks a .pt file before it is loaded.

A .pt file is a Python pickle: loading it can run any program that the author has put in it. This check reads the
file without loading it and lists which functions and classes it wants to use. Only the ones that an ordinary
Ultralytics model needs are accepted. Usage: python check_model.py file.pt
"""
import pickletools
import re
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
MAX_PICKLE = 64 * 1024 * 1024


class Unsafe(ValueError):
    pass


def scan(data):
    """Names in the pickle that are not allowed."""
    bad = set()
    try:
        for op, arg, _ in pickletools.genops(data):
            if op.name in ("GLOBAL", "INST"):
                if not any(p.match(arg) for p in ALLOWED):
                    bad.add(arg)
            elif op.name in ("STACK_GLOBAL", "EXT1", "EXT2", "EXT4", "OBJ"):
                bad.add(op.name)        # torch.save never writes these: the name cannot be read reliably
    except Exception as e:
        raise Unsafe(f"the file could not be read ({type(e).__name__})")
    return sorted(bad)


def check(path):
    """Raises Unsafe if the file could run something else than a model."""
    if not zipfile.is_zipfile(path):
        raise Unsafe("old or unknown file format")
    with zipfile.ZipFile(path) as z:
        names = [i for i in z.infolist() if not i.is_dir()]
        if len({i.filename for i in names}) != len(names):
            raise Unsafe("the same file name twice")
        if any("/code/" in "/" + i.filename or i.filename.endswith("constants.pkl") for i in names):
            raise Unsafe("contains program code (TorchScript)")
        pickles = [i for i in names if i.filename.endswith(".pkl")]
        if len(pickles) != 1 or not re.search(r"(^|/)data\.pkl\Z", pickles[0].filename):
            raise Unsafe("not an ordinary model file")
        if pickles[0].file_size > MAX_PICKLE:
            raise Unsafe("too large")
        bad = scan(z.read(pickles[0]))
    if bad:
        raise Unsafe("wants to use " + ", ".join(bad[:5]))


if __name__ == "__main__":
    try:
        check(sys.argv[1])
        print("OK")
    except Unsafe as e:
        print(f"REFUSED: {e}")
        sys.exit(1)
