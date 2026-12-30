"""Local recovery points and forward-only updates of an EvaOS appliance checkout."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from contextlib import redirect_stdout
from pathlib import Path

from hermes_cli import source_check
from hermes_cli.source_releases import is_eva_origin
from hermes_platform.resolver import resolve_usable_git

_SHA = re.compile("[0-9a-f]{40}")


def _git() -> str:
    git = resolve_usable_git()
    if not git:
        raise ValueError("Git is unavailable.")
    return git


def _local(repo: Path, *args: str) -> str:
    output = source_check._git_stdout(list(args), cwd=repo, timeout=120, git=_git())
    if output is None:
        raise ValueError("Could not verify the local Eva checkout.")
    return output


def clean_head(repo: Path) -> str:
    if _local(repo, "rev-parse", "--show-toplevel") != str(repo.resolve()):
        raise ValueError("Expected the Eva checkout root.")
    for variant in ((), ("--push",)):
        urls = _local(repo, "remote", "get-url", *variant, "--all", "origin").splitlines()
        if len(urls) != 1 or not is_eva_origin(urls[0]):
            raise ValueError("Expected a single AkitaLabsInc/eva origin for fetching and pushing.")
    if _local(repo, "symbolic-ref", "HEAD") != "refs/heads/main" or _local(repo, "status", "--porcelain", "-uall"):
        raise ValueError("Commit or preserve local changes and return to main first.")
    head = _local(repo, "rev-parse", "HEAD")
    if not _SHA.fullmatch(head):
        raise ValueError("Could not identify the installed revision.")
    return head


def checkpoint(repo: Path, home: Path, head: str) -> dict:
    from hermes_cli.backup import create_quick_snapshot

    with redirect_stdout(sys.stderr):
        snapshot = create_quick_snapshot(label="evaos", hermes_home=home)
    if not snapshot:
        raise ValueError("No state snapshot created.")
    manifest = json.loads((home / "state-snapshots" / snapshot / "manifest.json").read_text(encoding="utf-8-sig"))
    required = {name for name in ("config.yaml", ".env", "auth.json", "state.db") if (home / name).exists()}
    if manifest["failed_dbs"] or manifest["oversized_skipped"] or not required <= manifest["files"].keys():
        raise ValueError("State snapshot incomplete. Inspect eva backup before proceeding.")
    ref = "refs/evaos/checkpoints/" + snapshot
    _local(repo, "update-ref", ref, head, "0" * 40)
    if _local(repo, "rev-parse", ref) != head or clean_head(repo) != head:
        raise ValueError("Checkout changed while saving the checkpoint.")
    return {"snapshot": snapshot, "ref": ref, "head": head}


def remote_tip(repo: Path) -> str:
    result = source_check.remote_git_run([_git(), "ls-remote", "origin", "refs/heads/main"], cwd=repo, timeout=60)
    parts = result.stdout.split() if result is not None and not result.returncode else []
    if len(parts) != 2 or not _SHA.fullmatch(parts[0]) or parts[1] != "refs/heads/main":
        raise ValueError("Could not verify the AkitaLabsInc/eva main revision.")
    return parts[0]


def fast_forward(repo: Path, head: str, tip: str) -> bool:
    # Bring in the object for ancestry verification without moving any branch.
    result = source_check.remote_git_run(
        [_git(), "fetch", "--no-tags", "--no-write-fetch-head", "--no-recurse-submodules", "origin", tip],
        cwd=repo, timeout=300)
    return (result is not None and not result.returncode
            and source_check._git_ok(["merge-base", "--is-ancestor", head, tip], cwd=repo, git=_git()))


def apply_update(repo: Path) -> None:
    # The existing updater owns backup, deployment, dependency repair and restart debt.
    command = ["/root/.local/bin/eva", "update", "--channel", "main", "--backup", "--yes", "--no-gateway-restart"]
    try:
        result = subprocess.run(command, cwd=repo, stdin=subprocess.DEVNULL, stdout=sys.stderr,
                                check=False, env=source_check.source_git_env(), timeout=7200)
    except subprocess.TimeoutExpired as exc:
        raise ValueError("Update timed out. Check the running jobs and backup before retrying.") from exc
    if result.returncode:
        raise ValueError("Eva updater failed. Inspect the backup and update log before retrying.")


def update(repo: Path, home: Path, apply: bool) -> dict:
    head = clean_head(repo)
    tip = remote_tip(repo)
    if not apply or head == tip:
        return {"head": head, "target": tip, "action": "none" if head == tip else "verify ancestry before update"}
    if not fast_forward(repo, head, tip):
        raise ValueError("No verified fast-forward. Preserve local commits with eva-netbsd sync.")
    saved = checkpoint(repo, home, head)
    apply_update(repo)
    if clean_head(repo) != tip:
        raise ValueError("Installed revision differs from the planned target. Inspect git status and the checkpoint.")
    return {**saved, "target": tip, "action": "updated", "restart_deferred": True}
