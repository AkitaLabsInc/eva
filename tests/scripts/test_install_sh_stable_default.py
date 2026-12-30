"""Eva follows main unless stable is selected. Only the Eva repository may supply updates."""
from pathlib import Path
import os
import shutil
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[2]
OTHER_ORIGIN = "https://github.com/other/eva.git"
EVA_ORIGIN = "https://github.com/sh4un-dot-com/eva.git"

pytestmark = pytest.mark.platforms("posix")


def _git(cwd, *args, env=None):
    return subprocess.run(
        ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "-c", "commit.gpgsign=false", *args],
        cwd=cwd, check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env,
    ).stdout.strip()


@pytest.mark.parametrize("use_eva", [True, False], ids=["eva", "other"])
@pytest.mark.parametrize("side,start,args,tagged,lands", [
    (False, None, ["--channel", "stable"], True, "release"),
    (False, None, ["--channel", "stable"], False, None),
    (False, None, [], True, "tip"),
    (False, None, ["--channel", "main"], True, "tip"),
    (False, "before", [], True, "tip"),
    (False, "before", ["--channel", "stable"], True, "release"),
    (False, "tip", ["--channel", "stable"], True, "tip"),
    (False, None, [], False, "tip"),
    (False, "before", [], False, "tip"),
    # When the release is on a side branch, keep a checkout ahead of its fork point.
    (True, "tip", [], True, "tip"),
    (True, "tip", ["--channel", "stable"], True, "tip"),
    (True, "before", ["--channel", "stable"], True, "release"),
])
def test_install_uses_the_selected_eva_channel(tmp_path, use_eva, side, start, args, tagged, lands):
    url = EVA_ORIGIN if use_eva else OTHER_ORIGIN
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
    # Limit the local transport to data transfers so origin checks run against real Git.
    (bin_dir / "git").write_text(
        '#!/bin/sh\ncase " $* " in\n'
        '  *" clone "*|*" fetch "*) exec "$REAL_GIT" -c "url.$LOCAL_ORIGIN.insteadOf=$FIXTURE_URL" "$@" ;;\n'
        '  *) exec "$REAL_GIT" "$@" ;;\nesac\n', encoding="utf-8")
    (bin_dir / "git").chmod(0o755)
    (bin_dir / "curl").write_text(
        '#!/bin/sh\necho "$*" >> "$HOME/requests"\ncase "$*" in *api.github.com*) printf \'{\\n  "tag_name": "v1.2.3",\\n}\\n\';; *) exit 22;; esac\n',
        encoding="utf-8")
    (bin_dir / "curl").chmod(0o755)
    env = {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "HOME": str(home), "NO_COLOR": "1",
           "REAL_GIT": shutil.which("git"), "FIXTURE_URL": url, "LOCAL_ORIGIN": origin.as_uri(),
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_ALLOW_PROTOCOL": "file"}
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

    if not use_eva:
        assert result.returncode != 0 and "Eva installs require" in result.stdout + result.stderr
        assert not (home / "requests").exists()
        assert _git(install, "rev-parse", "HEAD") == commits[start] if start else not install.exists()
        return
    if args != ["--channel", "stable"]:
        assert not (home / "requests").exists()
    else:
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
