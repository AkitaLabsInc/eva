---
title: "Transit — Worldwide transit feeds, stop departures, TTC realtime and alerts"
sidebar_label: "Transit"
description: "Worldwide transit feeds, stop departures, TTC realtime and alerts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Transit

Worldwide transit feeds, stop departures, TTC realtime and alerts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/transit` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Transit`, `GTFS`, `GTFS-RT`, `TTC`, `Transitland`, `Mobility Database`, `Departures`, `Alerts`, `Travel` |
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
GTFS-Realtime, and alerts / realtime feeds for TTC, GO Transit (Metrolinx), STM
(Montréal) and TransLink (Metro Vancouver).

## When to Use

- "Which GTFS feed covers Toronto / Paris / my city, and does it need an API key?"
- "Where is the nearest bus/tram stop to this address, and when is the next departure?"
- "Is the subway running normally right now?" / "Any TTC service alerts on Line 1?"
- "What's the live GO / STM / TransLink status?"
- "Find the Mobility Database id and download URL for a transit operator."
- Planning a trip with real schedules/departures instead of guessing from memory.

## Prerequisites

- The `transit` plugin enabled (`eva plugins install transit --enable`, or copy the
  plugin dir into `$HERMES_HOME/plugins/` and enable it).
- Keyless: `transit_feeds`, `transit_ttc` and TTC alerts work with no account.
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
   (`feed` required), GO and TransLink alerts to one shape (`header_text`,
   `description_text`, `cause`, `effect`, `severity_level`, `active_periods`,
   `informed_entities`, `active`). English text is chosen when a feed offers translations.
   `active_only=true` (default) drops expired notices.
5. **Keyed agency realtime.** `transit_realtime(agency="go"|"stm"|"translink", kind=…)`
   returns vehicles, trip updates or alerts. STM publishes no alerts feed through this API
   (`unsupported_source`); use `vehicles` or `trip_updates` for STM.
6. **Quote freshness and attribution.** Every result embeds `feed.fetched_at` (and the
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
- **Keys stay out of output.** Never echo `TRANSITLAND_API_KEY`, `GO_API_KEY`,
  `STM_API_KEY` or `TRANSLINK_API_KEY`; the plugin never includes them in results or error
  messages. If a user pastes a key in chat, suggest `eva secrets set` instead.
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
- `feed.fetched_at` / header timestamp is checked before calling anything "live"; stale
  catalog reads are disclosed.
- Missing-key and upstream errors are reported as errors (with the reason), not worked
  around by guessing endpoints or fabricating data.
