"""Stage the pkgsrc service without starting anything on the build host."""
from pathlib import Path
import subprocess

import pytest

pytestmark = pytest.mark.platforms("posix")
SCRIPT = Path(__file__).resolve().parents[2] / "scripts/netbsd_tor.sh"


def test_appliance_installs_on_demand_without_replacing_local_tor_settings(tmp_path):
    template = tmp_path / "usr/pkg/share/examples/rc.d/tor"
    template.parent.mkdir(parents=True)
    template.write_text("#!/bin/sh\nexit 99\n")
    target = tmp_path / "etc/rc.d/tor"
    policy = tmp_path / "etc/rc.conf.d/tor"
    args = ["sh", str(SCRIPT), "--root", str(tmp_path)]
    subprocess.run(args, check=True)
    assert target.read_bytes() == template.read_bytes() and target.stat().st_mode & 0o111
    for setting in ("", "YES", "NO"):
        result = subprocess.run(["sh", "-c", 'tor=$2; . "$1"; echo "$tor"', "test", str(policy), setting],
                                check=True, capture_output=True, text=True)
        assert result.stdout.strip() == (setting or "NO")
    policy.write_text("tor=YES\n")
    target.write_text("local service\n")
    subprocess.run(args, check=True)
    assert policy.read_text() == "tor=YES\n" and target.read_text() == "local service\n"


def test_explicit_system_choice_is_respected(tmp_path):
    etc = tmp_path / "etc"
    etc.mkdir()
    (etc / "rc.conf").write_text("tor=NO\n")
    subprocess.run(["sh", str(SCRIPT), "--root", str(tmp_path)], check=True)
    assert not (etc / "rc.conf.d/tor").exists() and not (etc / "rc.d/tor").exists()
