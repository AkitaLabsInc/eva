---
title: "Arbitrage Scout — Spot and sanity-check apparent arbitrage gaps"
sidebar_label: "Arbitrage Scout"
description: "Spot and sanity-check apparent arbitrage gaps"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Arbitrage Scout

Spot and sanity-check apparent arbitrage gaps.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/arbitrage-scout` |
| Path | `optional-skills/research/arbitrage-scout` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Arbitrage`, `Spreads`, `Markets`, `Research`, `Risk` |
| Related skills | [`crypto-pulse`](../../optional/research/research-crypto-pulse.md), [`fx-correlations`](../../optional/research/research-fx-correlations.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Arbitrage Scout Skill

Hunt for *apparent* dislocations — the same asset priced differently across venues, a basis
that looks wide, a paired spread out of its range — then do the unglamorous work: verify both
legs from fetched quotes, subtract fees, funding, borrow and slippage, and deliver an honest
verdict on whether anything is actually there. Most "arbitrage" dies at this stage, and
saying so cleanly is the skill's main job. It never trades.

## When to Use

- "Is there an arbitrage here?" for a named pair/venues.
- Screening a watched basis/spread for unusual widening.
- Explaining why a visible gap is not free money.

## Prerequisites

- `web_extract` / `browser_exec` for both legs' quotes (venue, timestamp, both sides).
- `terminal` for the net-of-costs arithmetic with user-stated fee/funding assumptions.
- `fact-check` when a claimed gap comes from social media.

## How to Run

Quote both legs → net the costs → stress the assumptions → verdict. A gap that cannot be
quoted fresh on both legs is reported as unverified, full stop.

## Quick Reference

| Check | Kill criterion |
|---|---|
| Two-leg quotes | same moment, named venues, both sides |
| Net edge | after fees, funding/borrow, slippage allowance |
| Executability | size limits, transfer/withdrawal reality stated |

## Procedure

1. **Capture both legs.** Same asset/instrument, both venues, fetched back-to-back with UTC
   timestamps. Record bid/ask, not just last price: the spread you can *cross* is the only
   spread that exists.
2. **Net it in the open.** `terminal` arithmetic: gross gap − taker fees both legs − funding
   or borrow over the expected holding window − a stated slippage allowance. Print the inputs.
3. **Stress the assumptions.** Re-run with fees at the pessimistic tier the user actually pays
   and the hold stretched to the slow case (transfer times, settlement). If the edge dies, it
   dies here, on paper.
4. **Check executability.** Min sizes, withdrawal/transfer rails and times, venue restrictions,
   API/rate limits the user genuinely has. A theoretical gap on a venue the user cannot access
   is a science exhibit.
5. **Name the trap class.** Stale quote, illiquid print, withdrawal halt, paired-leg divergence
   (different assets), funding sign flip — the usual reasons gaps are mirages. Cite the fetched
   evidence for the classification.
6. **Verdict.** One of: net-positive on stated assumptions (with numbers), dead after costs,
   unverifiable from fetched quotes. No encouragement language either way.

## Pitfalls

- Screenshots of gaps are marketing, not quotes: fresh fetch or it did not happen.
- Last-trade prices on both legs manufacture fake gaps; both sides of the book or nothing.
- Funding/borrow flips sign; a basis that pays today can charge tomorrow — window it.
- Capacity matters: prints at size $100 say nothing about size $100k. State the size tested.

## Verification

- Both legs recompute from the fetched quotes, the net edge survives the pessimistic rerun to
  be called real, and the verdict names its assumptions.
