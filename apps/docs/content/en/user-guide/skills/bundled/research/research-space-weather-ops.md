---
title: "Space Weather Ops — Monitor NOAA space weather, aurora and alerts"
sidebar_label: "Space Weather Ops"
description: "Monitor NOAA space weather, aurora and alerts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Space Weather Ops

Monitor NOAA space weather, aurora and alerts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/space-weather-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `space-weather`, `noaa`, `swpc`, `aurora`, `solar-wind`, `geomagnetic`, `kp`, `research` |
| Related skills | [`storm-belt-ops`](../../bundled/research/research-storm-belt-ops.md), [`nasa-sky-ops`](../../bundled/research/research-nasa-sky-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Space Weather Ops

Keyless NOAA Space Weather Prediction Center (SWPC) monitoring through the
`space-weather` plugin: planetary Kp index with a derived geomagnetic G scale,
real-time solar wind plasma, recent SWPC alerts, and the OVATION aurora grid.
Informational only — official NOAA SWPC advisories prevail.

## When to Use

- "What's the Kp index / geomagnetic activity right now?" or "Is there a geomagnetic storm?"
- Aurora viewing: check the current OVATION aurora probability grid or the nearest
  1° grid cell to a latitude/longitude.
- HF-radio and satellite awareness: solar wind speed/density/temperature, recent
  SWPC alerts, warnings and watches.
- A saved watch asks for current space weather or aurora probability near a place.

Resolve a city/address to coordinates with the `maps` skill first; `space-weather`
does not geocode. For terrestrial storms (hurricanes, floods, severe weather) use
`storm-belt-ops`, `weather-alerts` or `hazard-watch-ops`.

## Tools (`eva space …`)

- `space_status` — offline source registry (no network call): four keyless SWPC
  endpoints, what was verified live on 2027-01-02, limits, timeout setting and
  caveats.
- `space_kp` — `hours` 1-48 (default 24). Fetches the SWPC planetary K-index JSON
  (3-hour UTC rows) and returns `{ok, fetched_at, hours, count, points, current,
  latest_kp, latest_time_utc, max_kp, max_kp_time_utc, max_g_scale, storm_rows,
  summary, g_scale_basis, source, note}`. Each point is `{time_utc, kp, g_scale,
  g_scale_derived, a_running, station_count}`. `g_scale` is **derived** from Kp
  (Kp 5=G1, 6=G2, 7=G3, 8=G4, 9=G5; null below 5) and labelled derived — it is
  not an official NOAA scale product.
- `space_solar_wind` — `hours` 1-24 (default 24). Fetches the SWPC RTSW 1-minute
  solar wind plasma product, preferring `active=true` rows when present, and
  returns `{ok, fetched_at, hours, count, returned_points, downsampled,
  max_points, points, latest, metrics, sources, active_only, source, note}`.
  Each point: `{time_utc, speed_km_s, density_p_cm3, temperature_k, source}`.
  `points` is evenly sampled to at most 120 rows; `metrics.speed_km_s`,
  `metrics.density_p_cm3` and `metrics.temperature_k` carry `latest/min/max/avg`
  over **every** row in the window. `latest` is the newest row; `count` is rows
  in the window before sampling.
- `space_alerts` — `limit` 1-20 (default 10). Returns `{ok, fetched_at, limit,
  count, total, alerts, source, note}` with `alerts` newest first, each
  `{issued, product, message}` and `message` reproduced as published (line
  endings normalized). The feed mixes alerts, warnings, watches and summaries
  and can include older items (weeks of history on 2027-01-02); always read
  `issued` and `total`.
- `space_aurora` — optional `lat` + `lon` (both or neither). Fetches the OVATION
  latest grid (65,160 one-degree triples `[lon 0-359, lat -90..90, aurora]`) and
  returns `{ok, fetched_at, observation_time, forecast_time, data_format, grid,
  query, source, note}`. Without coordinates `query` is `null` and `grid` gives
  `{points, resolution_degrees, longitude_range, latitude_range, nonzero_points,
  max_probability_percent, max_at}`. With coordinates `query` is `{lat, lon,
  grid_lon, grid_lat, distance_degrees, probability_percent}` — nearest 1-degree
  grid cell with longitude wrap-around, no interpolation.
- **CLI:** `eva space status|kp|wind|alerts|aurora` (all support `--json`;
  `kp`/`wind` take `--hours N`, `alerts` takes `--limit N`, `aurora` takes
  `--lat`/`--lon`). Errors print `✗ …` and exit 1. In text output the derived
  G scale is shown as e.g. `G1 (derived)`.

Every tool returns a `hermes_sdk.ToolError` (never raises) with
`details.reason` on failure (`invalid_arguments`, `network`, `http`, `too_large`,
`bad_upstream_response`, `error`). Quote `fetched_at` and row timestamps when
reporting conditions.

## Caveats

- **Informational only — never official safety advice.** Official NOAA SWPC
  advisories, warnings and watches prevail; do not use this plugin for
  life-safety, aviation, grid or HF-radio operational decisions.
- **G scale is derived locally from Kp.** Always label it derived; do not present
  it as an official NOAA bulletin.
- **Alerts feed is mixed and not filtered by recency.** `space_alerts` returns
  the newest `limit` entries of a feed that includes older alerts, warnings,
  watches and summaries; a short list does not mean no alerts exist elsewhere.
- **Solar wind URL moved.** `/products/solar-wind/plasma-1-day.json` (and the
  `/products/solar-wind/` directory) returned HTTP 404 on 2027-01-02; the plugin
  uses the verified `/json/rtsw/rtsw_wind_1m.json` product (~2.8 MB, 1-minute
  rows). Active-spacecraft rows are preferred, points are sampled to 120, and
  metrics summarize all rows in the window. Values are as published, with no
  quality flag beyond `active` / `source`.
- **Aurora is a 1° grid cell, not a local forecast.** `probability_percent` is
  the published OVATION grid value (0-100 scale) at the nearest grid cell; NOAA
  describes OVATION as aurora intensity and notes viewing probability can be
  derived from it linearly, so no conversion is applied. Cloud cover, daylight,
  local horizon and terrain are not considered. No interpolation is performed;
  `distance_degrees` tells you how far the cell is.
- **No cache or polling.** Every data call fetches SWPC live. Avoid tight loops
  and respect NOAA usage policies. A quiet/empty result means "not returned at
  fetch time", not a guarantee.

## Settings (`plugins.entries.space-weather.settings`)

No API keys. One optional tuning setting:

- `request_timeout_seconds` (default 15, range 1-120) — per-request HTTP timeout
  for `services.swpc.noaa.gov`. Set with
  `eva config set --force plugins.entries.space-weather.settings.request_timeout_seconds 20`.

Transport is Python stdlib `urllib` only, HTTPS, 8 MiB body cap, descriptive
User-Agent (`EvaSpaceWeather/0.1`). No files, cache, telemetry, subprocesses or
personal data; tool arguments never become URLs.

## Source URLs (verified live 2027-01-02)

- Kp: https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json
  (HTTP 200; 3-hour rows, 7 days; `{time_tag, Kp, a_running, station_count}`)
- Solar wind: https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json
  (HTTP 200; ~2.8 MB; 1-minute rows; `proton_speed`, `proton_density`,
  `proton_temperature`, `active`, `source`)
  - legacy 404: https://services.swpc.noaa.gov/products/solar-wind/plasma-1-day.json
- Alerts: https://services.swpc.noaa.gov/products/alerts.json
  (HTTP 200; newest-first `{product_id, issue_datetime, message}`)
- Aurora: https://services.swpc.noaa.gov/json/ovation_aurora_latest.json
  (HTTP 200; ~0.9 MB; `Observation Time`, `Forecast Time`, `coordinates`)

All keyless US Government public data on `services.swpc.noaa.gov`; plugin code
MIT (Akita Labs). No government logos bundled.

## Verify

- `eva space status --json` — source registry, verification notes and limits.
- `eva space kp --json` / `eva space kp --hours 48 --json` — Kp rows, current,
  max and derived G scale; check `g_scale_basis`.
- `eva space wind --json` — latest solar wind, metrics, sampling flags/sources.
- `eva space alerts --limit 5 --json` — newest alerts with `issued`/`total`.
- `eva space aurora --lat 43.65 --lon -79.38 --json` — nearest grid cell
  `probability_percent`; omit coordinates for the grid summary.
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/space-weather/tests -q`
