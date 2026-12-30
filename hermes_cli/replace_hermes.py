"""Replace a legacy Hermes source checkout with Eva while preserving user state.

The orchestrator is stdlib-safe at import so it can run under a system Python before the Eva
environment exists. It validates the old checkout fail-closed, stops owned services/processes,
writes a verified private backup of ``HERMES_HOME``, swaps a clean Eva clone into the same path
so launchers/services keep working, runs the installer stages that build the new checkout, and
rolls back the swap and services if any step fails.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone, UTC
from pathlib import Path, PureWindowsPath
from typing import Any

from hermes_cli._startup_fast import project_root_str
from hermes_cli.source_releases import OFFICIAL_REPO_URL as EVA_REPO_URL, is_eva_origin
from hermes_cli.update_lock import HANDOFF_PID_ENV, UpdateLock, checkout_lock_fds

INSTALL_STAGES = ("prerequisites", "venv", "python-deps", "config", "products", "complete")
_BACKUP_DEFAULT_NAME = ".eva-migration-backups"
_JOURNAL_NAME = ".eva-replace-state.json"
_CRITICAL_PATHS = (
    ".env", "config.yaml", "SOUL.md", "auth.json", "memories", "sessions", "skills", "cron",
    "hooks", "plugins", "pairing", "kanban.db", "profiles", "state.db",
)
_BACKUP_EXCLUDED_TOP = ("tools", "installs", "node", "cache", "audio_cache", "image_cache")
_GIT_LOCATION_ENV = (
    "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_COMMON_DIR", "GIT_PREFIX", "GIT_SUPER_PREFIX",
    "GIT_NAMESPACE",
)
_BACKUP_EXCLUDED_MARKERS = (
    ".hermes-update-in-progress", ".hermes-update-in-progress.lock", _JOURNAL_NAME,
    ".disk_reserve", ".backup.lock", ".install_id.lock",
    "models_dev_cache.json", "models_dev_cache.etag",
)
STOP_WAIT_SECONDS = 10.0


class ReplaceError(RuntimeError):
    """A preflight check refused the replacement or a mutation step failed."""


@dataclass
class Completed:
    returncode: int
    stdout: str = ""
    stderr: str = ""


class Runner:
    """Small subprocess seam so tests never execute git, services, or installers."""

    def run(
        self,
        argv: list[str],
        *,
        cwd: str | Path | None = None,
        env: dict[str, str] | None = None,
        pass_fds: tuple[int, ...] = (),
        timeout: float | None = 120,
        input_text: str | None = None,
    ) -> Completed:
        try:
            proc = subprocess.run(
                argv,
                cwd=None if cwd is None else str(cwd),
                env=env,
                pass_fds=pass_fds,
                stdin=subprocess.DEVNULL if input_text is None else None,
                input=input_text,
                text=True,
                capture_output=True,
                timeout=timeout,
                check=False,
            )
            return Completed(proc.returncode, proc.stdout or "", proc.stderr or "")
        except (OSError, subprocess.TimeoutExpired) as exc:
            return Completed(127, "", str(exc))


@dataclass
class ReplaceOptions:
    old_install: Path
    hermes_home: Path
    source: Path | None = None
    repo_url: str | None = None
    branch: str | None = None
    commit: str | None = None
    backup_dir: Path | None = None
    dry_run: bool = False
    yes: bool = False
    force: bool = False
    force_stop: bool = False
    include_desktop: bool = False
    no_start_services: bool = False
    skip_browser: bool = False
    skip_computer_use: bool = False
    verbose: bool = False
    runner: Runner | None = field(default=None, repr=False)
    process_control: Any = field(default=None, repr=False)


def _abs(path: Path | str) -> Path:
    return Path(path).expanduser().resolve()


def _run(
    runner: Runner,
    argv: list[str],
    *,
    cwd: str | Path | None = None,
    env: dict[str, str] | None = None,
    pass_fds: tuple[int, ...] = (),
    timeout: float | None = 120,
    ok_codes: tuple[int, ...] = (0,),
) -> Completed:
    res = runner.run(argv, cwd=cwd, env=env, pass_fds=pass_fds, timeout=timeout)
    if res.returncode not in ok_codes:
        detail = (res.stderr or res.stdout or "").strip()
        raise ReplaceError(f"command failed ({res.returncode}): {shlex.join(argv)}"
                           + (f"\n{detail}" if detail else ""))
    return res


def _git(runner: Runner, *args: str, cwd: Path | str | None = None, ok_codes=(0,)) -> Completed:
    return _run(runner, ["git", *args], cwd=cwd, ok_codes=ok_codes, timeout=120)


def _safe_ref(value: str | None, label: str) -> str | None:
    if value is None:
        return None
    if not value or value.startswith("-") or any(ch.isspace() or ord(ch) < 32 for ch in value):
        raise ReplaceError(f"invalid {label}: {value!r}")
    return value


def _normalize_origin(url: str) -> str:
    raw = url.strip().rstrip("/")
    raw = raw.removesuffix(".git")
    lowered = raw.lower()
    if lowered.startswith("git@") and ":" in lowered:
        lowered = lowered[4:].replace(":", "/", 1)
    elif "://" in lowered:
        scheme, rest = lowered.split("://", 1)
        if scheme in {"ssh", "git", "https", "http"}:
            host, _, path = rest.partition("/")
            if "@" in host:
                host = host.split("@", 1)[1]
            host = host.split(":", 1)[0]
            lowered = f"{host}/{path}" if path else host
    return lowered.rstrip("/")


def _is_eva_origin(url: str) -> bool:
    return _normalize_origin(url) == _normalize_origin(EVA_REPO_URL)


def _is_nous_origin(url: str) -> bool:
    return _normalize_origin(url) == "github.com/nousresearch/hermes-agent"


def _is_local_origin(url: str) -> bool:
    raw = url.strip()
    if raw.startswith(("file://", "/", "./", "../", "~/")):
        return True
    if "://" in raw:
        return False
    if PureWindowsPath(raw).drive:
        return True
    return ":" not in raw and "@" not in raw


def _git_worktree_count(runner: Runner, path: Path) -> int:
    res = _git(runner, "worktree", "list", "--porcelain", cwd=path, ok_codes=(0, 128))
    if res.returncode != 0:
        return 0
    return sum(1 for line in res.stdout.splitlines() if line.startswith("worktree "))


def _require_git_checkout(path: Path, runner: Runner, label: str) -> None:
    if not path.is_dir():
        raise ReplaceError(f"{label} not found: {path}")
    git_marker = path / ".git"
    if git_marker.is_symlink() or not git_marker.is_dir():
        raise ReplaceError(f"{label} is not a standalone git checkout (.git directory required): {path}")
    if _git_worktree_count(runner, path) > 1:
        raise ReplaceError(f"{label} is a linked git worktree; refusing to replace it: {path}")


def _require_clean(runner: Runner, path: Path, label: str, *, force: bool) -> None:
    status = _git(runner, "status", "--porcelain", "--untracked-files=normal", cwd=path)
    if status.stdout.strip():
        if not force:
            raise ReplaceError(
                f"{label} has uncommitted or untracked changes: {path}\n"
                "Save your changes first or install Eva in a separate checkout."
            )
    stash = _git(runner, "stash", "list", cwd=path, ok_codes=(0, 128))
    if stash.stdout.strip() and not force:
        raise ReplaceError(f"{label} has stashed changes: {path}. Save your work before migrating.")


def _validate_old_install(old_root: Path, home: Path, runner: Runner, *, force: bool) -> dict[str, str]:
    if old_root == home or home.is_relative_to(old_root):
        raise ReplaceError("the old install cannot be the home directory or contain it")
    _require_git_checkout(old_root, runner, "old installation")
    head = _git(runner, "rev-parse", "HEAD", cwd=old_root).stdout.strip()
    if not head:
        raise ReplaceError(f"could not resolve HEAD of old installation: {old_root}")
    origin_res = _git(runner, "config", "--get", "remote.origin.url", cwd=old_root, ok_codes=(0, 1))
    origin = origin_res.stdout.strip()
    if origin_res.returncode != 0 or not origin:
        raise ReplaceError(f"old installation has no origin remote: {old_root}")
    if _is_eva_origin(origin) and not force:
        raise ReplaceError("This checkout already uses Eva. Run 'eva update --check' instead.")
    _require_clean(runner, old_root, "old installation", force=force)
    if not (_is_eva_origin(origin) or _is_nous_origin(origin) or _is_local_origin(origin)):
        if not force:
            raise ReplaceError(
                f"old installation origin is not Eva, legacy Hermes, or local: {origin}\n"
                "Pass --force to replace it anyway."
            )
    refs = _git(
        runner, "for-each-ref", "--format=%(refname)", "refs/remotes/origin/", cwd=old_root,
    ).stdout.split()
    reachable = False
    if refs:
        for ref in refs:
            if _git(runner, "merge-base", "--is-ancestor", head, ref, cwd=old_root, ok_codes=(0, 1)).returncode == 0:
                reachable = True
                break
    if not reachable and not force:
        raise ReplaceError(
            f"old installation HEAD {head[:12]} is not reachable from any origin ref; fetch origin first or pass --force."
        )
    return {"head": head, "origin": origin}


def _resolve_local_commit(source: Path, branch: str | None, commit: str | None, runner: Runner) -> str:
    revision = commit or branch or "HEAD"
    res = _git(runner, "rev-parse", "--verify", f"{revision}^{{commit}}", cwd=source, ok_codes=(0, 128))
    if res.returncode != 0 or not res.stdout.strip():
        raise ReplaceError(f"cannot resolve {revision} in source checkout {source}")
    return res.stdout.strip()


def _validate_source(source: Path, branch: str | None, commit: str | None, runner: Runner, *, force: bool) -> dict[str, str | None]:
    _safe_ref(branch, "branch")
    _safe_ref(commit, "commit")
    _require_git_checkout(source, runner, "Eva source")
    _require_clean(runner, source, "Eva source", force=force)
    resolved = _resolve_local_commit(source, branch, commit, runner)
    return {"path": str(source), "commit": resolved}


def _validate_remote(repo_url: str, branch: str | None, commit: str | None) -> dict[str, str | None]:
    _safe_ref(branch, "branch")
    _safe_ref(commit, "commit")
    if not is_eva_origin(repo_url.strip()):
        raise ReplaceError(f"Remote replacement requires {EVA_REPO_URL}")
    return {"repo_url": repo_url.strip(), "branch": branch, "commit": commit}


def _privileged_prefix(runner: Runner) -> list[str]:
    if hasattr(os, "geteuid") and os.geteuid() == 0:
        return []
    probe = runner.run(["sudo", "-n", "true"], timeout=10)
    return ["sudo", "-n"] if probe.returncode == 0 else []


def _probe_ok(runner: Runner, argv: list[str], *, timeout: float = 30) -> bool:
    return runner.run(argv, timeout=timeout).returncode == 0


def _rcd_path(svc: dict[str, Any]) -> str:
    return svc.get("path") or f"/etc/rc.d/{svc['identifier']}"


def _is_active_service(kind: str, svc: dict[str, Any], runner: Runner) -> bool:
    ident = svc["identifier"]
    if kind == "systemd_user":
        return _probe_ok(runner, ["systemctl", "--user", "is-active", ident])
    if kind == "systemd_system":
        return _probe_ok(runner, ["systemctl", "is-active", ident])
    if kind in ("launchd_gateway", "launchd_dashboard"):
        return _probe_ok(runner, ["launchctl", "list", ident])
    if kind == "windows_task":
        return _probe_ok(runner, ["schtasks", "/Query", "/TN", ident])
    if kind == "rcd":
        return _probe_ok(runner, [_rcd_path(svc), "onestatus"])
    return False


def _snapshot_bytes(path: str | None) -> bytes | None:
    if not path:
        return None
    try:
        return Path(path).read_bytes()
    except OSError:
        return None


def _snapshot_mode(path: str | None) -> int | None:
    try:
        return os.stat(path).st_mode & 0o7777 if path else None
    except OSError:
        return None


def _update_marker(home: Path) -> Path:
    root = home.parent.parent if home.parent.name == "profiles" else home
    return root / ".hermes-update-in-progress"


def _discover_rcd_services(
    old_root: Path, home: Path, runner: Runner, *, rcd_dir: Path = Path("/etc/rc.d"),
) -> list[dict[str, Any]]:
    if not rcd_dir.is_dir():
        return []
    related = ("eva_", "hermes_")
    found: list[dict[str, Any]] = []
    try:
        entries = sorted(rcd_dir.iterdir())
    except OSError:
        return []
    for path in entries:
        if path.is_symlink() or not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        if not path.name.startswith(related) or not any(
            _references_root(text, str(path)) for path in (old_root, home)
        ):
            continue
        svc = {
            "kind": "rcd", "identifier": path.name, "path": str(path), "profile": "default",
            "active": False, "enabled": True, "snapshot": _snapshot_bytes(str(path)),
            "mode": _snapshot_mode(str(path)),
        }
        svc["active"] = _is_active_service("rcd", svc, runner)
        found.append(svc)
    return found


def discover_services(old_root: Path, home: Path, runner: Runner) -> tuple[list[dict[str, Any]], bool]:
    plat = sys.platform
    services: list[dict[str, Any]] = []
    foreign = False
    if plat.startswith("netbsd") or plat.startswith("freebsd") or plat.startswith("openbsd"):
        return _discover_rcd_services(old_root, home, runner), False
    if plat in ("linux", "darwin", "win32"):
        from hermes_cli.bundle_migration.services import discover_source_services_with_foreign

        refs, foreign = discover_source_services_with_foreign(old_root, home, platform=plat)
        for ref in refs:
            svc = {
                "kind": ref.kind, "identifier": ref.identifier, "path": ref.path,
                "profile": ref.profile, "active": False, "enabled": bool(ref.enabled),
                "snapshot": _snapshot_bytes(ref.path), "mode": _snapshot_mode(ref.path),
            }
            svc["active"] = _is_active_service(ref.kind, svc, runner)
            services.append(svc)
    return services, foreign


def _stop_service(svc: dict[str, Any], runner: Runner, *, force: bool) -> None:
    kind = svc["kind"]
    ident = svc["identifier"]
    if kind == "systemd_user":
        cmd = ["systemctl", "--user", "stop", ident]
    elif kind == "systemd_system":
        cmd = [*_privileged_prefix(runner), "systemctl", "stop", ident]
    elif kind in ("launchd_gateway", "launchd_dashboard"):
        cmd = ["launchctl", "remove", ident]
    elif kind == "windows_task":
        cmd = ["schtasks", "/End", "/TN", ident]
    elif kind == "rcd":
        cmd = [*_privileged_prefix(runner), _rcd_path(svc), "stop"]
    else:
        return
    res = runner.run(cmd, timeout=60)
    if res.returncode != 0 and svc.get("active"):
        if kind == "windows_task" or force:
            return
        detail = (res.stderr or res.stdout or "").strip()
        raise ReplaceError(f"could not stop service {ident}: {detail or res.returncode}")


def _start_service(svc: dict[str, Any], runner: Runner) -> None:
    kind = svc["kind"]
    ident = svc["identifier"]
    if kind == "systemd_user":
        cmd = ["systemctl", "--user", "start", ident]
    elif kind == "systemd_system":
        cmd = [*_privileged_prefix(runner), "systemctl", "start", ident]
    elif kind in ("launchd_gateway", "launchd_dashboard"):
        plist = svc.get("path")
        getuid = getattr(os, "getuid", None)
        if not plist or getuid is None:
            return
        cmd = ["launchctl", "bootstrap", f"gui/{getuid()}", plist]
    elif kind == "windows_task":
        cmd = ["schtasks", "/Run", "/TN", ident]
    elif kind == "rcd":
        cmd = [*_privileged_prefix(runner), _rcd_path(svc), "start"]
    else:
        return
    res = runner.run(cmd, timeout=60)
    if res.returncode != 0:
        detail = (res.stderr or res.stdout or "").strip()
        raise ReplaceError(f"could not start service {ident}: {detail or res.returncode}")


class ProcessControl:
    """Seam over signaling/scanning so tests can exercise process handling safely."""

    def signal(self, pid: int, sig: int) -> None:
        os.kill(pid, sig)

    def sleep(self, seconds: float) -> None:
        time.sleep(seconds)

    def monotonic(self) -> float:
        return time.monotonic()


def _ancestor_pids() -> set[int]:
    try:
        import psutil  # type: ignore

        pids: set[int] = set()
        p = psutil.Process()
        while p is not None:
            pids.add(p.pid)
            p = p.parent()
        return pids
    except Exception:
        return {os.getpid()}


def _references_root(text: str, root: str) -> bool:
    pattern = r"(?<![A-Za-z0-9_./-])" + re.escape(root) + r"(?![A-Za-z0-9_-])"
    return re.search(pattern, text) is not None


def _gateway_process(command: str) -> bool:
    # A standalone migration may have only the Python standard library. In that case
    # the service manager can still stop owned units. Leave manual processes alone.
    try:
        from gateway.status import looks_like_gateway_command_line
    except ImportError:
        return False
    return looks_like_gateway_command_line(command)


def find_old_root_processes(old_root: Path, runner: Runner) -> list[dict[str, Any]]:
    # NetBSD treats a comma after '=' as header text. Separate flags also preserve long paths.
    ps = runner.run(["ps", "-axww", "-o", "pid=", "-o", "ppid=", "-o", "command="], timeout=30)
    if ps.returncode != 0 or not ps.stdout.strip():
        raise ReplaceError("Cannot check for processes using the old installation. Check ps and try again.")
    ignored = _ancestor_pids()
    rows: list[tuple[int, int, str]] = []
    for line in ps.stdout.splitlines():
        parts = line.strip().split(None, 2)
        if len(parts) < 3:
            continue
        try:
            pid, ppid = int(parts[0]), int(parts[1])
        except ValueError:
            continue
        rows.append((pid, ppid, parts[2]))
    if not rows:
        raise ReplaceError("Cannot check for old installation processes. The process table has no usable rows.")
    parent = {pid: ppid for pid, ppid, _ in rows}
    ppid = os.getppid()
    while ppid and ppid not in ignored:
        ignored.add(ppid)
        ppid = parent.get(ppid, 0)
    root = str(old_root)
    found: list[dict[str, Any]] = []
    for pid, _ppid, command in rows:
        if pid in ignored:
            continue
        try:
            tokens = shlex.split(command)
        except ValueError:
            tokens = command.split()
        if not any(tok == root or tok.startswith(root + os.sep) or tok.startswith(f"cwd:{root}")
                   for tok in tokens) and not _references_root(command, root):
            continue
        kind = "gateway" if _gateway_process(command) else "other"
        found.append({"pid": pid, "command": command, "kind": kind})
    return found


def _stop_processes(
    processes: list[dict[str, Any]], *, force_stop: bool, runner: Runner, control: ProcessControl,
) -> None:
    if not processes:
        return
    blocked = [p for p in processes if p["kind"] != "gateway" and not force_stop]
    if blocked:
        listing = "\n".join(f"  pid {p['pid']}: {p['command']}" for p in blocked)
        raise ReplaceError(
            "processes from the old install are still running (stop them first, or pass --force-stop):\n"
            + listing
        )
    for proc in processes:
        control.signal(proc["pid"], signal.SIGTERM)
    deadline = control.monotonic() + STOP_WAIT_SECONDS
    remaining = [p["pid"] for p in processes]
    while remaining and control.monotonic() < deadline:
        alive = []
        for pid in remaining:
            probe = runner.run(["ps", "-p", str(pid), "-o", "pid="], timeout=10)
            if probe.returncode == 0 and probe.stdout.strip():
                alive.append(pid)
        remaining = alive
        if remaining:
            control.sleep(0.2)
    if remaining and force_stop:
        for pid in remaining:
            control.signal(pid, getattr(signal, "SIGKILL", signal.SIGTERM))
        control.sleep(0.2)
    elif remaining:
        raise ReplaceError(f"could not stop old-install processes: {remaining}")


def _iter_backup_entries(top: Path, excluded_prefixes: list[Path], excluded_top: set[str], excluded_names: set[str]):
    def walk(directory: Path, rel_dir: Path):
        try:
            entries = sorted(os.scandir(directory), key=lambda e: e.name)
        except OSError as exc:
            raise ReplaceError(f"cannot read {directory}: {exc}") from exc
        for entry in entries:
            path = Path(entry.path)
            rel = rel_dir / entry.name if str(rel_dir) != "." else Path(entry.name)
            if entry.name in excluded_names:
                continue
            if any(path == prefix or path.is_relative_to(prefix) for prefix in excluded_prefixes):
                continue
            if str(rel_dir) == "." and entry.name in excluded_top:
                continue
            if entry.is_symlink():
                yield rel, path, "symlink"
            elif entry.is_dir(follow_symlinks=False):
                yield rel, path, "dir"
                yield from walk(path, rel)
            elif entry.is_file(follow_symlinks=False):
                yield rel, path, "file"
            else:
                continue
    yield from walk(top, Path("."))


def _critical_existing(home: Path) -> list[str]:
    return [rel for rel in _CRITICAL_PATHS if os.path.lexists(home / rel)]


def _write_json_0600(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def _create_backup(
    *,
    home: Path,
    old_root: Path,
    backup_dir: Path,
    stage: Path,
    quarantine: Path,
    runner: Runner,
    old_commit: str,
    new_commit: str | None,
    services: list[dict[str, Any]],
    version: str,
) -> dict[str, Any]:
    backup_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    token = os.urandom(4).hex()
    archive = backup_dir / f"eva-replace-{home.name}-{stamp}-{token}.tar.gz"
    manifest_path = backup_dir / f"eva-replace-{home.name}-{stamp}-{token}.manifest.json"
    service_dir = backup_dir / f"eva-replace-{home.name}-{stamp}-{token}.services"
    existing_critical = _critical_existing(home)
    excluded_prefixes = [p for p in (old_root, backup_dir, stage, quarantine) if p.is_relative_to(home)]
    excluded_top = set(_BACKUP_EXCLUDED_TOP)
    if sys.platform == "win32":
        excluded_top.add("git")
    excluded_names = set(_BACKUP_EXCLUDED_MARKERS)
    members: list[str] = []
    file_count = 0
    try:
        fd = os.open(archive, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as raw, tarfile.open(fileobj=raw, mode="w:gz") as tar:
            for rel, path, kind in _iter_backup_entries(home, excluded_prefixes, excluded_top, excluded_names):
                arcname = str(rel).replace(os.sep, "/")
                try:
                    tar.add(path, arcname=arcname, recursive=False)
                except OSError as exc:
                    raise ReplaceError(f"failed to archive {path}: {exc}") from exc
                members.append(arcname)
                if kind == "file":
                    file_count += 1
        with tarfile.open(archive, "r:gz") as check:
            names = check.getnames()
        if len(names) != len(members) or set(names) != set(members):
            raise ReplaceError("backup archive verification failed: member list mismatch")
        for rel in existing_critical:
            if rel not in names:
                raise ReplaceError(f"backup archive verification failed: missing critical path {rel}")
        digest = hashlib.sha256()
        with archive.open("rb") as fh:
            for chunk in iter(lambda: fh.read(1024 * 1024), b""):
                digest.update(chunk)
        service_snapshots: list[dict[str, Any]] = []
        if services:
            service_dir.mkdir(parents=True, exist_ok=True)
            os.chmod(service_dir, 0o700)
            for svc in services:
                snap = svc.get("snapshot")
                if snap is None:
                    continue
                target = service_dir / svc["identifier"].replace("/", "_")
                target.write_bytes(snap)
                os.chmod(target, 0o600)
                service_snapshots.append({
                    "kind": svc["kind"], "identifier": svc["identifier"], "path": svc.get("path"),
                    "snapshot_file": target.name, "sha256": hashlib.sha256(snap).hexdigest(),
                })
        manifest = {
            "schema": 1,
            "created_at": datetime.now(UTC).isoformat(),
            "hermes_home": str(home),
            "old_install": str(old_root),
            "previous_checkout": str(quarantine),
            "old_commit": old_commit,
            "new_commit": new_commit,
            "version": version,
            "archive": archive.name,
            "sha256": digest.hexdigest(),
            "bytes": archive.stat().st_size,
            "member_count": len(names),
            "file_count": file_count,
            "critical_paths": existing_critical,
            "excluded": {
                "top_directories": sorted(excluded_top),
                "names": sorted(excluded_names),
                "prefixes": [str(p) for p in excluded_prefixes],
            },
            "services": [
                {k: v for k, v in svc.items() if k != "snapshot"} for svc in services
            ],
            "service_snapshots": service_snapshots,
        }
        _write_json_0600(manifest_path, manifest)
        return {"archive": archive, "manifest": manifest_path, "services_dir": service_dir,
                "manifest_data": manifest, "critical": existing_critical}
    except BaseException:
        for leftover in (archive, manifest_path):
            try:
                leftover.unlink(missing_ok=True)
            except OSError:
                pass
        if service_dir.exists():
            shutil.rmtree(service_dir, ignore_errors=True)
        raise


def _validate_swap_paths(old_root: Path, home: Path) -> None:
    if old_root == Path(old_root.anchor) or not old_root.is_dir():
        raise ReplaceError(f"invalid old installation path: {old_root}")
    if old_root == home or home.is_relative_to(old_root):
        raise ReplaceError("old installation cannot equal or contain HERMES_HOME")


def _stage_clone(
    *,
    old_root: Path,
    source: Path | None,
    repo_url: str | None,
    branch: str | None,
    commit: str | None,
    stage: Path,
    runner: Runner,
) -> str:
    if stage.exists():
        raise ReplaceError(f"staging path already exists: {stage}")
    if repo_url:
        _validate_remote(repo_url, branch, commit)
        effective = _git(runner, "ls-remote", "--get-url", repo_url).stdout.strip()
        if not is_eva_origin(effective):
            raise ReplaceError(f"Git must resolve the Eva source to {EVA_REPO_URL}")
        argv = ["git", "clone", "--no-hardlinks"]
        if branch:
            argv.extend(["--branch", branch])
        argv.extend([repo_url, str(stage)])
    else:
        assert source is not None
        argv = ["git", "clone", "--no-hardlinks", "--no-checkout", str(source), str(stage)]
    try:
        _git(runner, *argv[1:])
        if source is not None:
            resolved = _resolve_local_commit(source, branch, commit, runner)
            main = _git(runner, "-C", str(stage), "rev-parse", "--verify", "refs/remotes/origin/main",
                        ok_codes=(0, 128))
            if main.returncode == 0 and main.stdout.strip() == resolved and branch in (None, "main"):
                _git(runner, "-C", str(stage), "checkout", "-B", "main", "--track", "origin/main")
            else:
                _git(runner, "-C", str(stage), "checkout", "--detach", resolved)
        elif commit:
            _git(runner, "-C", str(stage), "checkout", "--detach", commit)
        head = _git(runner, "-C", str(stage), "rev-parse", "HEAD").stdout.strip()
        if not head:
            raise ReplaceError("staged Eva checkout has no HEAD commit")
        origin_res = _git(runner, "-C", str(stage), "config", "--get", "remote.origin.url", ok_codes=(0, 1))
        origin = origin_res.stdout.strip()
        if source is not None and (not origin or _is_local_origin(origin) or _is_nous_origin(origin)):
            _git(runner, "-C", str(stage), "remote", "set-url", "origin", EVA_REPO_URL)
        effective = _git(runner, "-C", str(stage), "remote", "get-url", "origin").stdout.strip()
        if not is_eva_origin(effective):
            raise ReplaceError(f"Git must resolve the installed Eva origin to {EVA_REPO_URL}")
        _require_clean(runner, stage, "staged Eva checkout", force=False)
        return head
    except BaseException:
        shutil.rmtree(stage, ignore_errors=True)
        raise


def _installer_command(
    checkout: Path, stage: str, home: Path, opts: ReplaceOptions,
) -> list[str]:
    if sys.platform == "win32":
        cmd = [
            "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
            str(checkout / "scripts" / "install.ps1"), "-Stage", stage,
            "-Dir", str(checkout), "-HermesHome", str(home), "-NonInteractive",
        ]
        if opts.include_desktop:
            cmd.append("-IncludeDesktop")
        if opts.skip_browser:
            cmd.append("-SkipBrowser")
        if opts.skip_computer_use:
            cmd.append("-SkipComputerUse")
        return cmd
    script = checkout / "scripts" / "install.sh"
    if not script.is_file():
        raise ReplaceError(f"installer script missing from new checkout: {script}")
    cmd = [
        "bash", str(script), "--stage", stage, "--dir", str(checkout),
        "--hermes-home", str(home), "--non-interactive",
    ]
    if opts.include_desktop:
        cmd.append("--include-desktop")
    if opts.skip_browser:
        cmd.append("--skip-browser")
    if opts.skip_computer_use:
        cmd.append("--skip-computer-use")
    return cmd


def _installer_env(home: Path) -> dict[str, str]:
    env = dict(os.environ)
    for name in _GIT_LOCATION_ENV:
        env.pop(name, None)
    for name in ("HERMES_PROFILE", "HERMES_INSTALL_CHANNEL", "HERMES_REPO_URL", "HERMES_INSTALL_DIR", "EVA_HOME"):
        env.pop(name, None)
    env["HERMES_HOME"] = str(home)
    env[HANDOFF_PID_ENV] = str(os.getpid())
    return env


def _verify_installed(
    *,
    checkout: Path,
    home: Path,
    expected_commit: str,
    critical_before: list[str],
    runner: Runner,
) -> None:
    head = _git(runner, "-C", str(checkout), "rev-parse", "HEAD").stdout.strip()
    if head != expected_commit:
        raise ReplaceError(f"installed checkout commit mismatch: expected {expected_commit}, got {head}")
    launchers = [checkout / ".hermes" / "bin" / name for name in ("eva", "eva.exe", "eva.cmd")]
    if not any(p.exists() for p in launchers):
        raise ReplaceError("installed checkout has no Eva launcher")
    if not (checkout / ".hermes-bootstrap-complete").exists():
        raise ReplaceError("installer did not write .hermes-bootstrap-complete")
    missing = [rel for rel in critical_before if not os.path.lexists(home / rel)]
    if missing:
        raise ReplaceError("user state missing after install: " + ", ".join(missing))


def _read_version(checkout: Path, runner: Runner) -> str:
    pyproject = checkout / "pyproject.toml"
    try:
        text = pyproject.read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return "unknown"
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("version") and "=" in stripped:
            return stripped.split("=", 1)[1].strip().strip("\"'")
    return "unknown"


def _write_journal(journal: Path, payload: dict[str, Any]) -> None:
    _write_json_0600(journal, payload)


def _print_plan(opts: ReplaceOptions, plan: dict[str, Any]) -> None:
    print("Eva replacement plan")
    print(f"  old install : {opts.old_install} ({plan['old']['head'][:12]})")
    print(f"  hermes home : {opts.hermes_home}")
    source = plan.get("source") or {}
    if source.get("repo_url"):
        print(f"  new source  : {source['repo_url']} (branch={source.get('branch') or 'default'})")
    else:
        print(f"  new source  : {source.get('path')} ({str(source.get('commit') or '')[:12]})")
    print(f"  backup dir  : {plan['backup_dir']}")
    svc = plan.get("services") or []
    print(f"  services    : {len(svc)}" + ("" if not svc else " (" + ", ".join(
        f"{s['identifier']}:{'active' if s['active'] else 'inactive'}" for s in svc) + ")"))
    procs = plan.get("processes") or []
    print(f"  processes   : {len(procs)} still running from old checkout")
    print("  rollback    : keep the original Git checkout alongside the new one")
    print(f"  installer   : stages {', '.join(INSTALL_STAGES)}")
    print(f"  user state  : backed up to {plan['backup_dir']} then preserved in place")


def prepare_replacement(opts: ReplaceOptions) -> dict[str, Any]:
    runner = opts.runner or Runner()
    raw_old = Path(opts.old_install).expanduser()
    if raw_old.is_symlink():
        raise ReplaceError(f"old installation path must not be a symlink: {raw_old}")
    old_root = raw_old.resolve()
    home = _abs(opts.hermes_home)
    if not home.is_dir():
        raise ReplaceError(f"HERMES_HOME not found: {home}")
    _validate_swap_paths(old_root, home)
    if home == Path(home.anchor) or not _critical_existing(home):
        raise ReplaceError(f"No recognizable Hermes data root at {home}. Check 'hermes -p default config path'.")
    if opts.source is not None and opts.repo_url is not None:
        raise ReplaceError("--source and --repo-url are mutually exclusive")
    if opts.source is not None:
        source = _abs(opts.source)
    else:
        source = None
    old_info = _validate_old_install(old_root, home, runner, force=opts.force)
    backup_dir = _abs(opts.backup_dir) if opts.backup_dir else (home.parent / _BACKUP_DEFAULT_NAME)
    if home.is_relative_to(backup_dir) or backup_dir.is_relative_to(home):
        raise ReplaceError("choose a dedicated backup directory outside the data root")
    if backup_dir == old_root or backup_dir.is_relative_to(old_root):
        raise ReplaceError("backup directory cannot be inside the old installation")
    journal = home / _JOURNAL_NAME
    if journal.exists():
        raise ReplaceError(f"unfinished replacement journal exists: {journal}. Recover or remove it after checking paths.")
    if opts.repo_url:
        source_info: dict[str, Any] = _validate_remote(opts.repo_url, opts.branch, opts.commit)
    elif source is not None:
        source_info = _validate_source(source, opts.branch, opts.commit, runner, force=opts.force)
    else:
        raise ReplaceError("no Eva source checkout given; pass --source or --repo-url")
    services, foreign = discover_services(old_root, home, runner)
    if foreign:
        raise ReplaceError("A service uses this checkout with another data directory. Migrate it separately.")
    processes = find_old_root_processes(old_root, runner)
    return {
        "old_root": old_root, "home": home, "source": source_info, "old": old_info,
        "backup_dir": backup_dir, "journal": journal, "services": services,
        "foreign_services": foreign, "processes": processes, "runner": runner,
        "checkout": old_root,
    }


def _restore_service_snapshots(services: list[dict[str, Any]]) -> None:
    for svc in services:
        path = svc.get("path")
        snap = svc.get("snapshot")
        if not path or snap is None:
            continue
        try:
            target = Path(path)
            if not (target.exists() and target.read_bytes() == snap):
                target.write_bytes(snap)
            mode = svc.get("mode")
            if mode is not None and target.exists() and (target.stat().st_mode & 0o7777) != mode:
                os.chmod(target, mode)
        except OSError as exc:
            print(f"warning: could not restore service definition {path}: {exc}", file=sys.stderr)


def _restart_services(services: list[dict[str, Any]], runner: Runner, *, only_active: bool = True) -> None:
    for svc in services:
        if only_active and not svc.get("active"):
            continue
        _start_service(svc, runner)


def _check_plan_before_stop(opts: ReplaceOptions, plan: dict[str, Any]) -> None:
    # A prompt or a long clone can leave the service snapshots and checkout out of date.
    root, home, runner = plan["old_root"], plan["home"], plan["runner"]
    if root.is_symlink() or _validate_old_install(root, home, runner, force=opts.force) != plan["old"]:
        raise ReplaceError("The old checkout changed. Preview the migration again.")
    services, foreign = discover_services(root, home, runner)
    if foreign or services != plan["services"]:
        raise ReplaceError("The services changed. Preview the migration again.")


def execute_replacement(opts: ReplaceOptions, plan: dict[str, Any]) -> dict[str, Any]:
    if opts.dry_run:
        raise ReplaceError("a dry-run plan cannot be executed")
    runner: Runner = plan["runner"]
    old_root: Path = plan["old_root"]
    home: Path = plan["home"]
    backup_dir: Path = plan["backup_dir"]
    journal: Path = plan["journal"]
    services: list[dict[str, Any]] = plan["services"]
    source_info: dict[str, Any] = plan["source"]
    token = os.urandom(4).hex()
    stage = old_root.parent / f".{old_root.name}.eva-stage-{token}"
    quarantine = old_root.parent / f".{old_root.name}.before-eva-{token}"
    failed = old_root.parent / f".{old_root.name}.eva-failed-{token}"
    lock = UpdateLock(path=_update_marker(home), install_root=old_root)
    if not lock.acquire():
        holder = getattr(lock, "holder", None)
        raise ReplaceError(f"another update holds the lock (holder={holder})")
    state: dict[str, Any] = {
        "old_root": str(old_root), "stage": str(stage), "quarantine": str(quarantine),
        "backup_dir": str(backup_dir), "phase": "locking",
    }
    swapped = False
    stopped = False
    backup_info: dict[str, Any] | None = None
    if journal.exists():
        lock.release()
        raise ReplaceError(f"unfinished replacement journal exists: {journal}")
    try:
        source = _abs(opts.source) if opts.source is not None else None
        state["phase"] = "staging"
        _write_journal(journal, state)
        staged_commit = _stage_clone(
            old_root=old_root, source=source, repo_url=source_info.get("repo_url"),
            branch=source_info.get("branch"), commit=source_info.get("commit"),
            stage=stage, runner=runner,
        )
        _check_plan_before_stop(opts, plan)
        state["new_commit"] = staged_commit
        state["phase"] = "stopping_services"
        _write_journal(journal, state)
        stopped = True
        for svc in services:
            _stop_service(svc, runner, force=False)
        survivors = find_old_root_processes(old_root, runner)
        control = ProcessControl()
        if opts.process_control is not None:
            control = opts.process_control
        _stop_processes(survivors, force_stop=opts.force_stop, runner=runner, control=control)
        state["phase"] = "backing_up"
        _write_journal(journal, state)
        version = _read_version(old_root, runner)
        backup_info = _create_backup(
            home=home, old_root=old_root, backup_dir=backup_dir, stage=stage,
            quarantine=quarantine, runner=runner, old_commit=plan["old"]["head"],
            new_commit=staged_commit, services=services, version=version,
        )
        state["backup"] = str(backup_info["archive"])
        state["manifest"] = str(backup_info["manifest"])
        state["phase"] = "swapping"
        _write_journal(journal, state)
        os.rename(old_root, quarantine)
        try:
            os.rename(stage, old_root)
        except OSError:
            os.rename(quarantine, old_root)
            raise
        swapped = True
        if sys.platform != "win32" and not lock.switch_checkout(old_root):
            holder = getattr(lock, "holder", None)
            raise ReplaceError(f"could not lock the new checkout after swap (holder={holder})")
        state["phase"] = "swapped"
        _write_journal(journal, state)
        state["phase"] = "installing"
        _write_journal(journal, state)
        env = _installer_env(home)
        fds = checkout_lock_fds(old_root) if sys.platform != "win32" else ()
        for install_stage in INSTALL_STAGES:
            cmd = _installer_command(old_root, install_stage, home, opts)
            if opts.verbose:
                print(f"→ {install_stage}")
            res = runner.run(cmd, env=env, pass_fds=fds, timeout=None)
            if res.returncode != 0:
                output = (res.stdout or "") + (res.stderr or "")
                raise ReplaceError(
                    f"installer stage {install_stage!r} failed (exit {res.returncode})"
                    + (f"\n{output.strip()}" if output.strip() else "")
                )
        state["phase"] = "verifying"
        _write_journal(journal, state)
        _verify_installed(
            checkout=old_root, home=home, expected_commit=staged_commit,
            critical_before=backup_info["critical"], runner=runner,
        )
        state["phase"] = "starting_services"
        _write_journal(journal, state)
        if not opts.no_start_services:
            _restart_services(services, runner)
        state["phase"] = "cleaning_up"
        _write_journal(journal, state)
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
        journal.unlink(missing_ok=True)
        return {
            "ok": True, "previous_checkout": str(quarantine), "old_install": str(old_root), "hermes_home": str(home),
            "old_commit": plan["old"]["head"], "new_commit": staged_commit,
            "backup": str(backup_info["archive"]), "manifest": str(backup_info["manifest"]),
            "services": [s["identifier"] for s in services],
            "services_started": 0 if opts.no_start_services else sum(1 for s in services if s.get("active")),
        }
    except BaseException:
        _rollback(
            opts=opts, plan=plan, state=state, journal=journal, stage=stage,
            quarantine=quarantine, failed=failed, swapped=swapped, stopped=stopped,
            runner=runner, backup_info=backup_info,
        )
        raise
    finally:
        lock.release()


def _rollback(
    *,
    opts: ReplaceOptions,
    plan: dict[str, Any],
    state: dict[str, Any],
    journal: Path,
    stage: Path,
    quarantine: Path,
    failed: Path,
    swapped: bool,
    stopped: bool,
    runner: Runner,
    backup_info: dict[str, Any] | None,
) -> None:
    old_root: Path = plan["old_root"]
    services: list[dict[str, Any]] = plan["services"]
    try:
        if stopped:
            for svc in services:
                try:
                    _stop_service(svc, runner, force=True)
                except Exception:
                    pass
        if swapped:
            if old_root.exists():
                if failed.exists():
                    shutil.rmtree(failed, ignore_errors=True)
                os.rename(old_root, failed)
            if quarantine.exists():
                os.rename(quarantine, old_root)
        if stage.exists():
            shutil.rmtree(stage, ignore_errors=True)
        if failed.exists():
            shutil.rmtree(failed, ignore_errors=True)
        if stopped:
            _restore_service_snapshots(services)
            for svc in services:
                if svc.get("active"):
                    try:
                        _start_service(svc, runner)
                    except Exception as exc:
                        print(f"warning: could not restart service {svc['identifier']}: {exc}", file=sys.stderr)
        journal.unlink(missing_ok=True)
        backup = state.get("backup") or "none"
        print(f"Rolled back replacement; old checkout restored at {old_root}. Backup: {backup}", file=sys.stderr)
    except Exception as exc:
        print(f"CRITICAL: rollback failed: {exc}. Journal kept at {journal}", file=sys.stderr)


def _confirm(opts: ReplaceOptions) -> bool:
    if opts.yes:
        return True
    if not sys.stdin.isatty():
        raise ReplaceError("no terminal for confirmation; re-run with --yes (or use --dry-run to preview)")
    answer = input("Replace the old checkout with Eva? [y/N] ").strip().lower()
    return answer in ("y", "yes")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="replace-hermes-with-eva",
        description="Replace a legacy Hermes source checkout with Eva, preserving settings, "
                    "memories, souls, bots, sessions, and other user state.",
    )
    parser.add_argument("--old-install", type=Path, help="old Hermes checkout (default: <HERMES_HOME>/hermes-agent)")
    parser.add_argument("--hermes-home", type=Path, default=Path(os.environ.get("HERMES_HOME") or (Path.home() / ".hermes")))
    parser.add_argument("--source", type=Path, help="local Eva checkout to install (default: this checkout)")
    parser.add_argument("--repo-url", help=f"clone {EVA_REPO_URL} (default uses the local checkout)")
    parser.add_argument("--branch", help="branch to install from")
    parser.add_argument("--commit", help="commit to install from")
    parser.add_argument("--backup-dir", type=Path, help="backup directory (default: sibling .eva-migration-backups)")
    parser.add_argument("--dry-run", action="store_true", help="validate and print the plan without changing anything")
    parser.add_argument("--yes", action="store_true", help="skip interactive confirmation")
    parser.add_argument("--force", action="store_true", help="allow discarding local code changes and nonstandard origins/commits")
    parser.add_argument("--force-stop", action="store_true", help="stop non-gateway processes from the old checkout")
    parser.add_argument("--include-desktop", action="store_true")
    parser.add_argument("--no-start-services", action="store_true")
    parser.add_argument("--skip-browser", action="store_true")
    parser.add_argument("--skip-computer-use", action="store_true")
    parser.add_argument("--verbose", action="store_true")
    return parser


def options_from_args(args: argparse.Namespace) -> ReplaceOptions:
    home = _abs(args.hermes_home)
    old = args.old_install.expanduser() if args.old_install else home / "hermes-agent"
    if args.source is not None:
        source = _abs(args.source)
    elif args.repo_url is None:
        source = Path(project_root_str())
    else:
        source = None
    return ReplaceOptions(
        old_install=old, hermes_home=home, source=source, repo_url=args.repo_url,
        branch=args.branch, commit=args.commit, backup_dir=args.backup_dir,
        dry_run=args.dry_run, yes=args.yes, force=args.force, force_stop=args.force_stop,
        include_desktop=args.include_desktop, no_start_services=args.no_start_services,
        skip_browser=args.skip_browser, skip_computer_use=args.skip_computer_use,
        verbose=args.verbose,
    )


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    opts = options_from_args(args)
    try:
        plan = prepare_replacement(opts)
        _print_plan(opts, plan)
        if opts.dry_run:
            print("Dry run only: nothing was changed.")
            return 0
        if not _confirm(opts):
            print("Cancelled; nothing was changed.")
            return 1
        result = execute_replacement(opts, plan)
        print(f"Replaced {result['old_install']} with Eva commit {result['new_commit'][:12]}.")
        print(f"Original checkout retained at {result['previous_checkout']}.")
        print(f"Backup preserved at {result['backup']} (manifest: {result['manifest']}).")
        if result["services"]:
            print(f"Services handled: {', '.join(result['services'])} "
                  f"(started: {result['services_started']}).")
        print(f"Use this data directory in your shell and services: export HERMES_HOME={shlex.quote(str(opts.hermes_home))}")
        print("Check 'eva -p default config path', 'eva profile list' and 'eva update --check'.")
        return 0
    except (OSError, ReplaceError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
