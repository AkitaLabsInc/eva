# Project Context Files

Eva injects project-level instructions into the system prompt by reading context files from the working directory. The discovery order is **first match wins** — only one project context source is loaded per session.

| File (in priority order) | Discovery | Use when |
|---|---|---|
| `.eva.md` / `EVA.md` | Nearest file, from the working directory up to the Git root | A project or package needs Eva-specific rules |
| `AGENTS.md` | Root through the working directory, with `AGENTS.override.md` taking priority in each directory | Several tools share the same project rules |
| `CLAUDE.md` | Working directory | The project already uses Claude Code |
| `.cursorrules` / `.cursor/rules/*.mdc` | Working directory | The project uses Cursor rules |

Eva checks `.eva.md`, `EVA.md`, `.hermes.md`, then `HERMES.md` at each level. A closer file wins even if it uses a legacy name. Outside Git, only the working directory is searched. Use `/context` to check what loaded.

`SOUL.md` in the active profile sets Eva’s identity independently. Put project rules inside the checkout so other workspaces keep their own instructions.

### Size and truncation

Each context file is capped at 20,000 characters. Files longer than that get **head + tail** truncated (the middle is dropped, with a `[...truncated...]` marker). For large project rules, prefer splitting into multiple skills over cramming one file.

### Security

All context files pass through the threat-pattern scanner before reaching the system prompt. Patterns matching prompt injection or promptware are replaced with a `[BLOCKED: ...]` placeholder. This means an `AGENTS.md` containing obvious injection attempts won't reach the model — the scanner blocks the content, not the file, so the rest of the file still loads.

### Disable for one session

`eva --ignore-rules` skips auto-injection of all project context files (`.eva.md`, `AGENTS.md`, `CLAUDE.md`, `.cursorrules`) **and** `SOUL.md` identity, plus user config, plugins, and MCP servers. Use it to isolate whether a problem is your setup or Eva itself.

### Example: a small `.eva.md`

```markdown
# My Project

Eva: when working in this repo, follow these rules.

## Build
- Always run `make test` before declaring a change done.
- Use `uv run` for Python, not `pip install`.

## Style
- Prefer `pathlib.Path` over `os.path`.
- No `print()` in production code — use the `logger`.
```

That file at `/home/me/projects/myrepo/.eva.md` is auto-loaded when Eva runs in any subdirectory of `/home/me/projects/myrepo`, but not when it runs in `/home/me/other-project`.
