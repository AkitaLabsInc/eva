---
title: "Crypto Pulse — Track crypto markets, flows and on-chain signals"
sidebar_label: "Crypto Pulse"
description: "Track crypto markets, flows and on-chain signals"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Crypto Pulse

Track crypto markets, flows and on-chain signals.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/crypto-pulse` |
| Path | `optional-skills/research/crypto-pulse` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Crypto`, `Bitcoin`, `Ethereum`, `Markets`, `On-chain` |
| Related skills | [`market-desk`](../../bundled/research/research-market-desk.md), [`event-impact`](../../optional/research/research-event-impact.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Crypto Pulse Skill

Take the pulse of crypto markets without the hype: prices with venue and timestamp, market
structure facts (ETF flows, funding, open interest where fetched), and the news actually
driving the move — rumours labelled as rumours. It reports the market; it never recommends
coins, entries or exits.

## When to Use

- "What's happening in crypto today?"
- "Did the BTC ETF flows reverse?"
- Explaining a sharp move in BTC/ETH/alts with cited causes.

## Prerequisites

- `web_search` / `web_extract` for price/flow pages and news; `fact-check` discipline for
  viral claims.
- `news-radar` state when a standing crypto watch exists.

## How to Run

Prices (venue + time) → structure (flows/funding/OI) → drivers (news, cited) → one-line tape
read. Social-media chatter is context, never evidence.

## Quick Reference

| Piece | Rule |
|---|---|
| Price | venue, pair, UTC timestamp, fetched |
| Flows | source named (filing, exchange data page) |
| Driver | news cited; rumour labelled rumour |

## Procedure

1. **Prices with provenance.** BTC/ETH (and named alts): quote page, venue, UTC time. Cross-
   venue spreads get stated when material; a lone screenshot price is not a quote.
2. **Structure.** ETF net flows (latest filing/data page, date stated), futures funding/OI
   where a fetched source prints them, stablecoin supply direction if a source covers it.
   Absence of a figure is declared.
3. **Drivers.** Search the news for the move: macro print (`macro-calendar`), regulation,
   exchange/issuer events, liquidations. Cite per `grounded-citations`; social posts are
   leads, not causes.
4. **Rumour hygiene.** Viral claims (hack, approval, whale) go through `fact-check`: primary
   source or "unverified rumour" label with the earliest traceable mention.
5. **Tape read.** One paragraph: trend over the stated horizon, volatility flavour (range,
   wicks), and what would change the read (a print, a filing date). No targets.
6. **Record.** Dated pulse entry in the user's crypto note; next pulse compares deliberately.

## Pitfalls

- "Whale bought" screenshots without chain/venue proof are noise; label them noise.
- 24/7 markets: every quote needs its UTC timestamp or it is archaeology.
- Exchange listing announcements ≠ endorsement; report the listing, not excitement.
- Leverage stats are regime descriptions, not predictions; liquidation cascades included.

## Verification

- Every price carries venue + timestamp, flows cite their filing/page, and each driver is
  either cited or honestly labelled rumour/unverified.
