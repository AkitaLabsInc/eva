---
name: eu-macro-desk-ops
description: "Eurostat and ECB euro-area macro data briefs."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Europe, Macro, Eurostat, ECB, Statistics, Research]
    category: research
    related_skills: [macro-calendar, market-desk, fact-check]
---

# EU Macro Desk Ops

Pull euro-area macro data through the `eu-macro-desk` plugin: Eurostat datasets
(JSON-stat 2.0) and ECB Data Portal series (SDMX-JSON 2.1). Toolset `eu-macro-desk`,
CLI `eva eu-macro status|eurostat|ecb`. No API key.

## When to Use

- "What is euro-area / German inflation or unemployment in the latest months?"
- "Get the ECB EUR/USD reference rate for a date range."
- "Compare GDP or HICP across a few EU countries."
- Building a euro-area macro brief before an ECB meeting or data release.

## Tools

| Need | Tool | Notes |
|---|---|---|
| Source status / limits | `macro_status` | No network; verified notes, allowlisted filters, limits |
| Eurostat dataset | `eurostat_dataset(dataset, filters?, limit?)` | JSON-stat; validated filter allowlist; latest observations only |
| ECB series | `ecb_series(flow_ref, key, start?, end?, limit?, max_series?)` | SDMX-JSON; bounded series and observations |

CLI: `eva eu-macro status`; `eva eu-macro eurostat <dataset> [--geo] [--time] [--since]
[--until] [--last-periods] [--filters JSON] [--limit]`; `eva eu-macro ecb <flow_ref>
<key> [--start] [--end] [--limit] [--max-series]`. All support `--json`.

## Endpoint Verification (2027-01-02)

- **Eurostat — verified live.** `GET /eurostat/api/dissemination/statistics/1.0/data/{dataset}?format=JSON&lang=EN`
  returned JSON-stat 2.0. `geo`, `coicop`, `sinceTimePeriod` and `lastTimePeriod` filters
  worked (e.g. `prc_hicp_manr?geo=DE&coicop=CP00`).
- **ECB Data Portal — verified live.** `GET /service/data/EXR/D.USD.EUR.SP00.A?format=jsondata`
  returned SDMX-JSON 2.1; `startPeriod`, `endPeriod` and `lastNObservations` worked.
  `dataflow/ECB?format=jsondata` returned SDMX-ML, so this plugin does not list dataflows
  — use known flow refs and keys.

## Settings

- `timeout_seconds` — request timeout, default 20 (1–60).
- `default_latest_periods` — Eurostat `lastTimePeriod` when no time filter is given,
  1–120 (8).
- `default_observations` — observation cap per dataset/series, 1–100 (24).
- `default_max_series` — ECB series cap per call, 1–20 (5).

## Procedure

1. **Eurostat query**: choose the dataset code (`une_rt_m`, `prc_hicp_manr`,
   `nama_10_gdp`, …). Pass only allowlisted filters: `geo`, `time`, `sinceTimePeriod`,
   `untilTimePeriod`, `lastTimePeriod`, `unit`, `freq`, `sex`, `age`, `coicop`,
   `na_item`, `s_adj`, `indic_bt`, `nace_r2`, `currency`, `bop_item`, `geoLevel`. Without
   a time filter the tool applies `lastTimePeriod` (default 8) so payloads stay small.
   Read `label`, `updated`, `filters`, `dimensions` and `observations` (`period`,
   `value`, `codes`, `labels`). If `total` is 0, the filter combination returned no
   values — say so and check the codes rather than assuming zero.
2. **ECB query**: call `ecb_series(flow_ref, key, start, end, limit, max_series)`.
   Keys are dotted dimension values in flow order, e.g. `D.USD.EUR.SP00.A` (daily,
   USD, EUR, spot, average). Leave a dimension empty with consecutive dots to allow all
   values (wider keys return many series; `max_series` caps the result). Read `title`,
   `prepared`, `series_total` vs `series_returned`, and each entry's `series` and
   `points`.
3. **Report** with the dataset code or flow/key, the period, the value, the unit/labels
   and the source update date (`updated` / `prepared`). If `truncated` is true, say the
   result shows the latest `count` observations (or first `series_returned` series), not
   the full history.

## Licences and Attribution

- Eurostat data: © European Union, source Eurostat; reuse is generally under CC BY 4.0
  (check Eurostat's copyright policy for the dataset). Cite "Eurostat, {dataset}".
- ECB data: source ECB Data Portal; check the ECB's terms of use. Cite "ECB Data Portal,
  {flow_ref} {key}".
- Neither source is investment advice; do not invent country codes or keys not shown in
  the response metadata.

## Rate Limits and Caching

- Responses are fetched live; no persistent cache. Eurostat datasets can be large —
  always filter by geo/time and keep `limit` modest (≤ 24 for briefs).
- A `too_large` error means the response exceeded 4 MB: narrow the filters, add
  `sinceTimePeriod`, or reduce limit. Do not retry the same broad query.
- Avoid repeated identical calls in one turn; reuse the values already returned.
- On HTTP 429 or 5xx, report the upstream failure; wait before retrying.

## Verification

- Every figure names its dataset or flow/key, period, unit and dimension labels.
- `truncated: true` is disclosed (latest N observations / capped series returned).
- Eurostat category lists are capped at 40 labels; use `category_count` and a narrower
  filter when the code you need is not in `categories`.
- An empty Eurostat result (`total: 0`) is reported as no values for that filter, never
  as a zero reading.
