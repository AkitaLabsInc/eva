---
title: "Global Stats Ops — Compare World Bank and WHO GHO indicators by country"
sidebar_label: "Global Stats Ops"
description: "Compare World Bank and WHO GHO indicators by country"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Global Stats Ops

Compare World Bank and WHO GHO indicators by country.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/global-stats-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `world-bank`, `who`, `gho`, `indicators`, `statistics`, `development`, `health`, `research` |
| Related skills | [`statcan-desk-ops`](../../bundled/research/research-statcan-desk-ops.md), [`eu-macro-desk-ops`](../../bundled/research/research-eu-macro-desk-ops.md), [`macro-calendar`](../../optional/research/research-macro-calendar.md), [`market-desk`](../../bundled/research/research-market-desk.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Global Stats Ops

Country-level development and health statistics through the `global-stats`
plugin: World Bank Indicators API v2 and the WHO Global Health Observatory
(GHO) OData API. Both keyless, stdlib `urllib` only, no telemetry or local
files.

## When to Use

- Compare countries on GDP, GDP per capita, growth, inflation, population,
  unemployment, poverty, education, internet access, electricity, CO2 or health
  spending using World Bank indicators.
- Look up WHO GHO health indicators by country (life expectancy, healthy life
  expectancy, mortality, health workforce, etc.), including sex-disaggregated
  rows and uncertainty ranges.
- Pull a short recent time series for one ISO3 country for a briefing or
  report, or resolve an indicator code before fetching data.
- Check which sources, limits and attributions apply before citing numbers.

Not for: real-time data, forecasts, subnational/regional detail, or official
current-year releases (these lag); not for comparing World Bank and WHO values
as if definitions were identical. For Canadian statistics use `statcan-desk-ops`;
for euro-area macro use `eu-macro-desk-ops`.

## Tools (`eva global …`)

Four tools on the `global-stats` toolset.

### `global_status`

No arguments, no network. Returns `{ok, plugin, version, keyless, probed_on,
sources, limits, settings, timeout_seconds, attribution, caveats, notes}`:
endpoints for World Bank (`https://api.worldbank.org/v2`) and WHO GHO
(`https://ghoapi.azureedge.net/api`), observed catalog sizes, limits, timeout
(default 45 s), attribution and live-probe notes.

### `global_countries`

Arguments: `query` (optional), `limit` (1–100; default from `default_limit`
setting, 20), `source` (`"wb"` default and the only supported value). Reads the World Bank country list (296 entries live on 2027-01-02)
and returns `{ok, source: "wb", query, count, total_matched, total_countries,
limit, countries, attribution, note}`. Each country is
`{iso2, iso3, name, region, income_level}`; missing values are `null`.
`query` filters case-insensitively over ISO2/ISO3, name, region and income
level (substring match). The list includes regional/income aggregates such as
`AFE` (region `"Aggregates"`); exclude them for country-only analysis.

### `global_indicators`

Arguments: `source` (`"wb"` default or `"who"`), `query` (optional), `limit`
(1–50; default from setting, 20). Returns `{ok, source, query, count,
total_matched, limit, indicators, attribution, note}` plus `total_catalog` when
known; each item is `{code, name, source, topic}` (`topic` may be `null`).

- **World Bank (`wb`)** — the catalog has ~29,544 indicators and the API has
  **no server-side text search** (`q`/`search` parameters are ignored). With no
  `query`, the first catalog page is returned. With `query`, an indicator-code
  token (e.g. `NY.GDP.MKTP.CD`) is looked up live at `/indicator/{code}` for
  the current name/topic; otherwise (and in addition) the query is matched
  case-insensitively against a curated snapshot of ~31 common indicators (GDP,
  population, inflation, unemployment, poverty, life expectancy, health,
  education, energy, CO2, etc.). Curated names are a snapshot and may lag
  (`search_scope`: `"exact"`, `"curated"`, `"exact+curated"` or `"none"`). If
  text doesn't match, the result is empty with a note telling you to supply an
  exact code — try direct country data with a known code or a WHO search.
- **WHO (`who`)** — fetches the full GHO indicator catalog (3,099 indicators,
  ~366 KB live) and filters client-side, case-insensitively on `IndicatorCode`
  and `IndicatorName`, ranking exact/prefix code matches first. This avoids
  OData's case-sensitive `contains()` and unsupported `substringof()`.

### `global_data`

Arguments: `source` (`"wb"` default or `"who"`), `country` (required, 3-letter
ISO3 such as `CAN`; aggregates are not accepted), `indicator` (required, single
code), `year_from` / `year_to` (optional, 1900–2100), `limit` (1–20 most-recent
observations; default from setting capped at 20).

World Bank returns `{ok, source: "wb", country, iso3, indicator_code,
indicator_name, values, count, limit, year_from, year_to, meta: {page, pages,
total, last_updated, missing_skipped}, attribution, caveats, note}` where each
value is `{year, value, unit, status}`. Null rows are skipped; values are
sorted newest-first; `date=YYYY:YYYY` filters the request. If the range has no
observations, the plugin still resolves `indicator_name` via a metadata lookup
and returns `values: []` with a note.

WHO returns `{ok, source: "who", country: iso3, iso3, indicator_code (canonical),
indicator_name, values, count, limit, year_from, year_to, meta: {vintage,
missing_skipped}, attribution, caveats, note, notes}`. Each value is `{year,
value, unit: null, status}` plus optional `display` (WHO's Value string, often
with an uncertainty range like `"81.4 [80.6-82.2]"`), `low`, `high` and `dim1`
(disaggregation, e.g. `SEX_BTSX` both sexes, `SEX_FMLE`, `SEX_MLE`). `value`
comes from `NumericValue` (falling back to a numeric `Value`). Rows are sorted
newest-first, then `dim1`; the same year can appear multiple times for
different sexes. `meta.vintage` is the latest row `Date` timestamp.

### CLI

```text
eva global status [--json]
eva global countries [--query TEXT] [--limit N] [--json]
eva global indicators [--source wb|who] [--query TEXT] [--limit N] [--json]
eva global data --country CAN --indicator CODE [--source wb|who] [--year-from YYYY] [--year-to YYYY] [--limit N] [--json]
```

Errors exit `1` with `✗ …`.

## Codespaces, API Quirks and Limits

- **World Bank and WHO codespaces are different.** WB codes look like
  `NY.GDP.MKTP.CD`; WHO GHO codes look like `WHOSIS_000001`. Cross-source
  codes return a `ToolError` (`reason: "invalid_request"` for WB,
  `"not_found"` for WHO) that names the right source.
- World Bank errors are often HTTP 200 with a one-item `[{message: [...]}]`
  array instead of `[meta, data]`; the plugin maps these to `invalid_request` /
  `upstream_error`. WHO unknown codes return HTTP 404 with an empty body;
  metadata filtering is case-insensitive, so `whosis_000001` resolves to the
  canonical `WHOSIS_000001` in `indicator_code`.
- WHO OData field names are case-sensitive (`SpatialDim`, `TimeDim`,
  `NumericValue`, `Dim1`, `Low`, `High`, `Date`); `$filter`, `$select`,
  `$orderby` and `$top` work; `contains()` works for indicator names;
  `substringof` fails with HTTP 400. Year filtering uses `SpatialDim eq 'CAN'
  and TimeDim ge YYYY and TimeDim le YYYY`; location is `SpatialDim` (ISO3).
- Live probe 2027-01-02: World Bank `/country?format=json&per_page=300` → 296
  entries; `/indicator` → 29,544 indicators / 296 pages at 100 per page;
  `/indicator/{code}` → live metadata; `/country/CAN/indicator/NY.GDP.MKTP.CD`
  → `[meta, data]`, `lastupdated` 2026-12-16. WHO `/api/Indicator` → 3,099
  indicators; `/api/WHOSIS_000001?$filter=SpatialDim eq 'CAN'` → rows.
- World Bank can be slow: one live request took ~22.6 s (later calls &lt;1 s);
  default timeout 45 s (`request_timeout_seconds`, 5–120), 8 MiB cap.
  Rate limit / HTTP errors map to ToolError reasons `rate_limited`, `http`,
  `network`, `bad_request`, `bad_upstream_response`, `too_large`.

## Caveats and Interpretation

- **Annual/periodic with publication lag — not real-time.** The latest year
  varies by indicator and country (often 1–3 years behind); do not present the
  latest returned year as "current". Note `meta.last_updated` / `meta.vintage`.
- **Definitions differ** across indicators and especially across World Bank and
  WHO (e.g. health expenditure, mortality, poverty lines and PPP vintages).
  Never compare a WB series with a WHO series as if interchangeable; cite the
  source and indicator code and check the indicator name/definition.
- **Missing values** mean not reported/modeled, not zero. Values can be revised
  between vintages. `null` World Bank rows are skipped, so `count` may be lower
  than the year span; `meta.missing_skipped` records skipped rows.
- **WHO disaggregation:** rows may exist for both sexes (`SEX_BTSX`) and for
  female/male separately. Choose and state the breakdown; do not sum or average
  without checking. `display` carries the published uncertainty range; use
  `low`/`high` if bounds matter.
- **Aggregates:** World Bank country list includes aggregates (`region:
  "Aggregates"`); `global_data` accepts only 3-letter ISO3 codes, so use a
  country code (or a specific aggregate code if you know it is accepted, but
  the plugin validates 3 letters only).
- **Curated World Bank names** can lag the live catalog; for exact codes the
  live lookup is authoritative.

## Attribution

- **World Bank:** open data is generally **CC BY 4.0** unless dataset/indicator
  metadata says otherwise — attribute "The World Bank: Dataset name: Data
  source (if known)" and do not imply World Bank endorsement
  (https://data.worldbank.org/summary-terms-of-use).
- **WHO GHO:** data is **© WHO**. The GHO API page carries no licence statement;
  WHO terms restrict commercial redistribution and WHO publications are
  typically **CC BY-NC-SA 3.0 IGO** — verify WHO terms before commercial reuse
  (https://www.who.int/data/gho/info/gho-odata-api). Attribute WHO; do not
  imply endorsement.
- Plugin code is MIT.

## Verify

```bash
eva global status --json
eva global countries --query Canada --json
eva global indicators --source wb --query NY.GDP.MKTP.CD --json
eva global indicators --source wb --query gdp --limit 5 --json
eva global indicators --source who --query "life expectancy" --limit 5 --json
eva global data --source wb --country CAN --indicator NY.GDP.MKTP.CD --year-from 2020 --year-to 2024 --json
eva global data --source who --country CAN --indicator WHOSIS_000001 --limit 5 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/global-stats/tests -q
```

Live probe 2027-01-02: WB Canada GDP 2020–2024 returned 2024=2.270076e12 USD
(newest first); WHO Canada `WHOSIS_000001` returned 2023 `SEX_BTSX` 81.4
[80.6–82.2], `SEX_FMLE` 83.4, `SEX_MLE` 79.3 (plus 2022 rows), with `dim1`
preserved.
