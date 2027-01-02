---
name: own-time-ops
description: "Use when giving Eva standing roles and own-time turns."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [own-time, roles, cron, notebook, automation]
    category: productivity
    related_skills: [eva]
---

# Own Time Ops

Own Time gives Eva standing responsibilities: a role has a charter, a notebook (notes kept
between turns) and an optional cadence. Arming a role creates an Eva cron job named
`own-time:<role-id>` (deliver local) whose prompt asks the agent to read the charter and recent
notes, do one useful piece of work, then record the outcome with `own_time_note`.

## Tools (`own_time`)

- `own_time_roles {action: list|get|add|update|remove|arm|disarm, name, charter, cadence, ...}` —
  manage roles and their cron arming.
- `own_time_note {action: add|get|list|search|remove, name, text}` — the per-role notebook.
- `own_time_desk {name?}` — roles, charters, recent notes, armed state, next run, counts.

## CLI (read-only views)

```bash
eva own-time status [--json]
eva own-time roles [--json]
eva own-time desk [--json]
eva own-time notes NAME [--limit N] [--json]
```

## Settings (`plugins.entries.own-time.settings`)

| key | default | meaning |
|---|---|---|
| `note_limit` | 5 | recent notes shown per role on the desk/prompt |

Storage: `$HERMES_HOME/plugin-data/own-time/own_time.db` (roles + notes, plaintext SQLite).

## Practices

- Give a role a crisp charter ("own the release notes; weekly on Monday; ask before posting").
- Cadence accepts Eva cron schedule strings (`30m`, `every 2h`, a 5-field cron expression);
  one-shot times are rejected. Invalid schedules come back as a ToolError.
- Arming needs Eva's cron service in this profile; inside a cron run, scheduling can be refused
  unless `cron.allow_agent_scheduling` is on. Without cron the CRUD/notes still work.
- A cadence turn is a fresh cron session with the role prompt — not the current chat history.
- Remove or disarm a role to stop its turns; the cron job is removed with the role.
