---
title: "Fantasy League Manager — Run a fantasy league: draft, waivers, lineups and trades"
sidebar_label: "Fantasy League Manager"
description: "Run a fantasy league: draft, waivers, lineups and trades"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Fantasy League Manager

Run a fantasy league: draft, waivers, lineups and trades.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/productivity/fantasy-league-manager` |
| Path | `optional-skills/productivity/fantasy-league-manager` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Fantasy Sports`, `Draft`, `Waivers`, `Lineups`, `Trades` |
| Related skills | [`sports-betting-lab`](../../optional/research/research-sports-betting-lab.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md), [`position-diary`](../../optional/research/research-position-diary.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Fantasy League Manager Skill

Adamantium (FreeBSD-based Workstation and Core) is fully supported: this skill runs there unchanged on the standard FreeBSD tools.

Manage a season-long fantasy team as a small, disciplined operation: league settings pinned,
draft board built from fetched projections, weekly waiver and lineup decisions made from current
news and injuries, and trades evaluated in the league's own scoring. It prepares decisions; the
league platform and the final clicks stay with the user. If the league carries entry fees or
prizes, the budget rule below applies exactly as written.

## When to Use

- "Prep my draft / rank my sleepers."
- "Who should I pick up / start / trade for?"
- Weekly waiver-wire and lineup checks during a season.

## Prerequisites

- `web_search` / `web_extract` for current projections, injury news and schedules.
- `terminal` for scoring arithmetic (replacement-level tiers, trade value gaps).
- `write_file` / `read_file` for the league state file (settings, roster, keepers, standings).

## How to Run

Setup once (format and rules are the constitution) → draft plan → weekly loop: news → waivers →
lineups → trades → review. Every player claim traces to a fetched source with its date.

## Quick Reference

| Piece | Rule |
|---|---|
| Scoring format | pinned in the state file; all values computed in it |
| Draft tiers | projection minus replacement level, by position |
| Weekly loop | injuries first, waivers second, lineups third |

## Procedure

1. **Pin the league.** Sport, roster slots, scoring (PPR/half/standard or category weights),
   keeper/dynasty rules, draft date and type (snake/auction), trade deadline and playoff weeks.
   Write it to the state file. Values computed in any other format are worthless; never mix.
2. **Budget rule (if money is involved).** Entry fees and any side stakes are an entertainment
   budget with a hard season cap recorded in the state file. The skill never suggests chasing
   losses with extra leagues or bigger side bets.
3. **Build the draft board.** Fetch current projections from named sources (2+ when they
   disagree materially). Compute tier breaks by position using replacement level for the
   league's roster size: value over replacement decides draft order more than raw totals.
   Bye weeks and schedule strength are noted per player, dated.
4. **Auction values (auction drafts).** Stars-and-scrubs arithmetic from the same tiers:
   nominated price = projection value share of the remaining pool, with a stated reserve for
   the final roster spots. Run the numbers in `terminal`; never eyeball a budget.
5. **Weekly waiver pass.** Injury/news first (`web_extract` on beat-reporter or team sources),
   then the wire ranked by role change (starter promotion, target/share shift) over raw
   counting-stats noise. Each pickup states: drop candidate, expected role, and the week it
   must pay off by.
6. **Lineup decisions.** Start/sit by the league scoring projection, matchup and injury status
   as fetched that week. A "gut start" over a healthy favourite needs a stated reason in the log.
7. **Trade evaluation.** Value both sides in the pinned scoring, include bye-week and schedule
   fit, and the roster-slot cost of consolidation. Present the gap and the risk (injury-prone
   asset, expiring keeper value); the user accepts or declines.
8. **Review weekly.** Standings, category/points trends, waiver hit rate, and one adjustment
   for next week. Filed in the state file so the season has a memory.

## Pitfalls

- Projections differ by source and go stale fast: fetch date rides with every board.
- A player's news can be priced in already; check whether the wire has already moved before
  recommending the pickup.
- Playoff weeks are a different optimisation target than the regular season; late-season moves
  are judged on weeks that matter.
- No player data from memory: names, stats and injury statuses come from fetched pages or the
  user's own league exports.

## Verification

- Roster counts match the pinned slot rules, draft values recompute from the stated projections
  and replacement levels, and every weekly decision names its fetched source and date.
