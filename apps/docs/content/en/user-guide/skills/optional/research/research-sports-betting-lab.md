---
title: "Sports Betting Lab — Evaluate sports bets: odds, EV, vig and bankroll risk"
sidebar_label: "Sports Betting Lab"
description: "Evaluate sports bets: odds, EV, vig and bankroll risk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Sports Betting Lab

Evaluate sports bets: odds, EV, vig and bankroll risk.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/sports-betting-lab` |
| Path | `optional-skills/research/sports-betting-lab` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Sports Betting`, `Odds`, `Expected Value`, `Bankroll`, `Responsible Play` |
| Related skills | [`position-diary`](../../optional/research/research-position-diary.md), [`arbitrage-scout`](../../optional/research/research-arbitrage-scout.md), [`market-desk`](../../bundled/research/research-market-desk.md), [`fantasy-league-manager`](../../optional/productivity/productivity-fantasy-league-manager.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Sports Betting Lab Skill

Adamantium (FreeBSD-based Workstation and Core) is fully supported: this skill runs there unchanged on the standard FreeBSD tools.

Evaluate a sports bet the way a risk desk would: convert the odds, name the breakeven
probability and the bookmaker's margin, compute expected value only against a probability the
user can source, and size the risk honestly against a stated bankroll. It is a mathematics and
record-keeping lab — it never makes picks, never promises profit, and never talks anyone into
a bet. Wagering happens only where it is legal and age-appropriate, through regulated
operators, with money the user can afford to lose entirely.

## When to Use

- "What does these odds actually mean / what EV is this?"
- "How much margin is the book taking here?"
- Reviewing a bet slip's maths before the user decides.
- Logging settled bets for an honest monthly review.

## Prerequisites

- `terminal` for all arithmetic — odds conversion, vig and EV are computed, never estimated.
- `web_extract` only when the user asks to fetch a current line, with venue and timestamp.
- `position-diary` for the settled-bet ledger when the user keeps one.

## How to Run

Intake the slip exactly as written → convert and compute → stress the probability input →
record the decision maths. No probability source, no EV claim: the lab says so and stops.

## Quick Reference

| Piece | Form |
|---|---|
| Breakeven | implied probability from the offered odds |
| Vig | bookmaker margin across the market's sides |
| EV | only with a sourced probability, assumptions printed |

## Procedure

1. **Guardrails first, every time.** Legal and age-appropriate in the user's jurisdiction,
   regulated operator only, entertainment budget with a hard loss limit set before any maths.
   No credit, no chasing losses, no in-play revenge betting. If any of these is absent, the
   lab's answer is the guardrail conversation, not arithmetic.
2. **Intake the slip verbatim.** Market, selection, odds format and value, stake the user is
   considering, limits and void rules as printed. Parlays are flagged: correlated legs multiply
   margin, and the lab shows the combined breakeven explicitly.
3. **Convert and compute.** In `terminal`: decimal/American/fractional conversion, implied
   probability, and the market vig where both sides are available. Print inputs alongside
   outputs.
4. **EV, honestly.** Expected value is computed only if the user supplies a probability
   estimate *and* its basis (their model, a sourced projection). The lab then shows EV per unit,
   the sensitivity (what the estimate must be to break even), and how wrong the estimate can be
   before the bet turns negative. No sourced probability, no EV number.
5. **Risk sizing as education.** If asked, show fractional-Kelly arithmetic as a risk concept
   with its assumptions and its ruin warnings, capped by the user's stated per-bet risk limit —
   presented as maths, never as a recommended stake.
6. **Line shopping note.** Where the user has multiple legal books, the same market at different
   prices is compared with timestamps; stale or suspended lines are excluded, not averaged in.
7. **Record and review.** Settled bets go to the diary with odds taken, closing line if known,
   and result. Monthly review uses the ledger: yield, average odds, and closing-line value as
   recorded facts — a memory of "being sharp" is not evidence.

## Pitfalls

- A tipster's confidence is not a probability input; unsourced certainty gets no EV.
- Odds boosts and profit boosts carry conditions (legs, caps, wagering) that change the maths —
  read the printed terms before computing.
- Cash-out values are the book's price, not fairness; the lab does not validate them as value.
- Past results, streaks and "due" narratives are not inputs. Closing-line value is recorded,
  not worshipped.

## Verification

- Every conversion and EV recomputes from the printed inputs in `terminal`, assumptions are
  stated beside results, and no pick or profit promise appears anywhere in the output.
