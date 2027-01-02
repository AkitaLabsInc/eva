---
name: quota-watch-ops
description: "Use when model providers rate-limit or run dry."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [quota, rate-limit, openrouter, credits]
    category: devops
    related_skills: [eva, usage-lens-ops]
---

# Quota Watch Ops

Quota Watch listens for provider rate-limit/quota failures and keeps a local signal log;
it can also read your OpenRouter credit balance.

## What it catches

- `api_request_error` hook: records a signal only for HTTP 429 or `rate`/`quota`/`limit`/
  `throttle` text in the failure's reason/type/message. Other failures are ignored. Fail-open.
- Reset times appear only when the failure carries a numeric `retry_after` — usually absent.

## Tools (`quota_watch`)

- `quota_status` → totals, window count (`window_hours`, default 24), by-provider, last signal/check, `openrouter_key_set`
- `quota_signals {days=7, provider?, limit=20}` → newest first
- `quota_check {provider: "openrouter"}` → `GET https://openrouter.ai/api/v1/credits` with
  `OPENROUTER_API_KEY` (optional_env); returns total/used/remaining; stores a check row

## CLI

```bash
eva quota-watch status [--json]
eva quota-watch signals [--days N] [--json]
eva quota-watch check [--json]
```

## Caveats

- Only OpenRouter has a balance check; other providers show observed 429s only.
- Keyword matching is broad (`limit` in an unrelated error text can record a signal).
- No polling/alerting/pruning in v0.1. DB: `$HERMES_HOME/plugin-data/quota-watch/quota_watch.db`.
