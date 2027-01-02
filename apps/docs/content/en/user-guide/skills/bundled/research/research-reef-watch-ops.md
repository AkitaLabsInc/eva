---
title: "Reef Watch Ops — Check NOAA coral bleaching heat stress at a point"
sidebar_label: "Reef Watch Ops"
description: "Check NOAA coral bleaching heat stress at a point"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Reef Watch Ops

Check NOAA coral bleaching heat stress at a point.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/reef-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `coral`, `reef`, `bleaching`, `noaa`, `erddap`, `ocean`, `research` |
| Related skills | [`air-watch-ops`](../../bundled/research/research-air-watch-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Reef Watch Ops

NOAA Coral Reef Watch satellite coral bleaching heat stress through the
`reef-watch` plugin: latest Bleaching Alert Area value and SST anomaly at a
point on the 0.05° (~5 km) global grid, plus static legend/threshold context.
Keyless NOAA CoastWatch ERDDAP; no key or account.

**Satellite heat stress is not a field survey and does not confirm coral
bleaching.** Values describe a ~5 km grid cell; local reef conditions may differ
(depth, currents, species, weather). Unofficial for navigation and marine
safety. For bleaching observations or official guidance, use in-water
monitoring, local reef management and official NOAA CRW advisories.

## When to Use

- "What is the coral bleaching heat stress / Bleaching Alert Area at San Juan
  or the Florida Keys right now?"
- "How warm is the sea surface anomaly around a reef?" → `reef_sst`.
- "What do Bleaching Alert Area levels 0–4 mean, and how do they relate to
  NOAA's updated thresholds?" → `reef_legend`.
- A trip, dive, marine or climate brief wants a point check on a reef area.

Resolve a city, island or address to latitude/longitude first (for example with
the `maps` skill); `reef-watch` does not geocode. The plugin is point-based:
to cover several reef spots, call `reef_point`/`reef_sst` once per point and
keep the calls modest (no cache, no polling). For air/weather context use
`air-watch-ops`/`weather-alerts`; for other hazards use `hazard-watch-ops`.

## Tools (`eva reef …`)

- `reef_status` — offline metadata (no network): ERDDAP dataset ids, variables,
  grid resolution/ranges, time coverage and latest timestamps verified live
  2027-01-02, limits, links, verified probe notes and caveats.
- `reef_point` — requires `lat` (-90..90) and `lon` (-180..180). Snaps the point
  to the nearest 0.05° cell center and fetches `bleaching_alert_area` + `mask`
  at `[last]` from dataset `noaacrwbaa7dDaily`. Returns `{ok, fetched_at,
  source, dataset, variable, lat, lon, grid_lat, grid_lon,
  grid_resolution_degrees, grid_note, time, bleaching_alert_area, label,
  known, mask, pixel, data_available, units, source_url, dataset_url,
  info_url, attribution, caveat, note}`.
  - Dataset numeric values published on 2027-01-02: `0` No Stress,
    `1` Bleaching Watch, `2` Bleaching Warning, `3` Bleaching Alert Level 1,
    `4` Bleaching Alert Level 2.
  - Values outside 0–4 are returned raw (`bleaching_alert_area: <n>`,
    `known: false`, `label: "Unknown BAA value (<n>)"`) — never guess a
    category.
  - `mask` values: `0` valid-water, `1` land, `2` missing, `4` ice. For
    land/ice/missing pixels, `bleaching_alert_area` and `label` are `null`,
    `data_available: false`, `pixel` names the mask category.
- `reef_sst` — requires `lat`/`lon`; snaps to the same grid and fetches
  `sea_surface_temperature_anomaly` + `mask` at `[last]` from
  `noaacrwsstanomalyDaily`. Returns `{ok, fetched_at, source, dataset,
  variable, lat, lon, grid_lat, grid_lon, grid_resolution_degrees, grid_note,
  time, sst_anomaly_c, units (degree_C), mask, pixel, data_available,
  source_url, dataset_url, info_url, attribution, caveat, note}`. Masked
  pixels return `sst_anomaly_c: null`, `data_available: false`. Anomaly is
  relative to the dataset climatology (CoralTemp v3.1) and is **not** a
  bleaching alert category.
- `reef_legend` — offline static legend: dataset category map 0–4, fill value
  (251 unsigned / −5 signed → JSON null), mask codes 0/1/2/4, unknown-value
  handling, NOAA's December 2023 extended scale (Alert Levels 0–5 with
  HotSpot/DHW conditions and potential bleaching/mortality wording) as
  context, and links.
- **CLI:** `eva reef status|point|sst|legend` (all support `--json`; `point`
  and `sst` take `--lat`, `--lon`). Errors print `✗ …` and exit 1.

Every tool returns a `hermes_sdk.ToolError` (never raises) with
`details.reason` on failure (`invalid_arguments`, `network`, `http`,
`too_large`, `bad_upstream_response`, `error`). Quote `time` (dataset
timestamp), `grid_lat`/`grid_lon` and `fetched_at` when reporting.

## Value mapping and the NOAA 2023 scale

The ERDDAP dataset `noaacrwbaa7dDaily` metadata documents the original 0–4
map: 0 No Stress, 1 Bleaching Watch, 2 Bleaching Warning, 3 Bleaching Alert
Level 1, 4 Bleaching Alert Level 2 (valid_min 0, valid_max 4). NOAA's
Bleaching Alert Area product page, updated December 2023, defines extended
Bleaching Alert Levels 3–5 for extreme DHW accumulation:

- Bleaching Warning: HotSpot ≥ 1 and 0 &lt; DHW &lt; 4
- Alert Level 1: HotSpot ≥ 1 and 4 ≤ DHW &lt; 8
- Alert Level 2: HotSpot ≥ 1 and 8 ≤ DHW &lt; 12
- Alert Level 3: HotSpot ≥ 1 and 12 ≤ DHW &lt; 16 (Risk of Multi-Species Mortality)
- Alert Level 4: HotSpot ≥ 1 and 16 ≤ DHW &lt; 20 (severe multi-species mortality)
- Alert Level 5: HotSpot ≥ 1 and DHW ≥ 20 (near complete mortality)
- No Stress: HotSpot ≤ 0; Bleaching Watch: 0 &lt; HotSpot &lt; 1

However, on 2027-01-02 the ERDDAP dataset's metadata and live values still
published only 0–4 (a 2,592-cell global latest subsample maxed at 4). This
plugin therefore maps the dataset's 0–4 values with the original labels and
marks anything above 4 unknown; it **does not** map 5 to Alert Level 3. Use
`reef_legend` when a user asks about the different scales.

## Grid and query notes

- 0.05° (~5 km at equator) global grid; `latitude -89.975..89.975` (3,600
  points, stored descending), `longitude -179.975..179.975` (7,200 points,
  −180..180 convention, not 0..360).
- Times are daily; `noaacrwbaa7dDaily` `time` is the reference time of the
  ending day of the 7-day period (a 7-day maximum composite of daily BAA), not
  a single day's snapshot. `reef_sst` is the daily SST anomaly.
- A point lookup snaps to the nearest cell center and queries exact coordinates
  with `[last]`; report both requested `lat`/`lon` and `grid_lat`/`grid_lon`.
- Latest timestamps on 2027-01-02 were `2026-12-31T12:00:00Z` for both
  datasets (one-to-two-day lag). If a user needs today's conditions, say the
  dataset timestamp — do not call it live real-time.

## Source URLs (verified live 2027-01-02)

- Bleaching Alert Area: `https://coastwatch.noaa.gov/erddap/griddap/noaacrwbaa7dDaily.html`
  — dataset `noaacrwbaa7dDaily`, variable `bleaching_alert_area` (0–4) + `mask`,
  15,251 daily steps from `1985-03-31T12:00:00Z` to `2026-12-31T12:00:00Z`.
  San Juan `18.4655, -66.1057` → grid `18.475, -66.125` → `0`; Florida Keys
  `24.555, -81.78` → grid `24.575, -81.775` → `0`.
- SST anomaly: `https://coastwatch.noaa.gov/erddap/griddap/noaacrwsstanomalyDaily.html`
  — dataset `noaacrwsstanomalyDaily`, variable
  `sea_surface_temperature_anomaly` (degree_C, valid −15..15) + `mask`, 15,340
  daily steps from `1985-01-01T12:00:00Z` to `2026-12-31T12:00:00Z`;
  San Juan grid cell returned `1.64` degree_C on `2026-12-31T12:00:00Z`.
- Product docs: &lt;https://coralreefwatch.noaa.gov/product/5km/index.php>;
  methodology: &lt;https://coralreefwatch.noaa.gov/product/5km/methodology.php>;
  extended BAA scale: &lt;https://coralreefwatch.noaa.gov/product/5km/index_5km_baa-max-7d.php>.
- Citizen reporting: CoralWatch &lt;https://coralwatch.org/> is link-only and not
  integrated; the plugin collects no observations and no personal data.
- Attribution: NOAA Coral Reef Watch Program (NOAA/NESDIS/STAR) via NOAA
  CoastWatch ERDDAP.

## Practices

- **Do not equate heat stress with bleaching.** Bleaching Alert Area and SST
  anomaly are satellite-derived risk indicators; bleaching is confirmed by
  in-water surveys. Phrase findings as "heat stress / bleaching risk", not
  "corals are bleaching".
- **State the grid cell and timestamp.** A 5 km cell may include land or
  differ from the exact dive site; always mention `time` and `grid_lat`/`grid_lon`.
- **Respect masks.** Land, ice and missing pixels return null values with
  `data_available: false`; never fill them with 0/No Stress.
- **Never guess unknown numeric values.** Values outside 0–4 have
  `known: false`; report the raw value and say the category is not defined by
  this dataset.
- **No navigation or safety use.** The plugin is informational; refer marine
  safety/navigation questions to official NOAA and maritime sources and local
  reef management for reef advisories.
- **Avoid tight loops.** No cache and no background polling; each call is a
  live ERDDAP request. Prefer one call per point and keep requests modest.

## Verify

- `eva reef status --json` — offline dataset metadata, grid, coverage, links.
- `eva reef point --lat 18.4655 --lon -66.1057 --json` — San Juan grid cell
  `18.475, -66.125`, latest BAA value/label and `time`.
- `eva reef sst --lat 18.4655 --lon -66.1057 --json` — SST anomaly in degree_C
  at the same grid cell.
- `eva reef point --lat 39.975 --lon -99.975 --json` — land pixel; expect
  `bleaching_alert_area: null`, `pixel: "land"`, `data_available: false`.
- `eva reef legend --json` — 0–4 dataset categories, mask codes, NOAA 2023
  extended thresholds and the scale caveat.
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/reef-watch/tests -q`
