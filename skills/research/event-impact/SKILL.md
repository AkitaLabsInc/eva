---
name: event-impact
description: "Trace breaking news into markets: who moved, why, what next."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Breaking News, Markets, Impact, Correlation, Events]
    category: research
    related_skills: [market-desk, news-radar, fact-check, fx-correlations]
---

# Event Impact Skill

When news breaks, trace the transmission into prices: which markets and names moved, by how
much, within what window — and separate the event's mechanical effect (a banned export, a
defaulted payment) from the sentiment wash around it. It works from fetched quotes and dated
reporting; the before/after is shown with timestamps, and lingering uncertainty is named
rather than narrated away. It explains impact; it never advises trading the event.

## When to Use

- A breaking story lands: "What did that do to markets?"
- Post-event reviews (election surprise, disaster, major default, policy shock).
- The "why did everything move at 14:32?" question.

## Prerequisites

- `web_search` / `web_extract` for the news timeline and market quotes.
- `fact-check` for the event's core claims before tracing effects.
- `grounded-citations` for attributing cause and effect.

## How to Run

Establish the fact base → timestamp the market window → measure moves on both sides → grade
the linkage (mechanical / sentiment / coincidence) → residual unknowns.

## Quick Reference

| Link grade | Meaning |
|---|---|
| Mechanical | contracts, bans, defaults force the move |
| Sentiment | risk repricing follows the headline |
| Coincidence | moves predate or outrun the news |

## Procedure

1. **Pin the event.** What happened, when it became public (timestamp), primary source.
   Viral versions get `fact-check` first; a misreported event traces into nothing.
2. **Set the window.** Pre-event close/print, first reaction window, current read — each
   fetched with timestamps. Moves are measured inside stated windows only.
3. **Measure across assets.** Equities (index + exposed names), rates, FX, relevant
   commodities (`commodity-watch`), crypto if material. Each with %/bp and timestamp.
4. **Grade the linkage.** Mechanical (sanctions bite specific exporters; a default reprices
   its curve) vs sentiment (broad risk-off wash) vs coincidence (the move started before the
   headline, or a scheduled print explains it better). Evidence quoted per grade.
5. **Second-order honesty.** Retaliations, policy responses and follow-on prints are *next*
   events; list them as watch items with dates (`macro-calendar`), not as folded-in facts.
6. **Write the trace.** Event line, window table, grades with reasons, residual unknowns. One
   page; the timeline is the spine.

## Pitfalls

- Post-hoc narration is the default failure: anything that moved "because of" the news needs
  timing evidence, not vibes.
- A market that does not move is data too (already expected, or judged immaterial) — report
  the dog that did not bark.
- Headline timestamps from rewrites drift; use the primary wire/release time when fetched.
- Retaliation spirals and policy pivots are scenarios: label them, date them, move on.

## Verification

- Every move states its window and source, every linkage grade cites its evidence, and the
  unknowns list is non-empty when the story is genuinely still unfolding.
