#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd -P)
SERVICE="$ROOT/studio-service"

require_meshory_uv() {
  command -v uv >/dev/null 2>&1 || { echo 'Install uv first.' >&2; exit 1; }
}

case "${1:-}" in
  install|update)
    require_meshory_uv
    uv --directory "$SERVICE" sync --locked --no-dev --python 3.12
    ;;
  test)
    require_meshory_uv
    uv --directory "$SERVICE" run --locked pytest -q
    ;;
  start)
    require_meshory_uv
    : "${MESHORY_API_TOKEN:?Set a private MESHORY_API_TOKEN of at least 32 characters}"
    [ "${#MESHORY_API_TOKEN}" -ge 32 ] || { echo 'Token is too short.' >&2; exit 1; }
    export MESHORY_DATA_DIR="${MESHORY_DATA_DIR:-$SERVICE/.data}"
    cd "$SERVICE"
    exec uv run --locked --no-dev uvicorn meshory.api:create_app --factory --host 127.0.0.1 --port 8765
    ;;
  uninstall)
    ENVIRONMENT="$SERVICE/.venv"
    [ "$(dirname -- "$ENVIRONMENT")" = "$SERVICE" ] || { echo 'Refusing a virtual environment outside the Studio service directory.' >&2; exit 1; }
    [ ! -L "$ENVIRONMENT" ] || { echo 'Refusing to remove a symlink virtual environment.' >&2; exit 1; }
    if [ ! -e "$ENVIRONMENT" ]; then
      echo 'No project virtual environment was found. The service data directory was preserved.'
      exit 0
    fi
    [ -d "$ENVIRONMENT" ] || { echo 'Refusing to remove a non-directory virtual environment.' >&2; exit 1; }
    if [ "${2:-}" = '--dry-run' ]; then
      [ "$#" -eq 2 ] || { echo 'Usage: studio-service.sh uninstall [--dry-run]' >&2; exit 2; }
      printf 'Would remove the project virtual environment at %s. Service data will be preserved.\n' "$ENVIRONMENT"
      exit 0
    fi
    [ "$#" -eq 1 ] || { echo 'Usage: studio-service.sh uninstall [--dry-run]' >&2; exit 2; }
    printf 'Stop the Studio service first. Type UNINSTALL to remove only its project virtual environment.\n'
    IFS= read -r CONFIRMATION
    [ "$CONFIRMATION" = 'UNINSTALL' ] || { echo 'Uninstall cancelled.'; exit 1; }
    rm -rf -- "$ENVIRONMENT"
    [ ! -e "$ENVIRONMENT" ] || { echo 'The Studio virtual environment could not be fully removed.' >&2; exit 1; }
    echo 'Removed the project virtual environment. The service data directory was preserved.'
    ;;
  *) echo 'Usage: studio-service.sh install|update|test|start|uninstall [--dry-run]' >&2; exit 2 ;;
esac
