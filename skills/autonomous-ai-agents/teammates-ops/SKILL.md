---
name: teammates-ops
description: "Use when naming specialists for delegation."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [teammates, delegation, roster, specialists]
    category: autonomous-ai-agents
    related_skills: [eva, swarm-ops]
---

# Teammates Ops

Teammates keeps a roster of named specialists (instructions, suggested toolsets, suggested
model) in SQLite and puts a compact roster in the system prompt. The agent picks a name,
calls `teammates_brief`, then hands `goal` + `context` to Eva's own `delegate_task`.

## Tools (`teammates`)

- `teammates_roster {action: list|get|add|update|remove, name, title, instructions, toolsets, model}`
- `teammates_brief {name, task?}` → `{goal, context}` ready for `delegate_task` (assignment logged)
- `teammates_status` → counts + names

## CLI

```bash
eva teammates list [--json]
eva teammates show NAME [--json]
eva teammates brief NAME [TASK] [--json]
eva teammates status [--json]
```

## Settings (`plugins.entries.teammates.settings`)

| key | default | meaning |
|---|---|---|
| `max_roster_shown` | 12 | roster lines in the system prompt section |

Storage: `$HERMES_HOME/plugin-data/teammates/teammates.db` (roster + assignment log).

## Caveats

- `delegate_task` cannot pin a child's model or toolset — `toolsets`/`model` in the roster are
  guidance written into the brief only.
- Names are lowercase slugs (`letters/digits/-/_`); spaces are rejected, not slugified.
- `update` treats empty strings as unchanged (cannot clear a field through the tool).
