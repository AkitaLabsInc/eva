---
title: "Climate Desk Ops — Pull NASA POWER history, monthly data and normals"
sidebar_label: "Climate Desk Ops"
description: "Pull NASA POWER history, monthly data and normals"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Climate Desk Ops

Pull NASA POWER history, monthly data and normals.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/climate-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `climate`, `weather`, `history`, `nasa-power`, `reanalysis`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`drought-desk-ops`](../../bundled/research/research-drought-desk-ops.md), [`air-watch-ops`](../../bundled/research/research-air-watch-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Climate Desk Ops

Historical climate/weather time series through the `climate-desk` plugin and
NASA POWER (keyless). Use it for daily history at a point, monthly/annual
summaries and climatology baselines. Values are modelled reanalysis on a
0.5° latitude × 0.625° longitude grid — not station measurements and not
forecasts.

## When to Use

- "What were daily temperatures/precipitation at &lt;lat,lon> in &lt;date range>?"
  → `climate_daily`.
- "Monthly climate for &lt;year> at &lt;place>?" → `climate_monthly` (place name
  needs lat/lon first via `maps`).
- "What is the 1991–2020 normal temperature/rainfall for &lt;place>?" →
  `climate_normals`.
- Rough historical context for farming, travel, energy or gardening planning,
  paired with a forecast/alert service for current/future conditions.

Not for: weather forecasts or warnings (`weather-alerts`), current drought
(`drought-desk-ops`), air quality (`air-watch-ops`), station-level observations,
or site-specific engineering/legal/safety/insurance/medical decisions. **No
geocoding is included** — callers supply `lat`/`lon`; resolve place names with
`maps`, `country-desk` or `time-desk` first.

## Tools (toolset `climate-desk`)

All tools are keyless; `climate_status` makes no network request.

Parameters (comma-separated string or list; default all six):

| Code | Daily field | Monthly/normals field | Units |
|---|---|---|---|
| `T2M` | `tmean_c` | `tmean_c` | °C mean 2 m temperature |
| `T2M_MAX` | `tmax_c` | `tmax_extreme_c` | °C daily max / monthly extreme |
| `T2M_MIN` | `tmin_c` | `tmin_extreme_c` | °C daily min / monthly extreme |
| `PRECTOTCORR` | `precip_mm` | `precip_mm_per_day` (+ derived `precip_mm`) | mm/day |
| `RH2M` | `humidity_pct` | `humidity_pct` | % |
| `WS2M` | `wind_ms` | `wind_ms` | m/s |

### `climate_status`

No arguments. Returns `{ok, plugin, version, keyless, verified_on, sources,
coverage, resolution, latency, parameters, limits, settings, timeout_seconds,
user_agent, attribution, licence, field_notes, caveats, notes}`. Reports
endpoints, resolution, fill value, caps and caveats without network.

### `climate_daily`

Arguments: `lat`, `lon`; optional `start_date`/`end_date` (YYYY-MM-DD
inclusive; omit both for the last 30 days ending today UTC); optional
`parameters`.

Limits: range ≤366 days, start ≥1981-01-01, end not in the future (UTC).

Returns `{ok, plugin, lat, lon, start_date, end_date, parameters, days,
summary, summary_units, missing_dates, field_notes, grid_cell, source,
upstream_sources, time_standard, verified_on, attribution, notes}`. Each day
is `{date, ...requested fields...}`; fill `-999.0` becomes `null`. `summary`
has `days`, `requested_days`, `days_with_data`, `missing_days` plus
`tmax_avg`/`tmin_avg`/`tmean_avg`, `precip_total_mm`+`precip_days`,
`humidity_avg`, `wind_avg` for requested parameters. `grid_cell` gives the
resolved cell centre/elevation.

### `climate_monthly`

Arguments: `lat`, `lon`; `year` (single year) OR `start_year`+`end_year` (range
≤10 years) OR omit all three for the previous complete UTC year; optional
`parameters`.

Returns `{ok, plugin, lat, lon, start_year, end_year, parameters, months,
annual, summary, field_notes, grid_cell, source, upstream_sources,
time_standard, verified_on, attribution, notes}`. Each month is `{month:
"YYYY-MM", tmean_c, tmax_extreme_c, tmin_extreme_c, precip_mm,
precip_mm_per_day, humidity_pct, wind_ms}` (requested fields only). `annual`
has one `{year: "YYYY", ...}` per year from upstream `YYYY13`.

- Upstream monthly `PRECTOTCORR` is a **mean daily rate (mm/day)**. The plugin
  keeps it as `precip_mm_per_day` and derives `precip_mm = rate × calendar
  days in month` (annual: ×365/366).
- Month 13 (`YYYY13`) is the annual aggregate upstream; it is moved to
  `annual`, not left in `months`.

### `climate_normals`

Arguments: `lat`, `lon`; optional `baseline_start`/`baseline_end` (default
1991 and 2020, max 30 years, years 1981..current UTC year); optional
`parameters`.

Returns `{ok, plugin, lat, lon, baseline: "YYYY-YYYY", baseline_start,
baseline_end, parameters, months, annual, field_notes, grid_cell, source,
upstream_sources, time_standard, header_range, verified_on, attribution,
notes}`. `months` has 12 entries keyed `JAN..DEC` with `{month, tmean_c,
tmax_extreme_c, tmin_extreme_c, precip_mm_per_day, humidity_pct, wind_ms}`;
`annual` holds the `ANN` values. `precip_mm_per_day` is a mean daily rate, not
a monthly total.

Errors: `invalid_coordinate`, `invalid_date`, `invalid_range`, `invalid_year`,
`invalid_parameters`, `rate_limit` (HTTP 429), `upstream_error` (NASA POWER
400/422 with its message), `network`, `http`, `too_large`,
`bad_upstream_response`.

## CLI

```text
eva climate status [--json]
eva climate daily LAT LON [--start-date YYYY-MM-DD] [--end-date YYYY-MM-DD] [--parameters T2M,T2M_MAX,...] [--json]
eva climate monthly LAT LON [--year YYYY] [--start-year YYYY --end-year YYYY] [--parameters ...] [--json]
eva climate normals LAT LON [--baseline-start YYYY] [--baseline-end YYYY] [--parameters ...] [--json]
```

CLI failures exit `1` with `✗ …`; success exits `0`. `eva climate` prints
usage. Static inspection of the Eva CLI inventory found no conflicting
`climate` command; if one ever appears, the root can fall back to
`climate-desk`.

## Historical Climate Analysis Caveats

- **Grid cell ≠ station.** NASA POWER meteorology is derived from MERRA-2 /
  GEOS-IT reanalysis at native 0.5° latitude × 0.625° longitude (~50 km);
  values are grid-cell averages, not point/station measurements. Elevation,
  coastlines, urban heat islands, valleys and local microclimates can differ
  substantially. Always report the grid cell (`grid_cell` in results) and avoid
  presenting values as local station readings.
- **Reanalysis bias.** Reanalysis is a model assimilation product with known
  biases (especially precipitation and near-surface temperature in complex
  terrain); precipitation `PRECTOTCORR` is modelled and bias-corrected, not a
  gauge measurement. Treat small differences as noise; do not over-interpret
  single days or single grid cells.
- **Not a forecast.** NASA POWER is historical/reanalysis data. Never use it
  for future weather; use a forecast/warning service.
- **Latency and revisions.** GEOS-IT near-real-time values trail by ~2 days
  and recent days/months can be fill (`-999.0` → `null`); MERRA-2
  climate-quality data replaces near-real-time values within 2–3 months and
  POWER can revise data. End trend analyses ~2 months behind real time, and
  report `missing_days`/`precip_days` with precipitation totals (totals only
  sum available days).
- **T2M_MAX/T2M_MIN are extremes on monthly/climatology endpoints.** Live
  verification 2027-01-02 showed monthly `T2M_MAX` is the highest daily max in
  the month (and `YYYY13` annual = max across months), and `T2M_MIN` the lowest
  daily min (annual = min across months); climatology does the same over the
  baseline (e.g. Phoenix 1991–2020 `T2M_MAX` JUL 50.62 °C, Toronto `T2M_MAX`
  ANN 32.22 °C). They are **not** average daily maxima/minima, so the plugin
  names them `tmax_extreme_c`/`tmin_extreme_c` for monthly/normals. Only the
  daily endpoint's `tmax_c`/`tmin_c` are plain daily max/min.
- **Precipitation units.** Daily `precip_mm` is that day's total. Monthly and
  climatology upstream `PRECTOTCORR` is mm/day mean rate; monthly `precip_mm`
  is derived (rate × days) and climatology exposes only `precip_mm_per_day`.
  Never label the upstream monthly rate as a monthly total.
- **Climatology baseline.** Default plugin baseline is 1991–2020 (custom
  `start=1991&end=2020` verified HTTP 200); POWER's precomputed no-date default
  is 2001–2025. Report the baseline used. Climatology header time standard is
  LST (as reported by POWER), unlike daily/monthly which request UTC.
- **No geocoding.** Resolve place names with `maps`/`country-desk`/`time-desk`
  and pass lat/lon. Gridded values should not drive site-specific engineering,
  legal, safety, insurance, agricultural or medical decisions without local
  validation and professional advice.

## Live-Verified Endpoints (2027-01-02)

Docs: https://power.larc.nasa.gov/docs/services/api/temporal/.

- `GET https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M,T2M_MAX,T2M_MIN,PRECTOTCORR,WS2M,RH2M&community=RE&longitude=-79.3832&latitude=43.6532&start=20260101&end=20260131&format=JSON&time-standard=UTC`
  returned `{type, geometry, properties, header, messages, parameters, times}`
  with values at `properties.parameter.<PARAM>.<YYYYMMDD>`, `header.fill_value
  = -999.0`, `geometry.coordinates` `[-79.383, 43.653, 98.64]`, units C, C, C,
  mm/day, m/s, %. `time-standard=UTC` accepted (daily defaults to LST when
  omitted). Recent dates (2026-12-31..2027-01-02 on the probe date) were
  `-999.0` while 2026-12-28..30 had values (~2-day lag).
- `GET .../api/temporal/monthly/point?...&start=2025&end=2025&format=JSON&time-standard=UTC`
  requires year start/end (`202501`/`20250101` → HTTP 422); returns
  `properties.parameter.<PARAM>.YYYYMM` through `YYYY12` plus `YYYY13` annual
  aggregate; `time-standard=UTC` accepted. 2026 months were available through
  November while 2026-12 was `-999.0` on 2027-01-02.
- `GET .../api/temporal/climatology/point?...&format=JSON` without dates
  returns precomputed 25-year baseline January 2001 – December 2025
  (`header.range`); adding `start=1991&end=2020` returns custom 30-year
  January 1991 – December 2020 (HTTP 200). Keys `JAN..DEC` + `ANN`;
  `header.time_standard` = `LST`; `start=202001` (month format) → HTTP 422.
- Invalid parameter names return HTTP 422 `{"header": "...failed...",
  "messages": ["One of your parameters is incorrect: NOPE."]}`; bad
  coordinates return HTTP 422 `{"detail": [...]}`; malformed dates return HTTP
  422 messages. The plugin maps these to `upstream_error`.
- Native meteorology resolution documented as 0.5° latitude × 0.625° longitude
  (solar 1° × 1°); daily API docs also mention a 0.5° × 0.5° regional grid
  wording, but native MERRA-2/GEOS-IT meteorology is 0.5° × 0.625°. Requests
  snap to the containing cell.

## Verify

```bash
eva climate status --json
eva climate daily 43.6532 -79.3832 --start-date 2026-01-01 --end-date 2026-01-31 --json
eva climate daily 43.6532 -79.3832 --parameters T2M,PRECTOTCORR --json
eva climate monthly 43.6532 -79.3832 --year 2025 --json
eva climate monthly 43.6532 -79.3832 --start-year 2024 --end-year 2025 --parameters T2M --json
eva climate normals 43.6532 -79.3832 --json
eva climate normals 43.6532 -79.3832 --baseline-start 2001 --baseline-end 2025 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv \
  uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 \
  python -m pytest /srv/eva-market/plugins/climate-desk/tests -q
```

Attribution: NASA POWER (NASA Langley Research Center) —
https://power.larc.nasa.gov.
