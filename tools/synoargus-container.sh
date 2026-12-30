#!/bin/sh
# Stops or restarts the SynoArgus container, also when Container Manager cannot.
#
# After a build the container sometimes keeps a temporary name (a1b2c3d4e5f6_synoargus) and can then neither be stopped
# nor replaced in Container Manager. This script finds it by its name, removes it and starts SynoArgus again.
# Settings, history and images are kept: they are in the data folder, not in the container.
#
# DSM: Control Panel > Task Scheduler > Create > Triggered Task > User-defined script. User: root, not enabled at boot.
# Run it by hand when needed:
#     sh /volume1/docker/synoargus/synoargus-container.sh restart
#
#   restart   stop and remove the container(s), then start SynoArgus again (default)
#   stop      stop and remove only. Start again with Build in Container Manager, or with restart
#   status    only show what is found
#
# Only containers named exactly synoargus, or 12 hexadecimal digits + _synoargus, are touched. Never the converter.
# Project folder: taken from the container, otherwise the folder this script is in. Own choice: PROJECT=/volume2/...

PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH
export PATH
MODE=${1:-restart}
WAIT=${WAIT:-60}                    # seconds a docker command may take before it counts as stuck

log() { echo "[SynoArgus] $*"; }
fail() { log "$*"; exit 1; }

case "$MODE" in restart|stop|status) ;; *) fail "Unknown choice: $MODE (restart, stop or status)" ;; esac
command -v docker >/dev/null 2>&1 || fail "docker was not found. Is Container Manager installed?"

# Runs a command, but never longer than WAIT seconds
limited() {
    if command -v timeout >/dev/null 2>&1; then timeout "$WAIT" "$@"; else "$@"; fi
}

found() { limited docker ps -a --format '{{.Names}}' 2>/dev/null | grep -E '^([0-9a-f]{12}_)?synoargus$'; }

label() { limited docker inspect -f "{{index .Config.Labels \"$2\"}}" "$1" 2>/dev/null; }

limited docker ps -a >/dev/null 2>&1 || fail "Docker does not answer. Run the task as root. If it already does: restart Container Manager in Package Center."

NAMES=$(found)
DIR=$PROJECT
PNAME=
if [ -n "$NAMES" ]; then
    for n in $NAMES; do
        log "Found: $n ($(limited docker inspect -f '{{.State.Status}}' "$n" 2>/dev/null || echo unknown))"
        [ -n "$DIR" ] || DIR=$(label "$n" com.docker.compose.project.working_dir)
        [ -n "$PNAME" ] || PNAME=$(label "$n" com.docker.compose.project)
    done
else
    log "No SynoArgus container found."
fi
[ "$MODE" = status ] && exit 0

# Find the project before anything is removed: without it SynoArgus could not be started again
compose_file() { for f in docker-compose.yml docker-compose.yaml compose.yml compose.yaml; do [ -f "$1/$f" ] && return 0; done; return 1; }
if [ "$MODE" = restart ]; then
    [ -n "$DIR" ] && compose_file "$DIR" || DIR=$(cd "$(dirname "$0")" && pwd)
    compose_file "$DIR" || fail "The project folder was not found, so nothing was changed. Write it first in the command: PROJECT=/volume1/docker/synoargus sh $0"
fi

for n in $NAMES; do
    log "Stopping $n"
    limited docker stop -t 15 "$n" >/dev/null 2>&1 || log "$n did not stop, removing it by force"
    limited docker rm -f "$n" >/dev/null 2>&1
done
LEFT=$(found)
if [ -n "$NAMES" ] && ! limited docker ps -a >/dev/null 2>&1; then LEFT="Docker does not answer"; fi
if [ -n "$LEFT" ]; then
    log "Still there: $(echo $LEFT)"
    fail "Not even a forced stop helped. Restart Container Manager in Package Center (this stops all containers for a moment) and run the task again."
fi
[ -n "$NAMES" ] && log "Removed. Settings and history are kept in the data folder."
[ "$MODE" = stop ] && exit 0

log "Starting SynoArgus from $DIR"
cd "$DIR" || fail "Cannot open $DIR"
# the project keeps its name, so that Container Manager still shows it as the same project
if docker compose version >/dev/null 2>&1; then
    docker compose ${PNAME:+-p "$PNAME"} up -d synoargus || fail "SynoArgus did not start, see above."
elif command -v docker-compose >/dev/null 2>&1; then
    docker-compose ${PNAME:+-p "$PNAME"} up -d synoargus || fail "SynoArgus did not start, see above."
else
    fail "docker compose was not found. Press Build in Container Manager to start SynoArgus."
fi
log "Done."
