---
title: "Weather Alerts — Check official US and Canadian weather warnings"
sidebar_label: "Weather Alerts"
description: "Check official US and Canadian weather warnings"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Weather Alerts

Check official US and Canadian weather warnings.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/weather-alerts` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Weather`, `Alerts`, `Safety`, `Research` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`agri-planner`](../../optional/research/research-agri-planner.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Weather Alerts Skill

Check active severe-weather alerts from the official US National Weather Service and
Environment and Climate Change Canada feeds through the `weather-alerts` plugin tools. It
reports what the feeds publish, with source and fetch time; it is not official advice and
does not replace local emergency officials.

## When to Use

- "Are there any weather alerts in NY / Ontario right now?"
- "Is there a warning where I am?" (a latitude/longitude, or a place you resolved to
  coordinates)
- Before travel, outdoor work, a drive or an event: check the states or provinces along
  the route.
- A scheduled check asks for the active weather warnings for a saved area.

## Prerequisites

- The `weather-alerts` plugin installed and enabled; its tools are `alerts_active`,
  `alert_detail` and `alerts_for_point` (toolset `weather-alerts`). No API key.
- US coverage is state/territory/marine codes (e.g. `NY`, `PZ`); Canada is
  province/territory codes (e.g. `ON`, `QC`). The tools do not geocode: resolve a city
  or address to coordinates (the `maps` skill) or to its state/province first.

## How to Run

Call the smallest tool that answers the question: `alerts_for_point` when you have
coordinates, `alerts_active` for a whole state or province, then `alert_detail` for the
full text of any alert that matters. Answer in plain language: what, where, until when,
what to do, and the fetch time.

## Quick Reference

| Need | Tool | Notes |
|---|---|---|
| Whole state/province | `alerts_active` (`area`, optional `severity`, `limit`) | US codes go to NWS; Canadian codes to ECCC |
| Near an address/place | `alerts_for_point` (`lat`, `lon`) | Queries both feeds; `errors` names a feed that failed |
| Full text / instructions | `alert_detail` (`id`) | Takes the `id` or `detail_url` from either tool |
| Only the worst alerts | `alerts_active` with `severity: "severe,extreme"` | Exact match on normalized severity |

## Procedure

1. **Locate the area.** Use a two-letter code for `alerts_active`, or decimal `lat`/`lon`
   for `alerts_for_point`. Never invent coordinates; if the place is ambiguous, ask.
2. **Fetch.** Call the tool. Read `count` (and `total` on `alerts_active`), `fetched_at`,
   the feed `updated` where present, and `notes`. If `alerts_for_point` returns `errors`,
   say which feed failed and that its coverage is unknown — unless the only note is the
   NWS HTTP 400 coverage message.
3. **Read the summaries.** Each alert carries `event`, `headline`, `severity`,
   `severity_basis`, `area`, `status`, `sent`, `expires`, `ends` and a clipped
   `description`; they are already ordered worst first. `excluded_inactive` counts ended
   ECCC or test/non-actual NWS entries left out of the active list.
4. **Get the full text when it matters.** For any alert you will describe, quote or act
   on, call `alert_detail` with its `id` to read the full `description` and the NWS
   `instruction`. Never invent instructions that are not in `instruction`.
5. **Report.** For each relevant alert: event, area, severity with its basis, when it is
   in effect (keep the published timezone/offset), the key risk line, and the instruction
   or action from the feed. Give the source (`NWS` or `ECCC`) and `fetched_at`. If there
   are no alerts, say so for that area and time — not "the weather is safe".
6. **Close with the caveat for high stakes.** When the user may act on a warning, say
   plainly that this is a public-feed summary and that local officials and official
   alerts are authoritative.

## Pitfalls

- **ECCC severity is derived, not published.** `severity_basis: "derived"` means the
  value came from `alert_type` (warning=severe, watch=moderate, advisory/statement=minor).
  Quote the actual `event` ("snowfall warning") rather than presenting "severe" as
  ECCC's own rating.
- **A quiet feed is not proof of safety.** Say "no active alerts in the feed at fetch
  time", never "no danger".
- **Ended and test entries are hidden from active lists by design.** Do not surface an
  `excluded_inactive` count as an alert; `alert_detail` still fetches one by id if the
  user asks about it.
- **The feeds lag and fail.** Always pass on `fetched_at`; never present an old answer as
  current. If a tool errors, say so rather than guessing.
- **Coverage is the US and Canada only.** NWS HTTP 400 for a point means outside US
  coverage, not "no alerts worldwide". A near-border point can return alerts from both
  countries.
- **Do not stretch it.** This plugin does not forecast, report road conditions or issue
  evacuations; use the weather-cards plugin for forecasts and point to official sources
  for life safety.

## Verification

- Every area or point claim names the code or coordinates queried, the source and the
  `fetched_at`.
- Any quoted instruction comes from `alert_detail`; no alert is described as active when
  it is absent from `alerts` or marked ended/test.
- Severity is presented with its basis whenever ECCC data is involved.
