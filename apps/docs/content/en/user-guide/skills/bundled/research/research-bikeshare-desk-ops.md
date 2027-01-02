---
title: "Bikeshare Desk Ops — Check bike-share station availability via GBFS and TfL"
sidebar_label: "Bikeshare Desk Ops"
description: "Check bike-share station availability via GBFS and TfL"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Bikeshare Desk Ops

Check bike-share station availability via GBFS and TfL.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/bikeshare-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `bikeshare`, `gbfs`, `cycling`, `transit`, `tfl`, `cities`, `research` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`transit`](../../bundled/productivity/productivity-transit.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Bike Share Desk Ops

Bike-share station availability through the `bikeshare-desk` plugin: public,
keyless GBFS feeds for New York City (Citi Bike), Toronto (Bike Share Toronto),
Montréal (BIXI), Chicago (Divvy) and Vancouver (Mobi by Rogers), plus London
Santander Cycles through the TfL BikePoint API. Geocoding and routing stay in
`maps`; general transit alerts stay in `transit`.

## When to Use

- "Are there bikes near ...?" / "Which Citi Bike station has docks?" — resolve
  the place to coordinates with `maps` if needed, then call `bikeshare_stations`
  with `lat`/`lon` (and optionally `radius_m`).
- Find a station by name in a supported city (`query` substring).
- Check one station's current counts (`bikeshare_station`), e.g. from a station id
  returned earlier.
- Confirm which cities/operators are supported, feed versions and caveats
  (`bikeshare_cities`, `bikeshare_status` — both offline).

Not for: free-floating e-scooters, trip planning, routing, reservations, rider
accounts, payments, or cities outside the six above. Confirm in the operator's own
app before relying on a bike or dock for a time-critical trip.

## Tools (`eva bikeshare …`)

All four tools live on the `bikeshare-desk` toolset. Stdlib `urllib` only; HTTPS,
per-request timeout (default 15 s), descriptive User-Agent, 8 MiB response cap.
Handlers return `ToolError` (never raise); CLI failures exit `1` with `✗ …`.

### `bikeshare_status`

No arguments, **no network**. Returns `{ok, plugin, version, keyless,
verified_date, coverage, cities, cache, timeout_seconds, gbfs_docs, caveats,
notes}`. Use it when unsure about supported cities, feed versions, observed
station counts/ttl or caveats.

### `bikeshare_cities`

No arguments, **no network**. Returns `{ok, count, verified_date, cities, note}`;
each city: `{key, name, operator, source, discovery_url, feed_version,
stations_observed, feed_ttl_observed_seconds, site_url, verified, notes}`.

### `bikeshare_stations`

Arguments: `city` (required: `nyc`, `toronto`, `montreal`, `chicago`,
`vancouver`, `london`; aliases such as `van`, `mtl`, `chi`, `ldn`, `bixi`,
`divvy`, `mobi` accepted), `query` (optional case-insensitive station-name
substring), `lat` and `lon` (optional decimals, both required together),
`radius_m` (optional 1–100000 m, requires `lat`/`lon`), `limit` (optional 1–30,
default 10; larger values are clamped to 30).

- Fetches the city's GBFS discovery file, `station_information` and
  `station_status` live (plus `vehicle_types` when e-bike counts need it), or the
  full TfL `/BikePoint/` list for London. Stations are joined by `station_id`.
- Returns `{ok, city, city_name, operator, source, feed_version, query, lat, lon,
  radius_m, limit, count, matched, stations, feed_ttl_seconds,
  feed_last_updated, ebikes_source, retrieved_at, note}` and `empty_note` when
  nothing matched.
- Each station: `{city, station_id, name, lat, lon, bikes_available?,
  ebikes_available?, docks_available?, capacity?, renting?, returning?,
  last_reported?, distance_m?}`. Optional fields are omitted when not reported;
  `last_reported` is ISO 8601 UTC; `distance_m` appears only with `lat`/`lon`
  and results are then sorted nearest-first.
- `matched` is the count after query/radius filtering and before `limit`. An empty
  list is a normal result (`count: 0` + `empty_note`), not an error.

### `bikeshare_station`

Arguments: `city` (required), `station_id` (required; from `bikeshare_stations`).
London accepts `BikePoints_1` or the bare number `1`; GBFS ids are case-sensitive.
Returns `{ok, city, city_name, operator, source, feed_version, station,
retrieved_at, note}` plus `feed_ttl_seconds`, `feed_last_updated`,
`ebikes_source` for GBFS cities. Unknown station → `ToolError not_found`.

### ToolError reasons

`unknown_city`, `invalid_coordinates`, `invalid_radius`, `invalid_limit`,
`invalid_station_id`, `not_found`, `network`, `http`, `rate_limited`,
`auth_failed`, `bad_request`, `bad_upstream_response`, `too_large`, `error`.

## CLI

```text
eva bikeshare status [--json]
eva bikeshare cities [--json]
eva bikeshare stations --city CITY [--query TEXT] [--lat LAT --lon LON]
                        [--radius-m M] [--limit N] [--json]
eva bikeshare station --city CITY --station-id ID [--json]
```

`--city` is an option; omitting it exits 1 with `✗ city is required …`.

## Caveats

- **Availability changes minute by minute.** Counts are a snapshot at fetch time;
  always tell the user they can change and suggest checking the operator app for a
  time-critical trip.
- **E-bike counts are optional.** NYC, Montréal, Chicago and TfL publish
  `num_ebikes_available`/`NbEBikes`; Toronto and Vancouver need `vehicle_types` +
  `vehicle_types_available` (`electric_assist` bicycles; standing scooters
  excluded). If a feed does not report e-bikes for a station, `ebikes_available`
  is omitted — never guess. Legacy GBFS 1.1 feeds may include e-bikes in
  `num_bikes_available`.
- **Third-party operator data.** Citi Bike and Divvy are Lyft systems, Bike Share
  Toronto is operated by Toronto Parking Authority, BIXI by BIXI Montréal, Mobi by
  Vancouver Bike Share (Fifteen), London by Transport for London. Fields, coverage
  and ids change without notice; feeds can lag. Do not describe operator data as
  Eva's own or as real-time guarantees.
- **London is TfL BikePoint, not GBFS.** `NbBikes` → `bikes_available`,
  `NbEBikes` → `ebikes_available`, `NbEmptyDocks` → `docks_available`, `NbDocks`
  → `capacity`; `renting`/`returning` = `Installed && !Locked`; `last_reported` is
  the latest `additionalProperties.modified` time. `/BikePoint/Search?query=`
  returns places without counts, so listings use the full 2.15 MB `/BikePoint/`
  list.
- **Montréal:** the discovery response omits the GBFS `version` field
  (`feed_version: null`); int/bool flags and v1/v2/v3 station shapes are all
  normalized.
- **Toronto:** discovery feed URLs have no `.json` suffix (they return HTTP 200
  JSON). **Vancouver:** the old `vancouver-gbfs.smoove.pro` host fails TLS
  hostname verification (certificate mismatch) — the verified discovery is
  `https://gbfs.kappa.fifteen.eu/gbfs/2.2/mobi/en/gbfs.json`.
- **No cache, no polling.** Every live call fetches the discovery file and
  station feeds. Respect each GBFS feed's `ttl` (observed: NYC 60 s, Toronto
  3–9 s, Montréal 10 s, Chicago 60 s, Vancouver 60 s) and never poll in a tight
  loop. Feed failures return `ToolError` — the plugin does not serve stale data.
- **Station ids** for GBFS cities are opaque strings (UUIDs for Citi Bike/Divvy,
  numeric strings for Toronto/Montréal/Vancouver) and case-sensitive.
- Feed URLs from discovery are restricted to plain HTTPS on public hostnames
  (literal IPs, credentials, non-443 ports and local hostnames are refused).

## Verify

```bash
eva bikeshare status --json
eva bikeshare cities --json
eva bikeshare stations --city nyc --limit 3 --json
eva bikeshare stations --city nyc --query Union --limit 5
eva bikeshare stations --city nyc --lat 40.7359 --lon -73.9911 --radius-m 800 --json
eva bikeshare station --city london --station-id BikePoints_1 --json
eva bikeshare stations --city toronto --limit 2
eva bikeshare stations --city montreal --limit 2
eva bikeshare stations --city vancouver --limit 2
eva bikeshare stations --city chicago --limit 2
# offline tests (no network):
cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/bikeshare-desk/tests -q
```

Live probe 2027-01-02: all six cities resolved through their discovery/API
endpoints (NYC 2,520 stations GBFS 1.1; Toronto 1,092 GBFS 2.3 with vehicle-types
e-bikes; Montréal 262 with discovery version absent; Chicago 2,097 GBFS 1.1;
Vancouver 262 GBFS 2.2 with vehicle-types e-bikes; London 792 BikePoints),
`bikeshare_station` returned live counts for each, NYC nearby
(40.7359, −73.9911, 800 m) matched 39 stations and sorted by distance, and
unknown city / unknown station / unknown TfL id returned honest errors.
