"""Exercise the workstation/NetBSD sync against isolated Git repositories."""

from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from scripts import netbsd_sync

pytestmark = pytest.mark.platforms("posix")


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, encoding="utf-8", check=True).stdout.strip()


def _commit(repo: netbsd_sync.Checkout, name: str, value: str) -> str:
    (repo.root / name).write_text(value + "\n")
    repo.git("add", name)
    repo.git("commit", "-m", value)
    return repo.git("rev-parse", "HEAD")


@pytest.fixture()
def pair(tmp_path, monkeypatch):
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME"):
        monkeypatch.delenv(key, raising=False)
    origin = tmp_path / "origin.git"
    monkeypatch.setattr(netbsd_sync, "_ORIGINS", (str(origin),))
    _git(tmp_path, "init", "--bare", "--initial-branch=main", str(origin))
    for name in ("workstation", "netbsd"):
        _git(tmp_path, "clone", str(origin), name)
        _git(tmp_path / name, "config", "user.email", "test@example.invalid")
        _git(tmp_path / name, "config", "user.name", "Eva" if name == "netbsd" else "Operator")
    local = netbsd_sync.Checkout("Workstation", tmp_path / "workstation")
    guest = netbsd_sync.Checkout("NetBSD", tmp_path / "netbsd")
    _commit(local, "base", "shared")
    local.git("push", "origin", "main")
    guest.git("pull", "--ff-only", "origin", "main")
    return local, guest


def _heads(local, guest):
    return (local.git("rev-parse", "HEAD"), guest.git("rev-parse", "HEAD"),
            _git(local.root.parent / "origin.git", "rev-parse", "main"))


def test_guest_only_commit_keeps_its_id_and_author_and_reruns_cleanly(pair, capsys):
    local, guest = pair
    eva = _commit(guest, "host.py", "Native Node lookup")
    initial = _heads(*pair)
    netbsd_sync.sync(*pair, preview=True)
    assert _heads(*pair) == initial
    assert "Native Node lookup" in capsys.readouterr().out
    for _ in range(2):
        netbsd_sync.sync(*pair)
        assert _heads(*pair) == (eva, eva, eva)
        assert local.git("show", "-s", "--format=%an", "HEAD") == "Eva"


def test_staged_commit_and_parallel_work_on_all_three_are_preserved(pair, tmp_path):
    local, guest = pair
    _git(tmp_path, "clone", str(tmp_path / "origin.git"), "third")
    third = netbsd_sync.Checkout("Third", tmp_path / "third")
    third.git("config", "user.name", "Another contributor")
    third.git("config", "user.email", "third@example.invalid")
    upstream = _commit(third, "remote", "GitHub change")
    third.git("push", "origin", "main")
    eva = _commit(guest, "guest", "Eva change")
    (local.root / "work").write_text("reviewed")
    local.git("add", "work")
    netbsd_sync.sync(*pair, message="Operator change")
    assert len(set(_heads(*pair))) == 1
    for repo in pair:
        history = repo.git("log", "--format=%H %s")
        assert eva in history and upstream in history and "Operator change" in history
        assert (repo.root / "work").read_text() == "reviewed"
        assert not repo.git("status", "--porcelain")
    assert local.git("rev-parse", "eva-netbsd/main") == guest.git("rev-parse", "HEAD")


def test_conflict_leaves_both_checkouts_and_github_untouched(pair):
    local, guest = pair
    _commit(local, "base", "left")
    _commit(guest, "base", "right")
    initial = _heads(*pair)
    with pytest.raises(netbsd_sync.SyncError, match="Nothing pushed"):
        netbsd_sync.sync(*pair)
    assert _heads(*pair) == initial
    assert not local.git("status", "--porcelain") and not guest.git("status", "--porcelain")
    assert local.git("worktree", "list", "--porcelain").count("worktree ") == 1


@pytest.mark.parametrize("side", [0, 1])
def test_unreviewed_files_and_wrong_branch_block_before_commit(pair, side):
    local, guest = pair
    (local.root / "reviewed").write_text("ready")
    local.git("add", "reviewed")
    extra = pair[side].root / "personal"
    extra.write_text("leave me here")
    initial = _heads(*pair)
    with pytest.raises(netbsd_sync.SyncError, match="uncommitted"):
        netbsd_sync.sync(*pair, message="staged")
    assert extra.read_text() == "leave me here"
    assert local.git("diff", "--cached", "--name-only") == "reviewed"
    extra.unlink()
    guest.git("switch", "-c", "other")
    with pytest.raises(netbsd_sync.SyncError, match="main"):
        netbsd_sync.sync(*pair, message="staged")
    assert _heads(*pair) == initial


def test_extra_push_destination_is_refused(pair, tmp_path):
    local, guest = pair
    _commit(guest, "new", "Guest change")
    initial = _heads(*pair)
    local.git("remote", "set-url", "--add", "--push", "origin", str(tmp_path / "origin.git"))
    local.git("remote", "set-url", "--add", "--push", "origin", str(tmp_path / "other.git"))
    with pytest.raises(netbsd_sync.SyncError, match="origin"):
        netbsd_sync.sync(*pair)
    assert _heads(*pair) == initial


def test_vm_commit_during_publication_survives_and_retry_converges(pair, monkeypatch):
    local, guest = pair
    work = _commit(local, "work", "workstation change")
    fetch = netbsd_sync.Checkout.fetch_origin
    late = []

    def changed_during_push(repo):
        if repo is guest and not late:
            late.append(_commit(guest, "late", "late Eva commit"))
        return fetch(repo)

    monkeypatch.setattr(netbsd_sync.Checkout, "fetch_origin", changed_during_push)
    with pytest.raises(netbsd_sync.SyncError, match="changed during sync"):
        netbsd_sync.sync(*pair)
    assert _heads(*pair) == (work, late[0], work)
    netbsd_sync.sync(*pair)
    assert len(set(_heads(*pair))) == 1
    history = local.git("log", "--format=%H")
    assert work in history and late[0] in history


def test_retry_after_push_does_not_duplicate_the_staged_commit(pair, monkeypatch):
    local, guest = pair
    (local.root / "work").write_text("receipt")
    local.git("add", "work")
    fetch = netbsd_sync.Checkout.fetch_origin

    def disconnected(repo):
        if repo is guest:
            raise netbsd_sync.SyncError("disconnected")
        return fetch(repo)

    with monkeypatch.context() as patch:
        patch.setattr(netbsd_sync.Checkout, "fetch_origin", disconnected)
        with pytest.raises(netbsd_sync.SyncError, match="disconnected"):
            netbsd_sync.sync(*pair, message="Operator change")
    after, old, published = _heads(*pair)
    assert old != after == published
    netbsd_sync.sync(*pair, message="Operator change")
    assert _heads(*pair) == (after, after, after)


def test_push_hook_failure_does_not_deploy_and_retry_keeps_the_commit(pair):
    local, _ = pair
    operator = _commit(local, "work", "workstation change")
    initial = _heads(*pair)
    hook = local.root / ".git" / "hooks" / "pre-push"
    hook.write_text("#!/bin/sh\nexit 1\n")
    hook.chmod(0o755)
    with pytest.raises(netbsd_sync.SyncError, match="push"):
        netbsd_sync.sync(*pair)
    assert _heads(*pair) == initial
    hook.unlink()
    netbsd_sync.sync(*pair)
    assert _heads(*pair) == (operator, operator, operator)


def test_remote_only_update_is_previewed_then_fast_forwarded(pair, tmp_path, capsys):
    local, guest = pair
    _git(tmp_path, "clone", str(tmp_path / "origin.git"), "publisher")
    publisher = netbsd_sync.Checkout("Publisher", tmp_path / "publisher")
    publisher.git("config", "user.name", "Publisher")
    publisher.git("config", "user.email", "publisher@example.invalid")
    published = _commit(publisher, "new", "new remote revision")
    publisher.git("push", "origin", "main")
    initial = _heads(local, guest)
    netbsd_sync.sync(*pair, preview=True)
    assert "new remote revision" in capsys.readouterr().out
    assert _heads(*pair) == initial
    netbsd_sync.sync(*pair)
    assert _heads(*pair) == (published, published, published)


def test_existing_merge_is_never_finished_by_sync(pair):
    local, guest = pair
    _commit(guest, "guest", "independent")
    local.fetch_guest(guest)
    local.git("merge", "--no-ff", "--no-commit", "eva-netbsd/main")
    initial = _heads(*pair)
    with pytest.raises(netbsd_sync.SyncError, match="unfinished"):
        netbsd_sync.sync(*pair, message="local work")
    assert _heads(*pair) == initial
    assert local.git("rev-parse", "MERGE_HEAD") == guest.git("rev-parse", "HEAD")


@pytest.mark.skipif(shutil.which("ssh") is None, reason="OpenSSH client required")
def test_ssh_reuse_is_private_to_one_run_even_when_interrupted(tmp_path, monkeypatch):
    config = tmp_path / ".local/share/eva-netbsd/sshconfig"
    config.parent.mkdir(parents=True)
    config.touch()
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(sys, "argv", ["netbsd-sync", "--preview"])
    sockets = []

    def interrupt(local, guest, **kwargs):
        # Ask OpenSSH how it would connect without opening a network connection.
        output = subprocess.check_output([*guest.ssh, "-G", "-T", "eva-netbsd-root"], text=True)
        options = dict(line.split(" ", 1) for line in output.splitlines() if line.startswith("control"))
        assert options["controlmaster"] == "auto"
        assert int(options["controlpersist"]) > 0
        path = Path(options["controlpath"])
        assert path.parent.stat().st_mode & 0o077 == 0
        sockets.append(path)
        raise netbsd_sync.SyncError("interrupted")

    monkeypatch.setattr(netbsd_sync, "sync", interrupt)
    for _ in range(2):
        assert netbsd_sync.main() == 1
        assert not sockets[-1].parent.exists()
    assert sockets[0] != sockets[1]


def test_sync_uses_renamed_repository_and_rejects_old_or_unrelated_push_targets(tmp_path):
    _git(tmp_path, "init", "--initial-branch=main")
    checkout = netbsd_sync.Checkout("Eva", tmp_path)
    checkout.git("config", "user.name", "Operator")
    checkout.git("config", "user.email", "test@example.invalid")
    head = _commit(checkout, "base", "shared")
    checkout.git("remote", "add", "origin", "https://github.com/AkitaLabsInc/eva.git")
    checkout.git("remote", "set-url", "--push", "origin", "git@github.com:AkitaLabsInc/eva.git")
    assert checkout.inspect() == head
    checkout.git("remote", "set-url", "origin", "https://github.com/akitalabsinc/eva.git")
    assert checkout.inspect() == head
    for remote in ("sh4un-dot-com/hermes-agent", "sh4un-dot-com/eva", "AkitaLabsInc/hermes-agent", "someone/eva"):
        checkout.git("remote", "set-url", "--push", "origin", f"https://github.com/{remote}.git")
        with pytest.raises(netbsd_sync.SyncError, match="origin"):
            checkout.inspect()


def test_disk_warning_checks_the_workstation_volume_holding_the_guest(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace

    usage = SimpleNamespace(total=100 * 2**30, free=4 * 2**30)
    monkeypatch.setattr(shutil, "disk_usage", lambda path: usage)
    netbsd_sync.warn_vm_storage(tmp_path)
    assert not capsys.readouterr().err
    (tmp_path / "data.qcow2").touch()
    netbsd_sync.warn_vm_storage(tmp_path)
    assert "4.0 GiB" in capsys.readouterr().err
    usage.free = 25 * 2**30
    netbsd_sync.warn_vm_storage(tmp_path)
    assert not capsys.readouterr().err
