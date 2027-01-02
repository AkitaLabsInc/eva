---
title: "Civic 311 Ops — Open511 road events and Open311 city service requests"
sidebar_label: "Civic 311 Ops"
description: "Open511 road events and Open311 city service requests"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Civic 311 Ops

Open511 road events and Open311 city service requests.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/civic-311-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `civic`, `311`, `open311`, `open511`, `roads`, `traffic`, `research` |
| Related skills | [`traffic`](../../bundled/productivity/productivity-traffic.md), [`transit`](../../bundled/productivity/productivity-transit.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`open-data-explorer-ops`](../../bundled/research/research-open-data-explorer-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Civic 311 Ops

Keyless civic data through the `civic-311` plugin: Open511 road events (DriveBC by
default) and Open311 GeoReport v2 service lists and service requests for cities with a
confirmed endpoint.

## When to Use

- "What's happening on BC highways right now?" / road closures, incidents and
  construction published through DriveBC's Open511 feed (optionally around a bbox).
- "What 311 request types does Boston/Chicago/San Francisco have?" and "what open 311
  requests are near this address/city?".
- Checking whether a city is even reachable via Open311 before promising 311 data.
- A scheduled civic watch for road events or a city's open 311 requests.

Not for: highway cameras (`highway-cameras`), Ontario 511 traffic (`traffic`), transit
alerts (`transit`), geocoding (`maps` — this plugin does not geocode), or cities
whose 311 data is only published as CSV/dataset (they are `link_only`).

## Tools (toolset `civic-311`)

- `civic_status` — registry, verified flags, timeout and notes. **No network.**
- `civic_road_events` — active Open511 road events.
  - `jurisdiction` optional: `bc` (default, DriveBC jurisdiction id `drivebc.ca`),
    `all` omits the filter, or another Open511 jurisdiction id such as `drivebc.ca`.
    With a custom `open511_base` and jurisdiction omitted, no jurisdiction filter is
    sent.
  - `bbox` optional: `min_lon,min_lat,max_lon,max_lat` in WGS84 degrees.
  - `limit` 1–50 (default 20).
  - Sends `GET {open511_base}/events?format=json&status=ACTIVE&limit=N` plus optional
    `jurisdiction` and `bbox`.
  - Returns `{ok, fetched_at, source, base_url, jurisdiction, count, retrieved,
    skipped, events, query, note}`. Each event is `{id, road, title, description,
    status, severity, event_type?, lat, lon, updated, url}`; status/severity are
    lower-cased, `title` is the published headline, duplicate ids are dropped, sorted
    worst severity first then most recently updated. LineString/Polygon events use the
    centre of their bounding box for `lat`/`lon` (approximate, not an exact site).
- `civic_311_services` — `city` required. `GET {base}/services.json`.
  - Returns `{ok, fetched_at, source, city, label, count, services, skipped,
    source_url, note}`; each service is `{service_code, name, description, group?,
    type?, metadata?, keywords?}`.
  - Returns a `ToolError` when the city is `link_only`, `unavailable`, has no
    endpoint, or is unknown — never an invented URL.
- `civic_311_requests` — `city` required; `status` `open` (default), `closed` or `all`
  (`all` omits the status parameter); `service_code` optional; `limit` 1–50 (default
  20).
  - Sends `GET {base}/requests.json?status=&service_code=&page=1&page_size=limit`
    (omits `status` for `all`/`service_code` when unset; adds `jurisdiction_id` only
    when the registry entry defines one).
  - Returns `{ok, fetched_at, source, city, label, count, retrieved, skipped, status,
    requests, query, source_url, note}`. Each request is `{id, service_code, status,
    address, lat, lon, requested_at, updated_at, description, service_name?}`;
    missing/invalid coordinates are `null`, deduplicated by id and sliced to `limit`.
  - Upstream Open311 error lists (e.g. `[{"code":404,"description":"Invalid
    jurisdiction id"}]`) become a `ToolError` with reason `upstream_error`.

CLI: `eva civic status | roads | services | requests` (all support `--json`; CLI
errors print `✗ …` and exit 1). `roads` takes `--jurisdiction`, `--bbox`, `--limit`;
`services` takes `--city`; `requests` takes `--city`, `--status`, `--service-code`,
`--limit`.

## City Registry (live-checked 2027-01-02)

Call `civic_status` first. Built-in entries:

| Key | Status | Endpoint / portal |
| --- | --- | --- |
| `boston` | verified | `https://311.boston.gov/open311/v2` (reads need no key; page/page_size work) |
| `chicago` | verified | `http://311api.cityofchicago.org/open311/v2` — **HTTP only**, HTTPS certificate hostname mismatch |
| `san-francisco` | verified | `https://mobile311.sfgov.org/open311/v2` — **omit `jurisdiction_id`**; `sfgov.org` returns 404 Invalid jurisdiction id |
| `montreal` | link_only | https://donnees.montreal.ca/dataset/requete-311 (CKAN/CSV dataset, not Open311) |
| `vancouver` | link_only | https://opendata.vancouver.ca/explore/dataset/3-1-1-service-requests/ (open data portal, not Open311) |
| `toronto` | unavailable | wiki-listed `secure.toronto.ca/webwizard/ws` returned 404 on 2027-01-02 |
| `ottawa` | unavailable | wiki-listed `city-of-ottawa-prod.apigee.net` host did not resolve on 2027-01-02 |
| `surrey` | unavailable | discovery resolves but `/SR` and `/api/open311` paths returned 404 |

Aliases work (`sf`, `san francisco`, `montréal`, etc.). `verified` means a live HTTP
check returned valid Open311 JSON; `link_only` means no confirmed Open311 endpoint;
`unavailable` means a previously documented endpoint failed a live probe. Do not
promise 311 data for a `link_only`/`unavailable` city; point to its portal/dataset
and say so plainly.

## Settings (`plugins.entries.civic-311.settings`)

No API keys. Optional tuning:

- `open511_base` (default `https://api.open511.gov.bc.ca`) — base URL for Open511
  events. Must be `https`, a public hostname, no query/fragment/credentials. For
  another Open511 jurisdiction, set this and pass `jurisdiction="all"` or that
  endpoint's own jurisdiction id.
- `cities` (default empty) — JSON object overriding/adding registry entries; keys are
  city slugs, `null` removes a built-in city. Entry fields: `label`, `country`,
  `status` (`verified|link_only|unavailable`), `base_url` (required for `verified`,
  must be `https`), `jurisdiction_id` (optional), `portal_url` (http/https),
  `aliases`, `notes`, `verified_at`, `verification`. Example:

  ```json
  {"mycity": {"label": "My City, ST", "country": "US", "status": "verified",
              "base_url": "https://311.mycity.gov/open311/v2",
              "portal_url": "https://mycity.gov/311", "notes": "probed 2027-01-02"}}
  ```

- `request_timeout_seconds` (15) — per-request timeout, 1–120.

## Coverage Caveats

- **Not every city has Open311.** The registry only marks a city `verified` after a
  live probe returned valid Open311 JSON. Many cities publish 311 data as CSV,
  CKAN/Socrata/OpenDataSoft datasets, or PDFs — those are `link_only`, not Open311.
  Never invent or guess an endpoint; add a city only after verifying it live.
- **Road events depend on Open511.** Only DriveBC (British Columbia) is built in.
  Ontario, Quebec, Alberta and most US states do not publish this Open511 feed; for
  Ontario 511 use the `traffic` skill, and do not claim Open511 coverage elsewhere
  without setting `open511_base` to a confirmed endpoint.
- **Open311 read limits.** GeoReport v2 servers usually return only the most recent
  90 days and cap rows (often 1,000); this plugin sends `page=1&page_size=limit`
  (max 50) and slices client-side, so it does not paginate beyond the first page.
  Some servers ignore paging parameters — the chunk is still capped at `limit`.
- **Fields vary by city.** Chicago often omits `description`; dates are returned as
  published (usually UTC `Z`); `status` is `open`/`closed` in the spec but may carry
  city-specific values. `lat`/`lon` are null when absent or invalid.
- **Road event normalization is ours.** Severity/status are lower-cased, duplicate
  ids are dropped, sorting is worst-severity then most-recently-updated, and
  LineString/Polygon `lat`/`lon` is a bounding-box centre — quote the event title
  and road, not the point as exact. Open511 currently publishes MINOR/MODERATE/MAJOR.
- **No cache or background polling.** Every call hits the public feed live. Call
  only when needed, keep `limit` modest, and report `fetched_at` with every claim.
  Empty results mean "no matching entries in the queried feed", not "no incidents
  exist" or "the city is safe".
- **Not official advice.** Public feeds lag, omit updates or fail. For travel or
  safety decisions, direct the user to DriveBC/local authorities and official alerts.
  DriveBC data is under the Open Government Licence – British Columbia; city service
  data belongs to the respective city.

## Verify

- `eva civic status --json` — registry, verified flags, timeout (no network).
- `eva civic roads --limit 5 --json` — DriveBC active events.
- `eva civic roads --jurisdiction all --bbox -123.5,49.0,-122.5,49.5 --limit 5 --json`.
- `eva civic services --city boston --json` — verified city service list.
- `eva civic requests --city boston --status open --limit 5 --json`.
- `eva civic services --city montreal --json` — expect `✗ … link_only …` exit 1.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/civic-311/tests -q`.
