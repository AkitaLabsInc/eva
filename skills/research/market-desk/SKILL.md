---
name: market-desk
description: "Daily market brief: indices, movers and what moved them."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Markets, Stocks, Briefing, Research, Daily]
    category: research
    related_skills: [earnings-radar, event-impact, morning-brief]
---

# Market Desk Skill

Open the day's market in one page: main indices, the names that actually moved, and — for the
big movers — the *why*, cited to the news that drove it. It assembles the morning picture from
fetched market pages; it never recommends buying or selling anything. Numbers are quoted with
their source and timestamp, because a stale quote presented as live is worse than none.

## When to Use

- "Market brief / what's moving today?"
- Pre-market or post-close summaries.
- The markets section of `morning-brief`.

## Prerequisites

- `web_search` / `web_extract` for index/mover pages and the news behind them.
- `grounded-citations` for attributing moves to causes.

## How to Run

Indices → top movers → causes for the top few → one-paragraph tape summary. Five minutes of
reading, one page of output.

## Quick Reference

| Piece | Rule |
|---|---|
| Quote | index value + % change + timestamp from the fetched page |
| Mover | % move and volume flavour, from one consistent source |
| Cause | news item cited; "no clear catalyst" is a valid answer |

## Procedure

1. **Timestamp everything.** Note when each page was fetched. Pre-market, intraday and close
   prints are different beasts; label which one the brief carries.
2. **Indices first.** The handful the user follows (default set if none named): level, % change
   today, and whether the move is broad or narrow (advancers known only if the source prints
   them — never invented).
3. **Top movers.** Biggest percentage movers among large, liquid names from a single consistent
   source. Micro-caps and illiquid oddities are excluded unless the user watches them.
4. **Causes.** For the top three movers, find the news (`web_search`): earnings, guidance,
   macro print, sector read-across — cited per `grounded-citations`. No catalyst found →
   write "no clear catalyst in fetched coverage", do not speculate.
5. **Tape line.** One paragraph: what kind of day it was (risk-on/off, rates-led, sector-led),
   supported by the fetched facts above. Opinion stays labelled as reading, not fact.
6. **Close with watch items.** Earnings, data prints or events in the next 48 h that could move
   the same names (cross-feed `earnings-radar` / `macro-calendar`).

## Pitfalls

- Never quote memorised prices or yesterday's close as today's tape.
- Percent moves without the base price and timestamp mislead; include them.
- A cause found for one mover does not explain the index; avoid narrative overreach.
- This brief is information, not advice: no buy/sell language, ever.

## Verification

- Every figure carries a fetched source + timestamp, the top movers' causes are cited or
  honestly absent, and the brief reads correctly as of its stated time.
