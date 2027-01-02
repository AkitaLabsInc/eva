---
name: atrium-ops
description: "Use when a visual overview of the profile floor is wanted."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [atrium, widget, overview, sessions, isometric]
    category: creative
    related_skills: [eva, genui-ops]
---

# Atrium Ops

Atrium draws an isometric floor view of this Eva's profile as an inline HTML widget: the
active profile, recent sessions as desks (title, source, message/tool counts, last activity),
and the skill, tool and plugin counts.

## Tool (`atrium`)

`atrium_render {limit=12}` → gathers `services.profiles`, `services.sessions.list(...,
include_preview=True)`, `services.skills()`, `services.inventory()`; writes
`<session cwd>/.atrium/atrium.html`; returns `{ok, file, directive, profile, sessions, hint}`.
Put the `::preview{file="…"}` directive line alone in the reply to show it.

## CLI

```bash
eva atrium render [--limit N] [--out FILE] [--json]
eva atrium data [--json]
```

## Caveats

- It's a snapshot at render time — re-run for a fresh floor.
- Reads local metadata only (session titles/previews/counts, skill/plugin counts); no
  network, no DB.
- Outside Desktop/Webapp the directive is plain text — open the file with `--out`.
