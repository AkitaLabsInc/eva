---
title: "Options Lab — Explain options structures, Greeks and payoff math"
sidebar_label: "Options Lab"
description: "Explain options structures, Greeks and payoff math"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Options Lab

Explain options structures, Greeks and payoff math.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/options-lab` |
| Path | `optional-skills/research/options-lab` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Options`, `Derivatives`, `Greeks`, `Education` |
| Related skills | [`market-desk`](../../bundled/research/research-market-desk.md), [`position-diary`](../../optional/research/research-position-diary.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Options Lab Skill

Teach and compute options structures on request: what a position pays at expiry for a range of
underlying prices, what the Greeks mean in plain words, and where the risk actually sits
(max loss, breakevens, assignment). It is an education and arithmetic skill — it never
recommends a trade, sizes a position for the user, or touches a brokerage.

## When to Use

- "Explain a covered call / iron condor / vertical spread."
- "What would this structure pay if the stock is at X at expiry?"
- "What does delta 0.3 mean here?"

## Prerequisites

- `terminal` for the payoff arithmetic (a five-line Python computation beats mental maths
  every time — run it, don't estimate).
- `web_extract` only when current chain quotes are asked for, with timestamp discipline from
  `market-desk`.

## How to Run

Define the legs → compute the payoff table at expiry → name breakevens and max loss → explain
the Greeks in one plain sentence each. Live quotes, when used, are labelled with their fetch
time like any other price.

## Quick Reference

| Piece | Form |
|---|---|
| Payoff | table at expiry across a price ladder |
| Breakevens | solved from the same numbers, shown |
| Greeks | plain-words sentence + directional meaning |

## Procedure

1. **Pin the structure.** Each leg: type (call/put), strike, expiry, long/short, premium paid
   or received (from the user or a fetched, timestamped quote). No premium, no arithmetic —
   say what is missing.
2. **Compute the payoff.** In `terminal`, a short Python script prints P&L at expiry across a
   ladder around spot/current. Include commissions only if the user states them.
3. **Name the geometry.** Max profit, max loss and every breakeven from the computed table —
   numbers, not adjectives.
4. **Explain the Greeks plainly.** Delta: expected $ move per $1 underlying move. Theta: rent
   paid per day. Vega: sensitivity to implied vol. Gamma: how fast delta itself moves. One
   sentence each, tied to *this* position's sign and size where computable.
5. **Name the traps.** Assignment (American exercise), pin risk at expiry, spread widening on
   illiquid series, and earnings IV crush — flagged where the structure is actually exposed.
6. **Close neutral.** Summary of mechanics and arithmetic. No "good trade" verdicts; the user
   decides, the lab computes.

## Pitfalls

- Premiums from memory are fiction: user-supplied or fetched-and-timestamped only.
- Payoff at expiry is not live P&L: before expiry, time value matters — say which picture is
  drawn.
- Multi-leg open orders fill at different prices; the lab computes the stated fills, and says
  so.
- Retail-options education still carries real risk language: max loss in dollars, every time.

## Verification

- The payoff table recomputes from the stated legs and premiums, breakevens match the table's
  zero crossings, and no recommendation language appears.
