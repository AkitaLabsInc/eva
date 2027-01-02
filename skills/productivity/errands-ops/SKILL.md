---
name: errands-ops
description: "Use when a browser errand needs a trust ledger."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [errands, trust, browser, preferences, ledger]
    category: productivity
    related_skills: [eva, browser-safety]
---

# Errands Ops

Errands is the ledger for browser errands: per-domain trust, remembered preferences and
corrections, and an errand log. Ledger only — it performs no browser automation.

## Trust model

`ask` (default) · `trusted` (may proceed to the final page) · `never` (stop).
Before a final submit on domain D, the agent calls `errand_gate {domain, action}`:
`allowed` true only when trust is `trusted`; `say` gives the one-line guidance to follow.

## Tools (`errands`)

- `errand_trust {action: list|get|set, domain, trust, note}` — set validates `ask|trusted|never`
- `errand_gate {domain, action}` — the decision (`allowed`, `trust`, `say`, `known`)
- `errand_prefs {action: list|get|set|remove, key, value}` — corrections (e.g. `seat` → `aisle`)
- `errand_log {action: list|add|update, id, title, site, status, note}` — open/waiting/done/abandoned

## CLI

```bash
eva errands status [--json]
eva errands trust [--json]
eva errands prefs [--json]
eva errands log [--json]
```

## Caveats

- The ledger is advisory: the plugin cannot intercept browser actions — the agent must call
  `errand_gate` and honour the answer.
- Domains are exact hosts (`www.` stripped); no wildcard or parent-domain inheritance.
- DB: `$HERMES_HOME/plugin-data/errands/errands.db` (plaintext SQLite).
