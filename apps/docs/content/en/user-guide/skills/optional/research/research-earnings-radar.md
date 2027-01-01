---
title: "Earnings Radar — Track earnings dates, surprises and guidance changes"
sidebar_label: "Earnings Radar"
description: "Track earnings dates, surprises and guidance changes"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Earnings Radar

Track earnings dates, surprises and guidance changes.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/earnings-radar` |
| Path | `optional-skills/research/earnings-radar` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Earnings`, `Stocks`, `Reporting`, `Research` |
| Related skills | [`market-desk`](../../bundled/research/research-market-desk.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Earnings Radar Skill

Watch the earnings calendar for a named watchlist and report what actually landed: dates,
the print versus consensus (from fetched sources), guidance changes, and the stock's reaction —
each figure cited. It tracks and explains reports; it never forecasts them as advice and never
presents whisper numbers as fact.

## When to Use

- "When does X report?" / "What happened in Y's earnings?"
- A scheduled tick before/after a report date.
- Building the week's earnings map for `market-desk`.

## Prerequisites

- `web_search` / `web_extract` for calendar pages and earnings releases; `deep-read` for the
  release itself.
- A watchlist state file under the profile home (tickers, report-date conventions).

## How to Run

Calendar first, then the print, then guidance, then reaction. Every number traced to the
release or a reputable summary with the consensus source named.

## Quick Reference

| Piece | Source |
|---|---|
| Date | exchange/company calendar page, fetched and dated |
| Print | the release (`deep-read` it) |
| Reaction | price % move with timestamp, cited |

## Procedure

1. **Confirm the date.** Fetch the calendar source; note confirmed vs estimated. Companies move
   dates; a stale calendar entry is a finding, not a schedule.
2. **Read the print.** `deep-read` the release: revenue, EPS (GAAP and adjusted as printed),
   the segment or metric the company emphasises, and any one-offs the release itself flags.
3. **Compare honestly.** Consensus from a named source with its as-of date. "Beat by X" requires
   both numbers on the page; without a consensus source, report the print alone.
4. **Guidance is the story.** Raised / lowered / withdrawn / reaffirmed — quoted exactly.
   Guidance changes usually dwarf the print in importance; say so when they do.
5. **Reaction with timestamp.** Post-report move at a stated time (after-hours print or next
   open), attributed to the fetched quote page. No price memory.
6. **Record.** Watchlist file gains: date, print lines, guidance verdict, reaction — the
   history the next quarter compares against.

## Pitfalls

- Adjusted vs GAAP EPS confusion is the classic earnings-radar bug: label which is quoted.
- A "beat" with lowered guidance is a negative quarter in disguise; grade on both.
- Pre-announcements and conference-call colour belong in the record only when sourced.
- Do not annualise one quarter into a thesis; report the quarter.

## Verification

- Date, print and guidance each trace to a fetched source, consensus is named or absent by
  declaration, and the reaction quote carries its timestamp.
