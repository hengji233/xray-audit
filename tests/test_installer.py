"""Exercise the installer with isolated files and simulated system commands."""
import os
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.name == "nt", reason="requires Linux shell tools")


def test_install_update_and_rollback(tmp_path):
    import fcntl

    source = (Path(__file__).parents[1] / "scripts/install.sh").read_text()
    env_dir = tmp_path / "etc"
    unit = tmp_path / "service"
    root = tmp_path / "releases-root"
    data = tmp_path / "data"
    logs = tmp_path / "logs"
    logs.mkdir()
    script = tmp_path / "install.sh"
    source = source.replace("ENV_DIR=/etc/xray-audit", f"ENV_DIR={env_dir}")
    source = source.replace("UNIT_FILE=/etc/systemd/system/$SERVICE", f"UNIT_FILE={unit}")
    source = source.replace("SERVICE_USER=audituser", "SERVICE_USER=test-user")
    lock = tmp_path / "installer.lock"
    source = source.replace("LOCK_FILE=/run/lock/$SERVICE.lock", f"LOCK_FILE={lock}")
    script.write_text(source)
    bindir = tmp_path / "bin"
    bindir.mkdir()

    def command(name, body):
        p = bindir / name
        p.write_text("#!/bin/bash\nset -e\n" + body + "\n")
        p.chmod(0o755)

    command("id", 'if [[ "${1:-}" == -u ]]; then echo 0; else exit 0; fi')
    command("getent", "exit 0")
    command("install", 'args=(); while (($#)); do if [[ $1 == -o || $1 == -g ]]; then shift 2; else args+=("$1"); shift; fi; done; exec /usr/bin/install "${args[@]}"')
    command("systemctl", 'echo "$*" >> "$CALLS"; exit 0')
    command("runuser", 'exit 1')
    command("curl", '''
[[ ! -f "$FAIL_HEALTH" ]]
if [[ ${!#} == */internal/installer-readiness ]]; then
  while [[ $1 != --header ]]; do shift; done
  header=$(cat "${2#@}")
  token=$(sed -n 's/^AUDIT_INSTALLER_READINESS_TOKEN=//p' "$TEST_ENV_FILE")
  [[ -n $token && $header == "X-Audit-Installer-Token: $token" ]]
  printf 204
else
  printf 200
fi''')
    command("sleep", 'exit 0')
    command("python3", '''
if [[ $1 == -m && $2 == venv ]]; then
  mkdir -p "$3/bin"
  cat > "$3/bin/python" <<'EOF'
#!/bin/bash
if [[ "$*" == *INSTALLER_READINESS_PATH* ]]; then
  [[ -f "$SUPPORT_READINESS" ]]
  exit $?
fi
if [[ "$*" == *"pip install"* && -f "$FAIL_INSTALL" ]]; then exit 1; fi
exit 0
EOF
  chmod +x "$3/bin/python"
  touch "$3/bin/xray-audit-api"
  chmod +x "$3/bin/xray-audit-api"
fi''')
    wheel = tmp_path / "xray_audit-1.0-py3-none-any.whl"
    wheel.write_text("test")
    calls = tmp_path / "calls"
    fail = tmp_path / "fail"
    fail_install = tmp_path / "fail-install"
    support_readiness = tmp_path / "support-readiness"
    env_file = env_dir / "xray-audit.env"
    env = {**os.environ, "PATH": str(bindir) + os.pathsep + os.environ["PATH"],
           "XRAY_AUDIT_WHEEL": str(wheel), "CALLS": str(calls), "FAIL_HEALTH": str(fail),
           "FAIL_INSTALL": str(fail_install), "SUPPORT_READINESS": str(support_readiness),
           "TEST_ENV_FILE": str(env_file)}

    def run(version, *options):
        return subprocess.run(["bash", str(script), "--version", version, "--unattended", *map(str, options)],
                              env=env, text=True, capture_output=True)

    first = run("1.0", "--install-root", root, "--data-dir", data,
                "--xray-log-dir", logs, "--listen-port", "9001")
    assert first.returncode == 0, first.stderr
    saved_env = (env_dir / "xray-audit.env").read_text()
    saved_unit = unit.read_text()
    assert "AUDIT_API_PORT=9001" in saved_env
    assert "unreadable" in first.stderr
    update = run("2.0")
    assert update.returncode == 0, update.stderr
    assert (env_dir / "xray-audit.env").read_text() == saved_env
    assert (root / "current").resolve() == root / "releases/2.0"
    fail.touch()
    failed = run("3.0", "--listen-port", "9002")
    assert failed.returncode != 0
    assert (root / "current").resolve() == root / "releases/2.0"
    assert (env_dir / "xray-audit.env").read_text() == saved_env
    assert unit.read_text() == saved_unit
    assert "daemon-reload" in calls.read_text()
    incomplete = root / "releases/4.0/venv"
    incomplete.mkdir(parents=True)
    assert run("4.0").returncode != 0
    assert (root / "current").resolve() == root / "releases/2.0"

    before_calls = calls.read_text()
    with lock.open("a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        busy = run("5.0")
    assert "another installation or update" in busy.stderr
    assert calls.read_text() == before_calls
    assert not (root / "releases/5.0").exists()

    fail.unlink()
    fail_install.touch()
    assert run("5.0").returncode != 0
    assert not (root / "releases/5.0").exists()
    assert (root / "current").resolve() == root / "releases/2.0"
    fail_install.unlink()
    assert run("5.0").returncode == 0

    protected_env = saved_env.replace(
        "AUDIT_AUTH_ALLOW_ANONYMOUS_HEALTH=true", 'AUDIT_AUTH_ALLOW_ANONYMOUS_HEALTH="false"'
    )
    env_file.write_text(protected_env)
    legacy = run("6.0")
    assert "does not support authenticated installer readiness" in legacy.stderr
    assert env_file.read_text() == protected_env
    assert (root / "current").resolve() == root / "releases/5.0"
    support_readiness.touch()
    assert run("7.0").returncode == 0
    assert env_file.read_text().startswith(protected_env)
    assert "AUDIT_INSTALLER_READINESS_TOKEN=" in env_file.read_text()
    ready_env = env_file.read_text()
    ready_unit = unit.read_text()
    fail.touch()
    assert run("8.0", "--listen-port", "9002").returncode != 0
    assert (root / "current").resolve() == root / "releases/7.0"
    assert env_file.read_text() == ready_env
    assert unit.read_text() == ready_unit
