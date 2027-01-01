---
title: "Amazon Price Watch — Watch Amazon prices with history, variants and alerts"
sidebar_label: "Amazon Price Watch"
description: "Watch Amazon prices with history, variants and alerts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Amazon Price Watch

Watch Amazon prices with history, variants and alerts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/amazon-price-watch` |
| Version | `1.1.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Amazon`, `Prices`, `Deals`, `Shopping`, `Alerts` |
| Related skills | [`price-watch`](../../bundled/productivity/productivity-price-watch.md), [`product-price-monitor`](../../bundled/productivity/productivity-product-price-monitor.md), [`receipt-runner`](../../bundled/productivity/productivity-receipt-runner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Amazon Price Watch Skill

Adamantium (FreeBSD-based Workstation and Core) is fully supported: this skill runs there unchanged on the standard FreeBSD tools.

Track specific Amazon products — exact variant, seller and condition — with a price history,
an all-in delivered target, and alerts only on genuine drops. Amazon pages resist naive
fetching and wear fake discounts proudly, so this skill is built around identity discipline
(ASIN + variant + seller) and honest observations: fetched when possible, user-supplied when
not, never invented.

A local watchlist app ships beside this skill at
`templates/amazon-price-watch.html`: a single self-contained page (no network calls of its
own) that stores watches and price history in the browser's local storage, draws a sparkline
per watch, and imports/exports JSON. Enter observations by hand or import a complete backup.
The page does not fetch prices or send alerts. Keep the scheduled check and delivery in Eva.

Record the marketplace, ASIN, variant, seller and condition on separate watches for distinct
offers. Export before importing. Each entry needs `name`, a nonnegative numeric `target` and
at least one `history` observation with an ISO date string `at` and a nonnegative numeric `price`.
Use a three-letter `currency` code (default CAD). Keep failed checks in the skill ledger.
One invalid entry rejects the whole import. Confirming a valid import replaces the list.

## When to Use

- "Watch this Amazon product and tell me when it's under $X."
- "Has the price dropped on this ASIN?"
- Deal verification: is this Prime Day / coupon price actually good?

## Prerequisites

- `web_extract` / `browser_exec` for listing checks where the page allows it.
- `write_file` / `read_file` for the watch state file, and the template app above when the
  user wants a visual watchlist.
- `cronjob_manage` for the recurring check, as in `price-watch`.

## How to Run

Pin the exact item once → baseline all-in price → scheduled checks → alert on a true crossing
only. The state file (and optionally the local app) is the memory; the chat is the alert.

## Quick Reference

| Piece | Rule |
|---|---|
| Identity | ASIN + variant + seller + condition, always |
| Price | all-in delivered: item + shipping − real coupons |
| History | every check logged, even failures |

## Procedure

1. **Pin the exact item.** Marketplace (amazon.ca/.com/…), ASIN, variant (size/colour/config),
   seller type (Amazon vs marketplace), condition (new/used/refurb), and currency. Two variants
   can never share a watch.
2. **Normalise the price.** Delivered all-in: list price after instant coupons the user
   qualifies for, plus shipping to the user's postal/ZIP area as the page states. Subscribe &
   Save is recorded as its own variant with the discount condition attached — never blended
   into the one-time price.
3. **Baseline honestly.** Fetch the page (`web_extract`, else `browser_exec` in the user's own
   session). If Amazon blocks the fetch, record the user-supplied price from a screenshot or
   paste and label its source. A baseline without provenance does not start a watch.
4. **Discount hygiene.** Strikethrough "list prices" are marketing until proven real: compare
   against the recorded history, not the crossed-out number. Coupon-clipping requirements and
   basket conditions are printed beside any deal claim.
5. **Schedule and check.** Create the recurring tick per `price-watch` with a sane cadence.
   Each check appends: timestamp, all-in price, seller/condition if changed, fetch success or
   failure reason. Seller changes are findings, not noise — a third-party seller at the target
   price is a different offer.
6. **Alert on crossings only.** Target hit (all-in ≤ target), or a genuine drop past the user's
   minimum-meaningful threshold: one alert with old/new price, variant, seller, and the
   history low. Cooldown applies. Silence otherwise.
7. **Sync the app if used.** Mirror the watch into `templates/amazon-price-watch.html` state
   (export/import JSON) so the visual history and the ledger agree; state which is master.

## Pitfalls

- Amazon blocks scrapers and varies prices per account/session: a failed fetch is recorded as
  failed, never filled with a guessed price or a CAPTCHA workaround.
- Same ASIN, different seller or condition is a different deal; pin all four or alert wrong.
- "Percentage off" claims are computed from the recorded history, not from Amazon's anchors.
- This skill never buys, bids to snipe auctions, or uses account credentials.

## Verification

- The state file shows the pinned identity, a sourced baseline, and a timestamped observation
  series; any alert's old/new prices both trace to recorded observations.
