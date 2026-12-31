"""Behaviour contract for ``scripts/netbsd_appliance.sh``.

The script is the on-host half of the NetBSD appliance spec: it converges
rc.conf, sysctl.conf, sshd_config, npf.conf and the package set on a dedicated
Eva box, and ``--check`` reports drift for anything already deployed. These
tests run it against a staged ``/etc`` on a temp root, so they exercise the
real file rewrite logic (block stripping, ordering, idempotency) with no
NetBSD host required.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "netbsd_appliance.sh"

BEGIN = "# >>> eva appliance >>>"
END = "# <<< eva appliance <<<"

RC_CONF = """rc_configured=YES
hostname=eva-netbsd
wscons=YES
sshd=YES
"""

SYSCTL_CONF = """kern.maxfiles=10000
"""

SSHD_CONFIG = """PermitRootLogin prohibit-password
MaxAuthTries 6
PasswordAuthentication no
AllowUsers root eva
Subsystem sftp internal-sftp
"""


def run(root: Path, *args: str, ext_if: str = "vioif0") -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "EVA_EXT_IF": ext_if}
    return subprocess.run(
        ["sh", str(SCRIPT), "--root", str(root), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        env=env,
        check=False,
    )


def stage(
    root: Path,
    *,
    rc_conf: str = RC_CONF,
    sysctl_conf: str = SYSCTL_CONF,
    sshd_config: str = SSHD_CONFIG,
    npf_conf: str = "# local ruleset\n",
) -> Path:
    etc = root / "etc"
    (etc / "ssh").mkdir(parents=True, exist_ok=True)
    (etc / "rc.d").mkdir(parents=True, exist_ok=True)
    content = {
        "rc.conf": rc_conf,
        "sysctl.conf": sysctl_conf,
        "ssh/sshd_config": sshd_config,
        "npf.conf": npf_conf,
        "rc.d/tailscaled": "",
    }
    for name, text in content.items():
        (etc / name).write_text(text, encoding="utf-8")
    return root


def block_of(text: str) -> str:
    body = text.split(BEGIN + "\n", 1)[1]
    return body.split(END, 1)[0]


@pytest.fixture
def staged(tmp_path: Path) -> Path:
    return stage(tmp_path / "root")


def test_apply_writes_managed_blocks_and_keeps_operator_lines(staged: Path):
    result = run(staged)
    assert result.returncode == 0, result.stdout + result.stderr

    rc_conf = (staged / "etc" / "rc.conf").read_text(encoding="utf-8")
    assert "hostname=eva-netbsd" in rc_conf
    assert rc_conf.count(BEGIN) == 1
    block = block_of(rc_conf)
    for line in (
        "sshd=YES",
        "ntpd=YES",
        "npf=YES",
        'npf_rules="/etc/npf.conf"',
        "npfd=YES",
        "blocklistd=YES",
        "tailscaled=YES",
        "wscons=NO",
    ):
        assert line in block.splitlines()

    sysctl = block_of((staged / "etc" / "sysctl.conf").read_text(encoding="utf-8"))
    assert "kern.securelevel=1" in sysctl.splitlines()
    assert "net.inet.ip.redirect=0" in sysctl.splitlines()
    assert "net.inet.icmp.rediraccept=0" in sysctl.splitlines()

    npf = (staged / "etc" / "npf.conf").read_text(encoding="utf-8")
    assert '$ext_if = "vioif0"' in npf
    assert "@EXT_IF@" not in npf
    assert 'ruleset "blocklistd"' in npf
    # securelevel 1 blocks loading bpfjit, so the ruleset must not ask for it.
    assert "set bpf.jit off" in npf.splitlines()
    # npf applies the last matching rule, so the default deny comes first.
    assert npf.index("block all apply") < npf.index("pass stateful out all")
    # tailnet peers arrive on tun0, whose own group must pass before the default deny.
    assert 'group "tailscale" on tun0 {' in npf
    assert npf.index('group "tailscale" on tun0') < npf.index("group default")


def test_second_apply_changes_nothing(staged: Path):
    assert run(staged).returncode == 0
    snapshot = {p: p.read_bytes() for p in (staged / "etc").rglob("*") if p.is_file()}

    second = run(staged)
    assert second.returncode == 0, second.stdout + second.stderr
    assert "updated:" not in second.stdout
    assert "ok" in second.stdout
    after = {p: p.read_bytes() for p in (staged / "etc").rglob("*") if p.is_file()}
    assert after == snapshot


def test_check_reports_drift_and_writes_nothing(tmp_path: Path):
    root = stage(tmp_path / "root", npf_conf="")
    before = {p: p.read_bytes() for p in (root / "etc").rglob("*") if p.is_file()}

    result = run(root, "--check")
    assert result.returncode == 1
    assert "drift:" in result.stdout
    after = {p: p.read_bytes() for p in (root / "etc").rglob("*") if p.is_file()}
    assert after == before

    assert run(root).returncode == 0
    clean = run(root, "--check")
    assert clean.returncode == 0, clean.stdout
    assert "ok" in clean.stdout


def test_check_fails_when_only_rc_conf_has_drifted(staged: Path):
    assert run(staged).returncode == 0
    rc_conf = staged / "etc" / "rc.conf"
    changed = rc_conf.read_text(encoding="utf-8").replace("wscons=NO", "wscons=YES")
    rc_conf.write_text(changed, encoding="utf-8")

    result = run(staged, "--check")
    assert result.returncode == 1, result.stdout + result.stderr
    assert f"drift: {rc_conf}" in result.stdout
    assert "baseline: ok" not in result.stdout
    assert rc_conf.read_text(encoding="utf-8") == changed


def test_check_leaves_an_empty_staging_root_empty(tmp_path: Path):
    root = tmp_path / "root"
    root.mkdir()

    result = run(root, "--check")
    assert result.returncode == 1, result.stdout + result.stderr
    assert f"drift: {root / 'etc/ssh/sshd_config'}" in result.stdout
    assert not list(root.iterdir())


def test_sshd_block_precedes_match_and_replaces_stale_limits(tmp_path: Path):
    root = stage(
        tmp_path / "root",
        sshd_config=SSHD_CONFIG + "Match User eva\n    AllowTcpForwarding yes\n",
    )
    assert run(root).returncode == 0

    lines = (root / "etc" / "ssh" / "sshd_config").read_text(encoding="utf-8").splitlines()
    match_at = lines.index("Match User eva")
    assert lines.index(BEGIN) < lines.index(END) < match_at
    # sshd keeps the first value it reads, so the stale global value is gone.
    assert "MaxAuthTries 6" not in lines
    assert "MaxAuthTries 3" in block_of("\n".join(lines))
    assert "AllowTcpForwarding local" in block_of("\n".join(lines))
    # The Match block's own settings survive.
    assert lines[match_at + 1 :] == ["    AllowTcpForwarding yes"]


def test_foreign_npf_conf_is_left_alone(tmp_path: Path):
    operator = "group default {\n    pass out all\n}\n"
    root = stage(tmp_path / "root", npf_conf=operator)

    result = run(root)
    assert result.returncode == 1
    assert "merge the baseline by hand" in result.stdout
    assert (root / "etc" / "npf.conf").read_text(encoding="utf-8") == operator


def test_operator_rules_outside_the_block_are_never_overwritten(tmp_path: Path):
    baseline = f"{BEGIN}\n$ext_if = \"vioif0\"\n{END}\n"
    operator = baseline + "group local {\n    pass in on vioif0 proto tcp to port 8080\n}\n"
    root = stage(tmp_path / "root", npf_conf=operator)

    result = run(root)
    assert result.returncode == 1
    assert "merge the baseline by hand" in result.stdout
    assert (root / "etc" / "npf.conf").read_text(encoding="utf-8") == operator


def test_missing_external_interface_refuses_npf_rewrite(staged: Path):
    result = run(staged, ext_if="")
    assert result.returncode == 1
    assert "EVA_EXT_IF" in result.stdout
    assert BEGIN not in (staged / "etc" / "npf.conf").read_text(encoding="utf-8")
    # The other files are still converged.
    assert BEGIN in (staged / "etc" / "rc.conf").read_text(encoding="utf-8")


def test_tailscaled_only_enabled_when_the_rc_script_exists(tmp_path: Path):
    root = stage(tmp_path / "root")
    (root / "etc" / "rc.d" / "tailscaled").unlink()
    assert run(root).returncode == 0
    assert "tailscaled=YES" not in (root / "etc" / "rc.conf").read_text(encoding="utf-8")


def test_preserve_disabled_tailscale_in_managed_block(staged: Path):
    assert run(staged).returncode == 0
    rc = staged / "etc" / "rc.conf"
    disabled = rc.read_text().replace("tailscaled=YES", "tailscaled=NO")
    rc.write_text(disabled)

    assert run(staged, "--check").returncode == 0
    assert run(staged).returncode == 0
    assert rc.read_text() == disabled


def test_respect_local_tailscale_assignment_across_reruns(tmp_path: Path):
    local = 'tailscaled="NO"  # pending kernel fix'
    root = stage(tmp_path / "root", rc_conf=RC_CONF + local + "\n")
    assert run(root).returncode == 0
    text = (root / "etc" / "rc.conf").read_text()
    assert local in text
    assert "tailscaled=" not in block_of(text)
    assert run(root, "--check").returncode == 0


def test_restricting_diagnostics_preserves_management_and_survives_reprovisioning(staged):
    from hermes_platform.host.netbsd import policy

    assert run(staged).returncode == 0
    target = staged / "etc/npf.conf"
    original = target.read_text()
    restricted = policy.restricted(original)
    assert "port 33434-33600" not in restricted and "icmp-type echo" not in restricted
    assert "port ssh" in restricted and 'ruleset "blocklistd"' in restricted
    assert policy.restricted(restricted) == restricted
    target.write_text(restricted)
    assert run(staged, "--check").returncode == 0
    assert run(staged).returncode == 0
    assert target.read_text() == restricted
    with pytest.raises(ValueError):
        policy.restricted("pass all\n" + original)
    with pytest.raises(ValueError):
        policy.restricted(original.replace("port ssh", "port 22"))


def test_unverified_reload_restores_the_original_rules_and_keeps_the_backup(staged):
    from hermes_platform.host.netbsd import policy

    assert run(staged).returncode == 0
    target = staged / "etc/npf.conf"
    original = target.read_text()
    records = []

    def reload_and_verify(path):
        records.append(path.read_text())
        return len(records) > 1

    with pytest.raises(ValueError, match="restored"):
        policy.install(target, staged, original, policy.restricted(original), reload_and_verify)
    assert records == [policy.restricted(original), original]
    assert target.read_text() == original
    backup, = staged.glob("npf-*.conf")
    assert backup.read_text() == original and backup.stat().st_mode & 0o777 == 0o600
