---
title: "Drought Desk Ops — US Drought Monitor state, history and county stats"
sidebar_label: "Drought Desk Ops"
description: "US Drought Monitor state, history and county stats"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Drought Desk Ops

US Drought Monitor state, history and county stats.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/drought-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `drought`, `usdm`, `agriculture`, `water`, `climate`, `usda`, `noaa`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`water-watch-ops`](../../bundled/research/research-water-watch-ops.md), [`fire-watch-ops`](../../bundled/research/research-fire-watch-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Drought Desk Ops

US Drought Monitor (USDM) statistics through the `drought-desk` plugin: latest
conditions for a state, weekly history and county-level latest maps. Keyless and
read-only. For agriculture and water-use context (crop stress, irrigation planning,
range/pasture conditions, municipal water restrictions), use it for situational
awareness — not as a forecast or an official declaration.

## When to Use

- "How dry is California / Texas / Puerto Rico right now?" → `drought_state`.
- "What has the drought trend been over the last 12 weeks in Nebraska?" →
  `drought_history`.
- "Which counties in Kansas are worst?" / "how dry is Los Angeles County?" →
  `drought_county`.
- Agriculture / water-use questions: compare drought area percentages across states or
  weeks before discussing irrigation, grazing, crop selection or water restrictions.
- A saved weekly drought-board check.

Not for: weather forecasts or rainfall (`weather-alerts`), streamflow/gauge levels
(`water-watch-ops`), wildfire risk (`fire-watch-ops`), Canadian drought (link-only
below), or official drought emergency declarations — check state/agency notices.

## Tools (toolset `drought-desk`)

| Tool | Arguments | Returns |
|---|---|---|
| `drought_status` | none (no network) | `{ok, plugin, version, verified_at, checked_at, coverage, limits, sources, settings, caveats, disclaimers}` — USDM verified + Canada link-only. |
| `drought_state` | `state`: 2-letter code (`CA`), full name (`California`) or 2-digit FIPS (`06`) | `{ok, fetched_at, source, state, state_name, state_fips, date, valid_start, valid_end, categories:{d0..d4}, none_percent, any_drought_percent, severe_plus_percent, dsci, source_url, note}`. |
| `drought_history` | `state`, `weeks` 1–52 (default 12) | `{ok, ..., state, weeks, count, first_date, last_date, points:[{date, d0, d1, d2, d3, d4, none_percent, dsci}], note}`, oldest → newest. |
| `drought_county` | `county_fips` (5 digits) OR `state`; optional `county` substring + `limit` 1–25 | Single county: latest stats incl. `county_fips`, `county`, `state`, `categories`, `dsci`. State listing: `{count, total_counties, truncated, counties:[{county_fips, county, state, date, categories, none_percent, any_drought_percent, severe_plus_percent, dsci}]}` sorted by severity then name. |

`categories` are **cumulative** percentages of area: `d0` = D0 or worse (any drought),
`d1` = D1 or worse, `d2` = severe or worse (`severe_plus_percent`), `d3` = extreme or
worse, `d4` = exceptional. `dsci` is USDM's 0–500 Drought Severity and Coverage Index
(null if the secondary DSCI request failed; `dsci_error` explains).

Handlers return `hermes_sdk.ToolError` (never raise). Common reasons: `invalid_state`,
`invalid_county`, `invalid_query`, `not_found`, `http`, `network`, `too_large`,
`bad_upstream_response`.

CLI: `eva drought status | state | history | county` (all accept `--json`; errors
print `✗ …` and exit 1). Examples:

```bash
eva drought state CA --json
eva drought history California --weeks 12 --json
eva drought county 06037 --json
eva drought county --state CA --county "Los Angeles" --limit 10 --json
```

## Source (live-checked 2027-01-02)

- Base `https://usdmdataservices.unl.edu/api/` — keyless GET; send
  `Accept: application/json` (swagger: `/swagger/v1/swagger.json`, 114 paths).
- State: `/api/StateStatistics/GetDroughtSeverityStatisticsByAreaPercent?aoi=<2-digit
  state FIPS>&startDate=M/D/YYYY&endDate=M/D/YYYY&statisticsType=1`.
  `aoi` is the **2-digit FIPS** (`06` = California); `aoi=CA` returns `[]`.
- County: `/api/CountyStatistics/GetDroughtSeverityStatisticsByAreaPercent` with
  `aoi=<5-digit county FIPS>` for one county or `aoi=<2-letter state abbrev>` for all
  counties in a state (verified with `06037` and `CA`).
- Index: `/api/StateStatistics/GetDSCI` and `/api/CountyStatistics/GetDSCI` with
  `aoi`, `StartDate`, `EndDate` → weekly `{dsci}`.
- `statisticsType` 1 = traditional cumulative (what this plugin uses), 2 = categorical
  (each category exclusive). Response fields: `mapDate`, `none`, `d0`..`d4`,
  `validStart`, `validEnd`; county rows add `fips`, `county`, `state`.
- A date range is mandatory — omitting dates returns HTTP 500 `SqlDateTime overflow`.
  Dates are documented as `M/D/YYYY` (ISO also worked in probes).
- Coverage: 50 US states, DC and Puerto Rico (FIPS 02–56, 11, 72). AS/GU/MP/VI
  returned `[]` on the check date.
- Maps are weekly Tuesday snapshots released Thursdays. Latest on 2027-01-02:
  `mapDate` 2026-12-29 (`validEnd` 2027-01-04). California: `none` 88.15, `d0` 11.85,
  `d1` 2.92, `dsci` 15.
- `/api/CurrentDroughtConditions/GetCurrentDroughtConditionsByState` returned **HTTP
  404** and is absent from the swagger; latest conditions come from the date-range
  statistics call.
- Canada: Agriculture and Agri-Food Canada Drought Watch
  (https://agriculture.canada.ca/en/agriculture-and-environment/drought-watch-and-agriweather)
  is **link-only** — no keyless API is implemented and the host timed out on
  2027-01-02. Do not invent Canadian numbers; say the source is link-only.

## Caveats

- **Cumulative categories, not exclusive.** Never add `d0 + d1 + d2 + d3 + d4` and
  call it 100% — `d0` already includes `d1..d4`. Use `d0` for "any drought" and
  `d2` for "severe or worse".
- **Weekly lag.** Maps are Tuesday snapshots released Thursday; the latest data can be
  several days old and conditions change between releases.
- **Boundary aggregates, not a forecast.** State/county percentages say nothing about a
  specific field or city; point-level detail needs the USDM map. Never call a DSCI or
  percent a prediction.
- **Not an official declaration.** Drought emergencies, watering bans and water
  restrictions come from state/tribal/local authorities and always prevail.
- **Attribution.** The U.S. Drought Monitor is produced by the National Drought
  Mitigation Center (NDMC), USDA and NOAA. Map courtesy of NDMC.

## Workflow

1. Resolve a place to a state/county name (`maps` skill can geocode if needed).
2. Call `drought_state` for the latest map; always report the **map date** and note
   that `d0` is any drought and `d2` is severe or worse.
3. For trend questions call `drought_history` and summarize the direction over the
   weeks (e.g. "d0 fell from 22.9% to 11.9% over 4 weeks").
4. For local questions call `drought_county` with the 5-digit FIPS, or `--state` plus
   `--county` name to find the worst counties first.
5. For agriculture/water-use advice, frame results as context ("11.9% of California
   area is in D0 or worse on the 2026-12-29 map") and point to local extension or
   water-authority guidance for decisions.

## Verify

```bash
eva drought status --json
eva drought state CA --json
eva drought history CA --weeks 8 --json
eva drought county 06037 --json
eva drought county --state CA --county "Los Angeles" --json
```

Expected errors: `eva drought state ZZ` exits 1 with `✗ … invalid state`; `eva drought
county` with no arguments exits 1 (`invalid_query`); `eva drought county 99999` exits 1
(`invalid_county`).

Offline suite (from the Eva checkout):

```bash
cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv \
  uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 \
  python -m pytest /srv/eva-market/plugins/drought-desk/tests -q
```
