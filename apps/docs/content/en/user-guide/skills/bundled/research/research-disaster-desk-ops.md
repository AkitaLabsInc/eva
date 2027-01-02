---
title: "Disaster Desk Ops — US and global disaster declarations, alerts, shelters"
sidebar_label: "Disaster Desk Ops"
description: "US and global disaster declarations, alerts, shelters"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Disaster Desk Ops

US and global disaster declarations, alerts, shelters.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/disaster-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `disaster`, `emergency`, `fema`, `gdacs`, `reliefweb`, `shelters`, `research` |
| Related skills | [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`storm-belt-ops`](../../bundled/research/research-storm-belt-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Disaster Desk Ops

US, Caribbean and global disaster board through the `disaster-desk` plugin: FEMA
declarations (OpenFEMA v2), GDACS global hazard alerts, ReliefWeb humanitarian items and
FEMA National Shelter System lookups.

**Official emergency instructions and evacuation orders always prevail over anything this
plugin returns. Data may lag.** Use it for situational awareness, not as a warning system.

## When to Use

- "What federal disasters were declared recently?" / "any declarations in Florida since
  last month?" (OpenFEMA, US states/DC/territories only).
- "Any Red/Orange GDACS alerts right now?" / earthquakes, cyclones, floods, volcanoes,
  drought or wildfire alerts worldwide (GDACS).
- "What humanitarian disasters is ReliefWeb tracking for Sudan / floods?" (ReliefWeb v2 —
  requires a pre-approved `appname`; without one the tool refuses honestly).
- "Are there open FEMA shelters near this state or point?" (FEMA NSS layer 0; layer 5
  with `open_only=false` for the broader mostly-closed locations registry).
- A saved daily disaster-board check.

Not for: weather warnings and forecasts (`weather-alerts`), tropical cyclone tracks
(`storm-belt-ops`), earthquakes/tsunami feeds (`hazard-watch-ops`), local 311 or road
status (`city-services-ops`, `traffic`), or confirming an evacuation order — use official
emergency management channels.

## Tools (toolset `disaster-desk`)

- `disaster_status` — no arguments, **no network**. Returns `{ok, plugin, version,
  verified_at, checked_at, sources, settings, disclaimers}` with each source's status,
  endpoint, verified fields/layers and notes.
- `disaster_declarations` — `state?` (2-letter US code), `incident_type?`,
  `since_days` 1–90 (default 30), `limit` 1–25 (default 15).
  - OpenFEMA `DisasterDeclarationsSummaries` via OData `$filter`
    (`declarationDate ge`, `state eq`, `substringof(...,incidentType)`),
    `$orderby=declarationDate desc`, `$top`/`$skip` paging (up to 3 pages).
  - OpenFEMA returns one row per designated area; results are deduplicated by
    `femaDeclarationString`/`disasterNumber`. Each declaration: `{id, disaster_number,
    title, state, type (DR/FM/EM), incident_type, declaration_date, start, end, url,
    designated_areas (≤10), designated_area_count}`. Dates are `YYYY-MM-DD`.
  - Invalid state codes (including full names like "California") return `ToolError`
    `invalid_state`; state list covers US states, DC and territories.
- `disaster_alerts` — `type?` (`EQ`, `TC`, `FL`, `VO`, `DR`, `WF`, or `all`/omitted),
  `min_alert?` (`Green`, `Orange` default, `Red`), `days` 1–90 (default 30), `limit`
  1–25 (default 15).
  - GDACS `geteventlist/SEARCH` with `fromDate`/`toDate` = now−days..today, `eventlist`
    (comma list), `alertlevel` (semicolon list built from `min_alert`), `limit`.
  - Each alert: `{id, type, episode_id, title, alert_level, severity, country, lat, lon,
    from_date, to_date, url, source:'GDACS'}`, sorted Red → Orange → Green then newest
    `from_date`; deduplicated by event/episode. `severity` prefers
    `severitydata.severitytext`.
  - **GDACS ignored `limit` on 2027-01-02** (returned up to 100 features), so results are
    capped locally; `retrieved` shows the upstream count. Invalid `type` →
    `invalid_type`; invalid `min_alert` → `invalid_alert_level`.
- `disaster_reports` — `query?`, `country?` (3-letter code or name), `limit` 1–20
  (default 15).
  - ReliefWeb API v2 `/v2/disasters` with `appname`, `limit`, `profile=list`,
    `preset=latest`, optional `query[value]`, and `filter[field]`/`filter[value]`
    (`primary_country.iso3` for 3-letter codes, `country.name` otherwise).
  - **Requires `reliefweb_appname`** (a pre-approved appname from
    https://apidoc.reliefweb.int/#appname). When unset, returns `ToolError`
    `appname_required` without making a request. HTTP 403 on the appname maps to
    `appname_rejected`. Items: `{id, title, country, status, date, url,
    source:'ReliefWeb'}`.
- `disaster_shelters` — `state?` (2-letter US code), `lat?`+`lon?`+`radius_km?`
  (1–500 km; all three or none), `open_only?` (default true), `limit` 1–25 (default 15).
  - FEMA NSS FeatureServer: `open_only=true` queries layer 0 **Open Shelters**;
    `open_only=false` queries layer 5 **Shelter Locations** (a planning registry of
    mostly CLOSED facilities). ArcGIS `where=state='XX'`, geometry point + `distance` km
    for radius.
  - Each shelter: `{name, address, city, state, zip, lat, lon, status, phone, capacity,
    source:'FEMA NSS'}`. `status` prefers `shelter_status_code` (OPEN/CLOSED) over the
    legacy `status` field; `capacity` prefers `post_impact_capacity` then
    `evacuation_capacity`. Partial location args → `invalid_location`.

All handlers return `ToolError` values on failure and never raise. Read `note` on every
response for source-specific caveats.

CLI: `eva disaster status | declarations | alerts | reports | shelters` (all support
`--json`; errors print `✗ …` and exit 1). `--include-closed` sets `open_only=false`;
`reports` exits 1 with `✗ …` until `reliefweb_appname` is configured.

## Source Coverage (live-checked 2027-01-02)

| Source | Status | Check result and caveats |
|---|---|---|
| OpenFEMA v2 `DisasterDeclarationsSummaries` | verified | Keyless OData; newest row at check was `FM-5680-HI` declared 2026-12-29. US states, DC and territories only; refreshes daily. |
| GDACS `geteventlist/SEARCH` | verified | Keyless; 6 Orange/Red events matched 2026-12-01..2027-01-02 (e.g. EQ 1584449 China, DR 1027450 East Africa). Alert levels are model-derived global estimates, **not** official local warnings. `limit` is not honoured upstream (100-feature cap observed). |
| ReliefWeb API v2 `/v2/disasters` | requires appname | v1 returned **HTTP 410** (decommissioned). v2 returned **HTTP 403 AccessDeniedHttpException** for `appname=eva` and other unapproved values on the check date; no endpoint works without a pre-approved appname. |
| FEMA NSS FeatureServer | verified | At check: layer 0 Open Shelters = **0**, layer 1 Closed = 72,035, layer 2 Full = 0, layer 3 Alert = 0, layer 5 Shelter Locations = 71,938. `shelter_status_code`: OPEN 0 / CLOSED 71,938; 16 layer-5 rows had legacy `status='OPEN'` while `shelter_status_code='CLOSED'` (the code field wins). A 50 km radius query near Nashville, TN worked. |

## Caveats

- **Never present any of this as an official warning or evacuation instruction.** Call
  local emergency management / 911 for life-safety decisions.
- OpenFEMA rows are one per designated area; deduplication can return fewer than `limit`
  unique declarations even when `rows_scanned` is larger. If a declaration spans many
  counties, up to 3 pages (`$top` ≤ 200 each) are scanned.
- GDACS SEARCH caps at 100 features upstream; with broad filters (e.g. `min_alert=Green`)
  older or lower-priority events can fall outside the upstream 100 before local sorting.
- FEMA NSS layer 0 being empty is normal when no shelter activation is underway; do not
  imply there are no shelters at all — layer 5 is the facility registry, mostly closed.
- FEMA's `url` (`https://www.fema.gov/disaster/<n>`) is a canonical page path; fema.gov
  returned HTTP 403 to non-browser clients at check, so link users may need a browser.
- ReliefWeb v2 response could only be verified against the documentation (the appname
  gate blocks live calls); treat `disaster_reports` as gated and re-verify once an
  approved appname is configured.

## Verify

Run the offline suite from the Eva checkout:

```bash
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest \
  /srv/eva-market/plugins/disaster-desk/tests -q
```

Live smoke (when network is available and the plugin is enabled):

```bash
eva disaster status --json
eva disaster declarations --state NJ --since-days 60 --limit 3
eva disaster declarations --incident-type Fire --since-days 90 --limit 3
eva disaster alerts --min-alert Orange --days 30 --limit 5
eva disaster alerts --type EQ --min-alert Green --days 30 --limit 2
eva disaster shelters --state TN --limit 3
eva disaster shelters --state TN --include-closed --limit 3
eva disaster shelters --lat 36.16 --lon -86.78 --radius-km 50 --include-closed --limit 3
```

Expected gated paths: `eva disaster reports` exits 1 with `✗ …` (appname_required) until
`reliefweb_appname` is set; `eva disaster shelters` with only `--lat` exits 1
(`invalid_location`); an invalid `--state California` exits 1 (`invalid_state`).
