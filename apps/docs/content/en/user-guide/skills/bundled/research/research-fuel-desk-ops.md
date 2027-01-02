---
title: "Fuel Desk Ops — Check US weekly retail gas and diesel prices (EIA)"
sidebar_label: "Fuel Desk Ops"
description: "Check US weekly retail gas and diesel prices (EIA)"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Fuel Desk Ops

Check US weekly retail gas and diesel prices (EIA).

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/fuel-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `fuel`, `gasoline`, `diesel`, `prices`, `eia`, `energy`, `united-states`, `research` |
| Related skills | [`market-desk`](../../bundled/research/research-market-desk.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Fuel Desk Ops

U.S. retail fuel prices through the `fuel-desk` plugin: weekly retail gasoline and
diesel averages from the U.S. Energy Information Administration (EIA) API v2,
dataset `petroleum/pri/gnd` (Weekly Retail Gasoline and Diesel Prices). Values are
`$/gal` regional survey averages, not station prices.

## When to Use

- "What is the average gas price in the US / Midwest / West Coast?" — call
  `fuel_prices` (fuel and region) or `fuel_regions` for one fuel across all six
  geographies at once.
- Compare regular, midgrade, premium and No 2 diesel prices, or track the last few
  weeks (`weeks` up to 12).
- Check whether an EIA API key is configured before promising a lookup
  (`fuel_status` — offline).

Not for: a specific gas station's price, Canadian retail prices (no clean open API
verified; not covered), live intraday prices, or forecasts. EIA weekly data lags the
survey week by several days to about a week.

## API Key Setup

**An EIA API v2 key is required.** Keyless requests return HTTP 403
`API_KEY_MISSING`; missing keys surface as `ToolError missing_key` with
`signup_url: https://www.eia.gov/opendata/register.php`.

- Register free: &lt;https://www.eia.gov/opendata/register.php>
- Configure (setting wins when both present):
  - `eva config set --force plugins.entries.fuel-desk.settings.eia_api_key "KEY"`
  - or `EIA_API_KEY` in the profile `.env`
- If `fuel_status` says `key_configured: false`, ask the user for the key; never
  invent one or guess a key. `DEMO_KEY` was live-tested on 2027-01-02: it returned
  HTTP 200 once, then HTTP 429 `OVER_RATE_LIMIT` after a few queries. It is a
  shared demo credential and the plugin never uses it automatically.
- The key is sent only as the `api_key` query parameter to `api.eia.gov` and is
  redacted (`[redacted]`) from errors, status and results. Never echo the key.

## Tools (`eva fuel …`)

Three tools on the `fuel-desk` toolset. Stdlib `urllib` only; HTTPS, per-request
timeout (default 15 s), descriptive User-Agent, 2 MiB response cap. Handlers return
`ToolError` (never raise); CLI failures exit `1` with `✗ …`.

### `fuel_status`

No arguments, **no network**. Returns `{ok, plugin, version, verified_date,
key_configured, key_source (settings|env|null), key_setting, key_env, signup_url,
docs_url, source, coverage, unit, frequency, fuels, regions, geography_note,
demo_key_note, canada_note, cache, timeout_seconds, limits, caveats, notes}`.
Never contains the key value.

### `fuel_prices`

Arguments:

- `fuel` — `regular` (default), `midgrade`, `premium`, `diesel` (No 2 diesel).
- `region` — `us` (default), `east_coast` (PADD 1), `midwest` (PADD 2),
  `gulf_coast` (PADD 3), `rocky_mountain` (PADD 4), `west_coast` (PADD 5).
- `weeks` — 1–12 weekly points, default 1; returned newest-first.

Makes one EIA request (`frequency=weekly`, `data[0]=value`,
`facets[series][]=<series_id>`, sort `period desc`, `length=<weeks>`, `api_key`).
Returns `{ok, fuel, fuel_label, region, region_name, padd, unit: '$/gal',
frequency, series_id, series_description, weeks, count, points: [{period, value,
series_id}], latest, period, value, source, dataset, docs_url, retrieved_at,
note}`. `period` is the survey week-ending date (YYYY-MM-DD); `value` is a float in
$/gal rounded by EIA to three decimals; `latest` is the newest point.

### `fuel_regions`

Argument: `fuel` (optional, default `regular`). One EIA request fetches the six
verified series (US + five PADDs) and picks the newest point per region. Returns
`{ok, fuel, fuel_label, unit, frequency, count, regions: [{region, name, padd,
series_id, period, value}], missing, latest_period, source, dataset, docs_url,
retrieved_at, note}`. Regions are ordered `us`, `east_coast`, `midwest`,
`gulf_coast`, `rocky_mountain`, `west_coast`; regions with no rows appear in
`missing` (if none have data → `ToolError no_data`).

### ToolError reasons

`missing_key` (details include `signup_url`), `invalid_key`, `invalid_fuel`,
`invalid_region`, `invalid_weeks`, `no_data`, `rate_limited`, `network`, `http`,
`bad_request`, `not_found`, `bad_upstream_response`, `too_large`, `error`.

## Verified Series Matrix (live 2027-01-02)

Endpoint: `https://api.eia.gov/v2/petroleum/pri/gnd/data/`; metadata
`https://api.eia.gov/v2/petroleum/pri/gnd/` and facet list
`/v2/petroleum/pri/gnd/facet/series/` (311 series; startPeriod 1990-08-20,
endPeriod 2026-12-28, default frequency weekly). Series pattern
`<PREFIX>_<PRODUCT>_PTE_<AREA>_DPG`:

- regular: `EMM_EPMR_PTE_<AREA>_DPG`
- midgrade: `EMM_EPMM_PTE_<AREA>_DPG`
- premium: `EMM_EPMP_PTE_<AREA>_DPG`
- diesel (No 2 Diesel): `EMD_EPD2D_PTE_<AREA>_DPG`

AREAs: `NUS` (US), `R10` (East Coast), `R20` (Midwest), `R30` (Gulf Coast),
`R40` (Rocky Mountain), `R50` (West Coast). All 24 ids are listed in the EIA
series facet metadata.

Latest period observed 2026-12-28 ($/gal): regular US 3.318, East Coast 3.261,
Midwest 3.046, Gulf Coast 2.902, Rocky Mountain 3.042, West Coast 4.424;
US midgrade 3.953; US premium 4.356; US No 2 diesel 4.708. Regular and midgrade
were confirmed for all six areas; premium/diesel ids come from the facet metadata
with US values confirmed live; a second DEMO_KEY pass hit HTTP 429 before the
remaining premium/diesel regional rows were sampled. Not verified with a real
user key — treat the keyed path as exercised offline plus DEMO_KEY-era probes.

## Caveats

- **EIA weekly survey averages, not live/station prices.** `period` is the survey
  week-ending date (typically Monday); publication lags by several days to about a
  week. Never present a value as today's price at a specific pump.
- **Regional, not local.** US and PADD averages cannot answer "what does the gas
  station on my corner charge?" Suggest a local price app/source for that.
- **US only.** Canadian retail fuel prices are not covered — no clean open API
  was verified; say so instead of substituting US data. EIA also publishes state
  series in this dataset, but the plugin exposes only US + the five PADDs.
- **Diesel:** `EMD_EPD2D_PTE_*` is "No 2 Diesel Retail Prices"; the ultra-low-sulfur
  variant `EMD_EPD2DXL0_PTE_*` is not exposed.
- **Missing weeks** are omitted rather than interpolated; duplicate periods keep
  the first row; non-matching series rows are ignored.
- **Rate limits:** EIA rate-limits calls (HTTP 429 `OVER_RATE_LIMIT` →
  `ToolError rate_limited`). Do not loop or bulk-poll; each call makes one request.
- **Key errors:** HTTP 403 with `API_KEY_MISSING` → `missing_key`; HTTP 403/401
  with `API_KEY_INVALID`/invalid key text → `invalid_key`. A 403 body that echoes
  the key is redacted.
- **No cache / no files / no telemetry / no subprocesses.**

## CLI

```text
eva fuel status [--json]
eva fuel prices [--fuel regular|midgrade|premium|diesel]
                 [--region us|east_coast|midwest|gulf_coast|rocky_mountain|west_coast]
                 [--weeks N] [--json]
eva fuel regions [--fuel regular|midgrade|premium|diesel] [--json]
```

`--fuel` and `--region` on the CLI are argparse choices; an out-of-range `--weeks`
exits 1 with `✗ weeks must be between 1 and 12 …`; a missing key exits 1 with
`✗ EIA API key required …` and the signup URL.

## Verify

```bash
eva fuel status --json
eva fuel prices --fuel regular --region us --weeks 4 --json
eva fuel prices --fuel diesel --region west_coast --json
eva fuel regions --fuel regular --json
eva fuel regions --fuel premium --json
# offline tests (no network):
cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/fuel-desk/tests -q
```

Live probe 2027-01-02 without a key: `fuel_status` reported
`key_configured: false`; `fuel_prices` returned `ToolError missing_key` with the
signup URL; keyless EIA requests returned HTTP 403 `API_KEY_MISSING`. With
`DEMO_KEY` as a temporary key, production `fuel_prices` and `fuel_regions` both
returned `ToolError rate_limited` (HTTP 429 `OVER_RATE_LIMIT`) — earlier direct
urllib probes with `DEMO_KEY` returned the series values listed above.
