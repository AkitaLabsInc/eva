---
title: "Agri Planner — Plan a farm week: fields, livestock, weather, markets"
sidebar_label: "Agri Planner"
description: "Plan a farm week: fields, livestock, weather, markets"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Agri Planner

Plan a farm week: fields, livestock, weather, markets.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/agri-planner` |
| Path | `optional-skills/research/agri-planner` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Agriculture`, `Farming`, `Crops`, `Livestock`, `Weather` |
| Related skills | [`commodity-watch`](../../optional/research/research-commodity-watch.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Agri Planner Skill

Put the farm week on one sheet: field and crop jobs by growth stage, livestock checks and
health flags, the weather window that governs them, and the market prices for what is being
sold or bought — every input named with its source and date. It plans and reminds; agronomic
and veterinary prescriptions stay with agronomists and vets.

## When to Use

- "Plan this week's farm work."
- Seasonal checklists (seed, spray windows, harvest prep).
- Market-aware selling/buying timing questions (facts only).

## Prerequisites

- `web_extract` for forecast pages and market prices; `commodity-watch` for price context.
- The farm's own records as given (field list, herd/flock counts, last spray/feed dates).

## How to Run

Weather window first, then jobs sequenced inside it, livestock flags, market line. Dated
weekly sheet, portable to the truck cab.

## Quick Reference

| Block | Content |
|---|---|
| Weather | 7-day forecast gist + frost/rain flags, source + date fetched |
| Fields | job by field/stage, sequenced to the dry windows |
| Livestock | checks due, health flags to watch, feed/water notes |
| Markets | sale/buy prices with timestamps (commodity-watch) |

## Procedure

1. **Weather window.** Fetch the local forecast; extract the working windows (dry hours,
   frost nights, wind for spraying) with the source and fetch date. Jobs get sequenced into
   windows, not wishes.
2. **Field jobs.** For each field: crop/stage, job due (scout, spray, irrigate, harvest prep),
   and the window it belongs to. Overdue relative to stage is flagged with the stage evidence.
3. **Livestock block.** Checks due (vaccination windows as *scheduled by the vet*, calving/
   lambing watch), feed stocks in days, water points. Health symptoms are described for the
   vet, never diagnosed here (route to `vet-triage`).
4. **Market line.** Sale candidates and input buys with `commodity-watch`-grade prices:
   contract/point, level, timestamp. Storage vs sell-now is presented as facts (basis, storage
   cost if given), decision stays with the farmer.
5. **Week sheet.** One page: windows, sequenced jobs, livestock flags, market line, and
   today's first three moves. Carry-overs from last week marked.
6. **Season hooks (on ask).** Crop-calendar reminders for the region from fetched extension
   sources, dated; local extension advice outranks generic calendars and is cited as such.

## Pitfalls

- Forecasts fetched yesterday are weather history; the fetch date goes on the sheet.
- Chemical/ veterinary instructions are never improvised: label rates and treatments come from
  product labels and professionals, fetched or stated by the farmer.
- Commodity prices without contract and timestamp mislead the sale decision; stamp them.
- Missing farm records are gaps on the sheet, not blanks to be filled by assumption.

## Verification

- Jobs sit inside fetched weather windows, market figures carry timestamps, and anything
  prescription-shaped is routed to a named professional source.
