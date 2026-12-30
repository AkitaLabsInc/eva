"""Eva's update clients follow one repository, even with a legacy upstream remote."""
from __future__ import annotations

import subprocess

import pytest

from hermes_cli import source_check, source_releases, update_channel, update_cmd, update_cmd_check

REPO = "AkitaLabsInc/eva"
URL = f"https://github.com/{REPO}.git"
OLD = "https://github.com/NousResearch/hermes-agent.git"


@pytest.fixture
def checkout(tmp_path):
    root = tmp_path / "checkout"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)

    def git(*args):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "--allow-empty", "-m", "base")
    git("remote", "add", "origin", URL)
    git("remote", "add", "upstream", OLD)
    return root, git


@pytest.mark.real_release_channels
@pytest.mark.parametrize("origin", [URL, URL.lower(), f"git@github.com:{REPO}", f"ssh://git@github.com/{REPO}.git/"])
def test_branch_and_stable_share_the_eva_repository(checkout, origin, monkeypatch):
    root, git = checkout
    git("remote", "set-url", "origin", origin)
    assert update_channel.default_channel(root) == "main"
    assert source_releases.source_repository() == REPO
    assert source_releases.resolve_source_target("main", ["git"], root).repository == REPO
    seen = []
    monkeypatch.setattr(source_releases, "_json", lambda url: seen.append(url) or {})
    with pytest.raises(ValueError):
        source_releases.resolve_source_target("stable", ["git"], root)
    assert seen and all(url.startswith(f"https://api.github.com/repos/{REPO}/") for url in seen)


def test_check_ignores_upstream_even_if_present(checkout, monkeypatch):
    root, _ = checkout
    fetches = []
    run = update_cmd_check._git

    def observe(cmd, cwd, args, **kwargs):
        if args[0] == "fetch":
            fetches.append(args)
            return subprocess.CompletedProcess(args, 0, "", "")
        return run(cmd, cwd, args, **kwargs)

    monkeypatch.setattr(update_cmd_check, "_git", observe)
    _, ref = update_cmd_check.fetch_compare_branch(["git"], root, "main", [])
    assert ref == "origin/main"
    assert fetches == [["fetch", "origin", "+refs/heads/main:refs/remotes/origin/main"]]


@pytest.mark.parametrize("foreign", [
    OLD, "https://github.com/sh4un-dot-com/hermes-agent.git", "https://github.com/sh4un-dot-com/eva.git",
    "https://github.com/AkitaLabsInc/hermes-agent.git", URL + ".other", "https://github.com/another/fork.git",
])
def test_foreign_origin_stops_before_check_or_apply(checkout, monkeypatch, tmp_path, foreign):
    root, git = checkout
    git("remote", "set-url", "origin", foreign)
    monkeypatch.setattr(source_check, "_branch_tip", lambda *_: pytest.fail("unexpected network probe"))
    monkeypatch.setattr(update_cmd._m(), "PROJECT_ROOT", root)
    result = source_check.check_for_updates(install_root=root, home=tmp_path / "profile", branch="main")
    assert result["error"] == "unsupported-origin" and REPO in result["message"]
    with pytest.raises(ValueError, match=REPO):
        source_releases.source_repository(["git"], root)
    with pytest.raises(SystemExit, match="1"):
        update_cmd._cmd_update_check(branch_explicit=True)
    with pytest.raises(SystemExit, match="1"):
        update_cmd._prepare_git_command()


def test_rewritten_origin_is_checked_before_contact(checkout):
    root, git = checkout
    git("config", f"url.{OLD}.insteadOf", URL)
    with pytest.raises(ValueError, match=REPO):
        source_releases.resolve_source_target("main", ["git"], root)
