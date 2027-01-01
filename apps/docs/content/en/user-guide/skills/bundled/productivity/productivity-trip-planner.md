---
title: "Trip Planner — Plan a trip: route, stays, calendar holds and budget"
sidebar_label: "Trip Planner"
description: "Plan a trip: route, stays, calendar holds and budget"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Trip Planner

Plan a trip: route, stays, calendar holds and budget.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/trip-planner` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Travel`, `Planning`, `Maps`, `Calendar`, `Budget` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`price-watch`](../../bundled/productivity/productivity-price-watch.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Trip Planner Skill

Turn "we're thinking about &lt;place> for &lt;roughly when>" into a concrete plan: the route and
drive times from `maps`, a day-by-day outline, stay options with real prices, calendar holds
for the travel days, and a rough budget — every figure traced to something fetched, nothing
booked. Booking stays with the user; this skill prepares the decision.

## When to Use

- "Plan a weekend in &lt;place>."
- "Road trip from A to B over three days — what makes sense?"
- Comparing two candidate destinations for the same dates.

## Prerequisites

- `maps` skill commands for distances, drive times and nearby places.
- `web_search` / `web_extract` (or `browser_exec`) for stay prices and opening hours.
- `caldav_add_event` when the CalDAV plugin is enabled, for the holds.

## How to Run

Pin the constraints first (dates, party, budget ceiling, must-sees), then gather route and
stays, then assemble. Present the plan with the budget table; create calendar holds only for
the travel days the user confirms.

## Quick Reference

| Piece | Source |
|---|---|
| Route + drive times | `maps` distance/directions |
| Stay prices | live listing fetch, dated |
| Budget | line items summed in the reply; no hidden rounding |

## Procedure

1. **Pin constraints.** Dates or window, travellers, car or transit, budget ceiling, and any
   must-do or must-not. If dates are vague, propose two windows and ask once.
2. **Route it.** Use `maps` for distances and realistic drive/walk times between anchors. A
   day whose driving exceeds a third of waking hours gets flagged, not silently accepted.
3. **Price the stays.** Fetch live prices for shortlisted options (`web_extract` /
   `browser_exec`); record date fetched and nightly all-in figure. A price from a summary page
   without a date is not a price.
4. **Draft the days.** One anchor activity per half-day maximum, with drive time between them
   from step 2. Keep slack: nobody enjoys a plan with no gaps.
5. **Budget it.** Transport, stays, food estimate, tickets known from sources. Sum in the open;
   label estimates as estimates and unknowns as unknowns.
6. **Hold the days.** With confirmation, create `caldav_add_event` holds titled with the trip
   and dates (no invented times). Leave booking links in the plan, not in the calendar.

## Pitfalls

- Never quote a fare or nightly rate from memory or an undated snippet.
- Timezone and cross-border quirks (driving side, documents) belong in the plan when relevant.
- Opening hours and seasonal closures come from fetched pages, cited with the date checked.
- The plan proposes; it does not book, pay or message anyone.

## Verification

- Drive times sum plausibly per day, every price carries a fetched date, and the budget total
  equals the sum of its lines.
