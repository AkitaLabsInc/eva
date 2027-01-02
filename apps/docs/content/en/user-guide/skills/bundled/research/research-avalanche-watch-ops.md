---
title: "Avalanche Watch Ops — Check Avalanche Canada forecasts and mountain weather"
sidebar_label: "Avalanche Watch Ops"
description: "Check Avalanche Canada forecasts and mountain weather"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Avalanche Watch Ops

Check Avalanche Canada forecasts and mountain weather.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/avalanche-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `avalanche`, `backcountry`, `safety`, `avalanche-canada`, `weather`, `open-meteo`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Avalanche Watch Ops

Backcountry avalanche safety through the `avalanche-watch` plugin: Avalanche
Canada forecast regions, current avalanche forecasts (danger ratings,
problems, confidence, summaries) and 3-day Open-Meteo mountain weather context.

## When to Use

- The user asks about the avalanche danger or forecast for a Canadian
  backcountry region (e.g. Banff, Chic-Chocs, Waterton, Glacier, a BC/AB/YT/QC
  or Newfoundland region covered by Avalanche Canada, including Parks Canada,
  Kananaskis and Avalanche Québec areas).
- The user wants to know which forecast regions exist or which region covers a
  named place.
- A trip-planning or weather workflow needs mountain weather context (daily
  snow, wind, temperatures, freezing level) for coordinates (`trip-planner`,
  `weather-alerts`, `maps`).

Not for: real-time avalanche observations, route-finding, closure decisions,
or replacing avalanche training. This plugin never issues a "safe to go"
verdict.

## Tools (`eva avalanche …`)

All four tools live on the `avalanche-watch` toolset. Stdlib `urllib` only;
HTTPS, per-request timeout, descriptive User-Agent, 4 MiB JSON cap. Handlers
return `ToolError` (never raise); CLI failures exit `1` with `✗ …`.

### `avalanche_status`

No arguments, no network. Returns `{ok, plugin, version, keyless, coverage,
sources, timeout_seconds, limits, safety, disclaimers, caveats, notes}`.
Sources: Avalanche Canada Products API
(`https://api.avalanche.ca/forecasts/en` — `/areas`, `/metadata`, `/products`,
`/products/{slug}`, `/products/point?lat=&long=`) and Open-Meteo
(`https://api.open-meteo.com/v1/forecast`). Call this if configuration or
coverage is in doubt.

### `avalanche_regions`

Arguments: `query` (optional filter).

- Reads `/forecasts/en/metadata` (keyless, ~38 KB) and returns `{ok, query,
  count, regions, source, url, attribution, note, safety}` sorted by name.
- Each region: `{id, slug, name, province, agency, owner, url, highest_danger,
  highest_danger_display, ratings, centroid, bbox, source}`.
- `ratings` is the current metadata icon summary `{alpine, treeline,
  below_treeline}` (strings such as `low`, `moderate`, `considerable`,
  `high`, `extreme`, `norating`, `earlyseason`) or null; `highest_danger` is
  the region's highest current rating.
- **`province` is always null** — Avalanche Canada does not publish a province
  field. Use `agency` (e.g. `Parks Canada`, `Avalanche Québec`, `Kananaskis`,
  `Avalanche Canada`) and `name`. Names are hyphen-joined subregion strings
  (e.g. `East Island-North Island-South Island-West Island`), so report the
  name as given or use `slug`/`id` for precision.
- `query` matches `name`, `agency`, `owner` as a case-insensitive substring,
  and `id`/`slug` exactly. No match → `ToolError` `not_found`; overlong query →
  `invalid_query`.

### `avalanche_forecast`

Arguments: `region` (required) — slug, area id, name, or name/agency substring.

Resolution against `/metadata`, in order: (1) exact `slug`, `id` or `name`
(case-insensitive), (2) name substring, (3) agency/owner substring.

- **Several matches** → returns `{ok: true, ambiguous: true, query, count,
  choices: [{id, slug, name, agency, url}], note, safety}` (up to 12 choices)
  and does **not** fetch a forecast. Pick a `slug` or `id` from `choices` and
  call again — never guess which region the user meant.
- **One match** → `GET /products/{slug}` (~7 KB) and returns `{ok, region: {id,
  slug, name, agency, url}, issued, valid_until, timezone, forecaster, danger:
  {alpine, treeline, below_treeline}, danger_days: [{date, day, alpine,
  treeline, below_treeline}], problems: [{type, type_value, likelihood, size,
  aspects, elevation, description}], confidence: {rating, display,
  statements}, highlights, summaries: [{type, title, content}],
  terrain_advice, url, source, attribution, safety}`.
- `danger` is the first entry of `danger_days` (current day); `danger_days`
  holds the multi-day breakdown exactly as the API provides it. Rating values
  are API strings (`low`, `moderate`, `considerable`, `high`, `extreme`,
  `norating`, `earlyseason`); `norating`/`earlyseason` mean no rating is
  published — do not describe those as "low".
- Problems: `type` is the display name (`Deep Persistent Slab`, `Wind Slab`,
  …); `likelihood` and `size` are the API's graphic alt text (`Possible`,
  `Small - Large`); `aspects` and `elevation` are lists split from the alt
  strings (e.g. `["belowTreeline", "Treeline", "Alpine"]`); `description` is
  the HTML-stripped comment. Missing factors become null/empty lists.
- `highlights`, problem comments, summary content and terrain advice are
  HTML-stripped and capped (1,200 / 800 / 800 / 600 chars).
- Unknown region, or metadata region whose product answers 404 (out of
  season/withdrawn) → `not_found`. Metadata region without a slug →
  `bad_upstream_response`; empty/overlong region → `invalid_region`; network
  failure → `network`.

### `avalanche_weather`

Arguments: `lat` (−90..90), `lon` (−180..180).

- Reads Open-Meteo for 3 days:
  `daily=temperature_2m_max,temperature_2m_min,snowfall_sum,wind_speed_10m_max`,
  `hourly=freezing_level_height`, `timezone=auto`, `forecast_days=3`.
- Returns `{ok, requested: {latitude, longitude}, latitude, longitude,
  elevation_m, timezone, daily: [{date, tmax_c, tmin_c, snowfall_cm,
  wind_max_kmh, freezing_level_max_m}], freezing_level_max_m,
  freezing_level_by_day, source, url, attribution, note, safety}`.
- `freezing_level_max_m` per day is the maximum non-null hourly
  `freezing_level_height` for that date; the top-level value is the max across
  the 3 days. Missing hourly data → null. `attribution` is `Weather data by
  Open-Meteo.com (CC BY 4.0)` — keep it when sharing weather output.
- Bad coordinates → `invalid_coordinates` (the schema also bounds lat/lon);
  malformed Open-Meteo payload → `bad_upstream_response`.

## CLI

```text
eva avalanche status [--json]
eva avalanche regions [QUERY] [--json]
eva avalanche forecast REGION [--json]
eva avalanche weather LAT LON [--json]
```

CLI failures exit `1` with `✗ …`. `avalanche forecast` on an ambiguous query
prints the matching choices with exit `0`.

## Source and Licence Notes (verified live 2027-01-02)

- **Avalanche Canada Products API** (`https://api.avalanche.ca/forecasts/en`):
  `GET /areas` (GeoJSON, 25 features, ~173 KB), `GET /metadata` (25 regions,
  ~38 KB), `GET /products` (25 forecasts, ~205 KB) and `GET /products/{slug}`
  (~7 KB) all answered HTTP 200 without a key on 2027-01-02;
  `/products/point?lat=&long=` (note `long`) also answered 200.
- **`docs.avalanche.ca` did not resolve from the Eva host on 2027-01-02**
  (DNS). The endpoint contracts were verified directly against the live API;
  the developer page `https://avalanche.ca/developers/docs` and data-sharing
  policy `https://avalanche.ca/data-sharing-policy` describe account/API-key
  terms, so review them before high-volume use.
- **Credit:** credit Avalanche Canada and the issuing agency (Parks Canada,
  Avalanche Québec, Kananaskis, etc.) and link `https://avalanche.ca` when
  sharing forecast content. Do not imply endorsement.
- **Open-Meteo** (`https://api.open-meteo.com/v1/forecast`): keyless; data is
  CC BY 4.0 (`Weather data by Open-Meteo.com`). Free tier is for
  non-commercial use — check Open-Meteo's terms for commercial deployments.
- Product payloads carry UUIDs in `area.name`; display names come from
  `/metadata`. The plugin resolves names from metadata, falling back to
  `report.title`.
- Plugin code is MIT.

## Safety and Education Caveat

**Avalanche forecasts are guidance only and can change quickly.** Every
forecast response carries this `safety` line; repeat the substance whenever
the user is making a decision:

- Always check the **current official forecast at avalanche.ca** (and the
  issuing agency's page) before heading out; check `issued` and `valid_until`
  — an expired forecast may no longer describe conditions.
- Carry a **transceiver, probe and shovel**, travel with trained partners, and
  get **avalanche training** (AST/Recreational Avalanche Skills). This plugin
  cannot assess the user's skill, equipment, group or terrain.
- Avalanche danger ratings and problems describe regional potential, not a
  particular slope; local conditions, wind loading and terrain traps can differ.
- `avalanche_weather` is **mountain weather context only — not an avalanche
  forecast**, and Open-Meteo is model data at a coordinate/elevation (not a
  slope-specific forecast). Never present snow or freezing-level figures as an
  avalanche danger signal on their own.
- This plugin is not a substitute for training, local observation,
  professional guidance, or official advice. Never tell a user a route or day
  is "safe"; state the forecast and the caveats and let them decide with
  training and local information.
- For emergencies or incidents, direct the user to local emergency services
  (911/911 equivalents) and Avalanche Canada's incident reporting — do not
  attempt rescue coordination.

## Coverage and Quirks

- Coverage is the Avalanche Canada forecast map (Canada), including partner
  agencies (`Parks Canada`, `Avalanche Québec`, `Kananaskis`) that appear as
  region `agency`; a region absent from `/metadata` has no current product.
- Region names are hyphen-joined subregion names, not human-friendly titles;
  "banff" matches `Banff-East Side 93N-…` but "parks canada" matches several
  regions (ambiguous result). Prefer `slug`/`id` for scripted calls.
- During shoulder/off season regions may still appear in metadata but have no
  forecast (`not_found` on the product) or show `earlyseason`/`norating`.
- Forecast payload `area.name` is a UUID; do not show it to the user as the
  region name.
- No caching: each call reads the live API. Keep call volume reasonable
  (regions/forecast = 2 requests; weather = 1).
- No API key, account, telemetry, subprocesses or local files; requests go
  only to `api.avalanche.ca` and `api.open-meteo.com` over HTTPS.

## Verify

```bash
eva avalanche status --json
eva avalanche regions --json
eva avalanche regions banff --json
eva avalanche forecast banff --json
eva avalanche forecast "parks canada" --json      # ambiguous -> choices
eva avalanche weather 51.178 -115.568 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/avalanche-watch/tests -q
```

Live probe (2027-01-02): `api.avalanche.ca/forecasts/en/areas` → 200
(~173 KB, 25 features), `/metadata` → 200 (~38 KB, 25 regions), `/products` →
200 (~205 KB), `/products/{slug}` → 200 (~7 KB);
`api.open-meteo.com/v1/forecast` with the 3-day parameters → 200.
