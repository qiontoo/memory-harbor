#!/usr/bin/env sh
set -eu

if [ "$#" -lt 1 ]; then
  echo "Usage: ./sync.sh <commit message> [--no-push]" >&2
  exit 2
fi
MESSAGE=$1
shift
SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if command -v python3 >/dev/null 2>&1; then PYTHON=python3; else PYTHON=python; fi
exec "$PYTHON" "$SCRIPT_DIR/scripts/memory_harbor.py" sync --vault "$SCRIPT_DIR" --message "$MESSAGE" "$@"
