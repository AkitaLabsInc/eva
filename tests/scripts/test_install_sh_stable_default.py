"""Eva tracks main by default. Explicit stable installs use the selected repository.

The legacy upstream tracks stable by default. Git and release API calls stay local.
"""
from pathlib import Path
import os
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
OFFICIAL = "https://github.com/NousResearch/hermes-agent.git"
EVA_ORIGIN = "https://github.com/sh4un-dot-com/hermes-agent.git"

pytestmark = pytest.mark.platforms("posix")


def _git(cwd, *args, env=None):
    return subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        cwd=cwd, check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env,
    ).stdout.strip()


@pytest.mark.parametrize("use_eva", [True, False], ids=["eva", "upstream"])
@pytest.mark.parametrize("side,start,args,tagged,lands", [
    (False, None, ["--channel", "stable"], True, "release"),
    (False, None, ["--channel", "stable"], False, None),
    (False, None, [], True, "release"),                 # fresh install: the release, not main's tip
    (False, None, ["--channel", "main"], True, "tip"),  # explicit opt-out: main's tip
    (False, "before", [], True, "release"),             # rerun behind the release: moves forward to it
    (False, "tip", [], True, "tip"),                    # rerun already containing it: never moves back
    (False, None, [], False, None),                     # release tag unreachable: fail, publish nothing
    (False, "before", [], False, "before"),             # ... a rerun keeps its checkout instead
    # The release cut on a release branch, main past the fork point (v0.22.2's shape): main moves
    # back only through `hermes update`, whose downgrade guard the installer cannot run.
    (True, "tip", [], True, "tip"),
    (True, "tip", ["--channel", "stable"], True, "tip"),
    (True, "before", [], True, "release"),
])
def test_install_lands_on_the_latest_stable_release(tmp_path, use_eva, side, start, args, tagged, lands):
    url = EVA_ORIGIN if use_eva else OFFICIAL
    origin, home, bin_dir = tmp_path / "origin", tmp_path / "home", tmp_path / "bin"
    install = home / ".hermes" / "hermes-agent"
    for d in (origin, home, bin_dir):
        d.mkdir()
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
    (home / ".gitconfig").write_text(f'[url "file://{origin}"]\n  insteadOf = {url}\n', encoding="utf-8")
    (bin_dir / "curl").write_text(
        '#!/bin/sh\necho "$*" >> "$HOME/requests"\ncase "$*" in *api.github.com*) printf \'{\\n  "tag_name": "v1.2.3",\\n}\\n\';; *) exit 22;; esac\n',
        encoding="utf-8")
    (bin_dir / "curl").chmod(0o755)
    env = {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "HOME": str(home), "NO_COLOR": "1",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file"}
    if use_eva and not args:
        lands = "tip"
    if not use_eva:
        env["HERMES_REPO_URL"] = url
    if start:
        install.parent.mkdir(parents=True)
        _git(tmp_path, "clone", "-q", url, str(install), env=env)
        _git(install, "checkout", "-q", "--detach", commits[start])

    result = subprocess.run(
        ["bash", str(ROOT / "scripts" / "install.sh"), "--stage", "repository", "--dir", str(install),
         "--hermes-home", str(home / ".hermes"), "--non-interactive", *args],
        check=False, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=120, env=env,
    )

    if use_eva and not args:
        assert not (home / "requests").exists()
    elif args != ["--channel", "main"]:
        slug = url.removeprefix("https://github.com/").removesuffix(".git")
        assert f"https://api.github.com/repos/{slug}/releases/latest" in (home / "requests").read_text()
    if lands is None:
        assert result.returncode != 0 and not install.exists(), result.stdout + result.stderr
        return
    assert result.returncode == 0, result.stdout + result.stderr
    assert _git(install, "rev-parse", "HEAD") == commits[lands], result.stdout + result.stderr
    assert _git(install, "status", "--porcelain") == "", result.stdout + result.stderr


def test_stable_on_a_local_mirror_uses_only_its_git_tags(tmp_path):
    origin = tmp_path / "mirror"
    origin.mkdir()
    _git(origin, "init", "-q", "-b", "main")
    _git(origin, "commit", "-q", "--allow-empty", "-m", "release")
    for tag in ("v1.2.9", "v1.2.10", "v1.2.11-rc1"):
        _git(origin, "tag", tag)

    script = """
        source "$1" --manifest
        curl() { echo "unexpected release lookup" >&2; touch "$HOME/request"; return 22; }
        latest_stable_release "$2"
    """
    result = subprocess.run(
        ["bash", "-c", script, "check-release", str(ROOT / "scripts/install.sh"), str(origin)],
        cwd=tmp_path, env={"PATH": os.environ["PATH"], "HOME": str(tmp_path), "GIT_ALLOW_PROTOCOL": "file"},
        check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=30,
    )
    assert result.stdout.strip() == "v1.2.10"
    assert not (tmp_path / "request").exists()
