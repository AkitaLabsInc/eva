"""Eva follows main unless stable is selected. Only the Eva repository may supply updates."""
from pathlib import Path
import os
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
OTHER_ORIGIN = "https://github.com/other/eva.git"
EVA_ORIGIN = "https://github.com/sh4un-dot-com/eva.git"

pytestmark = pytest.mark.platforms("windows")


def _git(cwd, *args, env=None):
    return subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        cwd=cwd, check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env,
    ).stdout.strip()


@pytest.mark.parametrize("use_eva", [True, False], ids=["eva", "other"])
@pytest.mark.parametrize("side,start,channel,tagged,lands", [
    (False, None, "stable", True, "release"),
    (False, None, "stable", False, None),
    (False, None, "", True, "tip"),
    (False, None, "main", True, "tip"),
    (False, "before", "", True, "tip"),
    (False, "before", "stable", True, "release"),
    (False, "tip", "stable", True, "tip"),
    (False, None, "", False, "tip"),
    (False, "before", "", False, "tip"),
    # When the release is on a side branch, keep a checkout ahead of its fork point.
    (True, "tip", "", True, "tip"),
    (True, "tip", "stable", True, "tip"),
    (True, "before", "stable", True, "release"),
])
def test_install_ps1_uses_the_selected_eva_channel(tmp_path, use_eva, side, start, channel, tagged, lands):
    powershell = shutil.which("powershell")
    if not powershell:
        pytest.skip("Windows PowerShell is required")
    url = EVA_ORIGIN if use_eva else OTHER_ORIGIN
    origin, home = tmp_path / "origin", tmp_path / "home"
    install = home / "hermes-agent"
    origin.mkdir()
    home.mkdir()
    _git(origin, "init", "-q", "-b", "main")
    _git(origin, "commit", "-q", "--allow-empty", "-m", "before")
    if side:
        _git(origin, "checkout", "-q", "-b", "release/1.2")
    _git(origin, "commit", "-q", "--allow-empty", "-m", "release")
    commits = {"before": _git(origin, "rev-parse", "HEAD~1"), "release": _git(origin, "rev-parse", "HEAD")}
    if tagged:
        _git(origin, "tag", "-a", "v1.2.3", "-m", "release")
    _git(origin, "checkout", "-q", "main")
    _git(origin, "commit", "-q", "--allow-empty", "-m", "newer")
    commits["tip"] = _git(origin, "rev-parse", "HEAD")
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "NO_COLOR": "1", "FIXTURE_URL": url, "LOCAL_ORIGIN": origin.as_uri()}
    env.pop("HERMES_INSTALL_CHANNEL", None)
    env["GIT_ALLOW_PROTOCOL"] = "file"
    if use_eva:
        env.pop("HERMES_REPO_URL", None)
    else:
        env["HERMES_REPO_URL"] = url
    if start:
        _git(tmp_path, "clone", "-q", origin.as_uri(), str(install), env=env)
        _git(install, "remote", "set-url", "origin", url, env=env)
        _git(install, "checkout", "-q", "--detach", commits[start], env=env)
    wrapper = tmp_path / "stage.ps1"
    wrapper.write_text(
        f". '{ROOT / 'scripts' / 'install.ps1'}' -InstallDir '{install}' -HermesHome '{home}' -Channel '{channel}'\n"
        # Limit the local transport to data transfers so origin checks run against real Git.
        "function git {\n"
        "  if ($args -contains 'clone' -or $args -contains 'fetch') {\n"
        '    & git.exe -c "url.$env:LOCAL_ORIGIN.insteadOf=$env:FIXTURE_URL" @args\n'
        "  } else { & git.exe @args }\n"
        "}\n"
        "function Ensure-Git { return $true }\n"
        "function Invoke-RestMethod { param($Uri, $Headers, $TimeoutSec)\n"
        "  [IO.File]::AppendAllText((Join-Path $PSScriptRoot 'requests'), $Uri)\n"
        "  return @{tag_name = 'v1.2.3'}\n"
        "}\n"
        "Stage-Repository\n", encoding="utf-8")

    result = subprocess.run(
        [powershell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(wrapper)],
        check=False, capture_output=True, text=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL, timeout=300, env=env,
    )

    requests = tmp_path / "requests"
    if not use_eva:
        assert result.returncode != 0 and "Eva installs require" in result.stdout + result.stderr
        assert not requests.exists()
        assert _git(install, "rev-parse", "HEAD", env=env) == commits[start] if start else not install.exists()
        return
    if channel != "stable":
        assert not requests.exists()
    else:
        slug = url.removeprefix("https://github.com/").removesuffix(".git")
        assert requests.read_text(encoding="utf-8") == f"https://api.github.com/repos/{slug}/releases/latest"
    if lands is None:
        assert result.returncode != 0 and not install.exists(), result.stdout + result.stderr
        return
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(install, "rev-parse", "HEAD", env=env) == commits[lands], result.stdout + result.stderr
    assert _git(install, "status", "--porcelain", env=env) == "", result.stdout + result.stderr
