"""Synchronize the Eva workstation, its GitHub main branch and the NetBSD appliance."""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile


_ORIGINS = tuple(
    f"{transport}{owner}/eva.git"
    for owner in ("AkitaLabsInc", "akitalabsinc")
    for transport in ("https://github.com/", "git@github.com:")
)
_MAIN = "refs/heads/main"
_REMOTE = "refs/remotes/origin/main"
_GUEST = "refs/remotes/eva-netbsd/main"


class SyncError(RuntimeError):
    """Stop without overwriting a checkout or discarding a commit."""


@dataclass(frozen=True)
class Checkout:
    name: str
    root: Path
    ssh: tuple[str, ...] = ()

    def git(self, *args: str) -> str:
        if self.ssh:
            cmd = shlex.join(["/usr/pkg/bin/git", "-C", str(self.root), *args])
            argv = [*self.ssh, "eva-netbsd-root", "export PATH=/usr/pkg/bin:$PATH GIT_TERMINAL_PROMPT=0; " + cmd]
        else:
            argv = ["git", "-C", str(self.root), *args]
        result = subprocess.run(argv, encoding="utf-8", errors="replace", stdout=subprocess.PIPE,
                                timeout=600, check=False)
        if result.returncode:
            detail = result.stdout.strip()[-600:]
            raise SyncError(f"{self.name} Git operation failed ({args[0]}). {detail}".strip())
        return result.stdout.rstrip("\n")

    def inspect(self, *, allow_staged: bool = False) -> str:
        if self.git("branch", "--show-current") != "main":
            raise SyncError(f"{self.name} must be on main.")
        if any(self.git("rev-parse", "--revs-only", ref) for ref in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD")):
            raise SyncError(f"{self.name} has an unfinished Git operation. Finish it before syncing.")
        for opts in ((), ("--push",)):
            if self.git("remote", "get-url", *opts, "--all", "origin") not in _ORIGINS:
                raise SyncError(f"{self.name} origin must point only to AkitaLabsInc/eva.")
        status = self.git("status", "--porcelain=v1", "--no-renames", "--untracked-files=normal")
        if status and not (allow_staged and all(s[:2] in {"A ", "D ", "M ", "T "} for s in status.splitlines())):
            raise SyncError(f"{self.name} has uncommitted work. Review git status before syncing.")
        return self.git("rev-parse", "HEAD")

    def fetch_origin(self) -> str:
        self.git("fetch", "--no-tags", "--no-recurse-submodules", "origin", f"{_MAIN}:{_REMOTE}")
        return self.git("rev-parse", _REMOTE)

    def fetch_guest(self, guest: Checkout) -> str:
        source = str(guest.root)
        opts: list[str] = []
        if guest.ssh:
            source = f"ssh://eva-netbsd-root{guest.root}"
            opts = ["-c", "core.sshCommand=" + shlex.join(guest.ssh)]
        self.git(*opts, "fetch", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head",
                 *(["--upload-pack=/usr/pkg/bin/git-upload-pack"] if guest.ssh else []),
                 source, f"{_MAIN}:{_GUEST}")
        return self.git("rev-parse", _GUEST)

    def advance(self, before: str, target: str) -> None:
        if self.inspect() != before:
            raise SyncError(f"{self.name} changed during sync. Review and retry.")
        if before != target:
            self.git("merge", "--ff-only", "--no-autostash", target)
        if self.inspect() != target:
            raise SyncError(f"{self.name} did not reach the expected commit. Review and retry.")


def _integrate(local: Checkout, heads: tuple[str, ...]) -> str:
    """Keep original commits. Resolve independent changes away from the operator's working tree."""
    tips: list[str] = []
    for head in dict.fromkeys(heads):
        if all(head == other or local.git("merge-base", head, other) != head for other in heads):
            tips.append(head)
    if len(tips) == 1:
        return tips[0]
    with tempfile.TemporaryDirectory(prefix="eva-merge-") as folder:
        scratch = Checkout("temporary merge", Path(folder) / "checkout")
        local.git("worktree", "add", "--quiet", "--detach", str(scratch.root), tips[0])
        try:
            for head in tips[1:]:
                scratch.git("merge", "--ff", "--no-edit", "--no-autostash", head)
            return scratch.git("rev-parse", "HEAD")
        except SyncError as exc:
            raise SyncError(f"{exc}\nNothing pushed. Resolve the histories on main using origin/main "
                            "and eva-netbsd/main, then retry.") from exc
        finally:
            # Only the disposable checkout can have an unfinished merge.
            local.git("worktree", "remove", "--force", str(scratch.root))


def _published(local: Checkout) -> str:
    return local.git("ls-remote", "--exit-code", "origin", _MAIN).split()[0]


def _sync(local: Checkout, guest: Checkout, message: str | None, preview: bool) -> None:
    here = local.inspect(allow_staged=bool(message or preview))
    staged = local.git("write-tree") if message else None
    there = guest.inspect()
    remote = local.fetch_origin()
    if local.fetch_guest(guest) != there:
        raise SyncError("Eva committed while fetching. Review and retry.")
    print(f"Workstation {here[:12]}  GitHub {remote[:12]}  NetBSD {there[:12]}", flush=True)
    if preview:
        for name, head in (("Workstation", here), ("NetBSD", there)):
            for source, dest, start, end in ((name, "GitHub", remote, head), ("GitHub", name, head, remote)):
                pending = local.git("log", "--oneline", f"{start}..{end}")
                if pending:
                    print(f"{source} commits missing from {dest}\n{pending}")
        print(local.git("diff", "--cached", "--stat") or "No staged workstation changes.")
        print("Preview only. No commit, merge or push.")
        return
    if message and staged != local.git("rev-parse", "HEAD^{tree}"):
        if local.inspect(allow_staged=True) != here or local.git("write-tree") != staged:
            raise SyncError("The staged changes moved during sync. Review and retry.")
        local.git("diff", "--cached", "--check")
        local.git("commit", "-m", message)
        here = local.inspect()
        if local.git("rev-parse", "HEAD^{tree}") != staged:
            raise SyncError("A hook or another command changed the commit. Review it before publishing.")
        print(f"Committed {here[:12]} on workstation main.", flush=True)
    target = _integrate(local, (remote, here, there))
    if guest.inspect() != there or _published(local) != remote:
        raise SyncError("NetBSD or GitHub changed during sync. Nothing pushed. Review and retry.")
    local.advance(here, target)
    if remote != target:
        local.git("push", "--no-follow-tags", "--recurse-submodules=no", "origin", f"{target}:{_MAIN}")
        print(f"Published {target[:12]} to GitHub.", flush=True)
    if guest.fetch_origin() != target:
        raise SyncError("NetBSD fetched a different GitHub tip. Review and retry.")
    guest.advance(there, target)
    if local.fetch_guest(guest) != target or local.inspect() != target or _published(local) != target:
        raise SyncError("A branch moved during verification. Review and retry.")
    print(f"Verified main at {target} on workstation, GitHub and NetBSD.")
    print("Running services were left alone.")


def sync(local: Checkout, guest: Checkout, *, message: str | None = None, preview: bool = False) -> None:
    import fcntl

    lock = Path(local.git("rev-parse", "--absolute-git-dir")) / "eva-netbsd-sync.lock"
    with lock.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise SyncError("Another Eva sync is running.") from exc
        _sync(local, guest, message, preview)


def warn_vm_storage(directory: Path) -> None:
    """The guest's free space cannot show whether a growing disk image will fit."""
    observed = set()
    for image in directory.glob("*.qcow2"):
        try:
            device = image.stat().st_dev
            if device in observed:
                continue
            usage = shutil.disk_usage(image)
        except OSError:
            continue
        observed.add(device)
        if usage.free < min(usage.total / 20, 8 * 2**30):
            print(f"Low workstation storage for {image.name} ({usage.free / 2**30:.1f} GiB free). "
                  "Check host space before backups or upgrades.", file=sys.stderr)


@contextmanager
def _guest_connection() -> Iterator[Checkout]:
    config = Path.home() / ".local/share/eva-netbsd/sshconfig"
    warn_vm_storage(config.parent)
    # All checks and Git uploads share one handshake. Bound the idle lifetime
    # in case the workstation exits before it can close the control socket.
    with tempfile.TemporaryDirectory(prefix="eva-ssh-") as folder:
        control = Path(folder) / "control"
        ssh = ("ssh", "-F", str(config), "-o", "BatchMode=yes", "-o", "ConnectTimeout=12",
               "-o", "ControlMaster=auto", "-o", "ControlPersist=90s", "-S", str(control))
        try:
            yield Checkout("NetBSD", Path("/srv/eva-agent"), ssh)
        finally:
            if control.exists():
                subprocess.run([*ssh, "-q", "-O", "exit", "eva-netbsd-root"], check=False, timeout=10)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("-m", "--message", help="Commit staged workstation changes before syncing.")
    action.add_argument("--preview", action="store_true", help="Fetch and show pending commits without publishing.")
    args = parser.parse_args()
    if args.message is not None and not args.message.strip():
        parser.error("Use a nonempty commit message.")
    local = Checkout("Workstation", Path(__file__).resolve().parents[1])
    try:
        with _guest_connection() as guest:
            sync(local, guest, message=args.message, preview=args.preview)
    except (SyncError, OSError, subprocess.TimeoutExpired) as exc:
        print(f"Sync stopped. {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
