---
name: context-loom-ops
description: "Use when compacted context must stay searchable."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [context, compaction, memory, archive, search, context-engine]
    category: devops
    related_skills: [eva, memory-recall-systems]
---

# Context Loom Ops

Context Loom is the Eva-first lossless context engine (`context.engine: context-loom`, plugin
`context-loom` in eva-market). On every compaction it archives the dropped window in a local
SQLite store (FTS5), folds the window into a summary node in a depth-aware summary DAG, and gives
the agent `loom_search` / `loom_expand` / `loom_status` plus the `eva context-loom` CLI.

## Turn it on

```bash
eva plugins install context-loom --enable      # or copy into $HERMES_HOME/plugins/context-loom
eva config set context.engine context-loom     # back to built-in: context.engine compressor
```

`context.engine` is read when an agent starts — restart the gateway (`eva gateway restart`) or
open a new session to pick it up. The plugin needs no `plugins.enabled` entry to be selected as an
engine; enabling adds the CLI.

## Settings (`plugins.entries.context-loom.settings`)

| key | default | meaning |
|---|---|---|
| `protect_first_n` | 3 | leading messages kept verbatim after the system prompt |
| `protect_last_n` | 6 | trailing messages kept verbatim |
| `summary_max_chars` | 2400 | budget for one summary digest |
| `redact_secrets` | true | mask credential shapes before archiving |

`eva config set --force plugins.entries.context-loom.settings.protect_last_n 8`

## Reading the archive

Tools (engine-provided, JSON string results):

- `loom_search {query, limit?, session?}` — FTS5 over archived message bodies; hits carry
  `id, session_id, seq, role, name, archived_at, tokens, snippet, score`.
- `loom_expand {summary_id, limit?, offset?}` — a summary node: digest, child summaries,
  covered archived messages (paged).
- `loom_status {}` — counts, depth histogram, db path.

CLI:

```bash
eva context-loom status [--json]
eva context-loom stats [--json]
eva context-loom search QUERY [--limit N] [--session ID] [--json]
eva context-loom expand SUMMARY_ID [--limit N] [--offset N] [--json]
```

A compacted summary message reads `Context Loom summary #N · depth D · M message(s) archived (seq
A–B)`; pass `N` to `loom_expand`.

## Where it lives

- Database: `$HERMES_HOME/plugin-data/context-loom/loom.db` (unencrypted SQLite; FTS5 index).
- Summary depth = 1 + deepest child summary; older summary nodes inside a window become children.
- Content marker: `[CONTEXT COMPACTION — REFERENCE ONLY]` + `_compressed_summary: true` on the
  carrier message; the summary is merged into the next real user message when alternation needs it.

## Pitfalls

- `loom_search` only covers archived (compacted / session-end) messages, not the live transcript.
- The digest is extractive (no model call) — it names what happened, not prose. Use
  `loom_expand` / `loom_search` for exact content.
- Deleting `loom.db` loses the archive; summaries already in a session then point at nothing.
- `eva plugins remove context-loom` leaves `context.engine` naming a missing engine — the agent
  then falls back to the built-in compressor with a "not found" warning; set it back to
  `compressor` when you remove the plugin.
