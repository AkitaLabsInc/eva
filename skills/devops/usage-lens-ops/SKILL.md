---
name: usage-lens-ops
description: "Use when checking token spend, budgets or tool usage."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [usage, tokens, cost, budget, telemetry]
    category: devops
    related_skills: [eva]
---

# Usage Lens Ops

Usage Lens is Eva's local usage ledger: three observer hooks (`post_api_request`,
`api_request_error`, `post_tool_call`) append one row per model call and per tool call to SQLite —
tokens, cost label/amount when known, latency, model/provider/session ids, tool name, status.

## Tools

- `usage_summary {days=7}` → totals, by-model/session/day, budget state (ok / warning / exceeded).
- `usage_tools {days=7, limit=10}` → per-tool calls, errors, average latency.
- `usage_lens_status` → ledger counts, retention, budgets.

## CLI

```bash
eva usage-lens status [--json]
eva usage-lens summary [--days N] [--json]
eva usage-lens tools [--days N] [--json]
eva usage-lens prune [--json]
```

## Settings (`plugins.entries.usage-lens.settings`)

| key | default | meaning |
|---|---|---|
| `daily_budget_usd` | 0 | daily spend warning threshold (0 = off) |
| `monthly_budget_usd` | 0 | monthly spend warning threshold (0 = off) |
| `retention_days` | 90 | prune rows older than this |

## Caveats

- No message text, prompts, tool args/results or error messages are stored — counters and ids only.
- Spend is only as complete as Eva's `cost.amount_usd`: included/unknown calls are counted
  separately and not estimated. Budgets use UTC days / calendar months.
- DB: `$HERMES_HOME/plugin-data/usage-lens/usage_lens.db` (plaintext, local).
