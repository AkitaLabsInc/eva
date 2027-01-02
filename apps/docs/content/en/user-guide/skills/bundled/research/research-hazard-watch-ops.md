---
title: "Hazard Watch Ops — Check public hazard alerts, floods and quakes"
sidebar_label: "Hazard Watch Ops"
description: "Check public hazard alerts, floods and quakes"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Hazard Watch Ops

Check public hazard alerts, floods and quakes.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/hazard-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `hazard`, `alerts`, `floods`, `earthquakes`, `weather`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), `weather-cards`, [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Hazard Watch Ops

Keyless public hazard feeds through the `hazard-watch` plugin: US NWS alerts, UK
Environment Agency flood warnings, USGS earthquakes, and ECCC GeoMet Canadian weather
alerts plus hydrometric stations — all normalized to one item shape.

## When to Use

- "Are there any weather/flood/earthquake alerts near me?" when you have coordinates.
- A trip, outdoor event or route check across the US, Canada or England.
- A scheduled watch asks for active public hazards around a saved point.
- You need a single merged view of alerts from different countries without API keys.

Resolve a city/address to latitude/longitude first (the `maps` skill); do not invent
coordinates. `hazard-watch` does not geocode.

## Tools (`eva hazard …`)

- `hazard_status` — configured feeds, collection names, settings and notes. No network.
- `hazard_alerts` — `lat`, `lon`, optional `country` (`us`, `ca`, `all`; omitted means
  enabled countries):
  - `us`: NWS `https://api.weather.gov/alerts/active?point=lat,lon` (US only; HTTP 400
    outside coverage).
  - `ca`: ECCC GeoMet collection `weather-alerts` queried by a small bbox around the
    point. Ended/cancelled alerts excluded and counted in `excluded_inactive`.
  - Severity normalized to `extreme|severe|moderate|minor|unknown`; ECCC severity is
    derived from `alert_type` (warning=severe, watch=moderate, advisory/statement=minor).
- `hazard_flood` — `lat`, `lon`, optional `country` (`uk`, `ca`, `all`):
  - `uk`: Environment Agency `/flood-monitoring/id/floods?lat=&long=&dist=`; level 4
    ("no longer in force") excluded; severity 1=severe, 2=moderate, 3=minor.
  - `ca`: ECCC GeoMet `hydrometric-stations` by bbox — **monitoring stations, not
    flood warnings**; severity `unknown`; Point coords when published.
- `hazard_quakes` — `lat`, `lon`, `radius_km` (1–2000, default 100), `min_magnitude`
  (0–10, default 2.5), `days` (1–90, default 7); USGS FDSN event query. Severity is
  derived from magnitude (≥7 extreme, ≥6 severe, ≥4.5 moderate, below minor).

Every result is an envelope: `{ok, fetched_at, count, alerts|floods|quakes, sources,
errors, excluded_inactive, query, note}`. Items are `{source, id, title, severity, area,
expires, url, coords?}` (quakes add `magnitude`; hydrometric adds `coords`), deduped by
`(source, id)` and sorted worst-first. Partial upstream failures appear in `errors` while
other sources still return; a ToolError is returned only when every queried source fails
(or the sole queried source fails).

CLI: `eva hazard status | alerts | flood | quakes` (all support `--json`; supply
`--lat` and `--lon`; CLI errors exit 1).

## Settings (`plugins.entries.hazard-watch.settings`)

No API keys. Optional tuning:

- `request_timeout_seconds` (15) — per-request timeout.
- `max_results` (50) — item cap after dedupe/sort.
- `enabled_countries` (`us,ca`) — used when `country` is `all`/omitted.
- `enabled_flood_sources` (`uk,ca`) — used when flood `country` is `all`/omitted.
- `ca_alert_collection` (`weather-alerts`) and `ca_hydrometric_collection`
  (`hydrometric-stations`) — verified GeoMet collection ids, validated `[a-z0-9-]`.
- `ca_bbox_delta_degrees` (0.25) — half-width of the ECCC bbox around the point.
- `ea_flood_radius_km` (25) — `dist=` radius for the EA endpoint.

## Source URLs and Licences

- US NWS: https://api.weather.gov/alerts/active — NOAA/NWS public data; NWS API usage
  guidelines apply.
- UK Environment Agency: https://environment.data.gov.uk/flood-monitoring/id/floods —
  Open Government Licence v3; attribution "this uses Environment Agency flood and river
  level data from the real-time data API (Beta)".
- USGS: https://earthquake.usgs.gov/fdsnws/event/1/query — US Government public data.
- ECCC GeoMet: https://api.weather.gc.ca/collections — Open Government Licence – Canada;
  verified collections `weather-alerts` and `hydrometric-stations`.
- Plugin code MIT; no government logos bundled.

## Practices

- **Official feeds only, reported as published.** Name the source and `fetched_at` for
  every claim. Never present an empty feed as "safe" — say "no matching entries in the
  queried feed at fetch time".
- **No safety-critical guarantee.** Public feeds lag, fail or omit updates. This plugin
  is informational, not official advice; for life-safety decisions direct the user to
  local emergency officials and official alerts.
- **Label derived severities.** ECCC alert-type mapping and USGS magnitude mapping are
  this plugin's normalization, not agency ratings. Quote the actual event/title.
- **Coverage limits.** NWS is US-only; EA is England-only; ECCC is Canada-only; USGS is
  global. A NWS HTTP 400 means outside US coverage, not "no hazards". Hydrometric
  stations are not warnings.
- **Cache/rate limits.** No cache or background polling; every call hits the public
  services live. Call only when needed, avoid tight loops, keep `max_results` modest, and
  respect each agency's usage policy. Check `errors` before claiming a source was quiet.
- **Partial results.** When `errors` is non-empty, tell the user which source failed and
  that its coverage is unknown rather than implying no hazards there.

## Verify

- `eva hazard status --json` — feeds, collections and settings.
- `eva hazard alerts --lat 45.0 --lon -75.0 --country us --json` (or `ca`/`all`).
- `eva hazard flood --lat 51.5 --lon -0.1 --country uk --json` (neutral example point;
  for Canada use `--country ca`).
- `eva hazard quakes --lat 45.0 --lon -75.0 --radius-km 100 --min-magnitude 2.5 --days 7 --json`.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/hazard-watch/tests -q`.
