#!/usr/bin/env bash
# Build wrapper around kas (runs natively on the host).
#
#   ./build.sh            build the SD-card image
#   ./build.sh sdk        build the cross-SDK installer
#   ./build.sh shell      open a bitbake shell
#   ./build.sh checkout   only clone/update the layers
#   ./build.sh test-sdk   run the ROS SDK tests against the built SDK
#   ./build.sh selftest   run the ROS build-system tests (oe-selftest)
#   ./build.sh test-board run the ROS runtime tests on the board over SSH
#
# Extra args after the command go to bitbake, e.g. ./build.sh image -k
#
# KAS_OVERLAY=path/to/overlay.yml adds a kas overlay to every command
# (tools/mutate uses it to apply one mutant at a time).
set -euo pipefail
cd "$(dirname "$0")"

KAS_FILE=kas/bbb-ros2.yml${KAS_OVERLAY:+:$KAS_OVERLAY}
KAS="${KAS:-$PWD/.venv/bin/kas}"
if [[ ! -x "$KAS" ]]; then
    python3 -m venv .venv && .venv/bin/pip install -q kas
fi

# Persistent caches outside build/ so they survive a clean
export DL_DIR="${DL_DIR:-$PWD/cache/downloads}"
export SSTATE_DIR="${SSTATE_DIR:-$PWD/cache/sstate-cache}"
mkdir -p "$DL_DIR" "$SSTATE_DIR"

cmd="${1:-image}"; shift || true
case "$cmd" in
    image)    exec "$KAS" build "$KAS_FILE" -- "$@" ;;
    sdk)      exec "$KAS" build "$KAS_FILE" --task populate_sdk -- "$@" ;;
    shell)    exec "$KAS" shell "$KAS_FILE" ;;
    checkout) exec "$KAS" checkout "$KAS_FILE" ;;
    test-sdk) exec "$KAS" build "$KAS_FILE" --task testsdk -- "$@" ;;
    selftest) exec "$KAS" shell "$KAS_FILE:kas/selftest.yml" -c "oe-selftest -r ros_cross_python $*" ;;
    test-board) exec "$KAS" build "$KAS_FILE:kas/test-board.yml" --task testimage -- "$@" ;;
    *) echo "usage: $0 [image|sdk|shell|checkout|test-sdk|selftest|test-board]" >&2; exit 2 ;;
esac
