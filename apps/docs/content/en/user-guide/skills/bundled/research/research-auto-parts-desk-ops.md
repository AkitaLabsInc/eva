---
title: "Auto Parts Desk Ops — Look up car parts and build retailer search links"
sidebar_label: "Auto Parts Desk Ops"
description: "Look up car parts and build retailer search links"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Auto Parts Desk Ops

Look up car parts and build retailer search links.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/auto-parts-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `automotive`, `parts`, `shopping`, `amazon`, `canada`, `research` |
| Related skills | [`car-owner-desk-ops`](../../bundled/research/research-car-owner-desk-ops.md), [`price-watch`](../../bundled/productivity/productivity-price-watch.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Auto Parts Desk Ops

Parts lookup and marketplace finding through the `auto-parts-desk` plugin
(toolset `parts`): Amazon.ca / Amazon.com search results normalized to part
listings, plus verified retailer search links. No free OEM part-catalog API was
verified — fitment must be checked against the OEM part number or VIN.

## When to Use

- "Find brake pads for my 2018 Toyota Camry" / "How much is part MKD658?"
- Comparing Amazon.ca and Amazon.com listings (price, rating, review count).
- Building search links for Canadian and US retailers: Amazon, eBay, RockAuto,
  AutoZone, NAPA Canada, O'Reilly, Canadian Tire, PartSource.
- Locating a part by OEM/aftermarket part number across marketplaces.

Not for: ordering/purchasing, logging into retailers, guaranteed fitment, OEM
catalog lookups (no free API), repair diagnosis, or reading other retailers'
pages (only Amazon search pages are fetched; everything else is links).

## Prerequisites

- `auto-parts-desk` plugin installed and enabled; tools: `parts_status`,
  `parts_search`, `parts_links`. CLI: `eva parts status|search|links`.
- No API keys. Settings: `request_timeout_seconds` (default 20) and
  `cache_ttl_seconds` (default 120, `0` disables the in-process cache).
- Amazon search pages can block/captcha/change; do not promise live results.

## Quick Reference

| Need | Tool | Notes |
|---|---|---|
| Markets, retailers, caveats | `parts_status` | No network; shows honest verification status per retailer |
| Amazon listings | `parts_search(query, market?, limit?, min_price?, max_price?)` | `market` ca/com/both (default both); `limit` 1–10 per market (default 10); price filters client-side, no FX |
| Retailer search URLs | `parts_links(part_number?, query?, year?, make?, model?)` | `part_number` or `query` required; year 1900–2100; returns 10 `{retailer, url}` links |

`parts_search` result fields: `{market, asin, title, price, currency, rating,
review_count, url}`; `url` is `https://www.amazon.ca/dp/{ASIN}` or
`https://www.amazon.com/dp/{ASIN}`. Sponsored results are kept, duplicate ASINs
dropped, missing fields are `null`.

## Procedure

1. **Pin down the part first.** Get the OEM or aftermarket part number and the
   vehicle details (year, make, model, engine/trim, ideally VIN). If the user
   is unsure, use `car-owner-desk-ops` or the dealer/OEM to confirm the part
   number — do not guess fitment from a listing title.
2. **Check `parts_status` once** when unsure what is covered. It lists the two
   Amazon markets and all link builders, with honesty labels (`live`,
   `pattern`, `blocked`) and the no-free-OEM-API note.
3. **Build retailer links with `parts_links`.** Supply `part_number` when
   known, otherwise `query` (e.g. `"front brake pads"`), and append `year`,
   `make`, `model`. RockAuto uses part-number search when `part_number` is
   given, else its catalog path (`/en/catalog/{make},{year},{model}`). Open
   Canadian Tire / PartSource / NAPA Canada for Canada, AutoZone / O'Reilly
   for the US.
4. **Search Amazon with `parts_search`.** Use a specific query (part number +
   vehicle if known). Use `market="both"` to compare .ca and .com, `limit`
   1–10 per market, and `min_price`/`max_price` only for client-side trimming
   (the comparison is on displayed price; no currency conversion). Keep the
   returned `search_urls` and `retrieved_at`.
5. **Read the failure fields.** If `partial: true`, one market failed — name
   which (`errors[].market`, `reason`, `message`) and report the results from
   the market that worked. If the tool returns a `ToolError` with reason
   `amazon_unavailable`, give the user the `search_urls` from its details and
   stop retrying (blocks and rate limits get worse). Never invent listings.
6. **Report a comparison, not a verdict.** For each option show retailer,
   title, part number if visible, price + currency, rating/review count, and
   URL. Remind the user to verify fitment against the OEM part number/VIN and
   to check shipping, duties, taxes, returns and seller before buying.
7. **Never buy, log in or store credentials.** The plugin only reads public
   Amazon search pages; it does not add to cart, place orders or use affiliate
   links.

## Data Caveats

- **Amazon (verified live 2027-01-02):** `https://www.amazon.ca/s?k=brake+pads`
  returned HTTP 200 HTML (~2.0 MB, 161 `data-asin` nodes, 60
  `s-search-result` blocks) and Amazon.com ~1.1 MB with the same markup when
  fetched with a browser-like User-Agent. Amazon may instead return a
  `bm-verify` interstitial/captcha, HTTP 403/429/503 or changed markup. One
  page per market per search; a short in-process cache (default 120 s) keeps
  repeat searches polite.
- **Currency:** read per item. Amazon.com returned CAD-localized prices from
  the verification host; never assume `.com` is USD. `min_price`/`max_price`
  compare the displayed number in each item's own currency — no conversion.
- **Retailer links (verified 2027-01-02):** AutoZone
  (`/searchresult?searchText=`), Canadian Tire (`/en/search-results.html?q=`),
  PartSource (`/search?q=`) and RockAuto (`/en/partsearch/?partnum=` and
  `/en/catalog/{make},{year},{model}`) returned live results. eBay.ca/com
  (`/sch/i.html?_nkw=`), NAPA Canada (`/en/search?text=`) and O'Reilly
  (`/search?q=`) were bot-blocked to scripts; their patterns are confirmed
  from site links/indexed pages and are link-only. PartsAvatar.ca has no
  verified keyword-search URL (its site search resolves to category slugs) and
  is omitted — browse https://partsavatar.ca/ if needed.
- **No free OEM catalog API:** OEM catalogs are make-specific and usually
  gated or licensed. Use `parts_links` to search retailers and verify against
  a dealer or the OEM part number; do not claim an OEM lookup happened.
- **Amazon ToS / affiliate:** search pages are read only for user-requested
  parts research; not affiliated with Amazon, no affiliate links, no
  purchases, no logins, no stored credentials. Amazon's Conditions of Use
  apply.
- **Result quality:** results include sponsored placements (not
  recommendations), and titles can be wrong or universal-fit. Review count and
  rating are `null` when absent. `parts_links` fetches nothing and makes no
  price claims.

## Pitfalls

- Never fabricate a price, ASIN, part number, fitment or availability. If
  `amazon_unavailable`, hand over `search_urls`.
- Do not retry the same blocked search in a loop; wait or use a retailer link.
- `parts_links` with neither `part_number` nor `query` returns ToolError
  `missing_query`; a year outside 1900–2100 returns `invalid_year`.
- When a price filter is set, items with no parsed price are excluded — say so
  if the count looks low.
- RockAuto keyword-only links open the catalog root; supply `make` (and ideally
  `year`, `model`) for a catalog path.
- Don't treat the cheapest or sponsored listing as the correct part; fitment
  and part number come first.
- Respect `limit` 1–10 per market; don't promise more than 10 results per
  market.

## Verify

- `eva parts status --json` — markets, retailers, verification labels, limits.
- `eva parts links --part-number MKD658 --year 2018 --make Toyota --model Camry --json`
  — all 10 retailer links; RockAuto uses `/partsearch/?partnum=`.
- `eva parts search "brake pads" --market ca --limit 5 --json` — live Amazon
  search (may return `amazon_unavailable` if Amazon blocks; that is honest).
- Offline tests:
  `cd /srv/eva-agent && uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/auto-parts-desk/tests -q`
