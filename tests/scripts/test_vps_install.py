"""Behaviour contract for ``scripts/vps_install.sh``.

The script is the remote half of the install story: it probes the target over
ssh, installs the missing prerequisites with the host's package manager, runs
``scripts/install.sh`` there, applies ``eva setup --standalone`` and installs
the gateway system service. These tests drive it with a stub ``ssh`` on PATH,
so the planned remote commands are exercised without a second host.
"""

from __future__ import annotations

import os
import shlex
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "vps_install.sh"

DEBIAN = (
    "os=Linux\nuid=0\nuser=root\nhome=/root\n"
    "git=/usr/bin/git\ncurl=/usr/bin/curl\nbash=/usr/bin/bash\nsudo=/usr/bin/sudo\n"
    "pkgmgr=apt-get\n"
)
DEBIAN_BARE = (
    "os=Linux\nuid=0\nuser=root\nhome=/root\n"
    "git=\ncurl=\nbash=/usr/bin/bash\nsudo=/usr/bin/sudo\n"
    "pkgmgr=apt-get\n"
)
NETBSD_BARE = (
    "os=NetBSD\nuid=0\nuser=root\nhome=/root\n"
    "git=\ncurl=/usr/pkg/bin/curl\nbash=\nsudo=\n"
    "pkgmgr=pkg_add\n"
)
NETBSD_ROOT = (
    "os=NetBSD\nuid=0\nuser=root\nhome=/root\n"
    "git=/usr/pkg/bin/git\ncurl=/usr/pkg/bin/curl\nbash=/usr/pkg/bin/bash\nsudo=\n"
    "pkgmgr=pkg_add\n"
)
DEBIAN_USER = (
    "os=Linux\nuid=1000\nuser=deploy\nhome=/home/deploy\n"
    "git=/usr/bin/git\ncurl=/usr/bin/curl\nbash=/usr/bin/bash\nsudo=/usr/bin/sudo\n"
    "pkgmgr=apt-get\n"
)


def stub_ssh(tmp_path: Path, probe: str, packages: str = "") -> tuple[Path, Path]:
    """A stub ssh that records each argv and answers the probes with ``probe``/``packages``."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    log = tmp_path / "ssh.log"
    stub = bin_dir / "ssh"
    stub.write_text(
        "#!/usr/bin/env bash\n"
        f"printf '%s\\n' \"$*\" | tr '\\n' ' ' >> {shlex.quote(str(log))}\n"
        'case "$*" in\n'
        f"  *uname*) cat <<'PROBE'\n{probe}PROBE\n ;;\n"
        f"  *pkgdb*) cat <<'PKGS'\n{packages}PKGS\n ;;\n"
        "  *) exit 0 ;;\n"
        "esac\n",
        encoding="utf-8",
    )
    stub.chmod(0o755)
    return bin_dir, log


def run(
    tmp_path: Path, probe: str, *args: str, packages: str = ""
) -> tuple[subprocess.CompletedProcess[str], Path]:
    bin_dir, log = stub_ssh(tmp_path, probe, packages)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}"}
    proc = subprocess.run(
        [str(SCRIPT), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )
    return proc, log


def test_dry_run_plans_installer_setup_and_system_service(tmp_path: Path):
    proc, log = run(tmp_path, DEBIAN, "--dry-run", "root@vps")
    assert proc.returncode == 0, proc.stderr
    assert "--non-interactive --channel main --no-gateway-service" in proc.stdout
    assert "--eva-home /root/.eva --dir /root/.eva/hermes-agent" in proc.stdout
    assert "setup --standalone openrouter" in proc.stdout
    assert "gateway install --system --run-as-user root --start-now" in proc.stdout
    lines = log.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1, "dry run must only send the read-only probe"


def test_missing_tools_are_installed_with_the_host_package_manager(tmp_path: Path):
    proc, _ = run(tmp_path, DEBIAN_BARE, "--dry-run", "root@vps")
    assert proc.returncode == 0, proc.stderr
    assert "apt-get install -y git curl" in proc.stdout


def test_netbsd_uses_pkg_add_package_names(tmp_path: Path):
    proc, _ = run(tmp_path, NETBSD_BARE, "--dry-run", "root@vps")
    assert proc.returncode == 0, proc.stderr
    assert "pkg_add git-base bash" in proc.stdout
    assert "/pub/pkgsrc/packages/NetBSD/$(uname -p)/" in proc.stdout
    assert "$(uname -r)" in proc.stdout


def test_channel_and_commit_reach_the_installer(tmp_path: Path):
    proc, _ = run(tmp_path, DEBIAN, "--dry-run", "--channel", "stable", "--commit", "abc123", "root@vps")
    assert proc.returncode == 0, proc.stderr
    assert "--channel stable" in proc.stdout
    assert "--commit abc123" in proc.stdout


def test_non_root_account_uses_passwordless_sudo(tmp_path: Path):
    proc, _ = run(tmp_path, DEBIAN_USER, "--dry-run", "--no-setup", "deploy@vps")
    assert proc.returncode == 0, proc.stderr
    assert "sudo -n HERMES_HOME=/home/deploy/.eva" in proc.stdout
    assert "--run-as-user deploy --start-now" in proc.stdout
    assert "setup --standalone" not in proc.stdout


def test_no_service_and_no_setup_leave_those_steps_out(tmp_path: Path):
    proc, _ = run(tmp_path, DEBIAN, "--dry-run", "--no-service", "--no-setup", "root@vps")
    assert proc.returncode == 0, proc.stderr
    assert "gateway install" not in proc.stdout
    assert "setup --standalone" not in proc.stdout


def test_invalid_options_are_refused(tmp_path: Path):
    proc, _ = run(tmp_path, DEBIAN, "--channel", "nightly", "root@vps")
    assert proc.returncode == 2
    proc, _ = run(tmp_path, DEBIAN, "--provider", "bogus", "root@vps")
    assert proc.returncode == 2
    proc, _ = run(tmp_path, DEBIAN, "--branch", "main", "--commit", "abc", "root@vps")
    assert proc.returncode == 2


def test_evaos_uses_the_appliance_layout_and_commissioning_steps(tmp_path: Path):
    proc, _ = run(tmp_path, NETBSD_ROOT, "--evaos", "--dry-run", "root@vps", packages="python314\nrust-bin\n")
    assert proc.returncode == 0, proc.stderr
    assert "pkg_add python314 rust-bin" in proc.stdout
    assert "--eva-home /srv/eva-home --dir /srv/eva-agent" in proc.stdout
    assert "security.root_access_acknowledged true" in proc.stdout
    assert "host setup --apply" in proc.stdout
    assert "host check" in proc.stdout
    assert "netbsd_appliance.sh" not in proc.stdout


def test_evaos_appliance_option_adds_the_baseline_step(tmp_path: Path):
    proc, _ = run(tmp_path, NETBSD_ROOT, "--evaos", "--appliance", "--dry-run", "root@vps")
    assert proc.returncode == 0, proc.stderr
    assert "sh scripts/netbsd_appliance.sh" in proc.stdout


def test_evaos_refuses_a_non_netbsd_host(tmp_path: Path):
    proc, _ = run(tmp_path, DEBIAN, "--evaos", "--dry-run", "root@vps")
    assert proc.returncode == 2
    assert "NetBSD" in proc.stderr


def test_ui_bundle_is_streamed_and_unpacked_over_the_checkout(tmp_path: Path):
    bundle = tmp_path / "ui.tar.gz"
    bundle.write_bytes(b"x")
    proc, _ = run(tmp_path, DEBIAN, "--ui-bundle", str(bundle), "--dry-run", "root@vps")
    assert proc.returncode == 0, proc.stderr
    assert "cat > /root/.eva/hermes-agent/.eva-portable-ui.tar.gz" in proc.stdout
    assert "tar -xzf /root/.eva/hermes-agent/.eva-portable-ui.tar.gz" in proc.stdout
