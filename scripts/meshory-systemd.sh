#!/usr/bin/env sh
set -eu

ACTION=${1:-}
REPOSITORY=/opt/meshory/model-vault
SERVICE_DIR="$REPOSITORY/studio-service"
UNIT_NAME=meshory-studio.service
UNIT_SOURCE="$REPOSITORY/studio-service/deploy/systemd/$UNIT_NAME"
UNIT_TARGET="/etc/systemd/system/$UNIT_NAME"
ENV_DIRECTORY=/etc/meshory
ENV_FILE="$ENV_DIRECTORY/studio.env"
DATA_DIRECTORY=/var/lib/meshory

require_root() {
  [ "$(id -u)" -eq 0 ] || { echo 'Run this action with sudo or as root.' >&2; exit 1; }
}

require_checkout() {
  [ -d "$REPOSITORY" ] && [ "$(CDPATH= cd -- "$REPOSITORY" && pwd -P)" = "$REPOSITORY" ] || {
    echo "Expected a non-symlink project checkout at $REPOSITORY." >&2
    exit 1
  }
  [ -d "$SERVICE_DIR" ] && [ "$(CDPATH= cd -- "$SERVICE_DIR" && pwd -P)" = "$SERVICE_DIR" ] || {
    echo "Expected a non-symlink Studio service directory at $SERVICE_DIR." >&2
    exit 1
  }
  [ -f "$SERVICE_DIR/pyproject.toml" ] && [ -f "$SERVICE_DIR/uv.lock" ] && [ -f "$UNIT_SOURCE" ] || {
    echo "Expected the project checkout at $REPOSITORY." >&2
    exit 1
  }
}

make_environment_file() {
  [ ! -L "$ENV_DIRECTORY" ] || { echo "Refusing a linked environment directory at $ENV_DIRECTORY." >&2; exit 1; }
  install -d -o root -g root -m 0700 "$ENV_DIRECTORY"
  [ "$(CDPATH= cd -- "$ENV_DIRECTORY" && pwd -P)" = "$ENV_DIRECTORY" ] || {
    echo "Refusing a redirected environment directory at $ENV_DIRECTORY." >&2
    exit 1
  }
  [ ! -L "$ENV_FILE" ] && [ ! -d "$ENV_FILE" ] || {
    echo "Refusing a linked or non-file service environment at $ENV_FILE." >&2
    exit 1
  }
  if [ ! -e "$ENV_FILE" ]; then
    PYTHON=$(command -v python3.12 || true)
    [ -n "$PYTHON" ] || { echo 'Python 3.12 is required to create the service token.' >&2; exit 1; }
    TOKEN=$("$PYTHON" -c 'import secrets; print(secrets.token_urlsafe(48))')
    umask 077
    {
      printf 'MESHORY_API_TOKEN=%s\n' "$TOKEN"
      printf 'MESHORY_DATA_DIR=%s\n' "$DATA_DIRECTORY"
    } > "$ENV_FILE"
  fi
  chown root:root "$ENV_FILE"
  chmod 0600 "$ENV_FILE"
  TOKEN=$(sed -n 's/^MESHORY_API_TOKEN=//p' "$ENV_FILE" | head -n 1)
  [ "${#TOKEN}" -ge 32 ] || { echo 'The service token is missing or shorter than 32 characters.' >&2; exit 1; }
  DATA=$(sed -n 's/^MESHORY_DATA_DIR=//p' "$ENV_FILE" | head -n 1)
  [ "$DATA" = "$DATA_DIRECTORY" ] || {
    echo "Set MESHORY_DATA_DIR=$DATA_DIRECTORY in $ENV_FILE for the systemd write policy." >&2
    exit 1
  }
}

ensure_service_account() {
  if ! getent group meshory >/dev/null 2>&1; then
    groupadd --system meshory
  fi
  if ! getent passwd meshory >/dev/null 2>&1; then
    useradd --system --gid meshory --home-dir "$DATA_DIRECTORY" --no-create-home --shell /usr/sbin/nologin meshory
  fi
  [ "$(id -u meshory)" -ne 0 ] || { echo 'Refusing to run the service as root.' >&2; exit 1; }
  [ "$(id -gn meshory)" = meshory ] || { echo 'The meshory account must use its dedicated primary group.' >&2; exit 1; }
  [ "$(id -Gn meshory)" = meshory ] || { echo 'The meshory account must not have supplementary groups.' >&2; exit 1; }
  SERVICE_HOME=$(getent passwd meshory | cut -d: -f6)
  SERVICE_SHELL=$(getent passwd meshory | cut -d: -f7)
  [ "$SERVICE_HOME" = "$DATA_DIRECTORY" ] || { echo 'The meshory account home must be the service data directory.' >&2; exit 1; }
  [ "$SERVICE_SHELL" = /usr/sbin/nologin ] || [ "$SERVICE_SHELL" = /sbin/nologin ] || {
    echo 'The meshory account must use a non-login shell.' >&2
    exit 1
  }
  [ ! -L "$DATA_DIRECTORY" ] || { echo "Refusing a linked service data directory at $DATA_DIRECTORY." >&2; exit 1; }
  install -d -o meshory -g meshory -m 0750 "$DATA_DIRECTORY"
  [ "$(CDPATH= cd -- "$DATA_DIRECTORY" && pwd -P)" = "$DATA_DIRECTORY" ] || {
    echo "Refusing a redirected service data directory at $DATA_DIRECTORY." >&2
    exit 1
  }
}

preflight_install() {
  command -v python3.12 >/dev/null 2>&1 || { echo 'Python 3.12 is required to create the service token.' >&2; exit 1; }
  command -v uv >/dev/null 2>&1 || { echo 'Install uv using your approved Linux package method first.' >&2; exit 1; }
  [ ! -L "$UNIT_TARGET" ] || { echo "Refusing a linked systemd unit at $UNIT_TARGET." >&2; exit 1; }
}

sync_dependencies() {
  UV=$(command -v uv || true)
  [ -n "$UV" ] || { echo 'Install uv using your approved Linux package method first.' >&2; exit 1; }
  "$UV" --directory "$SERVICE_DIR" sync --locked --no-dev --python 3.12
  [ -x "$SERVICE_DIR/.venv/bin/uvicorn" ] || { echo 'The locked service environment did not provide uvicorn.' >&2; exit 1; }
}

install_service() {
  require_root
  require_checkout
  command -v systemctl >/dev/null 2>&1 || { echo 'systemd is required.' >&2; exit 1; }
  preflight_install
  sync_dependencies
  ensure_service_account
  make_environment_file
  install -o root -g root -m 0644 "$UNIT_SOURCE" "$UNIT_TARGET"
  systemctl daemon-reload
  systemctl enable --now "$UNIT_NAME"
  printf 'Meshory service is enabled and binds only to 127.0.0.1:8765.\n'
  printf 'The bearer token is stored in the root-only file %s.\n' "$ENV_FILE"
  printf 'Configure a separately managed TLS reverse proxy before remote access.\n'
}

update_service() {
  require_root
  require_checkout
  [ -f "$UNIT_TARGET" ] || { echo 'Install the systemd unit before updating it.' >&2; exit 1; }
  systemctl stop "$UNIT_NAME"
  if ! sync_dependencies; then
    echo 'Dependency synchronization failed. The service remains stopped for review.' >&2
    exit 1
  fi
  install -o root -g root -m 0644 "$UNIT_SOURCE" "$UNIT_TARGET"
  systemctl daemon-reload
  systemctl start "$UNIT_NAME"
  systemctl is-active --quiet "$UNIT_NAME"
  echo 'Meshory service update completed.'
}

uninstall_service() {
  require_root
  printf 'This removes the systemd unit, service token file and project virtual environment.\n'
  printf 'It preserves /var/lib/meshory and the source checkout. Type UNINSTALL to continue: '
  IFS= read -r CONFIRMATION
  [ "$CONFIRMATION" = UNINSTALL ] || { echo 'Uninstall cancelled.'; exit 1; }
  if [ -d "$REPOSITORY" ]; then
    [ "$(CDPATH= cd -- "$REPOSITORY" && pwd -P)" = "$REPOSITORY" ] || { echo 'Refusing to remove files through a linked checkout.' >&2; exit 1; }
  fi
  if [ -d "$SERVICE_DIR" ]; then
    [ "$(CDPATH= cd -- "$SERVICE_DIR" && pwd -P)" = "$SERVICE_DIR" ] || { echo 'Refusing to remove files through a linked service directory.' >&2; exit 1; }
  fi
  if command -v systemctl >/dev/null 2>&1; then
    systemctl disable --now "$UNIT_NAME" 2>/dev/null || true
    rm -f -- "$UNIT_TARGET"
    systemctl daemon-reload
  fi
  rm -f -- "$ENV_FILE"
  if [ -e "$SERVICE_DIR/.venv" ] || [ -L "$SERVICE_DIR/.venv" ]; then
    [ ! -L "$SERVICE_DIR/.venv" ] || { echo 'Refusing to remove a linked virtual environment.' >&2; exit 1; }
    [ "$(dirname -- "$SERVICE_DIR/.venv")" = "$SERVICE_DIR" ] || { echo 'Invalid virtual environment path.' >&2; exit 1; }
    rm -rf -- "$SERVICE_DIR/.venv"
  fi
  echo 'Service files were removed. The data directory and checkout were preserved.'
  echo 'Revoke any copied bearer token separately. File removal is not secure media erasure.'
}

case "$ACTION" in
  install) install_service ;;
  update) update_service ;;
  status)
    command -v systemctl >/dev/null 2>&1 || { echo 'systemd is required.' >&2; exit 1; }
    systemctl status "$UNIT_NAME" --no-pager
    ;;
  uninstall) uninstall_service ;;
  *) echo 'Usage: meshory-systemd.sh install|update|status|uninstall' >&2; exit 2 ;;
esac
