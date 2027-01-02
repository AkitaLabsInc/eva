---
title: "City Services Ops — Multi-city 311 requests and waste schedules"
sidebar_label: "City Services Ops"
description: "Multi-city 311 requests and waste schedules"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# City Services Ops

Multi-city 311 requests and waste schedules.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/city-services-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `city`, `municipal`, `311`, `waste`, `open-data`, `research` |
| Related skills | [`civic-311-ops`](../../bundled/research/research-civic-311-ops.md), [`open-data-explorer-ops`](../../bundled/research/research-open-data-explorer-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# City Services Ops

Keyless municipal open data through the `city-services` plugin: recent 311 service
requests for NYC and Vancouver, and residential waste schedules for Toronto and Calgary.
This is the dataset-level counterpart to `civic-311-ops`, which handles Open311 GeoReport
v2 endpoints; `city-services` targets cities whose data lives in Socrata, OpenDataSoft,
CKAN or ArcGIS instead of a standard Open311 API.

## When to Use

- "What 311 complaints came in around here in the last few days?" for New York City or
  Vancouver.
- "When is garbage/recycling/organics collection for this Toronto calendar area?" or
  "which collection day applies to this Calgary address/community?"
- Checking which city datasets are actually verified and what each one publishes before
  promising data (call `city_status` first).
- A saved watch on recent 311 volume or a waste-schedule lookup.

Not for: Open311 service lists/requests in Boston, Chicago or San Francisco
(`civic-311-ops`), road events (`traffic`), geocoding (`maps`), or provinces/national
open-data portals (`open-data-explorer-ops`).

## Tools (toolset `city-services`)

- `city_status` — no arguments, **no network**. Returns registered cities
  (`nyc`, `toronto`, `vancouver`, `calgary`), each with 311/waste status, dataset
  identifiers, verified fields and freshness notes, plus `capabilities` lists and
  `settings`.
- `city_311` — `city` (required; `nyc`, `vancouver`; `toronto` returns a `ToolError`
  `unavailable`), `query?`, `days` 1–30 (default 7), `limit` 1–25 (default 15).
  - **nyc**: Socrata `erm2-nwe9.json`, `$where` on `created_date >= now-days` plus
    optional `upper(...) like` over complaint_type/descriptor/incident_address/borough,
    `$order=created_date DESC`, `$limit`. Records: `{city, id, type, descriptor, status,
    created, address, area (borough), url, lat, lon}`.
  - **vancouver**: OpenDataSoft v2.1 dataset `3-1-1-service-requests`, where
    `service_request_open_timestamp >= date'(now-days)'` plus optional `search("query")`,
    `order_by` timestamp desc, `limit`. The dataset publishes **no request/case id**, so
    `id` is null; `department` is mapped to `descriptor` and `local_area` to `area`.
  - Unknown cities return `ToolError` `unknown_city` listing supported cities.
- `city_waste` — `city` (required; `toronto` or `calgary`), `query?`, `limit` 1–25
  (default 25).
  - **toronto**: `query='Tuesday1'` (a calendar area Tuesday1..Friday2) returns dated
    rows from the latest active `pickup-schedule-YYYY` CKAN datastore resource, mapping
    GreenBin→organics, Garbage→garbage, Recycling→recycling, YardWaste→yard,
    ChristmasTree→christmas_tree and T/W/R/F→weekday. `query='Tuesday'` returns all
    areas on that weekday. No query, or an address-like query, returns the area-level
    schedule from ArcGIS `cot_geospatial21/FeatureServer/3` (Tuesday1..Friday2 + No
    Collection) with a note that address lookup is not available.
  - **calgary**: `query` is **required** and matches address or community substrings in
    Socrata `jq4t-b745`; Black→garbage, Blue→recycling, Green→organics, with
    `day` (winter/summer per `current_season`) and `season_start`/`season_end`.
    `date` is null because Calgary publishes no per-date schedule.
  - Unknown cities return `ToolError` `unknown_city` listing supported cities; Calgary
    without a query returns `query_required`.

All handlers return `ToolError` values on failure and never raise. Read the returned
`note` — it carries freshness and coverage caveats.

CLI: `eva city status | requests | waste` (all support `--json`; errors print `✗ …` and
exit 1). The 311 subcommand is spelled `requests` because the Eva SDK rejects all-digit
CLI command words such as `311` (`str.isidentifier()` is false).

## City Coverage (live-checked 2027-01-02)

| City | Capability | Status | Source and caveats |
|---|---|---|---|
| `nyc` | 311 | verified | Socrata `erm2-nwe9.json`. Newest record at check: 2027-01-01. `descriptor` `N/A` and invalid coordinates normalise to null. |
| `vancouver` | 311 | verified | OpenDataSoft `3-1-1-service-requests` (1,361,025 records at check, modified 2027-01-02). No case id → `id: null`. `total_count` is passed through when present. |
| `toronto` | 311 | unavailable | `311-service-requests-customer-initiated` publishes annual ZIP downloads only (no CKAN datastore); `311-open311-api-calls-for-service-requests` was retired 2021-12-05. No API is invented. |
| `toronto` | waste | verified (area-level) | Latest active CKAN resource at check was `pickup-schedule-2026` (418 rows; dates 2026-01-01..2026-12-31; dataset modified 2026-11-23). **No 2027 resource was published as of 2027-01-02.** ArcGIS layer 3 had 51 polygons / 9 `AREA_NAME` labels (Tuesday1..Friday2 + No Collection). Schedules are by calendar area, not address. |
| `calgary` | waste | verified | Socrata `jq4t-b745`. Commodity counts at check: Black 372,583 / Blue 370,065 / Green 370,170; rows updated 2027-01-02. Weekday + summer/winter window only, no calendar dates. |

## Caveats

- Toronto's schedule year can lag: always check `schedule.schedule_year` and the `note`;
  never present a prior year's `WeekStarting` dates as current without saying so.
- Toronto address queries do not geocode; they fall back to the area list. Tell the user
  to pick a Calendar area from the City map or provide `Tuesday1`-style input.
- Calgary `query` matches substrings with `LIKE`; short queries (e.g. `SW` or a common
  street name) can return many addresses. The adapter fetches at most `limit` addresses
  and slices normalised rows to `limit`, so per-address bins can be cut off at the end.
- Vancouver `search()` is ODS full-text; the ODS API may cap `total_count` (100 in some
  filtered responses at check) — compare with `retrieved`.
- Public municipal datasets can lag, omit updates or change fields; unexpected response
  shapes map to `ToolError` instead of guessed data.
- Results are informational, not official municipal advice; confirm collection days with
  the city.

## Verify

Run the offline suite from the Eva checkout:

```bash
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest \
  /srv/eva-market/plugins/city-services/tests -q
```

Live smoke (when network is available and the plugin is enabled):

```bash
eva city status --json
eva city requests --city nyc --days 7 --limit 3
eva city requests --city vancouver --query Pothole --limit 3
eva city waste --city toronto --query Tuesday1 --limit 5
eva city waste --city calgary --query "CANYON MEADOWS" --limit 6
```

Expected failure paths worth checking: `--city toronto` for `requests` exits 1 with the
retirement/ZIP explanation; an unknown city exits 1 listing `nyc, vancouver`; Toronto
`waste` without a calendar query returns `mode: "areas"` with the no-address-lookup note;
Calgary `waste` without `--query` exits 1 with `query_required`.
