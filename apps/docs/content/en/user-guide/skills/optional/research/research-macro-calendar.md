---
title: "Macro Calendar — Build the macro week: prints, meetings and what they move"
sidebar_label: "Macro Calendar"
description: "Build the macro week: prints, meetings and what they move"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Macro Calendar

Build the macro week: prints, meetings and what they move.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/macro-calendar` |
| Path | `optional-skills/research/macro-calendar` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Macro`, `Calendar`, `Central Banks`, `Data`, `Planning` |
| Related skills | [`bond-watch`](../../optional/research/research-bond-watch.md), [`fx-correlations`](../../optional/research/research-fx-correlations.md), [`earnings-radar`](../../optional/research/research-earnings-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Macro Calendar Skill

Assemble the week's macro moving parts into one dated calendar: the prints, auctions,
speeches and meetings that can actually move rates, FX and equities — with consensus where a
fetched source prints it, and the transmission channel named per event. It is the scheduling
spine the other market skills hang their catalysts on. It forecasts nothing.

## When to Use

- "What macro events are coming this week?"
- Planning around known volatility windows.
- The forward half of `market-desk` / `bond-watch`.

## Prerequisites

- `web_search` / `web_extract` for calendar pages (central-bank and statistics-agency
  schedules, reputable calendar aggregators).
- `write_file` for the week file the other skills can read back.

## How to Run

Collect dated events → consensus where sourced → channel per event → one-page week view,
timestamps in the user's timezone stated once.

## Quick Reference

| Piece | Form |
|---|---|
| Event | name, date/time (tz stated), source |
| Consensus | value + source + as-of, or "not fetched" |
| Channel | rates / FX / equities / commodities, one line |

## Procedure

1. **Gather from primaries.** Central-bank calendars, statistics agencies, treasury auction
   schedules; aggregators only as pointers, verified back to a primary where the event matters.
2. **Date and zone everything.** Local date/time with the event's own timezone converted and
   stated once at the top. A 08:30 ET print mislabelled is a corrupted calendar.
3. **Consensus honestly.** Attach it only from a fetched page that prints it, with the
   polling date. "Expected" figures from memory are not consensus.
4. **Name the channel.** Per event: what it moves first (yields via `bond-watch`, a currency
   via `fx-correlations`, equities via `market-desk`) and the surprise direction that would
   matter — framed as transmission mechanics, not a prediction.
5. **Flag collisions.** Same-hour clusters (e.g. US data + Fed speaker) get a collision note:
   attribution after the fact will be muddy, and desks should know why.
6. **File the week.** One dated file in the profile home; `market-desk` and `bond-watch` read
   their catalysts from it instead of re-deriving.

## Pitfalls

- Holiday-shortened weeks and daylight-saving edges are the classic calendar corruptors; check
  both when dates look odd.
- Revisions matter: first prints get revised; the calendar notes "revision-prone" on the
  usual suspects rather than pretending finals are instant.
- Speeches without prepared text are genuine unknowns: mark them, do not pre-write their impact.
- Leaked/embargoed timings in social posts are rumours until an agency page confirms.

## Verification

- Every event traces to a fetched calendar source with timezone stated, consensus is sourced
  or declared absent, and collisions are flagged.
