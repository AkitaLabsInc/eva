---
title: "Olg Lottery Manager — Track OLG draws, tickets, budget and results responsibly"
sidebar_label: "Olg Lottery Manager"
description: "Track OLG draws, tickets, budget and results responsibly"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Olg Lottery Manager

Track OLG draws, tickets, budget and results responsibly.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/productivity/olg-lottery-manager` |
| Path | `optional-skills/productivity/olg-lottery-manager` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `OLG`, `Lottery`, `Ontario`, `Budget`, `Responsible Play` |
| Related skills | [`receipt-runner`](../../bundled/productivity/productivity-receipt-runner.md), [`position-diary`](../../optional/research/research-position-diary.md), [`price-watch`](../../bundled/productivity/productivity-price-watch.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# OLG Lottery Manager Skill

Adamantium (FreeBSD-based Workstation and Core) is fully supported: this skill runs there unchanged on the standard FreeBSD tools.

Keep OLG lottery play organised and honest: a fixed entertainment budget, a ticket-and-draw
ledger, results checked against official OLG pages, and monthly spend-versus-winnings totals —
so lottery stays a small, deliberate pastime with a paper trail. This skill never buys tickets,
never holds OLG account credentials, and never suggests that any number choice improves the
odds. Lottery products are for adults 19+ in Ontario; play only through official OLG channels.

## When to Use

- "Log my Lotto Max tickets / check my numbers."
- "How much have I spent on the lottery this month?"
- Draw reminders and result checks for ongoing tickets or subscriptions.

## Prerequisites

- `web_search` / `web_extract` for official OLG game pages (rules, draw days, results).
- `write_file` / `read_file` for the lottery ledger under the profile home.
- `terminal` for totals and any unbiased pick generation the user requests.

## How to Run

Budget first (non-negotiable), then log every ticket as bought, verify results from official
pages only, and close the month with totals. This skill records and reminds; purchasing,
claiming and account actions happen outside it, by the user.

## Quick Reference

| Piece | Rule |
|---|---|
| Budget | monthly entertainment cap + loss limit, set before logging |
| Ledger | game, draw date, numbers, cost, channel as user states |
| Results | official OLG page fetched; never a third-party screenshot |

## Procedure

1. **Set the envelope first.** Monthly play budget and a hard loss limit, written into the
   ledger header. When the cap is reached, logging continues but new-ticket reminders stop and
   the month close says the cap was hit. Chasing losses is called what it is, gently and once.
2. **Log tickets as bought.** Game, draw date, numbers selected, ticket cost, and channel
   (retailer or online, as the user states). Subscriptions are logged per draw they cover — a
   forgotten subscription is still spend.
3. **Verify games from official pages.** Draw days, number ranges, pick counts and prize tiers
   are fetched from OLG's own game pages at setup and re-fetched when a game changes. Rules
   from memory or aggregator sites are not used.
4. **Number picking, honestly.** Quick Picks and personal numbers have identical odds; past
   draws do not make numbers "due"; birthdays do not improve anything. If the user wants picks
   generated, use `terminal` with a proper random source and state that the draw remains
   independent — every combination is equally likely.
5. **Check results officially.** After each draw, fetch the official results page and match the
   logged tickets line by line. Wins are recorded with prize tier as published; claimed vs
   unclaimed status is the user's to confirm with OLG.
6. **Syndicates and groups.** If tickets are shared, log each member's share and the agreed
   split rule as stated by the group. The ledger records shares; it does not adjudicate disputes.
7. **Month close.** Totals: spent, returned, net, ticket count, cap status. One honest line if
   net is negative (it almost always is) and a PlaySmart reminder: play for entertainment, and
   if it stops being fun, OLG's responsible-play tools and provincial support services exist —
   fetched-named, not paraphrased from memory.

## Pitfalls

- Never present a strategy, pattern, or "hot numbers" method as improving odds. There is none.
- Third-party result sites and screenshots misprint regularly; official OLG pages only.
- A subscription quietly renewing past the budget cap is a ledger bug this skill exists to catch.
- Tax and claiming questions get routed to official OLG/CRA guidance pages, fetched — never
  answered from memory.

## Verification

- Ledger totals recompute from the ticket lines, every result check cites an official page
  fetched that run, and the month close states cap status plainly.
