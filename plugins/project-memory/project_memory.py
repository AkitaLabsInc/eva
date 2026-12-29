"""Per-project memory store for the project-memory plugin.

A project owns ``$HERMES_HOME/memories/projects/<slug>/``: its ``MEMORY.md`` (``\n§\n``-separated
entries, the same shape as the core memory files) and a ``project.json`` recording the absolute root
the slug belongs to. The project is derived from the session cwd — its git root when the cwd is inside
a repository, else the cwd itself — so identity facts stay in the global MEMORY.md while work context
stays with its project.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator, Optional

from approval.threat_patterns import scan_for_threats
from hermes_constants import get_hermes_home, mkdir_under_hermes_home

ENTRY_DELIMITER = "\n§\n"
DEFAULT_CHAR_LIMIT = 2000
_BLOCK_RULE = "═" * 46
_MEMORY_FILE = "MEMORY.md"
_META_FILE = "project.json"
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_SLUG_SPEC_RE = re.compile(r"[a-z0-9][a-z0-9-]*")


@dataclass(frozen=True)
class Project:
    slug: str
    name: str
    root: Path


def projects_root() -> Path:
    return get_hermes_home() / "memories" / "projects"


def _slugify(name: str) -> str:
    return _SLUG_RE.sub("-", name.lower()).strip("-")[:48] or "project"


def _git_root(path: Path) -> Optional[Path]:
    for candidate in (path, *path.parents):
        if (candidate / ".git").exists():
            return candidate
    return None


def project_root_for(cwd: str | Path | None = None) -> Path:
    """The directory a session's project is identified by: git root, else the cwd itself."""
    path = Path(cwd).expanduser() if cwd else Path.cwd()
    with contextlib.suppress(OSError):
        path = path.resolve()
    if path.is_file():
        path = path.parent
    return _git_root(path) or path


def _read_meta(directory: Path) -> dict[str, Any]:
    try:
        data = json.loads((directory / _META_FILE).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_meta(directory: Path, project: Project) -> None:
    mkdir_under_hermes_home(directory)
    meta = {"slug": project.slug, "name": project.name, "root": str(project.root)}
    (directory / _META_FILE).write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")


def resolve_project(cwd: str | Path | None = None) -> Project:
    root = project_root_for(cwd)
    name = root.name or "root"
    slug = _slugify(name)
    existing = _read_meta(projects_root() / slug)
    if existing.get("root") and existing["root"] != str(root):
        slug = f"{slug}-{hashlib.blake2b(str(root).encode('utf-8'), digest_size=3).hexdigest()}"
    return Project(slug=slug, name=name, root=root)


def project_dir(project: Project) -> Path:
    return projects_root() / project.slug


def memory_path(project: Project) -> Path:
    return project_dir(project) / _MEMORY_FILE


def lookup_project(spec: str) -> Optional[Project]:
    """Resolve a path, slug, or name to a project; None when nothing matches."""
    if not spec:
        return resolve_project(None)
    candidate = Path(spec).expanduser()
    if candidate.exists():
        return resolve_project(candidate)
    if _SLUG_SPEC_RE.fullmatch(spec):
        meta = _read_meta(projects_root() / spec)
        if meta.get("root"):
            return Project(slug=spec, name=str(meta.get("name") or spec), root=Path(meta["root"]))
    for entry in list_projects():
        if entry["name"] == spec:
            return Project(slug=entry["slug"], name=entry["name"], root=Path(entry["root"]))
    return None


def list_projects() -> list[dict[str, Any]]:
    root = projects_root()
    if not root.is_dir():
        return []
    projects = []
    for directory in sorted(p for p in root.iterdir() if p.is_dir()):
        meta = _read_meta(directory)
        entries = _read_entries(directory / _MEMORY_FILE)
        projects.append({
            "slug": directory.name,
            "name": str(meta.get("name") or directory.name),
            "root": str(meta.get("root") or ""),
            "entries": len(entries),
            "chars": len(ENTRY_DELIMITER.join(entries)),
        })
    return projects


def _read_entries(path: Path) -> list[str]:
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return []
    return [entry for entry in (part.strip() for part in raw.split(ENTRY_DELIMITER)) if entry]


def read_entries(project: Project) -> list[str]:
    return _read_entries(memory_path(project))


@contextlib.contextmanager
def _file_lock(path: Path) -> Iterator[None]:
    try:
        import fcntl
    except ImportError:
        yield
        return
    mkdir_under_hermes_home(path.parent)
    lock_path = path.with_suffix(path.suffix + ".lock")
    flags = os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _write_entries(project: Project, entries: list[str]) -> None:
    directory = project_dir(project)
    mkdir_under_hermes_home(directory)
    _write_meta(directory, project)
    target = memory_path(project)
    tmp = target.with_suffix(".md.tmp")
    tmp.write_text(ENTRY_DELIMITER.join(entries) + "\n" if entries else "", encoding="utf-8")
    with contextlib.suppress(OSError):
        os.chmod(tmp, 0o600)
    os.replace(tmp, target)


def _char_count(entries: list[str]) -> int:
    return len(ENTRY_DELIMITER.join(entries))


def _threat_findings(content: str) -> list[str]:
    return scan_for_threats(content, scope="strict")


def _unique_match(entries: list[str], old_text: str) -> tuple[Optional[int], str]:
    needle = old_text.strip()
    if not needle:
        return None, "old_text is required"
    matches = [i for i, entry in enumerate(entries) if needle in entry]
    if not matches:
        return None, "no entry contains that text — read the memory first and copy the exact words"
    if len(matches) > 1:
        return None, f"{len(matches)} entries contain that text — include more of the wording to pick one"
    return matches[0], ""


def _usage(project: Project, entries: list[str], limit: int) -> str:
    return f"[{project.name}] {len(entries)} entries, {_char_count(entries)}/{limit} chars"


def apply(
    project: Project,
    action: str,
    *,
    content: str = "",
    old_text: str = "",
    limit: int = DEFAULT_CHAR_LIMIT,
) -> dict[str, Any]:
    """Run one memory action against *project*; ``{"success", "message"}``."""
    action = action.strip().lower()
    if action == "read":
        entries = read_entries(project)
        if not entries:
            return {"success": True, "message": f"{_usage(project, entries, limit)}\n(no notes yet)"}
        return {"success": True,
                "message": f"{_usage(project, entries, limit)}\n{ENTRY_DELIMITER.join(entries)}"}
    if action not in {"add", "replace", "remove"}:
        return {"success": False, "message": f"unknown action: {action!r} (add | replace | remove | read)"}

    path = memory_path(project)
    with _file_lock(path):
        entries = _read_entries(path)
        if action == "add":
            entry = content.strip()
            if not entry:
                return {"success": False, "message": "content is required to add a note"}
            if ENTRY_DELIMITER in entry:
                return {"success": False, "message": "content may not contain the entry delimiter (a lone § line)"}
            findings = _threat_findings(entry)
            if findings:
                return {"success": False,
                        "message": f"refused: content matches prompt-injection/exfil pattern(s): {', '.join(findings)}"}
            if entry in entries:
                return {"success": True, "message": f"already stored.\n{_usage(project, entries, limit)}"}
            updated = [*entries, entry]
        else:
            index, problem = _unique_match(entries, old_text)
            if index is None:
                return {"success": False, "message": problem}
            if action == "remove":
                updated = [e for i, e in enumerate(entries) if i != index]
            else:
                new_text = content.strip()
                if not new_text:
                    return {"success": False, "message": "content is required to replace a note"}
                findings = _threat_findings(new_text)
                if findings:
                    return {"success": False,
                            "message": f"refused: content matches prompt-injection/exfil pattern(s): "
                                       f"{', '.join(findings)}"}
                replacement = entries[index].replace(old_text.strip(), new_text)
                if ENTRY_DELIMITER in replacement:
                    return {"success": False, "message": "replacement may not contain the entry delimiter"}
                updated = [replacement if i == index else e for i, e in enumerate(entries)]
        total = _char_count(updated)
        if total > limit:
            return {"success": False,
                    "message": f"would exceed the project budget ({total}/{limit} chars). Consolidate with "
                               f"replace/remove first; {_usage(project, entries, limit)}"}
        _write_entries(project, updated)
        verb = {"add": "Added", "replace": "Updated", "remove": "Removed"}[action]
        return {"success": True, "message": f"{verb}.\n{_usage(project, updated, limit)}"}


def render_block(project: Project, entries: list[str], limit: int = DEFAULT_CHAR_LIMIT) -> str:
    """System prompt block for *project*; "" when the project has no notes."""
    if not entries:
        return ""
    content = ENTRY_DELIMITER.join(entries)
    pct = round(100 * len(content) / limit) if limit else 0
    title = f"PROJECT MEMORY ({project.name} — {project.root}) [{pct}% — {len(content)}/{limit} chars]"
    return f"{_BLOCK_RULE}\n{title}\n{_BLOCK_RULE}\n{content}"
