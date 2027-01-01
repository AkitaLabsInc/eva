---
title: "Traffic — Ontario 511 traffic, roadwork, conditions and alerts"
sidebar_label: "Traffic"
description: "Ontario 511 traffic, roadwork, conditions and alerts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Traffic

Ontario 511 traffic, roadwork, conditions and alerts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/traffic` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Travel`, `Ontario`, `511`, `Traffic`, `Roadwork`, `Road Conditions`, `Alerts` |
| Related skills | [`highway-cameras`](../../bundled/productivity/productivity-highway-cameras.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Traffic Skill (Ontario 511)

Live Ontario highway intelligence from the official **Ontario 511** feeds through the
`traffic` plugin (toolset `traffic`): active incidents and closures, roadwork and
construction projects, winter road conditions, and site-wide alerts. Keyless by default —
no account needed.

## When to Use

- "Any incidents or closures on Highway 401 right now?"
- "What roadwork is happening between Toronto and Ottawa this weekend?"
- "What are the road conditions on Highway 17 in Northeastern Ontario?"
- "Any 511 alerts for Eastern Ontario?"
- "Is the QEW blocked near St. Catharines?" — then maybe also grab a
  `highway-cameras` snapshot or check `weather-alerts`.

## Prerequisites

- The `traffic` plugin enabled (`eva plugins install traffic --enable`, or from a local
  checkout).
- No API key required. Optional `ONTARIO_511_API_KEY` in the profile `.env` enables the
  documented developer API first; never ask for or echo the key.
- If `traffic_*` tools are missing, the plugin is not enabled.

## Quick Reference

| Need | Tool | CLI |
|---|---|---|
| Incidents & closures | `traffic_events(highway="401", kind="all")` | `eva traffic events --highway 401` |
| Roadwork / projects | `traffic_construction(kind="roadwork", highway="401")` | `eva traffic construction --kind roadwork --highway 401` |
| Road conditions | `traffic_conditions(highway="17", region="Northeastern")` | `eva traffic conditions --highway 17 --region Northeastern` |
| Alerts | `traffic_alerts(region="Eastern")` | `eva traffic alerts --region Eastern` |

Common parameters on every tool: `query` (free-text match across descriptions/roads),
`limit` (1–200, default 25), `offset`, `refresh` (bypass the 120 s cache).
Regions: `Central`, `Eastern`, `Northeastern`, `Northwestern`, `Southwestern`.

## Procedure

1. **Pick the dataset.** Incidents/closures → `traffic_events`; roadwork and capital
   projects → `traffic_construction` (`kind="roadwork"`, `"projects"`, or `"all"`);
   snow/winter surface and visibility → `traffic_conditions`; 511 ticker and emergency
   banner → `traffic_alerts`.
2. **Filter by highway and region.** `highway` accepts "401", "Highway 401", "Hwy 401",
   "QEW", "Highway 17" etc. `region` must be one of the five official region names.
3. **Quote what the feed says** — description, roadway, direction, start/end times and
   `last_updated` (UTC). Include the `attribution` from the result:
   **Ontario 511 (https://511on.ca) — Open Government Licence - Ontario**.
4. **Check feed freshness.** If `feed.stale` is true the reading came from cache because a
   refresh failed (`feed.cache_error`); say so. `limit`/`offset` page through `total`.
5. **Combine when it matters.** For a drive, also consider `highway-cameras` (snapshot)
   and `weather-alerts`; for a border run, `border-waits`.

## Pitfalls

- **Never invent incidents.** If `traffic_events` returns none, say "no active incidents
  match" — do not describe a closure you did not receive.
- **`is_full_closure` can contradict the description** in the 511 feed; quote both rather
  than asserting one.
- **Times:** public-feed timestamps published in Ontario local time are converted to UTC
  by the plugin; always label times as UTC.
- **Region names are exact** — an unknown region returns an error listing the five valid
  names; don't guess ("Northern Ontario" is not a region).
- **Feeds lag.** `last_updated` may be hours stale; check `feed.fetched_at` and
  `last_updated` before saying "right now".
- **Advisory only.** Not for safety-critical, operational or legal decisions; advise
  checking 511on.ca directly when it matters.
- **Key handling:** with `ONTARIO_511_API_KEY` set, a failed keyed request falls back to
  the public feed with a notice — mention the fallback if it appears.

## Verification

- Every incident, roadwork item, condition or alert quoted comes from a tool result.
- Attribution + fetch/update times are included in the answer.
- If `feed.stale` or `feed.notice` is present, the answer repeats it.
