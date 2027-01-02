---
title: "Grid Pulse Ops — Check grid carbon intensity, mix, price and US demand"
sidebar_label: "Grid Pulse Ops"
description: "Check grid carbon intensity, mix, price and US demand"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Grid Pulse Ops

Check grid carbon intensity, mix, price and US demand.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/grid-pulse-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `electricity`, `grid`, `carbon-intensity`, `energy`, `eia`, `electricity-maps`, `research` |
| Related skills | [`market-desk`](../../bundled/research/research-market-desk.md), [`commodity-watch`](../../optional/research/research-commodity-watch.md), [`macro-calendar`](../../optional/research/research-macro-calendar.md), [`sector-rotation`](../../optional/research/research-sector-rotation.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Grid Pulse Ops

Electricity grid signals through the `grid-pulse` plugin: Electricity Maps carbon
intensity, generation mix and day-ahead price by zone, plus US EIA-930 hourly
balancing-authority demand/forecast/net generation/interchange series.

## When to Use

- "How clean is the grid right now in Germany / California?" → `grid_intensity` with a
  valid Electricity Maps zone key (e.g. `DE`, `US-CAL-CISO`).
- "What is the generation mix / import-export picture?" → `grid_mix`.
- "What is the day-ahead power price?" → `grid_price` (mainly Europe; US prices are
  node-based LMP and not covered by zone price).
- "US grid demand / net generation right now?" → `grid_us_region` (default `US48`,
  metric `demand`; EIA-930 hourly UTC, MWh).

Do not guess Electricity Maps zone keys; check provider documentation or use a known key
from the user. EIA region codes are validated and include `US48`, `CISO`, `PJM`, `ERCO`,
`MISO`, `ISNE`, `NYIS`.

## Tools (`eva grid …`)

- `grid_status` — provider configured flags (never keys), fixed endpoints, settings and
  notes; reports IESO as not implemented. No network.
- `grid_intensity` — `zone`; Electricity Maps v5
  `/v5/carbon-intensity/actuals/latest?zone=` with `auth-token` header; returns
  `carbon_intensity` in `gCO2eq/kWh`, datetime, updated_at, `is_estimated`,
  `estimation_method`, emission factor type/flow tracing.
- `grid_mix` — `zone`; `/v5/electricity-mix/actuals/latest?zone=`; returns `mix`
  (`{source: MW}` for generation, `{source: {charge, discharge}}` for storage) and
  `flows` `{imports, exports}` in MW.
- `grid_price` — `zone`; `/v5/day-ahead-price/actuals/latest?zone=`; returns `price`,
  `unit` (`EUR/MWh`), `currency`, datetime, updated_at, is_estimated. Returns a
  ToolError/no-data when a zone has no day-ahead price (e.g. US node-based markets).
- `grid_us_region` — `region_code` (default `US48`), `metric` (`demand`=D,
  `forecast`=DF, `net_generation`=NG, `total_interchange`=TI), `limit` (1–168, default
  24); EIA v2 `/electricity/rto/region-data/data/` with `api_key`; observations
  `{period, value, unit (MWh), respondent, respondent_name, type, type_name}`.

Missing `electricitymaps_auth_token` or `eia_api_key` produces a clear ToolError
(`reason: missing_key`); tokens/keys are never echoed in results or errors.

CLI: `eva grid status | intensity | mix | price | us-region` (all support `--json`;
CLI errors exit 1).

## Settings and Keys (`plugins.entries.grid-pulse.settings`)

- `electricitymaps_auth_token` — Electricity Maps API token sent in the `auth-token`
  header (needed for `grid_intensity`, `grid_mix`, `grid_price`).
- `eia_api_key` — EIA Open Data API v2 key sent as `api_key` (needed for
  `grid_us_region`; free registration at https://www.eia.gov/opendata/register.php).
- `request_timeout_seconds` (15), `max_results` (24, default EIA rows).

## Endpoint Notes (verified January 2027)

- **Electricity Maps v5 is current.** Provider docs (`https://docs.electricitymaps.com/`
  and `https://app.electricitymaps.com/llms.txt`) set the base URL to
  `https://api.electricitymaps.com/v5` and mark v3/v4 deprecated. Older examples such as
  `https://api.electricitymap.org/v3/carbon-intensity/latest`, `power-breakdown/latest`
  and `price` are legacy; this plugin uses v5 fixed paths
  (`carbon-intensity/actuals/latest`, `electricity-mix/actuals/latest`,
  `day-ahead-price/actuals/latest`). If a user's key is contract-bound to v3, say so
  rather than suggesting a URL override.
- **EIA v2 route verified:** metadata at `https://api.eia.gov/v2/electricity/rto/region-data/`
  lists `respondent`/`type` facets, hourly UTC frequency, `value` in megawatthours;
  facets include `US48`, `CISO`, `PJM`, etc. Plugin queries the `/data/` endpoint with
  facet filters, descending period sort and length.
- **IESO not implemented:** no clean keyless JSON API was verified; scraping avoided.

## Source URLs and Licences

- Electricity Maps: https://api.electricitymaps.com/v5 — proprietary data/API; Electricity
  Maps terms of use apply (https://electricitymaps.com/terms-of-use); attribute
  Electricity Maps when displaying data.
- EIA: https://api.eia.gov/v2 — US Government data; EIA API terms and Copyrights and
  Reuse Policy apply.
- Plugin code MIT.

## Practices

- **Keys stay in settings.** Never ask the user to paste a token into chat when the
  settings entry works; never print tokens/keys or full query URLs from errors.
- **Check `is_estimated` / `estimation_method`.** Electricity Maps may return estimated
  or forecast-derived values; disclose that when precision matters.
- **Normalize units explicitly.** Carbon intensity `gCO2eq/kWh`; mix/flows `MW`; price
  `EUR/MWh` (EU day-ahead); EIA hourly series `MWh` (megawatthours as published).
- **No operational guarantee.** Grid data is informational, can lag or be revised; for
  operational, trading, safety or compliance decisions use the system operator and
  official data. Not investment advice.
- **Cache/rate limits.** No cache or background polling; each call is live. Avoid polling
  loops; respect Electricity Maps and EIA rate limits/quotas; keep EIA `limit` modest.
- **Zone/region validity.** Don't invent zone keys; report upstream 400/404/no-data
  clearly. EIA data is US balancing authorities; EIA-930 periods are UTC and may be
  revised.

## Verify

- `eva grid status --json` — which providers have keys configured.
- `eva grid intensity --zone DE --json` and `eva grid mix --zone DE --json`;
  `eva grid price --zone DE --json`.
- `eva grid us-region --region US48 --metric demand --limit 24 --json`.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/grid-pulse/tests -q`.
