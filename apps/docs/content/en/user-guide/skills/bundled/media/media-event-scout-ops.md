---
title: "Event Scout Ops — Find live events, concerts, sports and venues"
sidebar_label: "Event Scout Ops"
description: "Find live events, concerts, sports and venues"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Event Scout Ops

Find live events, concerts, sports and venues.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/event-scout-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `events`, `concerts`, `sports`, `theatre`, `ticketmaster`, `venues`, `live-events`, `media` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`youtube-content`](../../bundled/media/media-youtube-content.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Event Scout Ops

Find live events and venues through the `event-scout` plugin (toolset `event-scout`:
`event_status`, `event_search`, `event_detail`, `event_venues`; CLI `eva event
status|search|detail|venues`). Data comes from the Ticketmaster Discovery API v2
(`https://app.ticketmaster.com/discovery/v2/`).

## When to Use

- Find concerts, sports, theatre, comedy, family events or film screenings by keyword,
  city, state/province, country, category or date range.
- Look up one event's local/UTC date, venue address, price ranges, description, images and
  official ticket link by Ticketmaster event id.
- Find venues by name keyword and/or city (address, coordinates, timezone, upcoming-event
  count).
- Check whether the Ticketmaster API key is configured before promising live results.

Not for buying tickets, checking live seat inventory or reserving anything. Always send
the user to the official ticket link/venue for availability, pricing, accessibility and
last-minute changes.

## Tools and CLI

- `event_status()` — no network. Reports `key_configured` (`settings`, `env` or `none`),
  base URL, endpoints, limits, attribution and terms notes. Never returns the key.
- `event_search(keyword?, city?, state?, country?, classification?, start_date?,
  end_date?, limit?, page?)` — searches `GET /discovery/v2/events.json`, sorted
  `date,asc`.
  - `state` is a code such as `ON` or `NY` (sent as `stateCode`).
  - `country` is a two-letter ISO code (`US`, `CA`, ...); **no default** — omit for global
    results. (Ticketmaster accepts one `countryCode`; it cannot express "US or CA" in one
    request.)
  - `classification`: `music`, `sports`, `arts&theatre`, `family`, `film`,
    `miscellaneous` (mapped to Ticketmaster segment names) or a direct name such as
    `Comedy`.
  - `start_date` / `end_date` are ISO `YYYY-MM-DD`, sent as UTC day bounds
    (`T00:00:00Z` / `T23:59:59Z`); local event dates can differ near midnight or in
    distant timezones, so verify.
  - `limit` 1–50 (default 20); `page` 0-based. Ticketmaster deep-paging requires
    `limit * page < 1000`.
  - Returns `{ok, source, api_version, query, count, returned_by_api, skipped, events,
    page, fetched_at, attribution, terms_url, note}`. Each event: `{id, name, type,
    classification, date_local, time_local, date_utc, timezone, status, venue: {name,
    city, state, country, lat, lon} | null, attractions: [names], price_range: {min, max,
    currency, type} | null, url, image}`. Empty results are normal: `events: []` plus an
    honest `note`.
- `event_detail(id)` — `GET /discovery/v2/events/{id}.json`. Adds `description`, `info`,
  `please_note`, rich `dates` (`start`/`end` with local date/time, UTC, TBA/TBD flags,
  timezone, status, `span_multiple_days`), full `venue` (address, postal code, lat/lon,
  timezone, url, `upcoming_events`), `attractions` objects (`id`, `name`, `url`,
  `classification`), `price_ranges`, `images` and `classifications`. A missing id returns
  `ToolError` with `reason="not_found"`.
- `event_venues(keyword?, city?, limit?, page?)` — `GET /discovery/v2/venues.json`; at
  least one of `keyword` or `city` is required. Returns normalized venues `{id, name,
  type, url, address, city, state, state_name, country, country_name, postal_code, lat,
  lon, timezone, upcoming_events}`. With `city`, results are also filtered client-side by
  city and `filtered_out` reports dropped entries.

```
eva event status [--json]
eva event search [--keyword TEXT] [--city CITY] [--state CODE] [--country CODE]
                 [--classification NAME] [--start-date YYYY-MM-DD]
                 [--end-date YYYY-MM-DD] [--limit N] [--page N] [--json]
eva event detail --id ID [--json]
eva event venues [--keyword TEXT] [--city CITY] [--limit N] [--page N] [--json]
```

CLI failures exit 1 with `✗ …`; `--json` prints the same payloads the tools return.
Tools return `hermes_sdk.ToolError` (never raise) with `details.reason`:
`missing_key`, `invalid_arguments`, `http`, `network`, `too_large`,
`bad_upstream_response`, `not_found` or `error`.

## Key and Settings

- A free Ticketmaster Discovery API key is required. Register at
  &lt;https://developer-account.ticketmaster.com/user/register>.
- Configure via plugin setting `plugins.entries.event-scout.settings.ticketmaster_api_key`
  or environment variable `TICKETMASTER_API_KEY` (the non-empty setting wins). Do not ask
  the user to paste a key into chat and never echo it; use the settings UI or
  `eva config set TICKETMASTER_API_KEY ...` if the user wants the profile `.env` route.
- `request_timeout_seconds` (int, default 15, clamped 1–120) controls each HTTPS request.
- The key is sent only as the `apikey` query parameter to `app.ticketmaster.com` and is
  redacted from errors; results, status and CLI output never include it. Without a key,
  search/detail/venues return `missing_key` while `event_status` still works.

## Ticketmaster Terms, Attribution and Privacy

- **Terms of Use** (General Terms, last updated June 27, 2023,
  &lt;https://developer.ticketmaster.com/support/terms-of-use/>): Event Content (names,
  dates, times, venues, prices, images) is owned by the organizers and/or Ticketmaster.
  Comply with Ticketmaster's Terms of Use and branding; do not build an app that
  replicates or replaces Ticketmaster.com/apps; do not sell, lease, sublicense or derive
  revenue from the API except through Ticketmaster's affiliate program; cache/store Event
  Content only for reasonable periods and remove it within 24 hours when the owner asks;
  do not make calls that are not primarily driven by direct user actions.
- **Attribution:** every response carries `attribution` and `terms_url`. When presenting
  results, credit Ticketmaster and include/link the official ticket URL; do not present
  Ticketmaster images as generic stock or hotlink them as image hosting.
- **Privacy:** the plugin stores no personal data, writes no cache/database, sets no
  cookies and uses no telemetry, subprocesses or background polling. Each call sends only
  the supplied search filters or event id plus the API key over HTTPS to
  `app.ticketmaster.com`. Avoid putting sensitive personal details into search fields.
- **Rate limits:** default quota is 5000 calls/day; the Getting Started page says 5
  requests/second while the FAQ says 2 requests/second (both fetched 2027-01-02). Make
  calls only in response to user requests; no automatic polling.
- **Availability:** event data may change, sell out or be cancelled at any time. Confirm
  date, time, venue, pricing and ticket availability on the official venue/ticket link.
  Prices may exclude fees; coverage varies by country/market/source (Ticketmaster,
  Universe, FrontGate, TMR).

## Verified Caveats (2027-01-02)

- Verified live: `events.json`, `events/{id}.json` and `venues.json` without a key, or
  with an invalid `apikey`, return **HTTP 401** (`Failed to resolve API Key variable`
  / `Invalid ApiKey`). Authenticated 200 responses were **not** live-probed without a key;
  normalization follows the published Discovery API v2 docs and handles missing fields.
- Docs verify event-search parameters `keyword`, `city`, `stateCode`, `countryCode`,
  `classificationName`, `startDateTime`, `endDateTime`, `size`, `page`, `sort=date,asc`
  and `dmaId`; detail path `/discovery/v2/events/{id}`; venue parameters `keyword`,
  `countryCode`, `stateCode`, `latlong`/`radius`/`unit`, `geoPoint`, `size`, `page`,
  `sort`.
- **Venue `city` caveat:** the official venue-search parameter table does not list
  `city`, though third-party specs/examples use it. The plugin sends `city` and filters
  returned venues by city client-side; an empty city search explains this in `note`.
- Deep paging: `limit * page < 1000` (first 1000 items only). Dates use UTC day bounds.
- Docs portals: &lt;https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/>.

## Verify

1. Call `event_status` and confirm `key_configured: true` (source `settings` or `env`) and
   the expected base URL/limits. Without a key, expect `false` and `missing_key` errors
   from the other tools.
2. With a key, run a small search such as `event_search(city="Toronto",
   classification="music", limit=3)`; check `events` is non-empty or read `note`, and
   confirm each `url` points to an official ticket page. Then call
   `event_detail(id=<first id>)` and check dates, venue and ticket link.
3. Run `event_venues(city="Toronto", limit=3)` and verify addresses/coordinates; try
   `keyword="Rogers Centre"` as a fallback if the city filter returns empty.
4. Offline regression suite (from `/srv/eva-agent`):
   `timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/event-scout/tests -q`.
   It uses a fake fetcher/monkeypatched `urlopen`; no network or key is needed.
