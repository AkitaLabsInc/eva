"""Provisioning preserves existing schedules and dumps and refuses foreign service files."""
from pathlib import Path
import subprocess

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/netbsd_body.sh"


@pytest.mark.platforms("netbsd")
def test_oneshot_service_reports_freshness_without_a_daemon(tmp_path):
    subprocess.run(["sh", str(SCRIPT), "--root", str(tmp_path)], check=True)
    # NetBSD registers daemon commands implicitly only when it can check a process.
    service = tmp_path / "etc/rc.d/eva_body"
    result = subprocess.run(["sh", str(service), "onestatus"], capture_output=True, text=True, check=False)
    assert result.stdout.startswith(("Eva body last wrote state", "Eva body monitor stopped"))


@pytest.mark.platforms("posix")
def test_appliance_schedule_survives_repeat_install(tmp_path):
    table = tmp_path / "var/cron/tabs/root"
    table.parent.mkdir(parents=True)
    table.write_text("5 3 * * * /etc/daily\n")
    archive = tmp_path / "srv/crash"
    archive.mkdir(parents=True)
    (archive / "netbsd.2.core.gz").write_bytes(b"saved")
    args = ["sh", str(SCRIPT), "--root", str(tmp_path), "--inbox", "--heal"]
    for _ in range(2):
        subprocess.run(args, check=True)
    subprocess.run([*args, "--check"], check=True)
    assert table.read_text().splitlines() == ["5 3 * * * /etc/daily", "*/2 * * * * /etc/rc.d/eva_body sample"]
    assert (archive / "netbsd.2.core.gz").read_bytes() == b"saved"
    assert archive.stat().st_mode & 0o777 == 0o700
    assert (archive / "minfree").read_text().strip() == "1048576"


@pytest.mark.platforms("posix")
def test_foreign_savecore_config_is_untouched(tmp_path):
    policy = tmp_path / "etc/rc.conf.d/savecore"
    policy.parent.mkdir(parents=True)
    policy.write_text("savecore_dir=/managed\n")
    result = subprocess.run(["sh", str(SCRIPT), "--root", str(tmp_path)], check=False)
    assert result.returncode != 0
    assert policy.read_text() == "savecore_dir=/managed\n"
    assert not (tmp_path / "etc/rc.d/eva_body").exists()
