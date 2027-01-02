---
name: genui-ops
description: "Use when a reply needs an inline HTML widget."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [genui, widget, preview, html, charts]
    category: creative
    related_skills: [eva]
---

# GenUI Ops

GenUI turns a structured JSON spec into a self-contained HTML widget in the session
workspace and returns Eva's `::preview{file="…"}` directive. Put that directive line ALONE
as a paragraph in the reply and the widget renders in an Eva Desktop / Webapp message.

## Kinds (`genui_blocks` lists them)

| kind | spec |
|---|---|
| `kpis` | `{"items":[{"label","value","hint"?}]}` |
| `table` | `{"columns":[...],"rows":[[...]]}` |
| `bars` | `{"labels":[...],"values":[...]}` |
| `checklist` | `{"items":[{"text","done"?}]}` |
| `note` | `{"lines":[...]}` |

## Tool (`genui`)

`genui_render {kind, title, spec}` → `{ok, kind, file, directive, hint}`.
Limits: spec ≤ 20,000 chars, ≤ `max_items` rows/items (default 200), strings clipped 500,
all text HTML-escaped, no scripts.

## CLI

```bash
eva genui kinds [--json]
eva genui render --kind table --spec '{"columns":["a"],"rows":[["1"]]}' [--title T] [--out FILE] [--json]
```

## Caveats

- Widgets are static (no interactive controls/data-hermes-send yet).
- Live in-chat rendering needs Desktop/Webapp; CLI prints the directive as text.
- Files land in `<session cwd>/.genui/<slug>-<hash8>.html` (or `--out`).
