---
title: "Water Quality Desk Ops — EPA Water Quality Portal stations and results"
sidebar_label: "Water Quality Desk Ops"
description: "EPA Water Quality Portal stations and results"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Water Quality Desk Ops

EPA Water Quality Portal stations and results.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/water-quality-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `water`, `water-quality`, `wqp`, `epa`, `usgs`, `environment`, `public-data`, `research` |
| Related skills | [`water-watch-ops`](../../bundled/research/research-water-watch-ops.md), [`drought-desk-ops`](../../bundled/research/research-drought-desk-ops.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Water Quality Desk Ops

Surface-water monitoring stations and sample results through the `water-quality-desk`
plugin: the EPA/USGS Water Quality Portal (WQP). Keyless and read-only. Use it to find
nearby monitoring stations and inspect reported sample values (e.g. *Escherichia
coli*, Nitrate, pH). It is **not** a drinking-water compliance tool and results are
often unscreened volunteer/agency data.

## When to Use

- "Which water-quality stations are near this lake / river / address?" →
  `wq_stations` or `wq_search` (geocode with `maps` first if needed).
- "What were the latest E. coli / Nitrate / pH results at station USGS-01647595?" →
  `wq_results`.
- "Find recent nitrate samples near these coordinates" → `wq_search` with
  `characteristic` (returns nearest stations plus matching results from the nearest
  ≤3).
- Checking whether WQP data covers a site or what formats/limits apply →
  `water_quality_status`.

Not for: current streamflow/gage height (`water-watch-ops`), drinking-water
compliance or safety advice, beach advisories (use official EPA/state/local notices),
or drought statistics (`drought-desk-ops`).

## Tools (toolset `water-quality-desk`)

| Tool | Arguments | Returns |
|---|---|---|
| `water_quality_status` | none (no network) | `{ok, plugin, version, verified_at, checked_at, coverage, sources, limits, settings, caveats, disclaimers}`. Documents WQP formats, limits and caveats. |
| `wq_search` | `lat`, `lon`, `radius_m` 1–25000 (default 5000), optional `characteristic`, `limit` 1–25 (default 10) | `{ok, ..., query, station_count, retrieved, total_in_radius, truncated, stations, result_count, result_retrieved, result_truncated, results, result_query?, result_error?, note}`. |
| `wq_stations` | `lat`, `lon`, `radius_m`, optional `characteristic`, `limit` | `{ok, ..., query:{lat,lon,radius_m,characteristic,bbox,limit}, count, retrieved, total_in_radius, truncated, stations, note}`. Station: `{site_id, name, organization, organization_name, lat, lon, county, state, url, type, provider, result_count, activity_count, distance_km}`. |
| `wq_results` | `site_id`, optional `characteristic`, `start_date`/`end_date` (`YYYY-MM-DD`), `limit` | `{ok, ..., site_id, query, count, retrieved, truncated, results, note}`. Result: `{site_id, date, characteristic, value, unit, result_status, organization, provider, fraction, media, activity_type, detection_condition, qualifier, url}` newest first. |

Handlers return `hermes_sdk.ToolError` (never raise). Common reasons: `invalid_location`,
`invalid_site_id`, `invalid_characteristic`, `invalid_date`, `http`, `network`,
`too_large`, `bad_upstream_response`.

CLI: `eva water-quality status | search | stations | results` (all accept `--json`;
errors print `✗ …` and exit 1). Examples:

```bash
eva water-quality stations --lat 38.90 --lon -77.05 --radius-m 5000 --characteristic Nitrate --json
eva water-quality results --site-id USGS-01647595 --characteristic Nitrate \
  --start-date 2020-01-01 --end-date 2020-12-31 --json
eva water-quality search --lat 38.90 --lon -77.05 --radius-m 5000 --characteristic "Escherichia coli" --json
```

## Source (live-checked 2027-01-02)

- Base `https://www.waterqualitydata.us`, keyless GET. Current guide:
  `/webservices_documentation/` (`/webservices` returns 404).
- **WQP retired JSON downloads: `mimeType=json` returned HTTP 406** on Station and
  Result on 2027-01-02. Do not add `mimeType=json`.
- Stations: `/data/Station/search?bBox=west,south,east,north&mimeType=geojson&zip=no`
  (optional `characteristicName=`) → `application/vnd.geo+json` FeatureCollection.
  `geometry.coordinates` is `[lon, lat]`; properties include
  `MonitoringLocationIdentifier`, `MonitoringLocationName`, `OrganizationIdentifier`,
  `OrganizationFormalName`, `ProviderName`, `MonitoringLocationTypeName`, `siteUrl`,
  `activityCount`, `resultCount`, `StateName`, `CountyName`. Verified: DC bbox
  `-77.08,38.86,-77.00,38.93` returned 284 features (30 with `characteristicName=Nitrate`).
- Results: `/data/Result/search?siteid=<id>&mimeType=csv&zip=no&sorted=no` (optional
  `characteristicName=`, `startDateLo=MM-DD-YYYY`, `startDateHi=MM-DD-YYYY`) →
  63-column CSV. Query date filters are **MM-DD-YYYY**; CSV `ActivityStartDate` values
  are **YYYY-MM-DD**. Multiple `siteid` values are semicolon-separated. Verified:
  `USGS-01647595` + `Nitrate` + 2020 returned 2 rows.
- The plugin converts `lat/lon/radius_m` to a small `bBox` and filters with Haversine
  distance; `radius_m` ≤ 25000, `limit` ≤ 25, timeout 45 s default, 8 MiB body cap.
- Coverage: United States — EPA, USGS and 400+ state/tribal/local contributors; not
  every waterbody is monitored.
- **Legacy WQP is WQX 2.2 and omits USGS data added after 2024-03-11.** The WQX 3.0
  beta lives at https://waterqualitydata.us/beta/ (not queried by this plugin).
- USGS Water Data OGC API (`api.waterdata.usgs.gov/ogcapi/v0/collections`, 40
  collections) had no discrete water-quality chemistry results collection on the check
  date; `water_quality_status` records this as `not_used`.
- Controlled vocabulary check (optional): `/Codes/characteristicname?text=nitrate&mimeType=json`
  still returns JSON `{codes:[{value, providers}]}`. Use exact WQP names
  (`Escherichia coli`, `Nitrate`, `pH`); "E. coli" may not match.

## Caveats

- **Often unscreened data.** WQP mixes USGS/EPA data with volunteer and agency
  submissions that are not uniformly quality-assured. Read `result_status`,
  `qualifier` and `detection_condition`; never present a single sample as a verdict on
  water safety.
- **Sampling dates vary widely** and may be decades old. Always report `date` and
  `retrieved`/`truncated`; never imply a historical result is current.
- **Not drinking-water compliance.** WQP is ambient/surface-water monitoring. Official
  EPA, state/local health and drinking-water advisories (and beach closures) always
  prevail.
- **Units and values as reported.** A blank `value` often means "Not Detected" or
  "Present Below Quantification Limit" — read `detection_condition`. Do not convert
  units silently (nitrate may be reported as `mg/l as N` or `mg/l asNO3`).
- **Legacy gap.** Absence of a result after 2024-03-11 for USGS data does not prove no
  sampling occurred; it may be in the WQX 3.0 beta only.
- **Size / latency.** Broad site queries can be slow or return `too_large`; add
  `characteristic` or `start_date`/`end_date`, or shrink the radius. No published SLA.

## Workflow

1. Geocode the place with `maps` if the user gave a name/address, then call
   `wq_stations` (or `wq_search` with a characteristic) with a modest radius (5–10 km).
2. Pick the station that matches intent (check `name`, `state`, `county` and
   `distance_km`); if querying a named station, skip straight to `wq_results`.
3. Call `wq_results` with the exact `site_id`; include `characteristic` and a date
   window to keep it small. Report sample `date`, `value`, `unit`, `result_status`
   (and any `detection_condition`/`qualifier`) and the station/org.
4. State the limits: these are reported samples, not a compliance determination or a
   guarantee of current safety; official advisories prevail.

## Verify

```bash
eva water-quality status --json
eva water-quality stations --lat 38.90 --lon -77.05 --radius-m 5000 --characteristic Nitrate --json
eva water-quality results --site-id USGS-01647595 --characteristic Nitrate \
  --start-date 2020-01-01 --end-date 2020-12-31 --json
eva water-quality search --lat 38.90 --lon -77.05 --radius-m 5000 --characteristic Nitrate --json
```

Expected errors: `eva water-quality stations` without `--lat/--lon` exits 1
(`invalid_location`); `--site-id "bad site!!"` exits 1 (`invalid_site_id`);
`--start-date 01-01-2020` exits 1 (`invalid_date`).

Offline suite (from the Eva checkout):

```bash
cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv \
  uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 \
  python -m pytest /srv/eva-market/plugins/water-quality-desk/tests -q
```
