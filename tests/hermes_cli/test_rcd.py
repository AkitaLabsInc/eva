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
