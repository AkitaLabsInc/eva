"""The native rc.subr interface must preserve account and profile boundaries."""
import os
from pathlib import Path
import subprocess

import pytest

from hermes_cli import rcd


@pytest.mark.platforms("freebsd", "netbsd")
def test_rc_subr_starts_only_the_bound_profile(monkeypatch, tmp_path):
    # Stub the privileged detach operation, then let the actual rc.subr and
    # worker exec the launcher as the test user. No installed files or services.
    home = tmp_path / "home's $(exit 17)"
    home.mkdir()
    name = rcd.service(home).name
    assert name != rcd.service(tmp_path).name
    script = tmp_path / name
    daemon = tmp_path / "detach"
    launcher = tmp_path / "a launcher"
    unit = rcd.Service(home, script, tmp_path / "config", run_dir=tmp_path)
    monkeypatch.setattr(rcd, "service_daemon", lambda: daemon)
    daemon.write_text('#!/bin/sh\nwhile [ "$1" != "-u" ]; do shift || exit 1; done\nshift 2\nexec "$@"\n')
    launcher.write_text('#!/bin/sh\nprintf "%s\\n" "$HERMES_HOME" "$HOME" "$USER" "$@" > "$HERMES_HOME/out"\nexit 78\n')
    rcd._publish(script, unit.render(launcher, "operator", str(tmp_path)), 0o700)
    for file in (daemon, launcher):
        file.chmod(0o700)
    # A service owner can query a stopped service even with a private /etc/rc.conf.
    status = subprocess.run([script, "onestatus"], text=True, capture_output=True, timeout=10, check=False)
    assert status.returncode == 1 and name in status.stdout, (status.stdout, status.stderr)
    subprocess.run([script, "onestart"], timeout=10, check=False)
    assert (home / "out").read_text().splitlines() == [
        str(home), str(tmp_path), "operator", "gateway", "run", "--external-supervisor",
    ]


@pytest.mark.platforms("freebsd")
def test_service_account_group_can_read_but_never_write_supervisor_pid(monkeypatch, tmp_path):
    import pwd

    account = pwd.getpwuid(os.getuid())
    if account.pw_uid == 0:
        pytest.skip("A root gateway keeps its supervisor PID private")
    unit = rcd.Service(tmp_path, tmp_path / "eva_test", tmp_path / "config", run_dir=tmp_path)
    daemon = tmp_path / "detach"
    monkeypatch.setattr(rcd, "service_daemon", lambda: daemon)
    # daemon -P creates the supervisor's PID file with mode 0600, regardless of umask.
    daemon.write_text('#!/bin/sh\nwhile [ "$1" != "-P" ]; do shift || exit 1; done\numask 077\necho $$ > "$2"\n')
    daemon.chmod(0o700)
    rcd._publish(unit.script, unit.render(tmp_path / "launcher", account.pw_name, account.pw_dir), 0o700)

    subprocess.run([unit.script, "onestart"], timeout=10, check=True)
    info = unit.pidfile.stat()
    assert info.st_gid == account.pw_gid
    assert info.st_mode & 0o777 == 0o640


@pytest.mark.platforms("posix")
def test_uninstall_preserves_foreign_definition_and_symlink_target(tmp_path, monkeypatch):
    target = tmp_path / "operator.conf"
    target.write_text("custom=YES\n")
    link = tmp_path / "service"
    link.symlink_to(target)
    monkeypatch.setattr(rcd, "is_root", lambda: True)
    for path in (target, link):
        unit = rcd.Service(tmp_path, path, tmp_path / "config")
        with pytest.raises(rcd.ServiceError, match="foreign"):
            unit.action("uninstall")
    assert link.is_symlink() and target.read_text() == "custom=YES\n"


@pytest.mark.platforms("freebsd", "netbsd")
def test_unprivileged_install_never_elevates(tmp_path):
    if os.geteuid() == 0:
        pytest.skip("This check needs an unprivileged account")
    with pytest.raises(rcd.ServiceError, match="administrator"):
        rcd.service(tmp_path).install(Path.cwd(), run_as_user="root")


@pytest.mark.platforms("freebsd", "netbsd")
def test_service_name_uses_the_eva_prefix(tmp_path):
    assert rcd.service(tmp_path).name.startswith("eva_gateway_")


@pytest.mark.platforms("freebsd", "netbsd")
def test_rendered_service_starts_through_eva_named_functions(monkeypatch, tmp_path):
    monkeypatch.setattr(rcd, "service_daemon", lambda: tmp_path / "detach")
    unit = rcd.Service(tmp_path, tmp_path / "eva_gateway_1", tmp_path / "config", run_dir=tmp_path)
    body = unit.render(tmp_path / "launcher", "operator", str(tmp_path))
    rcd._publish(unit.script, body, 0o700)
    # Let rc.subr load the service without starting it, then resolve its start hook.
    probe = 'service_file=$1; set -- onercvar; . "$service_file" >/dev/null; command -v "$start_cmd"'
    result = subprocess.run(
        ["/bin/sh", "-c", probe, "sh", unit.script], text=True, capture_output=True, timeout=10, check=True,
    )
    assert result.stdout.strip() == "eva_start"


@pytest.mark.platforms("posix")
def test_installed_service_keeps_operating_on_an_unmigrated_install(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    legacy, current = _service_pair(tmp_path, home)
    _publish_legacy(legacy)
    _as_root_owned(monkeypatch)
    monkeypatch.setattr(rcd, "service", lambda home=None: current)

    assert rcd.installed_service(home) == legacy

    rcd._publish(current.script, "exit 0\n", 0o755)
    assert rcd.installed_service(home) == current


def _as_root_owned(monkeypatch):
    """Report the test's files as root-owned so rcd's ownership gate can be exercised."""
    real = Path.lstat

    def lstat(self):
        fields = list(real(self))
        fields[4] = 0
        return os.stat_result(fields)

    monkeypatch.setattr(Path, "lstat", lstat)


def _service_pair(tmp_path, home):
    legacy_name = rcd._service_name(home, rcd._LEGACY_SERVICE_PREFIX)
    current_name = rcd._service_name(home)
    legacy = rcd.Service(home, tmp_path / "rc.d" / legacy_name, tmp_path / "rc.conf.d" / legacy_name, run_dir=tmp_path)
    current = rcd.Service(home, tmp_path / "rc.d" / current_name, tmp_path / "rc.conf.d" / current_name, run_dir=tmp_path)
    return legacy, current


def _publish_legacy(legacy, *, original_header=False):
    body = (f"# PROVIDE: {legacy.name}\nname={legacy.name}\nrcvar={legacy.name}_enable\n"
            "start_cmd=hermes_start\nhermes_start() {\n    :\n}\n"
            # Every rc.subr verb fails, so the service reads as stopped.
            "exit 1\n")
    rcd._publish(legacy.script, body, 0o755)
    rcd._publish(legacy.config, f"{legacy.name}_enable=YES\n", 0o644)
    if original_header:
        # Hermes used the same body digest before Eva renamed the service.
        for path in (legacy.script, legacy.config):
            path.write_text(path.read_text().replace("# Eva gateway rc.d ", "# Hermes gateway rc.d ", 1))
    legacy.pidfile.write_text("1234\n")


@pytest.mark.platforms("posix")
@pytest.mark.parametrize("original_header", [True, False], ids=["hermes", "eva"])
def test_legacy_hermes_service_is_renamed_to_eva(monkeypatch, tmp_path, original_header):
    home = tmp_path / "home"
    home.mkdir()
    legacy, current = _service_pair(tmp_path, home)
    _publish_legacy(legacy, original_header=original_header)
    _as_root_owned(monkeypatch)
    monkeypatch.setattr(rcd, "is_root", lambda: True)
    monkeypatch.setattr(rcd, "service", lambda home=None: current)

    assert rcd.installed_service(home).enabled()
    assert rcd.migrate_legacy_service(home) == {"ok": True, "renamed": True}

    assert not legacy.script.exists() and not legacy.config.exists() and not legacy.pidfile.exists()
    assert current.enabled()
    body = current.script.read_text()
    assert f"name={current.name}" in body and f"rcvar={current.name}_enable" in body
    assert "eva_start" in body and legacy.name not in body


@pytest.mark.platforms("posix")
def test_migration_is_a_no_op_once_the_eva_service_exists(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    legacy, current = _service_pair(tmp_path, home)
    _publish_legacy(legacy)
    rcd._publish(current.script, "exit 0\n", 0o755)
    _as_root_owned(monkeypatch)
    monkeypatch.setattr(rcd, "is_root", lambda: True)
    monkeypatch.setattr(rcd, "service", lambda home=None: current)

    assert rcd.migrate_legacy_service(home) == {"ok": True, "renamed": False}
    assert legacy.script.exists()


@pytest.mark.platforms("posix")
def test_migration_defers_without_administrator_rights(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    legacy, current = _service_pair(tmp_path, home)
    _publish_legacy(legacy)
    _as_root_owned(monkeypatch)
    monkeypatch.setattr(rcd, "is_root", lambda: False)
    monkeypatch.setattr(rcd, "service", lambda home=None: current)

    assert rcd.migrate_legacy_service(home) == {"ok": True, "renamed": False, "deferred": "requires an administrator"}
    assert legacy.script.exists() and not current.script.exists()


@pytest.mark.platforms("posix")
def test_migration_refuses_an_edited_legacy_script(monkeypatch, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    legacy, current = _service_pair(tmp_path, home)
    legacy.script.parent.mkdir(parents=True)
    legacy.script.write_text("#!/bin/sh\n# hand written\n")
    _as_root_owned(monkeypatch)
    monkeypatch.setattr(rcd, "is_root", lambda: True)
    monkeypatch.setattr(rcd, "service", lambda home=None: current)

    with pytest.raises(rcd.ServiceError, match="foreign"):
        rcd.migrate_legacy_service(home)
    assert legacy.script.read_text() == "#!/bin/sh\n# hand written\n" and not current.script.exists()


@pytest.mark.platforms("posix")
def test_migration_keeps_an_edited_hermes_service_in_place(monkeypatch, tmp_path):
    legacy, current = _service_pair(tmp_path, tmp_path)
    _publish_legacy(legacy, original_header=True)
    edited = legacy.script.read_text() + "# local change\n"
    legacy.script.write_text(edited)
    _as_root_owned(monkeypatch)
    monkeypatch.setattr(rcd, "is_root", lambda: True)
    monkeypatch.setattr(rcd, "service", lambda home=None: current)

    with pytest.raises(rcd.ServiceError, match="foreign"):
        rcd.migrate_legacy_service(tmp_path)
    assert legacy.script.read_text() == edited and not current.script.exists()


@pytest.mark.platforms("posix")
def test_install_takes_over_a_legacy_service(monkeypatch, tmp_path):
    if os.geteuid() == 0:
        pytest.skip("A root gateway has its own ownership checks")
    root = tmp_path / "install"
    launcher = root / ".hermes/bin/hermes"
    launcher.parent.mkdir(parents=True)
    launcher.write_text("#!/bin/sh\nexit 1\n")
    launcher.chmod(0o700)
    home = tmp_path / "home"
    home.mkdir()
    legacy, current = _service_pair(tmp_path, home)
    _publish_legacy(legacy)
    _as_root_owned(monkeypatch)
    monkeypatch.setattr(rcd, "is_root", lambda: True)
    monkeypatch.setattr(rcd, "service", lambda home=None: current)
    daemon = tmp_path / "detach"
    daemon.write_text("#!/bin/sh\nexit 0\n")
    daemon.chmod(0o700)
    monkeypatch.setattr(rcd, "service_daemon", lambda: daemon)
    monkeypatch.setattr(rcd, "service_path", lambda: "/usr/bin:/bin")

    current.install(root, enable=True, force=True)

    assert not legacy.script.exists() and current.installed() and current.enabled()
    assert "eva_start" in current.script.read_text()


@pytest.mark.platforms("posix")
def test_rc_conf_enable_line_follows_the_rename(tmp_path):
    rc_conf = tmp_path / "rc.conf"
    rc_conf.write_text("sshd=YES\nhermes_gateway_abc_enable=YES\n")
    rcd._rename_rc_conf(rc_conf, "hermes_gateway_abc", "eva_gateway_abc")
    assert rc_conf.read_text() == "sshd=YES\neva_gateway_abc_enable=YES\n"
    rcd._rename_rc_conf(tmp_path / "absent", "hermes_gateway_abc", "eva_gateway_abc")
