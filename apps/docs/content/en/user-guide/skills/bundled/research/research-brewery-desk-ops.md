---
title: "Brewery Desk Ops — Find breweries, cideries and brewpubs via Open Brewery DB (brewery-desk)"
sidebar_label: "Brewery Desk Ops"
description: "Find breweries, cideries and brewpubs via Open Brewery DB (brewery-desk)"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Brewery Desk Ops

Find breweries, cideries and brewpubs via Open Brewery DB (brewery-desk).

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/brewery-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `brewery`, `beer`, `cider`, `travel`, `local`, `directory`, `openbrewerydb`, `research` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`nearby-essentials-ops`](../../bundled/research/research-nearby-essentials-ops.md), [`recipe-scout-ops`](../../bundled/productivity/productivity-recipe-scout-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Brewery Desk Ops

Keyless brewery discovery through the `brewery-desk` plugin (toolset `brewery`),
backed by **Open Brewery DB**: search by name, city, state/province, country,
type or postal code; fetch one brewery's directory entry; list the accepted
brewery types. No API key. Setting: `request_timeout_seconds` (default 20,
5-120).

## When to Use

- "Find breweries in Toronto." / "What breweries are in Ontario?"
- "Any brewpubs named Dog near me?" / "Search for a brewery called X."
- "What's the address/website/phone for brewery ID ...?"
- "What types of breweries does the directory use?"
- Trip and local-discovery planning: shortlist candidate breweries to check
  before visiting.
- Not for: bars, cafés or restaurants (not systematically covered), beer menus,
  tap lists, opening hours, tours, reservations, ratings or availability. This
  is a directory of production locations, not a live bar inventory and not a
  booking/review service. Open Brewery DB has no distance-from-address filter in
  this plugin (API has `by_dist` but the four tools do not expose it) — resolve
  coordinates/locations with the `maps` skill instead.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `brewery_status` | none (no network) | `{ok, plugin, source, base_url, site, keyless, verified_on, timeout_seconds, tools, endpoints, coverage, rate_limits, rate_limit_notes, licensing, caveats, verified_notes, responsible_use}`. |
| `brewery_search` | `query?` (name), `city?`, `state?` (full name), `country?`, `type?`, `postal?`, `limit?` (1-25, default 10); at least one filter | `{source, endpoint, filters, count, limit, has_more, results: [{id, name, type?, address?, city?, state?, postal?, country?, lat?, lon?, phone?, website?}], fetched_at, notes}`. |
| `brewery_detail` | `id` (UUID) | `{id, name, type?, address?, address_2?, address_3?, city?, state?, state_province?, postal?, country?, lat?, lon?, phone?, website?, api_url, source, fetched_at, notes}`. |
| `brewery_types` | none (no network) | `{source, verified_on, count, types: [{value, description, documented, deprecated}], documented_filter_values, extra_observed_values, notes}`. |

CLI (all accept `--json`; errors print `✗ …` and exit 1):

```bash
eva brewery status --json
eva brewery search --city "Toronto" --type brewpub --json
eva brewery search --city "Toronto" --country "Canada" --limit 10 --json
eva brewery search --city "Portland" --state "Oregon" --type micro --json
eva brewery detail ae7b3174-8be8-4d53-a3a5-9b8240970eea --json
eva brewery types --json
```

## Workflow

1. **Orient** with `brewery_status` (no network) for coverage, rate limits and
   caveats.
2. **Pick filters:**
   - Name: `query="Dog"` — partial, case-insensitive, matches brewery names only.
   - Place: `city="Toronto"`, `state="Ontario"` (or `state="New York"`),
     `country="Canada"` / `"United States"`. `state` must be the **full** state or
     province name — `NY` is rejected with `invalid_state` (the API redirects
     invalid filters to its homepage instead of returning an error).
   - Type: call `brewery_types` first or use a known value: `micro`, `nano`,
     `regional`, `brewpub`, `large`, `planning`, `bar`, `contract`, `proprietor`,
     `closed`, `taproom`, `cidery`, `beergarden`.
   - Postal: `postal="90210"` (letters/digits/space/hyphen; Canadian codes work
     as a filter string but coverage is limited).
   - Combine filters freely (e.g. `city` + `type` + `country`); they map to the
     list endpoint's `by_city`, `by_type`, `by_country`, etc. `query` combined
     with other filters is sent as `by_name` (still partial).
3. **Read the results:** check `has_more`; if true, narrow the filters or raise
   `limit` (max 25) — don't paginate in a loop. Skip rows with `type: "closed"`
   when suggesting a visit.
4. **Detail:** `brewery_detail(id)` adds `address_2/3`, `state_province` and
   `api_url`. Missing `phone`/`website`/`lat`/`lon` means unknown, not absent.
5. **Before recommending a visit:** say the data is community-maintained and
   may be stale; check the brewery's own website/phone for hours and whether it
   is open. If a map is needed, hand coordinates to the `maps` skill.
6. **Responsible framing:** present results as a discovery shortlist, not an
   endorsement or drinking promotion; mention legal drinking age and not
   drinking and driving where relevant.

## Caveats and Limits

- **Coverage is uneven.** Live dataset (2027-01-02): 12,875 entries, **United
  States 8,476 (65.8%)**; Germany 1,447; Netherlands 841; Australia 514; Belgium
  478; Canada 283; New Zealand 243; South Africa 104; Portugal 72; Ireland 70;
  Finland 68; England 62; South Korea 62; many countries have only a handful.
  Absence from the dataset does **not** mean a brewery does not exist. US state
  coverage varies (California 919, Washington 530, Colorado 450, New York 420).
- **Community-maintained, imperfect.** Stale, closed, duplicate or misclassified
  entries exist; `closed` is a real type. README stats report 81.0% completeness
  (address 94%, website 89%, coordinates 88%, phone 87%).
- **Not a bar/cafe inventory.** Production breweries, cideries, brewpubs,
  taprooms and some beer gardens/bottleshops. No hours, menus, tap lists, tours,
  reservations, ratings or current operating status.
- **Filter quirks.** `by_state` requires full state/province names (no
  abbreviations). Name search (`query`/`by_name`/`/search`) matches names only,
  not cities or beer styles. Invalid filters return **HTTP 302 to the API
  homepage**, not a JSON error; the plugin detects the redirect and returns
  `invalid_filter` (client-side validation catches two-letter states and unknown
  types first). `/v1/breweries/autocomplete` is a 301 to `/search`; not used.
- **Type list.** Docs list 10 values (with `large` and `bar` deprecated); live
  dataset and `by_type` also accept `taproom`, `cidery`, `beergarden` — treated
  as `documented: false` in `brewery_types`.
- **Rate limits.** Docs claim no keys or rate limits, but live responses carried
  `x-ratelimit-limit: 120` / `x-ratelimit-remaining` headers (window
  undocumented). One request per call, no loops; for bulk use the project's
  `breweries.json`/`.csv`/`.sql` files rather than crawling.
- **Licensing.** `openbrewerydb/openbrewerydb` repo LICENSE is MIT (checked
  2027-01-02); attribute Open Brewery DB and link https://www.openbrewerydb.org/
  when republishing data.
- **Network.** Stdlib `urllib` only; HTTPS to `api.openbrewerydb.org/v1/breweries`
  only; per-call timeout and 4 MiB response cap; no telemetry, subprocesses or
  disk writes.

## Source (live-checked 2027-01-02 UTC)

- `GET https://api.openbrewerydb.org/v1/breweries?per_page=3&page=1` → 200 JSON
  array; first row `'s Antla Brauwirtshaus` (brewpub, Kronach, Germany,
  `ae7b3174-8be8-4d53-a3a5-9b8240970eea`). Fields include `address_1..3`,
  `state_province`, `postal_code`, `country`, `longitude`, `latitude`, `phone`,
  `website_url`, plus deprecated `state`/`street`.
- `by_city=toronto&per_page=2` → 200 (`3 Brewers`, `Amsterdam Barrel House`,
  Ontario, Canada, brewpub). `by_state=New%20York` → 200; `by_state=NY` → 302 to
  `https://api.openbrewerydb.org/`.
- `by_type=micro` → 200; `taproom`, `cidery`, `beergarden` → 200; `bogus` and
  `field` → 302 to homepage.
- `by_name=Dog&per_page=3` → 200 partial matches (2 Dogz and A Guy Brewing;
  Alpine Dog Brewing Co; Bad Bulldogs Brewery).
- `GET /v1/breweries/search?query=dog&per_page=3` → 200; first row `Dog & Pony
  Alehouse and Grill` (closed, Renton WA).
- `GET /v1/breweries/autocomplete?query=dog` → 301 to `/search?query=dog`.
- `GET /v1/breweries/ae7b3174-8be8-4d53-a3a5-9b8240970eea` → 200; unknown UUID →
  HTML 404.
- `GET /v1/breweries/meta` → 200, `total: 12875`.
- Response headers: `x-ratelimit-limit: 120`, `x-ratelimit-remaining`.

## Verify

- `eva brewery status --json` — source, coverage, caveats (no network).
- `eva brewery types --json` — 13 values, `taproom`/`cidery`/`beergarden`
  marked `documented: false`.
- `eva brewery search --city Toronto --type brewpub --json` — Toronto brewpub rows.
- `eva brewery search --city "New York" --type micro --json` — NYC micro rows.
- `eva brewery detail ae7b3174-8be8-4d53-a3a5-9b8240970eea --json` — one entry.
- `eva brewery search --state NY --json` — exits 1 with `✗ … full state or
  province name` (no request made).
- `eva brewery search --json` — exits 1 with `✗ Provide at least one filter…`.
