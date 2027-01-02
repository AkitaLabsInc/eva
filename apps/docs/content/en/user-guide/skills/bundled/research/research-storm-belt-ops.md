---
title: "Storm Belt Ops — Track NHC tropical cyclones, tracks and outlooks"
sidebar_label: "Storm Belt Ops"
description: "Track NHC tropical cyclones, tracks and outlooks"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Storm Belt Ops

Track NHC tropical cyclones, tracks and outlooks.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/storm-belt-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `hurricane`, `tropical-cyclone`, `nhc`, `noaa`, `storm`, `weather`, `research` |
| Related skills | [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Storm Belt Ops

Keyless NOAA/NHC tropical cyclone monitoring through the `storm-belt` plugin: active
storms from NHC CurrentStorms.json, forecast track points parsed from NHC's public
forecast-track KMZ, NHC Tropical Weather Outlook text, and US NWS tropical watches and
warnings. General NWS/ECCC/USGS hazards stay in `hazard-watch-ops`.

## When to Use

- "Are there any hurricanes or tropical storms right now?" / "Where is Storm X going?"
- Check the Atlantic, Eastern Pacific or Central Pacific Tropical Weather Outlook.
- Look up forecast track points, intensity, pressure, position, movement and official
  advisory links for an active NHC storm.
- Check US tropical storm / hurricane / storm surge watches and warnings for a state or
  point.
- A saved watch asks for active cyclones or the day's tropical outlook.

Resolve a city/address to coordinates with the `maps` skill before a `point` alert
query; `storm-belt` does not geocode. For floods, earthquakes, heat or non-tropical
alerts use `hazard-watch-ops`.

## Tools (`eva storm …`)

- `storm_status` — fetches CurrentStorms.json and, best-effort, the Atlantic GIS RSS
  `pubDate` (`https://www.nhc.noaa.gov/gis-at.xml`). Returns active count (total and by
  basin), brief storm list, `data_freshness` (`checked_at`, `latest_storm_update`,
  `gis_feed_published`), official `season` windows, `season_note`, `feeds`, `settings`,
  `errors`. A GIS feed failure is reported in `errors` while status still succeeds; a
  CurrentStorms failure returns a ToolError.
- `storm_active` — optional `basin` (`atlantic`, `east_pacific`, `central_pacific`;
  omit for all). Normalized storms from NHC CurrentStorms.json: `id`, `name`, `basin`,
  `classification` (code such as `HU`) + `classification_name`, `intensity_kt`,
  `pressure_mb`, `movement` (`direction_deg`, `direction`, `speed_mph`, `text`),
  `position` (`lat`, `lon`, `label`), `advisory_time`, `last_update`, advisory /
  discussion / graphics links, `forecast_track` and `track_cone` (`adv_num`,
  `issuance`, `zip_url`, `kmz_url` or null). `count` is after the basin filter;
  `total_active` is all basins. NHC publishes `movementSpeed` in mph.
- `storm_track` — `storm` = active id or name (case-insensitive, e.g. `ep222026` or
  `Vance`). Fetches the KMZ named by `forecastTrack.kmzFile` (NHC HTTPS hosts only) and
  parses KML Point placemarks into `forecast_points`: `{hour, valid_at, lat, lon,
  max_wind_kt, wind_gust_kt}`. Returns `track_available`, `point_count`, `kmz_url`,
  `zip_url`, `advisory`, `track_cone`, `meta`, `links` and `disclosure`. If CurrentStorms
  lists no KMZ: `track_available: false`, `forecast_points: []`, message and links — no
  coordinates are invented. ToolError for no active storms (`no_active_storms`), unknown
  storm (`not_found`), malformed KMZ or a non-allowlisted track URL.
- `storm_outlook` — `basin`: `atlantic` (default), `east_pacific` or `central_pacific`.
  Extracts the official NHC Tropical Weather Outlook text (`MIATWOAT`, `MIATWOEP`,
  `HFOTWOCP`) from the `<pre>` block on the fixed NHC text page. Returns `headline`,
  `office`, `scope`, `issued_text`, `issued_date`, `wmo_header`, `awips_id`,
  `off_season`, and the full `text` as published.
- `storm_alerts` — `state` (two-letter US state/territory code, e.g. `FL`) OR `lat` +
  `lon` (not both, one required). One NWS `alerts/active` query, filtered client-side to
  Hurricane, Tropical Storm and Storm Surge Watches/Warnings. Returns `alerts`
  (`{id, event, severity, headline, area, issued, expires, url}`), `count`,
  `excluded_inactive`, `ignored_non_tropical`, `errors`, `query`, `note`.

Every result includes `fetched_at`. CLI: `eva storm status | active | track | outlook |
alerts` (all support `--json`; `track` needs `--storm`; `alerts` needs `--state` or
`--lat`/`--lon`; `--basin` on `active`/`outlook`; errors exit 1 with `✗ …`).

## Official-Source-Only Caveat

- **Informational only — never official safety advice.** Official sources only, reported
  as published. For any life-safety decision, follow NHC advisories and local emergency
  officials (evacuation orders, curfews, local warnings); do not rely on this plugin
  alone. It has no safety-critical guarantee.
- **Off-season empty results are normal.** Official seasons: Atlantic Jun 1–Nov 30;
  Eastern Pacific May 15–Nov 30; Central Pacific Jun 1–Nov 30. Outside them
  CurrentStorms.json normally returns `{"activeStorms": []}`. NHC may still issue
  Special Tropical Weather Outlooks and off-season cyclones can occur. An empty list is
  not proof of "no threat" — say "no active cyclones are listed in CurrentStorms at
  fetch time".
- **Never invent a track or coordinates.** Only report points from `storm_track`; if
  `track_available` is false, say NHC lists no track and give the advisory links. Track
  points come from NHC's public KMZ (KML Point placemarks), not the authoritative GIS
  shapefile; `valid_at` is NHC's printed local-time label and is not converted to UTC.
  `advisory_time` / `issuance` are normalized to UTC.
- **Outlook freshness.** Off-season, the NHC text page can show the last scheduled
  outlook or a Special Tropical Weather Outlook from days earlier. Always quote
  `issued_text` / `issued_date`; `off_season: true` flags the off-season wording.
- **Coverage limits.** CurrentStorms lists cyclones NHC is issuing advisories for, not
  every disturbance — invest areas live in the outlook text. NWS tropical alerts cover
  US states, territories and coastal waters only and are filtered client-side to six
  watch/warning events; check `errors`, `excluded_inactive` and `ignored_non_tropical`.
  For non-US tropical cyclones (e.g. WMO/JMA/IBTrACS basins) this plugin has no data.
- **Report agency values.** Quote classification, intensity (kt), pressure (mb), position
  and movement as published; label `classification_name` / compass direction as
  normalization, not agency wording. Include `fetched_at` and the advisory/issuance time
  in summaries.
- **No cache, no polling.** Every call hits NHC/NWS live. Call only when needed, avoid
  tight loops, and respect NWS/NHC usage policies.

## Settings (`plugins.entries.storm-belt.settings`)

No API keys. Optional tuning:

- `request_timeout_seconds` (default 15, 1–120) — per-request timeout for NHC and NWS.
- `max_results` (default 50, 1–200) — maximum NWS tropical alerts returned after
  filtering and sorting.

Track URL host allowlist is fixed in code (`www.nhc.noaa.gov`, `nhc.noaa.gov`,
`www.hurricanes.gov`, `hurricanes.gov`, HTTPS only); tool arguments are never used as
URLs — `state` and `point` are validated and `urlencode`d.

## Source URLs

- NHC CurrentStorms JSON: https://www.nhc.noaa.gov/CurrentStorms.json
- NHC GIS RSS: https://www.nhc.noaa.gov/gis-at.xml (also `gis-ep.xml`, `gis-cp.xml`)
- NHC outlooks: https://www.nhc.noaa.gov/text/MIATWOAT.shtml (Atlantic),
  https://www.nhc.noaa.gov/text/MIATWOEP.shtml (Eastern Pacific),
  https://www.nhc.noaa.gov/text/HFOTWOCP.shtml (Central Pacific)
- NHC forecast track KMZ: `forecastTrack.kmzFile` from CurrentStorms.json (e.g.
  `https://www.nhc.noaa.gov/storm_graphics/api/<ID>_<ADV>adv_TRACK.kmz`)
- NWS active alerts: https://api.weather.gov/alerts/active

All are keyless US Government public data; plugin code MIT (Akita Labs). No government
logos bundled.

## Verify

- `eva storm status --json` — feeds, active count, freshness, season note.
- `eva storm active --json` — active storms (an empty list in off-season is expected).
- `eva storm active --basin east_pacific --json` — basin filter.
- `eva storm outlook --basin atlantic --json` — NHC outlook text and `issued_text`.
- `eva storm track --storm <ACTIVE_ID_OR_NAME> --json` — requires an active storm; off-season
  returns a clear ToolError (`no_active_storms`).
- `eva storm alerts --state FL --json` or
  `eva storm alerts --lat 25.76 --lon -80.19 --json` — US tropical alerts.
- Offline tests:
  `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/storm-belt/tests -q`
