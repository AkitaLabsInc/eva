"""Behaviour contract for ``scripts/evaos_install.sh``.

The script provisions a freshly installed NetBSD machine as EvaOS: native packages, the
``/srv`` checkout and Eva home, the source installer, the standalone profile, the gateway
system service and the EvaOS monitor. ``--dry-run`` prints that plan; these tests stub
``uname`` and ``id`` so the real script runs anywhere.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "evaos_install.sh"


def stubs(tmp_path: Path, *, os_name: str = "NetBSD", uid: str = "0") -> Path:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    uname = bin_dir / "uname"
    uname.write_text(f'#!/bin/sh\ncase "$1" in -p) echo x86_64;; -r) echo 11.1;; *) echo {os_name};; esac\n')
    uname.chmod(0o755)
    ident = bin_dir / "id"
    ident.write_text(f"#!/bin/sh\necho {uid}\n")
    ident.chmod(0o755)
    return bin_dir


def run(tmp_path: Path, *args: str, os_name: str = "NetBSD", uid: str = "0"):
    bin_dir = stubs(tmp_path, os_name=os_name, uid=uid)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    return subprocess.run(
        ["sh", str(SCRIPT), *args], capture_output=True, text=True, encoding="utf-8", env=env, check=False
    )


def test_dry_run_plans_the_whole_evaos_install(tmp_path: Path):
    proc = run(tmp_path, "--dry-run")
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert "pkg_add" in out and "python314" in out
    assert "https://cdn.netbsd.org/pub/pkgsrc/packages/NetBSD/x86_64/11.1/All/" in out
    assert "git clone --filter=blob:none" in out and "/srv/eva-agent" in out
    assert "scripts/install.sh" in out
    assert "--dir /srv/eva-agent --eva-home /srv/eva-home --non-interactive --no-gateway-service" in out
    assert "setup --standalone openrouter" in out
    assert "gateway install --system --run-as-user root --start-now" in out
    assert "config set security.root_access_acknowledged true" in out
    assert "host setup --apply" in out
    assert "host check" in out
    assert "netbsd_appliance.sh" not in out


def test_refuses_a_non_netbsd_host_and_a_non_root_account(tmp_path: Path):
    proc = run(tmp_path, "--dry-run", os_name="Linux")
    assert proc.returncode == 2 and "NetBSD" in proc.stderr
    proc = run(tmp_path, "--dry-run", uid="1000")
    assert proc.returncode == 2 and "root" in proc.stderr


def test_appliance_baseline_and_bundle_are_opt_in(tmp_path: Path):
    bundle = tmp_path / "ui.tar.gz"
    bundle.write_bytes(b"x")
    proc = run(tmp_path, "--dry-run", "--appliance", "--ui-bundle", str(bundle), "--model", "z-ai/glm-5.3")
    assert proc.returncode == 0, proc.stderr
    assert "sh /srv/eva-agent/scripts/netbsd_appliance.sh" in proc.stdout
    assert f"tar -xzf {bundle} -C /srv/eva-agent" in proc.stdout
    assert "setup --standalone openrouter --model z-ai/glm-5.3" in proc.stdout


def test_other_paths_skip_the_srv_layout_monitor(tmp_path: Path):
    proc = run(tmp_path, "--dry-run", "--dir", "/opt/eva-agent", "--eva-home", "/opt/eva-home")
    assert proc.returncode == 0, proc.stderr
    assert "host setup --apply" not in proc.stdout
    assert "skipped" in proc.stdout


def test_invalid_options_are_refused(tmp_path: Path):
    assert run(tmp_path, "--branch", "main", "--commit", "abc").returncode == 2
    assert run(tmp_path, "--provider", "bogus").returncode == 2
    assert run(tmp_path, "--ui-bundle", str(tmp_path / "nope.tar.gz"), "--dry-run").returncode == 2


def test_real_argument_boundaries_survive_the_installer_and_setup(tmp_path: Path):
    checkout = tmp_path / "Eva checkout"
    home = tmp_path / "Eva home"
    bin_dir = stubs(tmp_path)
    (checkout / ".git").mkdir(parents=True)
    (checkout / "scripts").mkdir()
    (checkout / ".hermes/bin").mkdir(parents=True)
    (bin_dir / "pkg_info").write_text("#!/bin/sh\nexit 0\n")
    (bin_dir / "pkg_info").chmod(0o755)
    (checkout / "scripts/install.sh").write_text('printf "%s\\n" "$@" > "$HERMES_HOME.install"\n')
    launcher = checkout / ".hermes/bin/hermes"
    launcher.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$HERMES_HOME.setup"\n')
    launcher.chmod(0o755)
    proc = run(tmp_path, "--dir", str(checkout), "--eva-home", str(home), "--model", "local model",
               "--no-service", "--skip-browser")
    assert proc.returncode == 0, proc.stderr
    assert home.with_suffix(".install").read_text().splitlines() == [
        "--dir", str(checkout), "--eva-home", str(home), "--non-interactive", "--no-gateway-service", "--skip-browser"]
    assert home.with_suffix(".setup").read_text().splitlines() == [
        "setup", "--standalone", "openrouter", "--model", "local model"]
