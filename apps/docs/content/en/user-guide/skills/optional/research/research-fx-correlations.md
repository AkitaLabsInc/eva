---
title: "Fx Correlations — Map currency pairs, drivers and correlation breaks"
sidebar_label: "Fx Correlations"
description: "Map currency pairs, drivers and correlation breaks"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Fx Correlations

Map currency pairs, drivers and correlation breaks.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/fx-correlations` |
| Path | `optional-skills/research/fx-correlations` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Forex`, `FX`, `Currencies`, `Correlations`, `Macro` |
| Related skills | [`macro-calendar`](../../optional/research/research-macro-calendar.md), [`event-impact`](../../optional/research/research-event-impact.md), [`market-desk`](../../bundled/research/research-market-desk.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# FX Correlations Skill

Explain and track how currency pairs actually move together (and when they stop): the drivers
behind a pair (rate differentials, risk sentiment, commodity terms of trade), estimated
correlations from fetched history where available, and correlation breaks flagged against the
stated baseline. It describes relationships; it never calls tops, bottoms or trade direction.

## When to Use

- "Why did AUD/JPY fall when equities dropped?"
- "Are EUR/USD and GBP/USD still moving together?"
- Correlation context around a macro print (`macro-calendar`).

## Prerequisites

- `web_search` / `web_extract` for pair pages and driver news; `terminal` for any correlation
  arithmetic over fetched series the user supplies.
- `macro-calendar` for the print that may have driven a break.

## How to Run

Drivers first, numbers second, verdict last: name each pair's main driver, compute or fetch the
correlation over a stated window, compare with the stated baseline, flag breaks with the
candidate cause cited.

## Quick Reference

| Piece | Form |
|---|---|
| Driver | one line per pair, sourced |
| Correlation | value + window + series source |
| Break | deviation vs baseline + candidate cause |

## Procedure

1. **Name the drivers.** For each pair: whose rates, whose risk appetite, whose commodity.
   Short, sourced lines ("AUD tracks iron-ore terms trade and China demand" — with the source
   that says so).
2. **Get the numbers honestly.** Correlation over an explicitly stated window from fetched
   history (a data page or the user's CSV through `terminal`). No window, no correlation
   claim.
3. **Compare to baseline.** The user's stated normal (e.g. 90-day rolling) or a fetched
   long-window figure. A number without its baseline is decoration.
4. **Flag breaks.** Where the recent window diverges materially, say which pair, by how much,
   since when — then hunt the cause in the news (`event-impact`): a speech, a print, a risk
   shock. Unfound causes are declared, not invented.
5. **Read-across carefully.** Correlation is co-movement, not causation and not a hedge ratio;
   if a hedge implication is drawn, label the arithmetic and its window.
6. **Record.** Pair, window, correlation, baseline, break flag and cause candidates go to the
   user's FX note so next time compares like with like.

## Pitfalls

- Spot levels from memory are forbidden; fetched-and-timestamped like every other price.
- A correlation over 5 days of crisis is not "the correlation"; windows are part of the fact.
- Safe-haven behaviour flips by regime (USD up on risk-off, sometimes down on US-specific
  shocks): regime first, generalisation second.
- No trade calls: "these moved together" is the deliverable, never "therefore buy".

## Verification

- Every correlation states window + source, every break cites its candidate cause or declares
  none found, and no directional recommendation appears.
