"""Eva's GitHub self-update awareness: cadence-gated checks, status receipts, safe self-apply.

The gateway runs this from housekeeping. It checks the checkout's own ``origin`` (the fork owns
its releases), persists a status receipt under ``<HERMES_HOME>/update-awareness/`` for
``eva diagnose`` and UI surfaces, and — when ``updates.auto_apply`` is enabled — starts the
existing detached ``eva update --gateway --yes`` flow once the checkout is clean and no update is
already in flight. Pure, injectable seams keep tests hermetic.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from contextlib import suppress
from datetime import datetime, timezone, UTC
from pathlib import Path
from typing import Any, Callable, Optional

from utils import atomic_write_text, is_truthy_value

_AWARENESS_DIR = "update-awareness"
_DEFAULT_INTERVAL_HOURS = 24.0
_SPAWN_CLAIM_SECONDS = 90.0
_MAX_COMMITS = 10
_MAX_FIELD_CHARS = 320
_tick_lock = threading.Lock()


def _marker_path() -> Path:
    """Last-run marker for the active profile (derivation only; never creates directories)."""
    from hermes_constants import get_hermes_home

    return get_hermes_home() / _AWARENESS_DIR / "last-run"


def _status_path() -> Path:
    return _marker_path().parent / "status.json"


def _state_dir_write() -> Path:
    from hermes_constants import mkdir_under_hermes_home

    return mkdir_under_hermes_home(_marker_path().parent)


def _claim_path() -> Path:
    """Cross-profile spawn claim in the shared profile-tree root home."""
    from hermes_cli.update_lock import update_marker_path

    return update_marker_path().parent / ".eva-update-awareness.claim"


def _read_config_value(section: str, key: str):
    from hermes_cli.config import cfg_get, load_config_readonly
    from hermes_cli.config_read_errors import FailedConfigRead

    config = load_config_readonly()
    if isinstance(config, FailedConfigRead):
        raise RuntimeError("config.yaml could not be read")
    return cfg_get(config, section, key, default=None)


def _truthy_setting(
    section: str,
    key: str,
    *,
    default: bool,
    on_error: bool,
    config_get: Optional[Callable] = None,
) -> bool:
    try:
        value = (config_get or _read_config_value)(section, key)
    except (Exception, SystemExit):
        return on_error
    return is_truthy_value(value, default=default)


def updates_check_enabled(config_get: Optional[Callable] = None) -> bool:
    """``updates.check`` (default true). An unreadable config cannot prove the user opted in."""
    return _truthy_setting(
        "updates", "check", default=True, on_error=False, config_get=config_get
    )


def auto_apply_enabled(config_get: Optional[Callable] = None) -> bool:
    """``updates.auto_apply`` (default true; unreadable config applies nothing)."""
    return _truthy_setting(
        "updates", "auto_apply", default=True, on_error=False, config_get=config_get
    )


def check_interval_hours(config_get: Optional[Callable] = None) -> float:
    """``updates.check_interval_hours``; 0 disables; default 24."""
    try:
        value = (config_get or _read_config_value)("updates", "check_interval_hours")
    except (Exception, SystemExit):
        return _DEFAULT_INTERVAL_HOURS
    if value is None:
        return _DEFAULT_INTERVAL_HOURS
    try:
        hours = float(value)
    except (TypeError, ValueError):
        return _DEFAULT_INTERVAL_HOURS
    return max(0.0, hours)


def check_due(
    now: Optional[float] = None,
    interval_hours: Optional[float] = None,
    config_get: Optional[Callable] = None,
) -> bool:
    if interval_hours is None:
        interval_hours = check_interval_hours(config_get)
    if interval_hours <= 0:
        return False
    now = time.time() if now is None else now
    try:
        last = _marker_path().stat().st_mtime
    except OSError:
        return True
    return (now - last) >= interval_hours * 3600


def _clean_text(value: Any, limit: int = _MAX_FIELD_CHARS) -> Optional[str]:
    if value is None:
        return None
    text = str(value).strip()
    return text[:limit] if text else None


def _commit_summaries(commits: Any) -> list[str]:
    if not isinstance(commits, list):
        return []
    out: list[str] = []
    for item in commits[:_MAX_COMMITS]:
        if isinstance(item, dict):
            text = (
                item.get("subject")
                or item.get("message")
                or item.get("sha")
                or item.get("hash")
            )
        else:
            text = item
        cleaned = _clean_text(text)
        if cleaned:
            out.append(cleaned)
    return out


def _iso_time(now: float) -> str:
    return datetime.fromtimestamp(now, UTC).isoformat(timespec="seconds")


def _normalise_status(result: dict, now: float) -> dict[str, Any]:
    supported = result.get("supported") is True
    error = _clean_text(result.get("error"))
    available = (
        supported and result.get("updateAvailable") is True and error is None
    )
    behind = result.get("behind")
    return {
        "checked_at": _iso_time(now),
        "checked_ts": now,
        "supported": supported,
        "update_available": available,
        "behind": behind if isinstance(behind, int) and behind >= 0 else None,
        "current_sha": _clean_text(result.get("currentSha"), 80),
        "target_sha": _clean_text(result.get("targetSha"), 80),
        "current_branch": _clean_text(result.get("currentBranch"), 120),
        "branch": _clean_text(result.get("branch") or result.get("channel"), 120),
        "dirty": result.get("dirty") is True,
        "held": _clean_text(result.get("held"), 120),
        "reason": _clean_text(result.get("reason"), 120),
        "error": error,
        "message": _clean_text(result.get("message")),
        "commits": _commit_summaries(result.get("commits")),
        "apply": "none",
        "apply_error": None,
        "output_path": None,
        "exit_code_path": None,
    }


def _persist_status(status: dict, now: float, log) -> None:
    try:
        directory = _state_dir_write()
        atomic_write_text(
            directory / "status.json",
            json.dumps(status, indent=2, sort_keys=True) + "\n",
            fsync=False,
        )
        atomic_write_text(_marker_path(), f"{int(now)}\n", fsync=False)
    except OSError as exc:
        log.debug("Could not persist Eva update-awareness status: %s", exc)


def _check_failure(exc: BaseException, now: float) -> dict[str, Any]:
    return {
        "checked_at": _iso_time(now),
        "checked_ts": now,
        "supported": False,
        "update_available": False,
        "behind": None,
        "current_sha": None,
        "target_sha": None,
        "current_branch": None,
        "branch": None,
        "dirty": False,
        "held": None,
        "reason": None,
        "error": f"{type(exc).__name__}: {exc}"[:_MAX_FIELD_CHARS],
        "message": None,
        "commits": [],
        "apply": "check-failed",
        "apply_error": None,
        "output_path": None,
        "exit_code_path": None,
    }


def _short_sha(value: Optional[str]) -> str:
    return value[:8] if value else "unknown"


def _log_check_result(status: dict, log) -> None:
    if status.get("error"):
        detail = status.get("message") or status.get("error")
        log.warning("Eva update check failed: %s", detail)
        return
    if not status.get("supported"):
        log.debug("Eva update check unsupported: %s", status.get("reason") or "unknown")
        return
    if not status.get("update_available"):
        log.debug("Eva is up to date on %s", status.get("branch") or "the update channel")
        return
    log.info(
        "Eva update available from GitHub: %s commit(s) behind origin/%s (%s -> %s)",
        status.get("behind"),
        status.get("branch") or "default",
        _short_sha(status.get("current_sha")),
        _short_sha(status.get("target_sha")),
    )


def _claim_time(path: Path) -> Optional[float]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8-sig"))
        return float(payload.get("created"))
    except (OSError, ValueError, TypeError, AttributeError):
        try:
            return path.stat().st_mtime
        except OSError:
            return None


def _claim_spawn(now: float) -> Optional[Path]:
    """Claim the single cross-profile spawn slot. Returns the claim path or None."""
    from hermes_constants import mkdir_under_hermes_home

    path = _claim_path()
    try:
        mkdir_under_hermes_home(path.parent)
    except OSError:
        return None
    for _ in range(2):
        try:
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            created = _claim_time(path)
            if created is not None and (now - created) < _SPAWN_CLAIM_SECONDS:
                return None
            with suppress(OSError):
                path.unlink()
            continue
        except OSError:
            return None
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump({"pid": os.getpid(), "created": now}, handle)
        except OSError:
            with suppress(OSError):
                path.unlink()
            return None
        return path
    return None


def _update_busy() -> bool:
    from hermes_cli.update_lock import update_in_progress

    try:
        return update_in_progress()
    except Exception:
        return True


def _spawn_self_update(
    status: dict,
    spawn_update_fn: Callable[[Path, Path], None],
    now: float,
    log,
) -> None:
    claim = _claim_spawn(now)
    if claim is None:
        status["apply"] = "already-spawning"
        log.debug("Eva self-update spawn already claimed by another profile/process")
        return
    try:
        directory = _state_dir_write()
        output_path = directory / "update-output.txt"
        exit_code_path = directory / "update-exit-code"
        with suppress(OSError):
            exit_code_path.unlink(missing_ok=True)
        spawn_update_fn(output_path, exit_code_path)
    except (Exception, SystemExit) as exc:
        with suppress(OSError):
            claim.unlink(missing_ok=True)
        status["apply"] = "spawn-failed"
        status["apply_error"] = f"{type(exc).__name__}: {exc}"[:_MAX_FIELD_CHARS]
        log.warning("Could not start Eva self-update: %s", exc)
        return
    status["apply"] = "spawned"
    status["output_path"] = str(output_path)
    status["exit_code_path"] = str(exit_code_path)
    log.info(
        "Eva self-update started (%s commit(s) behind); the gateway restarts after it completes",
        status.get("behind"),
    )


def _decide_apply(
    status: dict,
    spawn_update_fn: Optional[Callable[[Path, Path], None]],
    log,
    config_get: Optional[Callable],
    now: float,
) -> None:
    if not status.get("update_available"):
        _log_check_result(status, log)
        return
    _log_check_result(status, log)
    if status.get("held"):
        status["apply"] = "held"
        log.info(
            "Eva update held (%s); run `eva update` to inspect the release notice",
            status.get("held"),
        )
        return
    if not auto_apply_enabled(config_get):
        status["apply"] = "disabled"
        log.info("Eva update available; automatic apply is disabled. Run `eva update` to install it.")
        return
    if status.get("dirty"):
        status["apply"] = "dirty-tree"
        log.warning(
            "Eva update available, but the checkout has local changes; skipping automatic "
            "update. Commit or stash them, then run `eva update`."
        )
        return
    if _update_busy():
        status["apply"] = "update-in-progress"
        return
    if spawn_update_fn is None:
        status["apply"] = "unavailable"
        return
    _spawn_self_update(status, spawn_update_fn, now, log)


def _run_check_locked(
    *,
    check_fn: Callable[..., dict],
    spawn_update_fn: Optional[Callable[[Path, Path], None]],
    log,
    config_get: Optional[Callable],
    now: float,
) -> dict:
    try:
        result = check_fn(passive=True, force=True)
    except (Exception, SystemExit) as exc:
        status = _check_failure(exc, now)
        _persist_status(status, now, log)
        _log_check_result(status, log)
        return status
    if not isinstance(result, dict):
        status = _check_failure(TypeError("update check returned no status"), now)
        _persist_status(status, now, log)
        _log_check_result(status, log)
        return status
    status = _normalise_status(result, now)
    _decide_apply(status, spawn_update_fn, log, config_get, now)
    _persist_status(status, now, log)
    return status


def run_scheduled_check(
    *,
    check_fn: Optional[Callable[..., dict]] = None,
    spawn_update_fn: Optional[Callable[[Path, Path], None]] = None,
    log=None,
    config_get: Optional[Callable] = None,
    now: Optional[float] = None,
) -> Optional[dict]:
    """One cadence tick: config gate → clock gate → check → status receipt → safe apply."""
    if log is None:
        log = logging.getLogger(__name__)
    if not updates_check_enabled(config_get):
        return None
    now = time.time() if now is None else now
    if not check_due(now=now, config_get=config_get):
        return None
    if not _tick_lock.acquire(blocking=False):
        log.debug("Eva update check already in flight — skipping tick")
        return None
    try:
        if check_fn is None:
            from hermes_cli.source_check import check_for_updates

            check_fn = check_for_updates
        return _run_check_locked(
            check_fn=check_fn,
            spawn_update_fn=spawn_update_fn,
            log=log,
            config_get=config_get,
            now=now,
        )
    finally:
        _tick_lock.release()


def maybe_run_gateway_check(
    *,
    check_fn: Optional[Callable[..., dict]] = None,
    spawn_update_fn: Optional[Callable[[Path, Path], None]] = None,
    log=None,
) -> Optional[dict]:
    """Gateway entry point. Cadence failures are logged, never fatal."""
    try:
        return run_scheduled_check(
            check_fn=check_fn, spawn_update_fn=spawn_update_fn, log=log
        )
    except (Exception, SystemExit) as exc:
        (log or logging.getLogger(__name__)).warning(
            "Eva update awareness failed: %s", exc, exc_info=True
        )
        return None


def read_status() -> Optional[dict[str, Any]]:
    """Read the last persisted status receipt. Never performs network I/O and never raises."""
    try:
        data = json.loads(_status_path().read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None
