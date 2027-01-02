---
name: refusal-guard-ops
description: "Use when model refusals need logging and a retry primer."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [refusal, replies, middleware, log]
    category: devops
    related_skills: [eva]
---

# Refusal Guard Ops

Refusal Guard watches final replies with local, rule-based detection for refusal phrasing
(direct refusals, policy invocations, soft refusals, deflections). Detected refusals are logged
to SQLite; an optional `retry_preprompt` can be appended to the session's next model request.

## Tools

- `refusal_scan {text}` → `{refused, kind, phrase}` (dry-run classifier).
- `refusal_log {limit=20, kind?, session?}` → recent logged refusals.
- `refusal_guard_status` → totals, by-kind counts, armed sessions, whether a preprompt is set.

## CLI

```bash
eva refusal-guard status [--json]
eva refusal-guard log [--limit N] [--json]
eva refusal-guard scan TEXT [--json]
eva refusal-guard rules [--json]
```

## The preprompt option

`eva config set --force plugins.entries.refusal-guard.settings.retry_preprompt "…"` — appended
once to the next model request in that session after a detected refusal (blank = off; the plugin
ships no text).

## Caveats

- Heuristic, English-first phrase matching; false positives/negatives are possible. Only the
  opening of a reply is scanned; fenced code and conditional/idiom phrases are skipped.
- It does **not** retry on another model by itself — pair with Eva `fallback_providers` and a
  retry to make refusal → fallback work.
- Snippets (≤280 chars) are stored unencrypted in `refusals.db` in the plugin data dir.
