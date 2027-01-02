---
title: "Water Watch Ops — Check USGS, ECCC and NDBC water levels and marine obs"
sidebar_label: "Water Watch Ops"
description: "Check USGS, ECCC and NDBC water levels and marine obs"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Water Watch Ops

Check USGS, ECCC and NDBC water levels and marine obs.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/water-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `water`, `hydrology`, `streamflow`, `usgs`, `eccc`, `ndbc`, `marine`, `public-data`, `research` |
| Related skills | [`tide-watch-ops`](../../bundled/research/research-tide-watch-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Water Watch Ops

Keyless river/stream gauge and marine buoy observations through the
`water-watch` plugin: USGS Water Services NWIS (US), ECCC MSC GeoMet
hydrometric collections (Canada), and NOAA NDBC realtime2 buoy reports. No API
keys, no telemetry. For tides and coastal predictions use `tide-watch-ops`; for
weather warnings use `weather-alerts`.

## When to Use

- "How high is the Potomac / what's the flow at USGS 01646500?"
- "What is the water level/discharge at ECCC station 02GA016?"
- "Which river gauges are near these coordinates?" (resolve places with the
  `maps` skill first — this plugin does not geocode)
- "What are the waves, wind, water temperature at NDBC buoy 44025 / 41009?"
- Check the latest observed conditions before kayaking, fishing, boating,
  fieldwork or monitoring a flood-prone area.

Not for: forecasts, tide predictions (use `tide-watch-ops`), reservoir
operations, water quality advisories, flood warnings, or historical time
series beyond the single latest value. For official flood/storm/marine
warnings use `weather-alerts` / `hazard-watch-ops` and agency notices.

## Tools (`eva water …`)

Toolset: `water-watch`. CLI: `eva water status|gauge|nearby|marine` (all accept
`--json`; errors print `✗ …` and exit 1). Tools return a dict or a `ToolError`
with `{reason}`.

- `water_status` — no network. Verified sources, endpoints, USGS parameter
  codes and units, limits (radius ≤ 100 km, limit ≤ 15, timeout 15 s default),
  `ndbc_format_note` and `caveats`. Use it to answer "is there a key?" or "what
  does 00065 mean?".
- `water_gauge` — `source` (`usgs` | `canada`), `site_id` required, optional
  `params`:
  - USGS: 5-digit codes, default `00060,00065` (discharge ft³/s = cfs, gage
    height ft); aliases `discharge`, `gage_height`, `flow`, `temperature` etc.
    Also `00010` water temp °C, `00300` DO mg/L, `63680` turbidity FNU,
    `00045` precipitation in.
  - Canada: `level` (m) and `discharge` (m³/s), default both (aliases
    `water_level`, `gage_height`, `00065`, `00060`).
  - Returns `{source, site_id, name?, lat?, lon?, observed_at?, values:
    [{parameter, value, unit, qualifiers?}], url}` plus `data_kind` for Canada
    (`realtime` | `daily_mean` | `metadata_only`) and a `note` when values are
    missing or fall back to daily means. `observed_at` is UTC ISO-8601 (a
    `YYYY-MM-DD` date for daily means).
- `water_nearby` — `lat` (-90..90), `lon` (-180..180) required; `radius_km`
  (0 &lt; radius ≤ 100, default 25), `source` (`usgs` | `canada` | `both`,
  default `both`), `limit` (1–15, default 10), optional `params`. Converts the
  radius to a bbox, returns `{ok, lat, lon, radius_km, source, bbox, count,
  total_before_limit, gauges, sources_succeeded, errors}` with gauges sorted
  nearest-first and each `{source, site_id, name?, lat, lon, distance_km,
  observed_at?, values, url, note?}`. Requests are capped: USGS = 1 site-list
  + 1 multi-site values request; ECCC = 1 station-list (≤100 rows) + ≤15
  per-station detail requests. One failing source is listed in `errors` while
  the other still returns; only if every requested source fails do you get a
  ToolError.
- `water_marine` — `station_id` required, exactly 5 letters/digits (e.g.
  `44025`, `41009`; case-insensitive). Parses the fixed-width
  `realtime2/<station>.txt` latest row: `{station, time_utc, wind_dir_deg?,
  wind_speed_kt?, gust_kt?, wave_height_m?, dominant_period_s?,
  pressure_hpa?, air_temp_c?, water_temp_c?, source_url, note?}`. `WSPD`/`GST`
  are m/s in the file and converted to knots; `MM` values are omitted.

## Units and data-quality caveats

- **USGS is US only; ECCC is Canada only; NDBC is a global buoy network.** If
  `water_nearby` with `source=both` returns nothing for a US location from
  Canada, that is expected (and vice versa).
- **USGS values are provisional** and may be revised or discontinued. A `P`
  qualifier means provisional; report it. Discharge is `ft3/s` (cfs) and gage
  height is `ft` — say so; do not silently convert.
- **ECCC real-time data can lag.** If the realtime collection returns no rows,
  the tool falls back to `hydrometric-daily-mean` and sets
  `data_kind: "daily_mean"` with a note; daily means are historical and can lag
  by months or years (e.g. station 02GA016's latest daily mean was 2025-12-31
  when checked on 2027-01-02). Never present a daily mean as a current reading.
- **NDBC observations are not quality-controlled.** Missing fields are normal
  (e.g. 44025 reported `MM` for wind/pressure/air temp on 2027-01-02); do not
  fill gaps or invent values. `/data/latest_obs/<station>.txt` is a
  human-readable summary, not the fixed-width table — the tool uses
  `realtime2` and converts m/s to knots.
- **Check the timestamp.** Always report `observed_at` / `time_utc` and the
  units; stale or frozen sensors happen. If `values` is empty, say no reading
  was returned rather than guessing.
- **Flood and marine safety.** These are raw observations, not warnings or
  forecasts. For floods, storm surge, small-craft advisories, rip currents and
  evacuation decisions, **official agency warnings always prevail** (NWS/NOAA,
  ECCC/Wateroffice, USGS/state agencies, Coast Guard). Tell the user to follow
  official instructions; never tell someone it is safe to enter water, cross a
  flooded road or go boating based on this data.
- **No API keys are required.** If a source is unreachable (e.g. ECCC
  `api.weather.gc.ca` timed out from this host at TCP connect on 2027-01-02), the
  tool returns an honest `unreachable`/`timeout` ToolError — report it instead
  of retrying in a loop or substituting another source's numbers.

## Workflow

1. Resolve place names to coordinates with `maps` (geocode) when the user gives
   a city/address; then `water_nearby` with a small radius (10–25 km) first,
   widening to ≤100 km if empty.
2. Pick the gauge that matches the user's intent (nearest river gauge vs
   station they named) and report its `site_id`, `name`, `distance_km`,
   `observed_at` and values with units.
3. For a named station, call `water_gauge` directly — avoid nearby if you
   already know the id.
4. For marine questions, use the NDBC station id (5 chars); if unsure of the
   id, say so rather than guessing.

## Verify

- `eva water status --json` — sources, parameter codes, limits, caveats.
- `eva water gauge --source usgs 01646500 --json` — USGS discharge/gage height.
- `eva water gauge --source canada 02GA016 --params level,discharge --json`.
- `eva water nearby --lat 38.94 --lon -77.12 --radius-km 15 --source both --limit 10 --json`.
- `eva water marine 44025 --json` — NDBC latest observation.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/water-watch/tests -q`.

Checked 2027-01-02: USGS NWIS iv/site and NDBC realtime2 endpoints answered
HTTP 200; ECCC collection shapes and `sortby` parameters were verified from
MSC GeoMet docs and responses, but `api.weather.gc.ca` was unreachable from
this host (TCP timeout), so ECCC calls are covered by offline tests here.
