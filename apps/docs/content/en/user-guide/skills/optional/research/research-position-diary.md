---
title: "Position Diary — Keep a trade journal: thesis, entry, exit, lesson"
sidebar_label: "Position Diary"
description: "Keep a trade journal: thesis, entry, exit, lesson"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Position Diary

Keep a trade journal: thesis, entry, exit, lesson.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/position-diary` |
| Path | `optional-skills/research/position-diary` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Journal`, `Trading`, `Diary`, `Review`, `Records` |
| Related skills | [`options-lab`](../../optional/research/research-options-lab.md), [`market-desk`](../../bundled/research/research-market-desk.md), [`receipt-runner`](../../bundled/productivity/productivity-receipt-runner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Position Diary Skill

Keep the user's own trade/position journal honest: thesis written *before* entry, the plan
(invalidation, size logic as the user states it), the exit reason, and a cold review line —
all dated, all theirs. It records and reflects; it never trades, never sizes positions for the
user, and never rates their decisions as good or bad trades.

## When to Use

- "Log this trade/position." (before or after the fact)
- "Review my last month of trades."
- Pre-trade sanity pass: "here's my thesis, poke holes."

## Prerequisites

- `write_file` / `read_file` for the diary file (one dated ledger under the profile home).
- `terminal` only for arithmetic the user asks for (risk-percentage of stated capital, R
  multiples from stated numbers).

## How to Run

Thesis → plan → outcome → review. Entries are append-only; corrections are new lines, never
edits to history. A missing pre-trade thesis is logged as missing, not backfilled.

## Quick Reference

| Field | Captured |
|---|---|
| Thesis | the edge in one or two sentences, dated before entry |
| Plan | invalidation, exit conditions as user states them |
| Review | what the thesis got right/wrong, one line |

## Procedure

1. **Open the entry at decision time.** Instrument, direction, thesis (the reason, sourced
   where the user sources it), and the date/time the decision was made. Backfilled entries are
   labelled "logged late" with the real decision time if known.
2. **Record the plan as stated.** Invalidation level/event, intended exits, size in the user's
   own framing (units, or % of capital if they give it). The diary stores their plan; it does
   not improve it unasked.
3. **Close with the reason.** Exit price(s) as user reports, exit reason verbatim-ish (plan hit,
   invalidation hit, discretionary), and hold duration computed from the timestamps.
4. **Review line, cold.** Thesis vs outcome: which premise held, which broke, what the diary
   itself shows (e.g. "third stopped-out earnings play"). Behaviour patterns are observations
   with counts, not judgements.
5. **Periodic review.** Month-end: expectancy in R or % as user units allow, best/worst by
   thesis *type*, discipline flags (plan deviations counted). Numbers recompute from the diary
   file, stated inputs only.
6. **Pre-trade hole-poking (on ask).** Read the thesis back against `fact-check` standards:
   sourced claims, stated invalidation, known scheduled catalysts (`macro-calendar`,
   `earnings-radar`). Gaps are listed; the decision stays the user's.

## Pitfalls

- Never fabricate entry/exit prices: user-reported or fetched-and-timestamped, labelled which.
- Sunk-cost soothing ("it will come back") has no place in a review line; evidence only.
- Tax/loss thoughts are the user's accountant's domain; the diary records, it does not advise
  on deductibility.
- Diary contents are private: no summary of it leaves the profile home without explicit ask.

## Verification

- Entries are dated, append-only, thesis precedes outcome in the file, and monthly numbers
  recompute from the recorded inputs.
