#!/usr/bin/env sh
# ResearchBook launcher for macOS and Linux. Mirrors start.bat.
# Options: --no-browser | --rebuild | --setup-only
set -u

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd) || exit 1
cd "$SCRIPT_DIR" || exit 1

PYTHON=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 &&
    "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)' >/dev/null 2>&1; then
    PYTHON="$candidate"
    break
  fi
done
if [ -z "$PYTHON" ]; then
  echo "[ResearchBook] Python 3.10+ was not found. Install Python from https://www.python.org and run start.sh again." >&2
  exit 1
fi

"$PYTHON" "$SCRIPT_DIR/scripts/launcher.py" "$@"
STATUS=$?
# Exit code 75 = the "Install update" button: relaunch on the updated code.
if [ "$STATUS" -eq 75 ]; then
  "$PYTHON" "$SCRIPT_DIR/scripts/launcher.py" "$@" --restarted
  STATUS=$?
fi
exit "$STATUS"
