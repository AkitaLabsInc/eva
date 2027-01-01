---
title: "Bond Watch — Track yields, curve shape and credit spreads"
sidebar_label: "Bond Watch"
description: "Track yields, curve shape and credit spreads"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Bond Watch

Track yields, curve shape and credit spreads.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/bond-watch` |
| Path | `optional-skills/research/bond-watch` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Bonds`, `Yields`, `Rates`, `Credit`, `Macro` |
| Related skills | [`macro-calendar`](../../optional/research/research-macro-calendar.md), [`fx-correlations`](../../optional/research/research-fx-correlations.md), [`market-desk`](../../bundled/research/research-market-desk.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Bond Watch Skill

Watch the rates complex the way equity desks watch earnings: benchmark yields and curve shape,
the moves that matter today, spread behaviour, and the macro prints scheduled to move them.
It explains the machinery (duration, curve, spreads) with fetched numbers; it never advises
on positioning.

## When to Use

- "What did the 10-year do today?" / "Is the curve still inverted?"
- Context before a central-bank decision (`macro-calendar`).
- Explaining why equities or FX moved: often it was rates (`fx-correlations`).

## Prerequisites

- `web_search` / `web_extract` for yield pages and auction/calendar sources.
- `terminal` for the duration/price-change arithmetic when asked.

## How to Run

Benchmarks with timestamps → curve shape in one line → today's drivers → upcoming catalysts.
Numbers from fetched pages only, units (percent, basis points) never dropped.

## Quick Reference

| Piece | Form |
|---|---|
| Yields | level + day change in bp, timestamped |
| Curve | 2s10s sign stated in words |
| Catalyst | next auction/print/meeting, dated |

## Procedure

1. **Benchmarks, stamped.** The user's curve set (default: 2y/10y/30y for the relevant
   issuer): yield, day change in basis points, fetch time. "Yields rose" without bp is not a
   report.
2. **Curve in words.** Inverted / flat / steep, with the 2s10s spread value when printed.
   Inversions are regime facts, not recession clocks with dates attached.
3. **Drivers.** Today's auctions (size, tail/stop from fetched results), data prints, central-
   bank speakers — cited. A quiet day is reported as quiet, with the lull explained by the
   calendar, not filled with narrative.
4. **Price maths when asked.** Duration-based estimate: price change ≈ −duration × Δyield,
   computed in `terminal` from stated inputs, convexity caveat attached. Approximation labelled
   as approximation.
5. **Spreads.** Credit (IG/HY) or sovereign spreads where a fetched source prints them: level,
   direction, one-line read. Unsourced spread talk is cut.
6. **Calendar ahead.** Next macro prints, auctions and meetings that can move the curve,
   shared with `macro-calendar` timing.

## Pitfalls

- Basis points vs percent: "up 0.1" is meaningless until the unit is named. Always name it.
- Auction results quoted from headlines without the fetched result page are hearsay.
- Yield up ≠ bonds "good" or "bad" without a holder's frame; stay descriptive.
- Curve-shape punditry ("inversion means recession in N months") is labelled as contested
  commentary, never as the watch's finding.

## Verification

- Every yield carries bp change + timestamp, curve shape matches the printed spread, and the
  duration maths (when used) recomputes from the stated inputs.
