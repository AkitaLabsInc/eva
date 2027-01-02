---
title: "Air Watch Ops — Check air quality, forecasts and nearby sensors"
sidebar_label: "Air Watch Ops"
description: "Check air quality, forecasts and nearby sensors"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Air Watch Ops

Check air quality, forecasts and nearby sensors.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/air-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `air-quality`, `aqi`, `pm2-5`, `open-meteo`, `airnow`, `purpleair`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), `weather-cards`, [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Air Watch Ops

Current air quality and a 2-day hourly forecast through the `air-watch` plugin. Open-Meteo
is keyless and always available; US EPA AirNow and PurpleAir observations join in when
their API keys are configured.

## When to Use

- "What is the air quality / AQI where I am?" (coordinates supplied or resolved with
  the `maps` skill).
- "Is it smoky / high PM2.5 today?" or "should I run outdoors later?" — pair current
  observations with the 2-day hourly forecast.
- You want nearby PurpleAir sensors or official AirNow reporting areas in addition to a
  model-based Open-Meteo reading.
- A morning brief or trip check wants a quick air-quality snapshot.

`air-watch` does not geocode; resolve a city/address to latitude/longitude first.

## Tools (`eva air …`)

- `air_status` — configured sources and whether optional keys are present (never prints
  keys), settings and notes. No network.
- `air_current` — `lat`, `lon`, optional `sources` (comma string or list of
  `open-meteo`, `airnow`, `purpleair`), optional `radius_km` (1–100, PurpleAir only).
  - `open-meteo` (always keyless): current PM2.5, PM10, US AQI, CO, NO2, O3 with units
    and derived category.
  - `airnow` (needs `airnow_api_key`): current observations within 25 miles, grouped per
    reporting area/observation hour with parameters (e.g. PM2.5, O3) and `us_aqi` = max
    AQI across reported parameters.
  - `purpleair` (needs `purpleair_api_key`, sent as `X-API-Key`): nearby sensors in a bbox
    around the point, sorted nearest-first, raw `pm2_5`/`pm2_5_10minute` in µg/m³ and
    `distance_km` — **not a regulatory AQI**.
  - Omitting `sources` uses Open-Meteo plus every keyed source whose key is set; others
    appear in `skipped` with a reason. Explicitly requesting a keyed source without a
    key puts it in `errors`; ToolError only if no requested source succeeds.
- `air_forecast` — `lat`, `lon`; Open-Meteo 2-day hourly `pm2_5` and `us_aqi` (UTC) with
  derived US EPA `category` per hour.

Envelopes: `air_current` → `{ok, fetched_at, count, observations, sources, errors,
skipped, query, note}`; `air_forecast` → `{ok, source, fetched_at, location, timezone,
units, count, hours, errors, note}`.

CLI: `eva air status | current | forecast` (all support `--json`; `current` accepts
`--sources` and `--radius-km`; CLI errors exit 1).

## Settings and Keys (`plugins.entries.air-watch.settings`)

- `airnow_api_key` (empty) — optional AirNow API key (https://docs.airnowapi.org/).
- `purpleair_api_key` (empty) — optional PurpleAir API key (X-API-Key header).
- `request_timeout_seconds` (15), `purpleair_radius_km` (10), `max_results` (50).

Keys are read via `services.settings.get(key, default)` and never echoed. Errors avoid
the request URL because AirNow carries `API_KEY` in its query string.

## Source URLs and Licences

- Open-Meteo Air Quality: https://air-quality-api.open-meteo.com/v1/air-quality —
  keyless; data under CC BY 4.0 with attribution to Open-Meteo and its upstream data
  providers (including CAMS/Copernicus); check Open-Meteo terms for commercial use.
- AirNow: https://www.airnowapi.org/aq/observation/latLong/current/ — US EPA/interagency
  data; AirNow API terms of use apply; attribute AirNow and reporting agencies.
- PurpleAir: https://api.purpleair.com/v1/sensors — PurpleAir terms apply; community /
  low-cost sensor data, not regulatory monitors.
- Plugin code MIT.

## Practices

- **Informational, not medical or emergency advice.** Do not diagnose or tell someone to
  change medication/activity based on a single reading; refer health concerns to a
  clinician and local health advisories for official guidance.
- **Do not conflate sources.** Open-Meteo is a model/aggregation estimate; AirNow is
  official US monitoring but grouped at reporting-area resolution; PurpleAir is raw
  low-cost sensor PM2.5. Report the source alongside each number, and note AirNow's
  `us_aqi` is the max across reported parameters for that area/hour.
- **Categories are derived.** `category` is computed here from the numeric US AQI using
  the US EPA bands; it is not a separate agency label. PurpleAir gets no invented AQI.
- **Graceful degradation.** If AirNow/PurpleAir keys are absent, Open-Meteo still works.
  Tell the user which optional sources were skipped; never claim AirNow/PurpleAir data
  without a successful source in `sources`.
- **Cache/rate limits.** No cache, no background polling; each call is live. Keep call
  frequency modest and respect provider quotas (especially AirNow and PurpleAir keys).
  Prefer one `air_current` call over repeated polling.
- **Coverage.** AirNow is US-focused; PurpleAir coverage is uneven; Open-Meteo is global.

## Verify

- `eva air status --json` — which sources are configured (no keys shown).
- `eva air current --lat 45.0 --lon -75.0 --json` — Open-Meteo always; add keys for
  AirNow/PurpleAir or request `--sources open-meteo`.
- `eva air forecast --lat 45.0 --lon -75.0 --json` — 2-day hourly forecast.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/air-watch/tests -q`.
