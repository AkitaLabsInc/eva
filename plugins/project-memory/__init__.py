"""project-memory plugin — per-project memory scoped to the project a session works in.

Notes live in ``$HERMES_HOME/memories/projects/<slug>/MEMORY.md`` and the current project's notes are
frozen into each new session prompt (``after_memory``): identity facts stay in the global MEMORY.md,
work context stays with its project. Maintain them with the ``project_memory`` tool, ``/project-memory``
in session, or ``eva project-memory list|show|add|remove|path`` from the shell.
"""

from __future__ import annotations

import argparse
import logging
from typing import Any, Mapping, Optional

from agent.runtime_cwd import resolve_agent_cwd

from . import project_memory as pm

logger = logging.getLogger(__name__)

_HELP_TEXT = """\
/project-memory — notes scoped to the project this session is working in

  (no args)            show this project's notes
  list                 every project with notes
  show [project]       notes for a project (slug, name, or path)
  add <text>           add a note to this project
  remove <text>        remove the entry containing <text>
  path [project]       print the project's MEMORY.md path

Notes live in $HERMES_HOME/memories/projects/<slug>/MEMORY.md; the current project's notes load
into every new session prompt.
"""

_TOOL_SCHEMA = {
    "name": "project_memory",
    "description": (
        "Read or edit notes remembered for the current project (the git repository, or the working "
        "directory when there is none). Use it for work context that belongs to this codebase — "
        "conventions, decisions, gotchas, environment quirks — instead of the global memory."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {
                "type": "string",
                "enum": ["add", "replace", "remove", "read"],
                "description": "add a note, replace the entry containing old_text, remove that entry, or read.",
            },
            "content": {
                "type": "string",
                "description": "The note to store (add), or the replacement text (replace).",
            },
            "old_text": {
                "type": "string",
                "description": "Unique wording inside the existing entry to change (replace/remove).",
            },
            "project": {
                "type": "string",
                "description": (
                    "Project slug, name, or path. Defaults to the current session's project; give a "
                    "path to start notes for a project not seen yet."
                ),
            },
        },
        "required": ["action"],
    },
}

_TOOL_USAGE = "usage: project_memory(action=add|replace|remove|read, content=..., old_text=..., project=...)"

_CHAR_LIMIT = pm.DEFAULT_CHAR_LIMIT


def _char_limit() -> int:
    return _CHAR_LIMIT


def _char_limit_from(ctx: Any) -> int:
    """``plugins.entries.project-memory.settings.char_limit``, else the default."""
    try:
        value = ctx.get_config("char_limit", pm.DEFAULT_CHAR_LIMIT)
    except Exception:
        logger.exception("project-memory: could not read char_limit; using the default")
        return pm.DEFAULT_CHAR_LIMIT
    return value if isinstance(value, int) and not isinstance(value, bool) and value > 0 else pm.DEFAULT_CHAR_LIMIT


def _session_cwd() -> Optional[str]:
    try:
        return str(resolve_agent_cwd())
    except OSError:
        logger.exception("project-memory: could not resolve the session cwd")
        return None


def _resolve_spec(spec: str, *, fallback_cwd: Optional[str] = None) -> tuple[Optional[pm.Project], str]:
    """A project from a slug/name/path, or the current project when *spec* is empty."""
    if not spec.strip():
        return pm.resolve_project(fallback_cwd), ""
    project = pm.lookup_project(spec.strip())
    if project is None:
        known = ", ".join(entry["slug"] for entry in pm.list_projects()) or "none"
        return None, f"error: no project matches {spec!r} (known: {known})"
    return project, ""


def _mutate(project: pm.Project, action: str, *, content: str = "", old_text: str = "") -> str:
    result = pm.apply(project, action, content=content, old_text=old_text, limit=_char_limit())
    return result["message"] if result["success"] else f"error: {result['message']}"


def _mutate_now(
    action: str, *, content: str = "", old_text: str = "", spec: str = "", fallback_cwd: Optional[str] = None
) -> str:
    project, problem = _resolve_spec(spec, fallback_cwd=fallback_cwd)
    return problem if project is None else _mutate(project, action, content=content, old_text=old_text)


def _handle_tool(args: dict[str, Any], **_kwargs: Any) -> str:
    action = str(args.get("action") or "").strip().lower()
    if action not in {"add", "replace", "remove", "read"}:
        return f"error: unknown action {action!r}\n{_TOOL_USAGE}"
    return _mutate_now(
        action,
        content=str(args.get("content") or ""),
        old_text=str(args.get("old_text") or ""),
        spec=str(args.get("project") or ""),
        fallback_cwd=_session_cwd(),
    )


def _format_projects() -> str:
    projects = pm.list_projects()
    if not projects:
        return "No project memory yet. Work in a project and add a note with /project-memory add <text>."
    lines = []
    for entry in projects:
        root = f" — {entry['root']}" if entry["root"] else ""
        lines.append(f"  {entry['slug']}: {entry['entries']} entries, {entry['chars']} chars{root}")
    return "\n".join(lines)


def _show_text(spec: str, *, fallback_cwd: Optional[str]) -> str:
    project, problem = _resolve_spec(spec, fallback_cwd=fallback_cwd)
    if project is None:
        return problem
    entries = pm.read_entries(project)
    if not entries:
        return f"{project.name} ({project.root})\nNo notes yet. Add one: project_memory(action='add', content='...')"
    return f"{project.name} ({project.root})\n{pm.ENTRY_DELIMITER.join(entries)}"


def _path_text(spec: str, *, fallback_cwd: Optional[str]) -> str:
    project, problem = _resolve_spec(spec, fallback_cwd=fallback_cwd)
    return problem if project is None else str(pm.memory_path(project))


def _handle_slash(raw_args: str, **_kwargs: Any) -> str:
    parts = raw_args.strip().split(None, 1)
    verb = parts[0].lower() if parts else ""
    rest = parts[1].strip() if len(parts) > 1 else ""
    cwd = _session_cwd()
    if verb in {"", "show"}:
        return _show_text(rest, fallback_cwd=cwd)
    if verb == "list":
        return _format_projects()
    if verb == "add":
        return _mutate_now("add", content=rest, fallback_cwd=cwd)
    if verb == "remove":
        return _mutate_now("remove", old_text=rest, fallback_cwd=cwd)
    if verb == "path":
        return _path_text(rest, fallback_cwd=cwd)
    if verb in {"help", "-h", "--help"}:
        return _HELP_TEXT
    return f"Unknown subcommand: {verb}\n\n{_HELP_TEXT}"


def _cli_register(parser: argparse.ArgumentParser) -> None:
    subs = parser.add_subparsers(dest="project_memory_command")
    subs.add_parser("list", help="List projects with remembered notes")
    p_show = subs.add_parser("show", help="Show a project's notes (default: this directory)")
    p_show.add_argument("project", nargs="?", default="")
    p_path = subs.add_parser("path", help="Print a project's MEMORY.md path")
    p_path.add_argument("project", nargs="?", default="")
    p_add = subs.add_parser("add", help="Add a note to a project (default: this directory)")
    p_add.add_argument("text", nargs="+")
    p_add.add_argument("-p", "--project", default="")
    p_remove = subs.add_parser("remove", help="Remove the entry containing text")
    p_remove.add_argument("text", nargs="+")
    p_remove.add_argument("-p", "--project", default="")


def _cli_add(args: argparse.Namespace, spec: str) -> str:
    return _mutate_now("add", content=" ".join(args.text), spec=spec)


def _cli_remove(args: argparse.Namespace, spec: str) -> str:
    return _mutate_now("remove", old_text=" ".join(args.text), spec=spec)


_CLI_ACTIONS = {
    "list": lambda _args, _spec: _format_projects(),
    "show": lambda _args, spec: _show_text(spec, fallback_cwd=None),
    "path": lambda _args, spec: _path_text(spec, fallback_cwd=None),
    "add": _cli_add,
    "remove": _cli_remove,
}


def _cli_dispatch(args: argparse.Namespace) -> int:
    spec = str(getattr(args, "project", "") or "")
    handler = _CLI_ACTIONS.get(getattr(args, "project_memory_command", None) or "")
    print(handler(args, spec) if handler else _HELP_TEXT)
    return 0


def register(ctx) -> None:
    global _CHAR_LIMIT
    _CHAR_LIMIT = _char_limit_from(ctx)

    def _render_section(info: Mapping[str, Any]) -> str:
        project = pm.resolve_project(str(info.get("cwd") or "") or None)
        return pm.render_block(project, pm.read_entries(project), _CHAR_LIMIT)

    ctx.register_tool(
        name="project_memory",
        toolset="project_memory",
        schema=_TOOL_SCHEMA,
        handler=_handle_tool,
        description=_TOOL_SCHEMA["description"],
        emoji="📁",
    )
    ctx.register_system_prompt_section("project-memory", content=_render_section, position="after_memory")
    ctx.register_command(
        "project-memory",
        handler=_handle_slash,
        description="Per-project memory: notes scoped to the project this session works in.",
        args_hint="show|list|add <text>|remove <text>|path",
    )
    ctx.register_cli_command(
        name="project-memory",
        help="Manage per-project memory",
        setup_fn=_cli_register,
        handler_fn=_cli_dispatch,
    )
