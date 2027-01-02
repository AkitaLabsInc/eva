---
title: "Tide Watch Ops — Check coastal tides, water levels and marine conditions"
sidebar_label: "Tide Watch Ops"
description: "Check coastal tides, water levels and marine conditions"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Tide Watch Ops

Check coastal tides, water levels and marine conditions.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/tide-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `tide`, `water-level`, `coastal`, `marine`, `waves`, `noaa`, `open-meteo`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`storm-belt-ops`](../../bundled/research/research-storm-belt-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Tide Watch Ops

Keyless coastal water level, tide prediction and marine conditions through the
`tide-watch` plugin: NOAA Tides & Currents CO-OPS for US tide predictions,
observed water levels and tide stations; Open-Meteo Marine for global wave height,
wave period, wave direction and sea surface temperature. General weather alerts
stay in `weather-alerts`; tropical cyclones stay in `storm-belt-ops`.

## When to Use

- "When is high tide / low tide in New York, Miami, San Francisco, San Juan?"
- "What is the current water level at station 8518750?" / "Is the tide coming in?"
- "Find the nearest NOAA tide station to these coordinates / this place."
- "How big are the waves and how warm is the sea in Barbados / Puerto Rico?"
- Check a 3-day marine model forecast (significant wave height, period, direction,
  SST) before planning a beach day, surf session or boat excursion.

This plugin does **not** geocode. Resolve a city or address to latitude/longitude
with the `maps` skill before `tide_stations --lat/--lon` or `tide marine`.
For floods, storm surge, rip currents, small-craft advisories and other official
warnings, check `weather-alerts` / `hazard-watch-ops` and official agency notices.

## Tools (`eva tide …`)

- `tide_status` — no network. Reports sources, providers, coverage notes,
  configured `request_timeout_seconds`, datum (`MLLW`), limits (7-day predictions,
  20 stations, 24 marine hours), notes and disclaimer. Use it when a user asks
  what Tide Watch covers or whether it needs a key.
- `tide_stations` — provide `query` (name, US state/territory code or station id;
  case-insensitive, all words must match) OR both `lat` and `lon` (nearest
  stations by haversine distance). `limit` 1–20 (default 10). Returns `matched`,
  `returned`, `truncated`, `stations` each `{id, name, state, lat, lon, type,
  tide_type, time_meridian, timezone_correction_hours, reference_id}` plus
  `distance_km` in nearest mode. Fetches the full NOAA tide-prediction catalog
  (~2 MB) on each call and filters locally; avoid repeating identical searches.
- `tide_predictions` — `station` required. Dates: `date` (single day),
  `start_date` + optional `end_date`, or `start_date` + `days` (1–7); omit all
  date fields for today (UTC), default 1 day. Whole range max 7 calendar days.
  `high_low: true` requests only high/low events (`interval=hilo`) and adds
  `type: H | L`. Returns `{ok, station, datum, start_date, end_date, time_zone,
  units, high_low, interval, count, predictions, time_note, note, disclaimer,
  fetched_at}`; each prediction is `{time, value_ft, value_m}` (plus `type`).
  Values are requested in feet (`units=english`, `datum=MLLW`), meters derived
  (`ft × 0.3048`). `time` is station local time (`lst_ldt`) exactly as NOAA
  publishes; no UTC offset is supplied.
- `tide_current` — `station` required (must be a water-level station). Fetches a
  window around today (UTC) and returns the newest valid observation: `{ok,
  station: {id, name, lat, lon}, datum, units, window, count, latest, time_note,
  note, disclaimer, fetched_at}`. `latest` is `{time, value_ft, value_m,
  sigma_ft, sigma_m, flags, quality, quality_label}` or null with `message` when
  the station has no water-level observations. Quality `p` = preliminary
  (subject to revision), `v` = verified.
- `marine_forecast` — `latitude` (−90..90) and `longitude` (−180..180) required.
  Fetches Open-Meteo Marine current conditions plus 3 days hourly; returns
  `current` (`wave_height_m/ft`, `wave_period_s`, `sea_surface_temperature_c/f`),
  `hourly` next 24 points from the current time (or first 24 if no current time)
  with `wave_direction_deg`, `hourly_available`, `hourly_window_hours`, and a
  24-hour `summary` (wave min/max, period min/max, SST min/max/mean). Missing
  model values are null. Times are in the returned timezone (GMT/UTC by default).

CLI (all support `--json`; errors exit 1 with `✗ …`):

```bash
eva tide status --json
eva tide stations --query "san juan pr" --limit 5 --json
eva tide stations --lat 18.46 --lon -66.1 --limit 5 --json
eva tide predictions --station 8518750 --date 2027-01-02 --high-low --json
eva tide predictions --station 9755371 --start-date 2027-01-02 --days 3 --json
eva tide now --station 8518750 --json
eva tide marine --lat 18.46 --lon -66.1 --json
```

## Coverage and Caveats

- **NOAA coverage is US-first.** NOAA Tides & Currents stations cover US coasts
  and US territories, including Puerto Rico (e.g. `9755371` San Juan) and the
  US Virgin Islands (`9751639` Charlotte Amalie, `9751364` Christiansted).
  Most other Caribbean islands (e.g. Barbados, Jamaica) have **no NOAA tide
  stations or water levels** in this plugin. NOAA's catalog does include a few
  non-US subordinate `TEC…` prediction stations (e.g. `TEC4623` Nassau,
  Bahamas, verified live), so run `tide_stations` before declaring an island
  uncovered. Observed water levels come from US stations only. Use
  `marine_forecast` everywhere for waves/SST; it is global, including the
  Caribbean.
- **Not for navigation or safety decisions.** Tide predictions are astronomical
  tides referenced to MLLW and exclude storm surge, wind setup, river flow and
  barometric effects. Observed water levels are published data that may lag,
  have gaps or be preliminary. Open-Meteo marine values are model forecasts for
  the nearest grid cell, not buoy observations. Official Coast Guard notices,
  NOAA forecasts/warnings and local authority instructions always prevail.
- **Report values with their frame.** Always state the station id and name, datum
  (`MLLW`), units (ft with derived m), and that times are station local time
  (`lst_ldt`) with no UTC offset. Do not silently convert local times to UTC.
  Include `fetched_at` and the observation/prediction times when summarizing.
- **Report quality honestly.** Say "preliminary" for `quality: "p"` and never
  present predictions as measured water levels. For `tide_current`, if `latest`
  is null, say no observation was returned in the window (the station may lack a
  water-level sensor or data may be delayed) instead of inventing a value.
- **Units and dates.** NOAA requests use `units=english`; `value_m` is derived.
  Dates submitted to NOAA are `begin_date`/`end_date` as `YYYYMMDD`; default start
  is today (UTC), which can differ from the station's local date. `tide_predictions`
  defaults to fine-grained predictions; use `high_low` for a compact tide table.
- **Station catalog size and limits.** The NOAA station catalog is about 2 MB and
  is fetched fresh for each `tide_stations` call; limits are 20 stations and 7
  prediction days. No cache, no polling: call only when needed and respect the
  public API terms of both providers.

## Settings (`plugins.entries.tide-watch.settings`)

No API keys. Optional tuning:

- `request_timeout_seconds` (default 20, 5–120) — per-request timeout for NOAA
  and Open-Meteo.

All URLs are fixed HTTPS constants in code; station ids and coordinates are
validated and `urlencode`d, never used as URLs. No telemetry, no subprocesses, no
writes to disk.

## Source URLs

- NOAA datagetter: https://api.tidesandcurrents.noaa.gov/api/prod/datagetter
  (`product=predictions|water_level`, `application=Eva`, `datum=MLLW`,
  `time_zone=lst_ldt`, `units=english`, `format=json`, optional `interval=hilo`)
- NOAA station catalog: https://api.tidesandcurrents.noaa.gov/mdapi/prod/webapi/stations.json?type=tidepredictions
- Open-Meteo Marine: https://marine-api.open-meteo.com/v1/marine
  (`hourly=wave_height,wave_period,wave_direction,sea_surface_temperature`,
  `current=wave_height,wave_period,sea_surface_temperature`, `forecast_days=3`)

All are keyless public APIs; plugin code MIT (Akita Labs). No logos bundled.

## Verify

- `eva tide status --json` — sources, coverage notes, timeout, limits (no network).
- `eva tide stations --query "san juan pr" --json` — NOAA station search; expect
  station `9755371` (SAN JUAN, PR).
- `eva tide stations --lat 40.7 --lon -74.0 --limit 3 --json` — nearest stations
  with `distance_km`; expect New York Harbor stations such as Brooklyn Bridge
  (`8517847`) or NEW YORK (The Battery) (`8518750`).
- `eva tide predictions --station 8518750 --date YYYY-MM-DD --high-low --json` —
  high/low events with `type`, `value_ft`, `value_m`, MLLW, station local time.
- `eva tide now --station 8518750 --json` — latest observation and metadata;
  `latest: null` with a message is a valid no-data response.
- `eva tide marine --lat 18.46 --lon -66.1 --json` — current + next 24 hourly
  points + summary (global coverage; works for non-US Caribbean points too).
- Error paths: `eva tide now --station 0000000` and `eva tide marine --lat 999
  --lon 0` should exit 1 with `✗ …`.
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/tide-watch/tests -q`
