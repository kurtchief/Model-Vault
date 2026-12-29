from pathlib import Path


ROOT = Path(__file__).parents[1]


def test_systemd_unit_runs_as_service_user_with_loopback_and_bounded_writes():
    unit = (ROOT / "deploy" / "systemd" / "meshory-studio.service").read_text()
    directives = {
        line.split("=", 1)[0]: line.split("=", 1)[1]
        for line in unit.splitlines()
        if "=" in line and not line.startswith("#")
    }

    assert directives["User"] == "meshory"
    assert directives["Group"] == "meshory"
    assert directives["EnvironmentFile"] == "/etc/meshory/studio.env"
    assert directives["ReadWritePaths"] == "/var/lib/meshory"
    assert directives["ProtectSystem"] == "strict"
    assert directives["ProtectHome"] == "true"
    assert directives["NoNewPrivileges"] == "true"
    assert "--host 127.0.0.1 --port 8765 --workers 1" in directives["ExecStart"]
    assert "PrivateDevices" not in directives


def test_systemd_lifecycle_script_requires_confirmation_and_preserves_data():
    script = (ROOT.parent / "scripts" / "meshory-systemd.sh").read_text()

    assert 'REPOSITORY=/opt/meshory/model-vault' in script
    assert 'CONFIRMATION" = UNINSTALL' in script
    assert 'rm -rf -- "$SERVICE_DIR/.venv"' in script
    assert 'rm -rf -- "$DATA_DIRECTORY"' not in script
    assert 'systemctl enable --now "$UNIT_NAME"' in script
    assert 'systemctl stop "$UNIT_NAME"' in script


def test_systemd_install_checks_tools_before_creating_system_account():
    script = (ROOT.parent / "scripts" / "meshory-systemd.sh").read_text()
    install = script.split("install_service() {", 1)[1].split("\n}", 1)[0]

    assert install.index("preflight_install") < install.index("ensure_service_account")
    assert install.index("sync_dependencies") < install.index("ensure_service_account")
    assert "command -v python3.12" in script
    assert "command -v uv" in script
    assert 'Refusing a linked systemd unit at $UNIT_TARGET.' in script


def test_systemd_service_identity_and_secret_file_are_restricted():
    script = (ROOT.parent / "scripts" / "meshory-systemd.sh").read_text()

    assert 'id -u meshory' in script
    assert 'id -Gn meshory' in script
    assert 'SERVICE_SHELL=$(getent passwd meshory | cut -d: -f7)' in script
    assert 'chmod 0600 "$ENV_FILE"' in script
    assert 'printf \'MESHORY_API_TOKEN=%s\\n\' "$TOKEN"' in script
    assert 'printf "%s" "$TOKEN"' not in script
