---
title: "Plow Tracker — Check Niagara-on-the-Lake snow plow activity"
sidebar_label: "Plow Tracker"
description: "Check Niagara-on-the-Lake snow plow activity"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Plow Tracker

Check Niagara-on-the-Lake snow plow activity.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/plow-tracker` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Weather`, `Snow`, `Plows`, `Niagara-on-the-Lake`, `Ontario`, `Roads` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`highway-cameras`](../../bundled/productivity/productivity-highway-cameras.md), [`traffic`](../../bundled/productivity/productivity-traffic.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Plow Tracker Skill (Niagara-on-the-Lake)

The Town of Niagara-on-the-Lake publishes a public Snow Plow Tracker (Telus FOCUS,
notl.focus511.com). The `plow-tracker` plugin (toolset `plows`) exposes it as
`plows_status`, `plows_roads` and `plows_summary`: where plows are reporting, which
streets and sidewalks were serviced and how recently, and a portal overview.

## When to Use

- "Are the plows out in Niagara-on-the-Lake right now?"
- "Has Queen Street been plowed? When?"
- "Which streets were serviced in the last 8 hours?"
- "What's the plow tracker showing for NOTL?" — then combine with `weather-alerts`
  or `highway-cameras` when the user is about to drive.

## Prerequisites

- The `plow-tracker` plugin enabled (catalog install or local copy). No API key.
- If `plows_*` tools are missing, the plugin is not enabled.

## Quick Reference

| Need | Tool | Notes |
|---|---|---|
| Plow positions / activity | `plows_status()` | `plows` list may be empty; read `generation_time`, `generation_age_seconds`, `notes` |
| Street service records | `plows_roads(street="Queen")` | `street` substring; also filter by `status` (`serviced`, `no_recent_service`, `not_maintained`, `unknown`, or a state-label fragment), `layer` (`Streets`, `Sidewalks`), `limit` (1–200) |
| Portal overview | `plows_summary()` | plow count, per-operation and per-state totals, generation times |

`refresh=true` on any tool bypasses the 120 s snapshot cache.

## Procedure

1. **Positions first for "is it happening now":** call `plows_status`. If `plows` is
   empty, say the tracker is reporting no plow positions (normal between storms) rather
   than inferring anything. Quote `generation_time` / `generation_age_seconds` — the
   portal itself says data can lag (Town: updates ~every 15 min, covers the past 48 h).
2. **Street lookups:** `plows_roads(street="King")` returns merged street-name variants
   (`KING STREET` / `King Street`), `segment_count` and per-operation `services` entries:
   `operation` (`Plowing`, `Salt/ Sanding`, `Snow Clearing`, `Sidewalks`), the Town's own
   label in `state` (e.g. "Serviced Within Last 8 Hrs", "No Recent Servicing",
   "Not Town Maintained") and this plugin's derived `state_category`.
3. **Filter by recency:** `status="serviced"` for streets with any recent service,
   `status="no_recent_service"` or `"not_maintained"` for the opposite.
4. **Summarize when asked:** `plows_summary` for counts by operation and state.
5. **Say it's the Town's data and a pilot service** — informational only, not a
   confirmation a road is clear or safe.

## Pitfalls

- **Empty plows ≠ no snow.** The positions feed is empty when no plows are reporting;
  check the street/sidewalk service records instead of concluding nothing happened.
- **States are the Town's words; `state_category` is derived.** Don't present a derived
  category as an official statement.
- **Staleness is explicit.** If `stale=true`, the snapshot came from cache because the
  refresh failed (`cache_error`); say so and quote `generation_time`.
- **Street names merge across case and punctuation** but only within the Town's own
  street list — a "King" query also matches "King Street" variants, not other towns.
- **Coverage is the Town of Niagara-on-the-Lake only** — not the wider Niagara Region.
- **Never invent plow locations or service times.** Only quote fields a tool returned.
- A refresh contacts only notl.focus511.com; never echo raw URLs or upstream error bodies.

## Verification

- Every street, time and state quoted comes from a tool result.
- Include the portal generation time and note any `stale`/`cache_error` flags.
