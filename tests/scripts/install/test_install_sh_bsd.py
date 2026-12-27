"""Exercise the installer with the native ports/pkgsrc interpreter."""

import json
import os
from pathlib import Path
import subprocess

import pytest

from hermes_platform.resolver.bsd import package_command


@pytest.mark.platforms("freebsd", "netbsd")
def test_bsd_installer_bootstraps_offline(tmp_path):
    repo = Path(__file__).resolve().parents[3]
    bash = package_command("bash")
    assert bash
    env = {**os.environ, "HOME": str(tmp_path), "HERMES_HOME": str(tmp_path / "app"),
           "HERMES_RUNTIME_DIR": str(tmp_path / "tools"), "PATH": "/bin:/usr/bin"}
    result = subprocess.run(
        [bash, repo / "scripts/install.sh", "--dir", repo, "--stage", "venv", "--json"],
        cwd=tmp_path, env=env, capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout.splitlines()[-1]) == {"ok": True, "stage": "venv", "skipped": False}
    assert not (tmp_path / "tools").exists()
