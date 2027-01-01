---
title: "Price Watch — Track a price and alert only on a real drop"
sidebar_label: "Price Watch"
description: "Track a price and alert only on a real drop"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Price Watch

Track a price and alert only on a real drop.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/price-watch` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Prices`, `Shopping`, `Alerts`, `Watches` |
| Related skills | [`product-price-monitor`](../../bundled/productivity/productivity-product-price-monitor.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Price Watch Skill

Watch one purchasable item at a time and ping only when its all-in price genuinely falls past
the threshold. It builds on the `product-price-monitor` contract (exact item, normalised
price, cooldown) and adds a persistent price history, so a "drop" is proven against past
observations — not one possibly-misread page. It never buys anything.

## When to Use

- "Tell me when this drops below $X."
- A scheduled tick asks for the price-watch check.
- "Has that graphics card come down yet?"

## Prerequisites

- `web_extract` or `browser_exec` for the listing page.
- A watch state file per item under the profile home (created on setup).
- `cronjob_manage` for the recurring check; see `product-price-monitor` for the job shape.

## How to Run

Setup once in the foreground (exact item, threshold, baseline fetch), then a scheduled tick per
watch: fetch, normalise, append to history, compare, alert only on a true crossing.

## Quick Reference

| Piece | Where |
|---|---|
| Watch contract | `price-watches/<slug>.json` (item, threshold, currency) |
| History | append-only observations in the same file |
| Alert | fires once per crossing, then cooldown |

## Procedure

1. **Define the exact item.** Source URL/provider, variant, condition, seller and any login or
   membership assumptions, per `product-price-monitor`. Two variants must never be confusable.
2. **Set the rule.** Currency, all-in vs listed price, maximum acceptable price, minimum
   meaningful drop (absolute or percent), and cooldown days. Write it into the contract file.
3. **Baseline.** Fetch the live listing now (`web_extract`/`browser_exec`), record the
   normalised all-in price with timestamp and source. Do not schedule until this fetch works.
4. **Tick.** Re-fetch, normalise the same way, append the observation. Compare against the
   last *alerted* price, not the last observation, so slow drifts alert once, at the end.
5. **Alert or stay silent.** On a true crossing: one message with old price, new price, the
   drop, the source and the date. Otherwise no message at all — silence is the design.
6. **Report history on ask.** "Show me the price history" prints the observation series (date,
   price) and the lowest seen, straight from the state file.

## Pitfalls

- Compare all-in prices only; a listed-price cut with higher shipping is not a drop.
- A page that fails to load, or a variant mismatch, is a failed observation — record it as
  such, never as a price of zero.
- Respect site terms and rate limits: one fetch per tick, sane cadence, no scraping bursts.
- Do not re-alert inside the cooldown even if the price wobbles around the threshold.

## Verification

- The history shows every fetch (success or failure) and the baseline matches the live page.
- A synthetic crossing (threshold just above the last price) produces exactly one alert.
