---
name: commodity-watch
description: "Track energy, metals and agriculture drivers and prices."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Commodities, Energy, Metals, Agriculture, Markets]
    category: research
    related_skills: [event-impact, macro-calendar, fx-correlations]
---

# Commodity Watch Skill

Track the commodity complexes that move the world — energy, metals, agriculture — from the
supply/demand facts up: inventories, outages, weather, policy and shipping. Prices come from
fetched pages with timestamps; drivers come from primary-ish sources (exchange/agency reports
and reputable coverage), each cited. It never calls direction.

## When to Use

- "Why is oil/gas/wheat moving?"
- Weekly commodity digest for the `morning-brief` or `news-radar`.
- Cross-checking an inflation print's commodity inputs.

## Prerequisites

- `web_search` / `web_extract` for price pages and agency reports.
- `deep-read` for long reports (EIA/OPEC/USDA-style releases when fetched).

## How to Run

Prices stamped → the physical fact of the week → demand/policy colour → read-across to FX and
equity sectors, carefully labelled.

## Quick Reference

| Complex | Usual drivers to check first |
|---|---|
| Energy | inventories, OPEC+ signals, outages, shipping |
| Metals | mine supply, China demand, dollar, rates |
| Agriculture | weather vs crop calendars, export policy, stocks |

## Procedure

1. **Prices with stamps.** Benchmark contract, level, day/week change, fetch time, from one
   consistent page per complex. Front-month vs deferred stated when the curve matters.
2. **The physical fact.** Inventories drawn/built, outage announced, harvest revision,
   export restriction — from the agency/exchange source itself where fetched, otherwise
   reputable coverage *named as such*.
3. **Demand and policy colour.** PMI/industrial reads, tariffs, strategic-stock moves: only
   with sources and dates; politician quotes are labelled proposals, not enacted policy.
4. **Curve structure.** Backwardation/contango where a fetched term structure prints it, in one
   plain sentence. Storage economics explained, not implied.
5. **Read-across, labelled.** Which currencies (`fx-correlations`) and sectors feel it, as
   correlation-with-cause reasoning, hedged verbs ("tends to", "historically coincides").
6. **Calendar ahead.** Report dates, OPEC-style meetings, crop-report dates from
   `macro-calendar` sources, dated.

## Pitfalls

- Spot headlines ("oil spikes") without contract + timestamp are not data.
- Seasonal patterns (driving season, harvest) are background, not explanations for today's tick.
- Single-source rumours of outages get `fact-check` treatment before they dress the digest.
- Currency denomination effects: a dollar-driven move is partly an FX story; say so.

## Verification

- Every price carries contract + timestamp, every driver cites its source type honestly, and
  the curve sentence matches the fetched structure.
