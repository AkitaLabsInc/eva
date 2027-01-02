---
title: "Fire Watch Ops — Track active wildfires, satellite hotspots and smoke"
sidebar_label: "Fire Watch Ops"
description: "Track active wildfires, satellite hotspots and smoke"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Fire Watch Ops

Track active wildfires, satellite hotspots and smoke.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/fire-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `wildfire`, `fire`, `smoke`, `nifc`, `wfigs`, `bc-wildfire`, `nasa-firms`, `research` |
| Related skills | [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`air-watch-ops`](../../bundled/research/research-air-watch-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Fire Watch Ops

Active wildfire and satellite-hotspot monitoring through the `fire-watch` plugin:
NIFC WFIGS current wildfire incidents (United States), BC Wildfire Service current
fire locations (British Columbia) via DataBC WFS, and optional NASA FIRMS satellite
detections. Informational only.

**Satellite detections are thermal hotspots, not official fire perimeters. For
evacuation orders, closures and life-safety decisions follow local emergency
officials and the official wildfire agencies.**

## When to Use

- "Are there active wildfires near me / in BC / in the US right now?"
- Check current NIFC WFIGS wildfire incidents or BC Wildfire current fire points.
- Look up NASA FIRMS satellite hotspots in a bounding box (or around a
  latitude/longitude) for smoke/detection awareness.
- A saved watch asks for active fires in a region.

Resolve a city/address to coordinates with the `maps` skill first; `fire-watch`
does not geocode. For smoke/air quality measurements use `air-watch-ops`; for
weather alerts use `weather-alerts`; for general hazards use `hazard-watch-ops`.

## Tools (`eva fire …`)

- `fire_status` — offline source registry (no network call): NIFC/BC configured
  (keyless), NASA FIRMS `configured` + `key_source` only (never the key), verified
  notes from 2027-01-02, limits and caveats.
- `fire_active` — `source` = `nifc` | `bc` | `nasa` | `all` (default `all`);
  optional `lat` + `lon` with `radius_km` (1-1000, default 50); `limit` 1-50
  (default 50). Returns `{ok, fetched_at, source, sources_requested,
  sources_succeeded, count, total_before_limit, by_source, fires, errors,
  skipped, source_meta, query, attribution, note}`. Each fire:
  `{source, kind, id, name, lat, lon, brightness, confidence, frp, area_acres,
  area_ha, containment_percent, status, status_derived, discovered_at,
  updated_at, url, ...}` (`kind` is `incident` for official sources or
  `satellite_detection` for FIRMS).
  - `nifc`: current `WFIGS_Incident_Locations_Current` layer 0,
    `where=IncidentTypeCategory='WF'` (prescribed `RX` excluded), with
    `returnGeometry=true&outSR=4326` and a point-geometry fallback because most
    rows have null `InitialLatitude`/`InitialLongitude`. `IncidentSize` is acres
    (`area_acres` published, `area_ha` derived); `status` is derived
    (`active`/`contained`/`out`) with `status_derived: true`.
  - `bc`: DataBC WFS 2.0 `PROT_CURRENT_FIRE_PNTS_SP`, JSON/GeoJSON, EPSG:4326,
    server-side `CQL_FILTER=FIRE_STATUS<>'Out'`; `CURRENT_SIZE` is hectares
    (`area_ha` published, `area_acres` derived); `status` is the published
    `FIRE_STATUS` (e.g. `Active`, `Being Held`, `Under Control`, `Contained`);
    `url` only for HTTPS `wildfiresituation.nrs.gov.bc.ca`.
  - `nasa`: FIRMS `VIIRS_SNPP_NRT`, 1 day, using a bounding box converted from
    `lat`/`lon`/`radius_km`. Requires both a MAP_KEY and `lat`/`lon`; under
    `source=all` NASA is listed in `skipped` when the key or location is missing.
  - With `lat`/`lon`, all records are filtered to `radius_km` great-circle
    distance (the FIRMS bbox is an approximate square); results sort by
    `discovered_at` newest first then `limit`. `total_before_limit` and
    `by_source` show what the limit cut.
- `fire_firms` — `dataset` = `VIIRS_SNPP_NRT` (default) | `MODIS_NRT`;
  `bbox` `"west,south,east,north"` OR `lat` + `lon` (+ optional `radius_km`);
  `days` 1-5 (default 1); `limit` 1-200 (default 100). Requires a FIRMS MAP_KEY
  (`missing_key` ToolError without one). Returns `{ok, fetched_at, source,
  dataset, count, total_detections, limit, truncated, detections, query,
  source_meta, source_url, attribution, note}`. Each detection adds `dataset`,
  `satellite`, `instrument`, `daynight`; `brightness` is kelvin, `confidence` is
  VIIRS `L`/`N`/`H` or MODIS 0-100, `frp` is MW, `discovered_at` is UTC
  acquisition time. No country parameter: FIRMS's country endpoint returned
  HTTP 400 `Invalid API call.` and is marked not available in docs — use a bbox.
- **CLI:** `eva fire status|active|firms` (all support `--json`; `active` takes
  `--source`, `--lat`, `--lon`, `--radius-km`, `--limit`; `firms` takes
  `--dataset`, `--bbox` or `--lat`/`--lon`/`--radius-km`, `--days`, `--limit`).
  Errors print `✗ …` and exit 1.

Every tool returns a `hermes_sdk.ToolError` (never raises) with
`details.reason` on failure (`missing_key`, `invalid_key`, `invalid_arguments`,
`network`, `http`, `too_large`, `bad_upstream_response`, `upstream`, `error`).
Quote source and `fetched_at`/record timestamps when reporting.

## NASA FIRMS MAP_KEY setup

1. Request a free `MAP_KEY` at https://firms.modaps.eosdis.nasa.gov/api/map_key/
   (FIRMS emails the key).
2. Provide it as either:
   - profile secret `FIRMS_MAP_KEY` in `.env` (declared `optional_env`), or
   - plugin setting:
     `eva config set --force plugins.entries.fire-watch.settings.firms_map_key "<key>"`.

The setting takes precedence over the env var. Missing key behaviour:
`fire_status` shows `sources.nasa.configured: false`; NIFC/BC still work;
`fire_active --source all` skips NASA in `skipped`; `fire_firms` or
`fire_active --source nasa` returns a `ToolError` (`missing_key`). The key is
sent only in the FIRMS URL path to `firms.modaps.eosdis.nasa.gov`, never
echoed in results, status or errors (request URLs/upstream bodies are not
included in error messages).

## Caveats

- **Satellite detections ≠ official perimeters.** FIRMS rows are thermal
  hotspots with no name, perimeter, containment or official status; false
  positives occur (industrial heat, flares, agricultural burns). Never present
  them as confirmed fires or perimeters.
- **Evacuation information only from officials.** This plugin carries no
  evacuation orders or alerts. Direct users to local emergency management and
  wildfire agencies for life-safety decisions.
- **NIFC current list quirks.** Older service names such as
  `Current_WildlandFire_Perimeters` now return HTTP 200 with an embedded
  `{"error":{"code":499,"message":"Token Required"}}`; the plugin uses the
  verified `WFIGS_Incident_Locations_Current` service. The current layer includes
  year-round fires not yet declared out; 78 of 110 WF rows on 2027-01-02 had
  null `InitialLatitude`/`InitialLongitude` (resolved from point geometry).
  `status` is derived and flagged `status_derived: true`.
- **BC current layer includes non-Out statuses.** `CQL_FILTER=FIRE_STATUS<>'Out'`
  keeps `Under Control`/`Contained`/`Active`/`Being Held`; read `status`. The
  layer has no percent containment and BC sizes are hectares (converted acres
  are derived). BC features are capped at 500 per call (`truncated` flags cap).
- **Derived values are labelled.** Unit conversions (NIFC acres ↔ BC hectares),
  NIFC derived status and radius-to-bbox square approximation are not agency
  values; report published values as published.
- **FIRMS caps and freshness.** Area CSV body is capped at 8 MiB (`too_large`
  → narrow bbox or lower days); `fire_active` caps at 50 fires, `fire_firms` at
  200 detections. Authenticated FIRMS CSV rows were not live-probed without a
  key; output follows the published VIIRS/MODIS columns. No cache or polling —
  avoid tight loops and respect agency usage policies.
- **EFFIS is link-only.** Probed on 2027-01-02: MapServer CGI endpoints only
  (`/effis`, `/effis/rest/services`), no verified simple keyless JSON/ArcGIS
  endpoint; not implemented.
- **No personal data.** Tools take only coordinates/radius/source/limits;
  nothing is stored or logged by the plugin.

## Settings (`plugins.entries.fire-watch.settings`)

- `firms_map_key` (secret, default empty, env `FIRMS_MAP_KEY`) — NASA FIRMS key.
- `request_timeout_seconds` (default 20, range 1-120) — per-request HTTP timeout
  for NIFC, BC WFS and FIRMS. Set with
  `eva config set --force plugins.entries.fire-watch.settings.request_timeout_seconds 30`.

Transport is Python stdlib `urllib` only, HTTPS, 8 MiB body cap, descriptive
User-Agent (`EvaFireWatch/0.1`). No files, cache, telemetry, subprocesses or
extra dependencies. BC `FIRE_URL` values pass an HTTPS host allowlist
(`wildfiresituation.nrs.gov.bc.ca`).

## Source URLs (verified live 2027-01-02)

- NIFC WFIGS incidents:
  https://services3.arcgis.com/T4QMspbfLg3qTGWY/arcgis/rest/services/WFIGS_Incident_Locations_Current/FeatureServer/0/query
  (layer 0 `Incidents`, point geometry; `where=IncidentTypeCategory='WF'` → 110
  WF of 513 current rows; `WFIGS_Interagency_Perimeters_Current` layer 0 public
  with 15 current perimeters, not queried)
- BC Wildfire current fire points:
  https://openmaps.gov.bc.ca/geo/pub/WHSE_LAND_AND_NATURAL_RESOURCE.PROT_CURRENT_FIRE_PNTS_SP/ows
  (WFS 2.0 `GetFeature`, `outputFormat=application/json`, `srsName=EPSG:4326`,
  `CQL_FILTER=FIRE_STATUS<>'Out'` → 4 non-Out of 1,482 current-season points)
- NASA FIRMS area CSV:
  `https://firms.modaps.eosdis.nasa.gov/api/area/csv/{MAP_KEY}/{SOURCE}/{west,south,east,north}/{day_range}`
  (API v4.3.2; `VIIRS_SNPP_NRT` / `MODIS_NRT`; day range 1-5; docs
  https://firms.modaps.eosdis.nasa.gov/api/area/; key page
  https://firms.modaps.eosdis.nasa.gov/api/map_key/)
- EFFIS probe: https://maps.effis.emergency.copernicus.eu/effis (link-only)

Agency data belongs to NIFC, BC Wildfire Service/DataBC and NASA FIRMS; plugin
code MIT (Akita Labs). No government logos bundled.

## Verify

- `eva fire status --json` — source config, key state (never the key), limits.
- `eva fire active --source nifc --json` — WFIGS WF incidents with areas,
  derived status and discovered timestamps.
- `eva fire active --source bc --json` — BC non-Out fires with published
  `FIRE_STATUS` and hectares.
- `eva fire active --source all --json` — combined official results; check
  `skipped`/`errors` (NASA is skipped without a key or location).
- `eva fire active --lat 49.28 --lon -123.12 --radius-km 100 --json` — local
  filter; includes FIRMS when a MAP_KEY is configured.
- `eva fire firms --bbox "-123.5,49.0,-122.5,49.5" --days 1 --json` — FIRMS
  detections (requires MAP_KEY).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/fire-watch/tests -q`
