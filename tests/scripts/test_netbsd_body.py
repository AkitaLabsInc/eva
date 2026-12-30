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


@pytest.mark.platforms("posix")
def test_evaos_plan_is_read_only_and_policy_changes_preserve_the_previous_state(tmp_path):
    def run(*options):
        return subprocess.run(["sh", str(SCRIPT), "--root", str(tmp_path), *options],
                              capture_output=True, text=True, check=True).stdout

    before = set(tmp_path.iterdir())
    plan = run("--plan", "--heal")
    assert "eva_body" in plan and "heal=YES" in plan and "inbox=NO" in plan
    assert "gateway at boot" in plan and "on-demand Tor" in plan
    assert set(tmp_path.iterdir()) == before
    run("--heal")
    previous = (tmp_path / "etc/rc.conf.d/eva_body").read_bytes()
    run("--inbox")
    backups = list((tmp_path / "var/backups/evaos").iterdir())
    assert len(backups) == 1
    assert backups[0].stat().st_mode & 0o777 == 0o700
    assert (backups[0] / "etc/rc.conf.d/eva_body").read_bytes() == previous
    assert (backups[0] / "root.crontab").is_file()
    run("--inbox")
    run("--check", "--inbox")
    assert list((tmp_path / "var/backups/evaos").iterdir()) == backups


@pytest.mark.platforms("posix")
def test_later_cron_jobs_do_not_move_the_monitor_or_inherit_different_settings(tmp_path):
    table = tmp_path / "var/cron/tabs/root"
    table.parent.mkdir(parents=True)
    entry = "*/2 * * * * /etc/rc.d/eva_body sample\n"
    expected = "MAILTO=root\n" + entry + "MAILTO=operator\n0 4 * * * /etc/daily\n"
    args = ["sh", str(SCRIPT), "--root", str(tmp_path), "--heal", "--inbox"]
    subprocess.run(args, check=True)
    table.write_text(expected)
    subprocess.run([*args, "--check"], check=True)
    table.write_text(expected + entry)
    assert subprocess.run([*args, "--check"], check=False).returncode != 0
    subprocess.run(args, check=True)
    assert table.read_text() == expected
    subprocess.run([*args, "--check"], check=True)


@pytest.mark.platforms("posix")
def test_drift_reports_affected_items_and_rejects_malformed_crash_reserve(tmp_path):
    args = ["sh", str(SCRIPT), "--root", str(tmp_path)]
    subprocess.run(args, check=True)
    (tmp_path / "etc/rc.d/eva_body").chmod(0o600)
    check = subprocess.run([*args, "--check", "--inbox"], text=True, capture_output=True, check=False)
    assert check.returncode == 1
    assert check.stdout.splitlines() == ["drift: policy", "drift: service"]
    reserve = tmp_path / "srv/crash/minfree"
    reserve.write_text("1048576\nmalformed\n")
    assert subprocess.run(args, capture_output=True, check=False).returncode != 0
    assert reserve.read_text() == "1048576\nmalformed\n"
