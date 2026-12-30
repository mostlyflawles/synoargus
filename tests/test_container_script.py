"""tools/synoargus-container.sh against a stand-in for docker: only SynoArgus' own containers are touched, a stuck one is
removed by force, and nothing is removed when the project folder is not found. Never tried against a real NAS here."""
import os, shutil, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(ROOT, "tools", "synoargus-container.sh")
if not shutil.which("sh"): print("skipped: no sh"); sys.exit(0)
T = tempfile.mkdtemp(prefix="synoargus-script-")
BIN, STATE, PROJ = (os.path.join(T, x) for x in ("bin", "state", "proj map"))
for d in (BIN, STATE, PROJ): os.makedirs(d)
open(os.path.join(PROJ, "docker-compose.yml"), "w").write("services: {}\n")
FAKE = r'''#!/bin/sh
echo "$*" >> "$T/calls"
[ -f "$T/dead" ] && { sleep 30; exit 1; }
case "$1" in
  ps) case "$*" in *format*) ls "$T/state";; esac ;;
  inspect) case "$3" in *working_dir*) cat "$T/dir" 2>/dev/null;; *compose.project*) echo mitt-projekt;; *) echo running;; esac ;;
  stop) [ -f "$T/stuck" ] && exit 1; exit 0 ;;
  rm) [ -f "$T/immortal" ] && exit 1; rm -f "$T/state/$3" ;;
  compose) [ "$2" = version ] && exit 0; pwd > "$T/up"; : > "$T/state/synoargus" ;;
esac
'''
p = os.path.join(BIN, "docker"); open(p, "w").write(FAKE); os.chmod(p, 0o755)
# the script puts the system folders first in PATH: the stand-in has to win
src = open(SCRIPT).read(); assert src.count("PATH=/usr/local/bin:") == 1
S = os.path.join(T, "s.sh"); open(S, "w").write(src.replace("PATH=/usr/local/bin:", f"PATH={BIN}:/usr/local/bin:"))

def go(mode, names, flags=(), dir=PROJ, env=None):
    for f in ("calls", "stuck", "immortal", "dead", "up", "dir"):
        if os.path.exists(os.path.join(T, f)): os.remove(os.path.join(T, f))
    for f in os.listdir(STATE): os.remove(os.path.join(STATE, f))
    for n in names: open(os.path.join(STATE, n), "w").close()
    for f in flags: open(os.path.join(T, f), "w").close()
    if dir: open(os.path.join(T, "dir"), "w").write(dir)
    r = subprocess.run(["sh", S] + ([mode] if mode else []), capture_output=True, text=True, timeout=60, env={"PATH": os.environ["PATH"], "T": T, "WAIT": "1", **(env or {})})
    return r.returncode, r.stdout + r.stderr, open(os.path.join(T, "calls")).read() if os.path.exists(os.path.join(T, "calls")) else "", sorted(os.listdir(STATE))

OTHERS = ["synoargus-converter", "0123456789ab_synoargus-converter", "homebridge", "my_synoargus", "synoargus2", "0123456789AB_synoargus"]
TMP = "a1b2c3d4e5f6_synoargus"
# a stuck container with a temporary name: forced away, started again from its own folder and project name
code, out, calls, left = go(None, [TMP] + OTHERS, ["stuck"])
assert code == 0 and "by force" in out and left == sorted(["synoargus"] + OTHERS), (code, out, left)
assert open(os.path.join(T, "up")).read().strip() == PROJ and "compose -p mitt-projekt up -d synoargus" in calls, calls
assert not any(o in l.split() for l in calls.splitlines() for o in OTHERS), calls
# both the temporary and the ordinary one, stop only
code, out, calls, left = go("stop", [TMP, "synoargus"] + OTHERS); assert code == 0 and left == sorted(OTHERS) and "up -d" not in calls, (out, calls)
# status changes nothing
code, out, calls, left = go("status", [TMP]); assert code == 0 and left == [TMP] and "rm -f" not in calls and TMP in out
# not even force helps: says so and does not start a second one
code, out, calls, left = go("restart", [TMP], ["stuck", "immortal"]); assert code == 1 and "Restart Container Manager" in out and "up -d" not in calls, out
# docker does not answer
code, out, calls, left = go("restart", [TMP], ["dead"]); assert code == 1 and "does not answer" in out and left == [TMP], out
# the project folder is unknown: nothing is removed
code, out, calls, left = go("restart", [TMP], dir=""); assert code == 1 and "nothing was changed" in out and left == [TMP] and "stop" not in calls, out
code, out, calls, left = go("restart", [TMP], dir="", env={"PROJECT": PROJ}); assert code == 0 and left == ["synoargus"], out
# no container at all, the script lies in the project folder: just start
S = shutil.copy(S, os.path.join(PROJ, "s.sh")); code, out, calls, left = go("restart", [], dir=""); assert code == 0 and left == ["synoargus"], out
code, out, calls, left = go("remove", [TMP]); assert code == 1 and not calls and "Unknown choice" in out
print("ALL container script OK")
