---
title: "Game Desk Ops — Steam store data, prices, news, player counts and Epic freebies"
sidebar_label: "Game Desk Ops"
description: "Steam store data, prices, news, player counts and Epic freebies"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Game Desk Ops

Steam store data, prices, news, player counts and Epic freebies.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/game-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `games`, `steam`, `epic`, `freebies`, `deals`, `prices`, `players`, `news`, `media` |
| Related skills | [`movie-desk-ops`](../../bundled/media/media-movie-desk-ops.md), [`price-watch`](../../bundled/productivity/productivity-price-watch.md), `fire-watch` |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Game Desk Ops

Look up Steam games, regional prices, current player counts, recent Steam news and
current Epic free games with the `game-desk` plugin (toolset `game-desk`:
`game_status`, `game_search`, `game_detail`, `game_freebies`, `game_news`,
`game_players`; CLI `eva game status|search|detail|freebies|news|players`).
All Steam endpoints used are keyless; nothing is purchased, downloaded or installed.

## When to Use

- The user asks about a video game: what it costs in CAD/USD, whether it is free,
  genres, developers/publishers, release date, Metacritic score or platforms.
- The user wants to search the Steam store by title or look up a game by Steam appid.
- The user asks "what's free on Epic right now?" or "what's on sale on Steam?" —
  use `game_freebies`.
- The user wants recent Steam news/patches for a game or how many people are playing
  it right now (`game_news`, `game_players`).
- The user asks whether a game is free-to-play or what region a price came from.

Do not use for Xbox/PlayStation/Nintendo/Switch eShop prices, in-game purchases,
game-key resale, PC hardware or movie/TV metadata (use `movie-desk-ops`). For general
shopping price tracking outside games use `price-watch`.

## Tools and CLI

- `game_status` (no args, no network) — sources and verification, default region
  (`CA`) and currency (`CAD`), optional key state, endpoints, limits, timeout,
  attribution and caveats. Returns `{ok, plugin, version, toolset, tools, region,
  currency, steam_key_configured, steam_key_source, timeout_seconds, sources,
  endpoints, settings, limits, attribution, epic_attribution, terms_urls, notes}`.
  Key values are never returned.
- `game_search` — args: `query` (required, ≤100 chars), `cc` (`CA` default | `US`;
  omitted uses the plugin `region` setting). Calls Steam `storesearch` with
  `term`, `cc`, `l=en`. Returns `{ok, source, query, region, currency, count,
  returned_by_api, total, skipped, unpriced, results, fetched_at, attribution,
  note, notes}`. Each result: `{appid, name, price, currency, platforms,
  image_url}`. `price` is final price in dollars (integer cents ÷ 100) or `null`
  when no price is listed for the region (a note is added); `platforms` is a list
  from `windows, mac, linux`. Returns the store's first page (usually 10 items).
- `game_detail` — arg: `appid` (positive integer Steam app id). Calls Steam
  `appdetails` with the plugin region setting (`CA` default). Returns `{ok,
  source, region, currency, result, fetched_at, attribution, note, notes}` with
  `result`: `{appid, name, type, short_description, developers, publishers,
  release_date, coming_soon, price, currency, original_price, discount_percent,
  is_free, genres, categories, metacritic, platforms, url, header_image}`.
  `metacritic` is `{score, url}` or `null`; `price`/`currency` are `null` for
  free-to-play or region-restricted titles with a note. Unknown appids return
  ToolError `reason: not_found`.
- `game_freebies` — arg: `cc` (`CA` default | `US`; omitted uses `region` setting).
  Fetches Epic's `freeGamesPromotions` storefront endpoint and Steam
  `featuredcategories` specials. Returns `{ok, source, region, currency, count,
  counts: {epic_freebies, steam_specials}, results, sources: {epic, steam},
  fetched_at, attribution, epic_attribution, note, notes}`. Each result:
  `{source, title, deal, original_price, final_price, discount_percent, ends,
  url, appid?, currency}`. Epic results (`source: "epic"`, `deal: "free"`) come
  first and only include currently active 100%-off offers; Steam results
  (`source: "steam"`, `appid` present, e.g. `deal: "35% off"`) are discounted
  featured specials, not free games. `ends` is UTC ISO or `null`. If Epic is
  unavailable it is omitted with `sources.epic.ok=false` and a note, while Steam
  results still return.
- `game_news` — args: `appid`, `limit` (1–10, default 5). Calls Steam
  `ISteamNews/GetNewsForApp/v2` with `count=limit&maxlength=300&format=json`.
  Returns `{ok, source, appid, limit, count, returned_by_api, skipped,
  total_news, results, fetched_at, attribution, note, notes}`. Each result:
  `{title, date, contents_short, url}`; `date` is UTC ISO, `contents_short` is
  HTML-stripped and truncated to about 240 characters.
- `game_players` — arg: `appid`. Calls Steam
  `ISteamUserStats/GetNumberOfCurrentPlayers/v1`. Returns `{ok, source, appid,
  current_players, player_count, fetched_at, attribution, note, notes}`. A
  missing count (`result != 1`) returns ToolError `reason: not_found`.

CLI mirrors the tools and accepts `--json`:

```text
eva game status [--json]
eva game search QUERY [--cc CA|US] [--json]
eva game detail APPID [--json]
eva game freebies [--cc CA|US] [--json]
eva game news APPID [--limit N] [--json]
eva game players APPID [--json]
```

`eva game` was checked against `eva --help` and the plugin registry on 2027-01-02:
no top-level `game`, `steam` or `epic` command conflicts. If a future plugin claims
`game`, re-register the CLI root as `game-desk`. CLI failures print `✗ …` and exit 1.

## Workflow

1. Resolve the title with `game_search`; keep the returned `appid` for
   `game_detail`, `game_news` and `game_players`.
2. For price questions, call `game_detail` and report the region/currency with the
   amount (e.g. "2.49 CAD in the CA store"). If `price` is `null`, say the store
   lists no price for that region instead of guessing 0 or "free".
3. For "what's free?", call `game_freebies`. Separate Epic free games (`source:
   epic`) from Steam discounted specials (`source: steam`) — only Epic entries are
   free; Steam specials are discounts. Mention that Epic's feed is unofficial.
4. When quoting a launch/offer end time or news date, present it as UTC ISO
   (`ends`, `date`) and note that Steam prices/offers can change before checkout.

## Caveats

- **Steam prices** come from the regional store API and may lag the store page or
  change; the final checkout price is authoritative. Integer cents are converted
  to dollars. Prices differ by region (`CA` = CAD, `US` = USD); `game_detail`
  always uses the plugin `region` setting (default `CA`), while `cc` on
  `game_search`/`game_freebies` overrides per call.
- **Null prices** mean the store returned no price for that region (free-to-play,
  unpriced, region-restricted or bundle-only). The response carries
  `price: null` and a note; do not invent a price.
- **Epic free games** come from an unofficial, undocumented public storefront
  endpoint (`https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions`),
  not an official Epic API. It can return 403, rate-limit or change shape without
  notice. The plugin degrades to Steam specials plus a note; confirm any offer on
  &lt;https://store.epicgames.com/> before telling the user it is claimable. Regional
  availability and deadline can differ.
- **Steam data** is subject to Valve's Steam Web API terms
  (&lt;https://steamcommunity.com/dev/apiterms>) and store terms; this plugin is not
  affiliated with or endorsed by Valve or Epic Games. Do not imply endorsement.
  News feeds can include external press articles, not only official announcements.
- **Keyless endpoints:** storesearch, appdetails, featuredcategories, Steam news
  and current players all answer without a key. An optional `steam_api_key`
  setting (env `STEAM_API_KEY`) is accepted for future keyed endpoints, but no
  current tool sends it; it is never echoed and redacted from errors.

## Privacy

- No account, login, purchase, download, cache, files or personal data. Each request
  sends only the query/appid/region plus a descriptive User-Agent over HTTPS to
  `store.steampowered.com`, `api.steampowered.com` or the Epic storefront endpoint.
- No telemetry, subprocesses or extra dependencies; production uses only the
  Python standard library (`urllib`, `urlencode`, timeouts).
- Images are returned as URLs only (Steam CDN / Epic CDN) and are never downloaded.

## Verify

Offline tests (fake fetcher + monkeypatched `urlopen`; no network):

```bash
cd /srv/eva-agent
timeout 300 uv run --with pytest --no-project python -m pytest \
  /srv/eva-market/plugins/game-desk/tests -q
```

Live endpoint checks (2027-01-02):

- `GET https://store.steampowered.com/api/storesearch/?term=portal&cc=CA&l=en` →
  HTTP 200, `{"total": 10, "items": [...]}`; items carry `type`, `name`, `id`,
  `price {currency, initial, final}` (integer cents; Portal 2 CAD 1249→249),
  `tiny_image`, `platforms`.
- `GET https://store.steampowered.com/api/appdetails?appids=620&cc=CA&l=en` →
  HTTP 200, `{"620": {"success": true, "data": {...}}}` with CAD `price_overview`
  and `is_free: false`; `appids=570` → `is_free: true` with no `price_overview`;
  `appids=999999999` → `{"999999999": {"success": false}}`.
- `GET https://store.steampowered.com/api/featuredcategories?cc=CA&l=en` → HTTP
  200; `specials.items` has 10 entries with `discount_percent`, `original_price`,
  `final_price` (cents), `currency`, `discount_expiration` (Unix seconds).
- `GET https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=620&count=5&maxlength=300&format=json`
  → HTTP 200, `appnews.newsitems` with `title`, `url`, `contents`, `date` (Unix);
  unknown appid → `{}`.
- `GET https://api.steampowered.com/ISteamUserStats/GetNumberOfCurrentPlayers/v1/?appid=620&format=json`
  → HTTP 200, `{"response": {"player_count": 4028, "result": 1}}`; unknown appid
  → `{"response": {"result": 42}}`.
- `GET https://store-site-backend-static-ipv4.ak.epicgames.com/freeGamesPromotions?locale=en-US&country=CA&allowCountries=CA`
  → HTTP 200, `data.Catalog.searchStore.elements` with one element (PAYDAY 3) on
  2027-01-02: `promotions.promotionalOffers` window 2026-12-31..2027-01-07,
  `discountPercentage: 0`, `price.totalPrice` CAD, `productSlug: "payday-3"`.
  Remember this endpoint is unofficial.
- Runtime: `game_status` reports `region: CA`, `currency: CAD`, verified sources and
  notes without any network call; `eva game status --json` mirrors it.
