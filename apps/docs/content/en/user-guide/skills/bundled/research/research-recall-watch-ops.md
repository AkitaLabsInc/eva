---
title: "Recall Watch Ops — Use when checking food, drug or vehicle recalls"
sidebar_label: "Recall Watch Ops"
description: "Use when checking food, drug or vehicle recalls"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Recall Watch Ops

Use when checking food, drug or vehicle recalls.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/recall-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `recalls`, `openfda`, `nhtsa`, `vin`, `food-safety`, `product-safety` |
| Related skills | [`news-radar`](../../bundled/research/research-news-radar.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`package-tracker`](../../bundled/productivity/productivity-package-tracker.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Recall Watch Ops

Check food/drug recalls from openFDA, decode a VIN, list NHTSA vehicle recall campaigns,
and keep a local watchlist of searches or vehicles. Plugin `recall-watch`, tools in the
`recall` toolset, CLI `eva recall …`. All sources are public and keyless.

## When to Use

- "Any recalls for this food / drug / brand?" → `recall_fda`
- "What vehicle is this VIN?" → `recall_vin`, then "does it have recalls?" → `recall_vehicle`
- "Are there recalls for a 2020 Toyota Camry?" → `recall_vehicle`
- "Watch this product line / vehicle and tell me when something new shows up" →
  `recall_watchlist` (`add`, then `check` on later runs)
- Before buying a used car or citing a recall in a safety-sensitive answer.

## Tools

| Tool | Arguments | Notes |
|---|---|---|
| `recall_status` | — | Sources, limits, watchlist size, key configured. No network. |
| `recall_fda` | `category` (`food`/`drug`, default `food`), `search`, `limit` (1–100, default 10) | `search` is an openFDA expression: `product_description:"water"`, `recalling_firm:"Acme"`, `classification:"Class I"`. Empty returns recent recalls. 404/`NOT_FOUND` = normal empty result. |
| `recall_vin` | `vin` (17 chars) | Validated before request (no I/O/Q). `clean_decode` false means read `error_text`; missing fields do not prove a feature is absent. |
| `recall_vehicle` | `make`, `model`, `year`, `limit` (1–100, default 20) | Uses NHTSA's `modelYear` parameter (not `year`). Make/model matching is exact — `Toyota`/`Camry`, not misspellings. |
| `recall_watchlist` | `action` (`list`/`add`/`remove`/`check`), `kind`, `category`, `search`, `make`, `model`, `year`, `label`, `id`, `limit` | Local SQLite (`recall.db`). `add` dedupes; `check` re-runs every item and isolates per-item upstream errors. |

CLI: `eva recall status`, `eva recall fda [SEARCH] --category food|drug --limit N`,
`eva recall vin VIN`, `eva recall vehicle MAKE MODEL YEAR --limit N`,
`eva recall watchlist --action list|add|remove|check …`. Add `--json` for machine output.

## Settings

- `request_timeout_seconds` (default 15, 1–120) — per-request timeout.
- `fda_api_key` (default empty) — **optional** openFDA key for higher rate limits. No key
  is required for any source; never echo or log this value.
- `max_watch_items` (default 50, 1–500) — watchlist cap.

## Practices

1. **Check status first** when a call fails: `recall_status` shows limits and watchlist
   size without touching the network.
2. **Use openFDA's field:value syntax.** Quote phrases: `product_description:"baby
   formula"`. Bad syntax returns `invalid_query` with the upstream parser message — fix
   the expression, don't retry blindly.
3. **Read dates and classifications carefully.** `classification` (Class I/II/III) is
   openFDA's severity class; `status` is the recall's state (Ongoing/Terminated/Completed).
   Report dates as published; don't imply the issue is resolved.
4. **NHTSA exact names.** The recalls endpoint needs NHTSA's exact make/model spelling
   and the `modelYear` parameter. A zero-count result means no campaigns for that exact
   combination — say that, don't claim the vehicle has no recalls (use VIN lookup at
   nhtsa.gov/recalls for a definitive per-vehicle answer).
5. **VINs are identifiers, not secrets** — but don't store them in watchlist labels or
   send them anywhere except `vpic.nhtsa.dot.gov`. Invalid VIN shape returns `invalid_vin`
   without a network call.
6. **Watchlist discipline.** Add only the searches/vehicles the user asked to track; keep
   labels generic; remove items when done. `check` costs one request per item (up to
   `max_watch_items`), so use small `limit` values (default 5).
7. **Rate limits.** openFDA anonymous limits are modest; `rate_limited` (HTTP 429) means
   back off, not retry in a loop. An `fda_api_key` raises the quota if the user provides one.
8. **No medical/legal/safety advice.** Present recall data as published and suggest
   checking the regulator or manufacturer for action.

## Verify

- `eva recall status` — sources and watchlist size (no network).
- `eva recall fda --limit 1` — returns JSON; `count` ≤ `limit`.
- `eva recall vin <17-char VIN>` — `clean_decode` true and `vehicle.make` populated.
- `eva recall vehicle <make> <model> <year>` — `query.model_year` matches and `count` ≤ `limit`.
- `eva recall watchlist --action list` — saved items only, no personal data required.
- Tool errors arrive as `ToolError` with `reason` (`invalid_vin`, `invalid_query`,
  `rate_limited`, `http`, `network`, `not_found`, `watchlist_full`).
