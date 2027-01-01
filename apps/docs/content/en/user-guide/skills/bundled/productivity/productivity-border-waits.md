---
title: "Border Waits — Check US-Canada and US-Mexico border wait times"
sidebar_label: "Border Waits"
description: "Check US-Canada and US-Mexico border wait times"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Border Waits

Check US-Canada and US-Mexico border wait times.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/border-waits` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Travel`, `Border`, `Wait Times`, `CBP`, `CBSA`, `Canada`, `Mexico` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Border Waits Skill

Quote official border wait times before a crossing: US CBP publishes **into-the-US** waits
at US ports of entry (Canadian and Mexican borders), and CBSA publishes **into-Canada** waits
at Canadian customs offices. Both feeds are keyless and arrive through the `border-waits`
plugin (toolset `border`: `border_crossings`, `border_waits`, `border_summary`). Unlike a
generic search or map lookup, the figures are per lane group and per published lane type,
carry the agency's own timestamp, and say `stale` when the live refresh failed.

## When to Use

- "How long is the wait at Peace Bridge right now?"
- "Which crossing into the US is least delayed — Blaine or Lynden?"
- "Is it faster to cross into Canada via Lacolle or Stanstead?"
- "Any long truck delays at the Mexican border this morning?"
- Planning when to leave for a crossing so the user arrives before a delay builds.

## Prerequisites

- The `border-waits` plugin enabled (catalog: `eva plugins install border-waits --enable`;
  from source: `eva plugins install file:///abs/path/eva-market --ref <sha> --enable`).
- No API key or account. If the `border_*` tools are missing, the plugin is not enabled.

## Quick Reference

| Need | Tool | CLI |
|---|---|---|
| Find the exact crossing name | `border_crossings(direction=…, border=…, query=…)` | `eva border-waits crossings --query …` |
| One crossing's wait | `border_waits(direction, crossing, vehicle=…, lane=…)` | `eva border-waits waits DIRECTION CROSSING` |
| Overview / worst delays | `border_summary(direction=…, border=…, vehicle=…, lane=…, top=…)` | `eva border-waits summary` |

## Directions, vehicles and lanes

| Argument | Values | Notes |
|---|---|---|
| `direction` | `into-us` | US CBP feed: entering the United States — Canadian **and** Mexican border ports. Passenger, commercial and pedestrian lanes. |
| | `into-canada` | CBSA feed: entering Canada at Canadian border crossings. Travellers and commercial only — **no pedestrian** data. |
| `vehicle` | `passenger` / `commercial` / `pedestrian` | Default `passenger`. |
| `lane` | `standard` / `nexus` / `fast` / `ready` / `all` | Default `standard`. `nexus` (passenger NEXUS/SENTRI) and `fast` (commercial FAST) exist only in CBP; `all` returns every lane of the group. CBSA has one number per flow, so only `standard`/`all`. |

`border_waits` returns `status` (`no_delay`, `delay`, `closed`, `not_applicable`, `no_data`),
`delay_text` (human wording), `delay_minutes` (null unless published), `lanes_open` /
`maximum_lanes` (CBP), `updated_text` (agency local time), `updated_utc` (null if the feed
prints no zone abbreviation), `stale`, and the full `lanes` list for that vehicle group.
`no_data` covers CBP `Update Pending` and CBSA `--` — never read either as zero delay.

`border_summary` buckets numeric delays as `0` no delay, `1–14` minor, `15–29` moderate,
`30–59` major, `60+` severe, and lists the worst crossings per direction. Bands use the
published minute count even when CBP's status is `no_delay` with a small non-zero value.

## Procedure

1. **Fix the direction first.** Entering the US → `into-us` (CBP names US ports like
   `Buffalo/Niagara Falls — Peace Bridge`, `Blaine — Pacific Highway`). Entering Canada →
   `into-canada` (CBSA names Canadian offices like `Peace Bridge`, `St-Bernard-de-Lacolle`).
   The same corridor often has different names on each side: CBP `Champlain` is CBSA
   `St-Bernard-de-Lacolle`; CBP `Blaine` is CBSA `Pacific Highway` / `Douglas` / `Boundary Bay`.
2. **Pick the vehicle group and lane.** Passenger cars → `passenger`/`standard`; trucks →
   `commercial`/`standard` (add `--lane fast` for FAST). Pedestrians only exist `into-us`.
3. **Name the crossing precisely.** If unsure, call `border_crossings` with `query` first.
   A shared port name returns an `ambiguous` error listing candidates — e.g. `Blaine` has
   Pacific Highway, Peace Arch and Point Roberts; `Buffalo` has Peace, Rainbow and Lewiston
   bridges; `Detroit` has Ambassador, Gordie Howe and Windsor Tunnel; `Lacolle` has Route 221
   and Route 223. Refine with the bridge name (`Blaine Pacific Highway`) rather than guessing.
4. **Read the result with its timestamp.** Quote `delay_text`, the lane count when present,
   and the observation time; say "CBP reported at 17:26 EST" rather than "right now". If
   `stale` is true, the fetch failed and the reading is cached — mention that when it matters.
5. **Offer the alternative when it helps.** For a quick "which way is better", compare two or
   three candidates with `border_waits` on each, or use `border_summary` (add `border=canada`
   / `border=mexico` for CBP) and point at the worst crossings. A table of crossing → delay →
   observation time is the clearest answer.

## Pitfalls

- **Never invent a wait time.** If the tool errors (`not_found`, `fetch_failed`), say the feed
  did not answer; do not substitute an estimate.
- **Local timestamps are not UTC.** `updated_text` is the agency's own port time (e.g.
  `2027-01-01 17:20 EST`); `updated_utc` is populated only when the feed publishes a zone
  abbreviation. Do not guess a conversion when it is `null`.
- **`Update Pending` / `--` is missing data**, not "no delay". Report it as unreported.
- **CBSA has no pedestrian lanes** and no NEXUS/FAST/ready breakdown; asking for either returns
  `unsupported_vehicle` / `unsupported_lane`. Don't try to infer them from the CBP feed.
- **The CBSA U.S.-bound columns are not used** — they read `--` in the live feed. `into-us`
  means CBP, always.
- **A single word can resolve to one crossing even when several are nearby.** Query names are
  matched, not geocoded: "Windsor" resolves to `Windsor Tunnel`, not to every Detroit port.
  When the user means a general area, list crossings with `border_crossings(query=…)` first.
- **Crossing a border is not just the wait**: border hours, document requirements and closures
  change; this skill reports what the feed publishes and does not judge whether the crossing
  is open beyond its `port_status` / `closed` fields.

## Verification

- Every quoted delay has a crossing name, direction, vehicle/lane and an observation time from
  the tool result.
- `delay_minutes` is non-null only when `status` is `no_delay` or `delay`; otherwise quote
  `delay_text` as-is.
- If `stale: true` appeared, the answer notes the reading came from cache (`cache_error` says
  why the refresh failed).
