#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
SERVICE="$ROOT/studio-service"
command -v uv >/dev/null 2>&1 || { echo 'Install uv and Python 3.12 first.' >&2; exit 1; }

case "${1:-}" in
  install|update)
    uv --directory "$SERVICE" sync --locked --no-dev
    ;;
  test)
    uv --directory "$SERVICE" run --locked pytest -q
    ;;
  start)
    : "${MESHORY_API_TOKEN:?Set a private MESHORY_API_TOKEN of at least 32 characters}"
    [ "${#MESHORY_API_TOKEN}" -ge 32 ] || { echo 'Token is too short.' >&2; exit 1; }
    export MESHORY_DATA_DIR="${MESHORY_DATA_DIR:-$SERVICE/.data}"
    cd "$SERVICE"
    exec uv run --locked --no-dev uvicorn meshory.api:create_app --factory --host 127.0.0.1 --port 8765
    ;;
  *) echo 'Usage: studio-service.sh install|update|test|start' >&2; exit 2 ;;
esac
