---
title: "Transit — Find transit feeds, departures, TTC updates and alerts"
sidebar_label: "Transit"
description: "Find transit feeds, departures, TTC updates and alerts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Transit

Find transit feeds, departures, TTC updates and alerts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/transit` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Transit`, `GTFS`, `GTFS-RT`, `TTC`, `TfL`, `London`, `Transitland`, `Mobility Database`, `Departures`, `Alerts`, `Travel` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`traffic`](../../bundled/productivity/productivity-traffic.md), [`highway-cameras`](../../bundled/productivity/productivity-highway-cameras.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Transit Skill

Public-transit data for Eva through the `transit` plugin (toolset `transit`):
`transit_feeds`, `transit_nearby`, `transit_departures`, `transit_ttc`,
`transit_alerts`, `transit_realtime`. Covers world-wide GTFS feed discovery from the
Mobility Database catalog, stop search and departures through Transitland, keyless TTC
GTFS-Realtime, keyless Transport for London (TfL) line statuses and arrivals, and
alerts / realtime feeds for TTC, GO Transit (Metrolinx), STM (Montréal), TransLink
(Metro Vancouver) and TfL.

## When to Use

- "Which GTFS feed covers Toronto / Paris / my city, and does it need an API key?"
- "Where is the nearest bus/tram stop to this address, and when is the next departure?"
- "Is the subway running normally right now?" / "Any TTC service alerts on Line 1?"
- "Is the Tube / London Overground / Elizabeth line / DLR running normally?" (TfL)
- "When is the next train from King's Cross / Waterloo?" (TfL arrivals)
- "What's the live GO / STM / TransLink status?"
- "Find the Mobility Database id and download URL for a transit operator."
- Planning a trip with real schedules/departures instead of guessing from memory.

## Prerequisites

- The `transit` plugin enabled (`eva plugins install transit --enable`, or copy the
  plugin dir into `$HERMES_HOME/plugins/` and enable it).
- Keyless: `transit_feeds`, `transit_ttc`, TTC alerts and the TfL provider
  (`transit_alerts(source="tfl")`, `transit_departures(source="tfl")`) work with no
  account. Optional TfL setting `tfl_app_key` (plugin settings, not an env secret) raises
  TfL limits; keyless works without it.
- Keys (optional, set with `eva secrets set NAME`, never ask for them in chat):
  - `TRANSITLAND_API_KEY` — free key from transit.land; required for `transit_nearby`,
    `transit_departures`, Transitland feed search and Transitland alerts.
  - `GO_API_KEY` — Metrolinx OpenDataAPI key; GO realtime and alerts.
  - `STM_API_KEY` — STM (Montréal) GTFS-RT vehicle positions and trip updates.
  - `TRANSLINK_API_KEY` — TransLink vehicles, trip updates and alerts.
- If `transit_*` tools are missing, the plugin is not enabled. A missing key returns a
  `missing_api_key` error naming the exact env var — tell the user which one to set.

## Quick Reference

| Need | Tool | CLI |
|---|---|---|
| Find GTFS feeds worldwide | `transit_feeds(query="TTC", country="CA", data_type="gtfs_rt")` | `eva transit feeds TTC --country CA --type gtfs_rt` |
| Stops near a place or coordinate | `transit_nearby(place="Toronto, Ontario", radius_m=800)` | `eva transit nearby "Toronto, Ontario"` |
| Next departures at a stop | `transit_departures(stop="s-dp3-14768", limit=10)` | `eva transit departures s-dp3-14768` |
| TTC vehicles / trips / alerts (keyless) | `transit_ttc(kind="vehicles", route="96")` | `eva transit ttc vehicles --route 96` |
| Alerts from any source | `transit_alerts(source="ttc", route="1")` | `eva transit alerts --source ttc --route 1` |
| London line status / alerts (keyless) | `transit_alerts(source="tfl", route="victoria")` | `eva transit alerts --source tfl --route victoria` |
| London arrivals by station / NaPTAN id | `transit_departures(source="tfl", stop="Kings Cross")` | `eva transit departures "Kings Cross" --source tfl` |
| GO / STM / TransLink realtime | `transit_realtime(agency="go", kind="vehicles")` | `eva transit realtime go vehicles` |

## Procedure

1. **Discover a feed before relying on it.** `transit_feeds` searches the Mobility
   Database catalog (keyless, worldwide). Narrow queries match provider words in the
   catalog filename (acronyms work: `TTC` → Toronto Transit Commission) and fetch the
   per-feed catalog JSON; broad queries or `status` filters use the official CSV export
   in one request. Read `catalog.source`, `authentication` (`none`, `api_key_query`,
   `api_key_header`, `ad_hoc`) and `api_key_parameter_name`: keyed feeds cannot be fetched
   with a bare request. `status` may be `development`/`inactive`/`deprecated` — say so
   rather than assuming the feed is production-ready. `source="transitland"` searches
   Transitland's live `/feeds` instead (needs `TRANSITLAND_API_KEY`).
2. **Find the stop, then the departure.** `transit_nearby` accepts a `place` (geocoded
   with OpenStreetMap Nominatim) or explicit `lat`/`lon`; the search radius is capped at
   10 km by Transitland. Pass the returned stop's `onestop_id` (or
   `<feed_onestop_id>:<stop_id>`) to `transit_departures`. Each departure separates
   scheduled and realtime-estimated times (`scheduled_utc`, `estimated_utc`,
   `estimated_delay_seconds`, `alert_count`); null `estimated_*` means no realtime trip
   update matched, not "on time".
3. **TTC without a key.** `transit_ttc(kind=…)` reads the TTC textproto snapshots:
   `vehicles` (~1 200 surface vehicles), `subway_trips` (subway trip updates for routes
   1/2/4/6), `bus_trips` (large surface trip updates), `alerts` (all) or `bus_alerts`
   (surface only). Filter with `route`, `vehicle`, `stop`, `query` (alerts) and
   `lat`+`lon`+`radius_km` (vehicles, straight-line). Alert kinds default to
   `active_only=true`; pass `active_only=false` to see expired/future notices too.
4. **Alerts across agencies.** `transit_alerts(source=…)` normalises TTC, Transitland
   (`feed` required), GO, TransLink and TfL alerts to one shape (`header_text`,
   `description_text`, `cause`, `effect`, `severity_level`, `active_periods`,
   `informed_entities`, `active`). English text is chosen when a feed offers translations.
   `active_only=true` (default) drops expired notices.
   - **TfL**: `source="tfl"` reads `/Line/Mode/{modes}/Status?detail=true`. `mode` is a
     comma-separated subset of `tube,dlr,overground,elizabeth-line,tram,bus` (default
     `tube,dlr,overground,elizabeth-line,tram`; add `bus` explicitly). Good Service
     (severity 10, no reason) is omitted from `alerts`; every queried line is summarised
     in `line_statuses` so an empty `alerts` list means all queried lines are normal.
     `route` filters on TfL line id (`victoria`, `elizabeth`, `dlr`, bus number); TfL
     alerts are line-level and carry no stop entities. Cause/effect/severity are
     approximate GTFS mappings of TfL statuses.
5. **London arrivals.** `transit_departures(source="tfl", stop=…)` is keyless and takes a
   NaPTAN/StopPoint id (`940GZZLUKSX`, `HUBKGX`) directly or a station/stop name
   (`Kings Cross`, `Waterloo`) resolved through TfL `/StopPoint/Search` with
   `includeHubs=false`. It returns live TfL arrival predictions only: `estimated_utc`
   comes from `expectedArrival`, `time_to_station_seconds` from `timeToStation`;
   `scheduled_*`, delay and `schedule_relationship` are null, and `stop_alerts` is empty
   (use `transit_alerts(source="tfl")` for line status). `next_seconds` filters by
   `timeToStation`, `route` matches line id/name, and `relative_date` is invalid for TfL.
6. **Keyed agency realtime.** `transit_realtime(agency="go"|"stm"|"translink", kind=…)`
   returns vehicles, trip updates or alerts. STM publishes no alerts feed through this API
   (`unsupported_source`); use `vehicles` or `trip_updates` for STM.
7. **Quote freshness and attribution.** Every result embeds `feed.fetched_at` (and the
   GTFS-RT header timestamp); `age_seconds` on vehicles/trips shows how old each
   observation is. Realtime feeds are fetched fresh per call; only the catalog index and
   geocodes are cached (staleness is flagged with `catalog.stale`/`cache_error`).

## Pitfalls

- **Never invent stops, departures or alerts.** If a tool returns an empty list, say
  nothing matched — do not fill in times or service changes from memory.
- **Transitland needs its key.** `missing_api_key` on `transit_nearby`,
  `transit_departures` or Transitland alerts means `TRANSITLAND_API_KEY` is not set; the
  keyless catalog (`transit_feeds`) and TTC (`transit_ttc`) still work without it.
- **Transitland only covers imported operators**, has a 10 km geographic search limit,
  and its `stops` response may omit route lists when `routes=false` (default is true).
  `total` is the number of results returned, not a server-side count.
- **TTC quirks.** `subway_trips` covers only the subway (routes 1, 2, 4, 6); surface TRIP
  updates live in the much larger `bus_trips`. `bustime.ttc.ca/gtfsrt/vehicles` is the
  same document as the keyless vehicles feed. TTC's alerts file mixes textproto and a few
  JSON-style `entity { … }` blocks — already handled; don't try to parse raw textproto
  yourself. Vehicle occupancy is often `EMPTY` and `label` is absent.
- **TfL quirks.** TfL `/StopPoint/Search` returns hub ids such as `HUBKGX` unless
  `includeHubs=false` is sent, and hub `/Arrivals` returned an empty list in live
  verification — the plugin sends `includeHubs=false` and prefers rail matches. NaPTAN
  ids look like `940GZZLUKSX` / `490000129D`; names without a plausible id go through
  search. `/Line/{id}/Disruptions` returned HTTP 404 in live verification, so disruption
  text comes from the inline `lineStatuses[].disruption` objects in the detailed status
  response. TfL line statuses are line-level (no stop entities), `Good Service` is
  normal and not an alert, and TfL arrivals are predictions without schedule or alerts.
  An invalid `tfl_app_key` receives HTTP 429 with "Invalid app_key" from TfL and is
  reported as `rate_limit`; omit a key if unsure. `tfl_app_key` is a plugin setting
  (`plugins.entries.transit.settings.tfl_app_key`), never an env secret.
- **Keys stay out of output.** Never echo `TRANSITLAND_API_KEY`, `GO_API_KEY`,
  `STM_API_KEY`, `TRANSLINK_API_KEY` or `tfl_app_key`; the plugin never includes them in
  results or error messages (`feed.endpoint` omits query keys). If a user pastes a key in
  chat, suggest `eva secrets set` (or `eva config set` for `tfl_app_key`) instead.
- **Times are UTC ISO 8601** (`…Z`); convert for the user's local timezone when quoting.
- **Feed metadata can lag.** `transit_feeds` reflects the catalog's last update, not a
  live check of the provider URL; `status` and URLs can be stale or deprecated.
- **Advisory only.** These feeds can lag, omit updates or be offline; not for
  safety-critical, operational, legal or accessibility-critical decisions.
- **Attribution.** Results carry the provider credit (e.g. TTC, Transitland, Mobility
  Database CC0 metadata, © OpenStreetMap contributors for geocoding). Keep it when
  quoting data.

## Verification

- Every feed id, stop id, route, time or alert quoted comes from a tool result in this
  conversation.
- TfL claims name the line/mode/status from `line_statuses` or `alerts`; an empty TfL
  `alerts` list is only reported as "normal" for the modes actually queried (default rail
  modes exclude buses).
- `feed.fetched_at` / header timestamp is checked before calling anything "live"; stale
  catalog reads are disclosed.
- Missing-key and upstream errors are reported as errors (with the reason), not worked
  around by guessing endpoints or fabricating data.
