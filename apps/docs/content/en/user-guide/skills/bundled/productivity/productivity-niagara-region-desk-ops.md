---
title: "Niagara Region Desk Ops"
sidebar_label: "Niagara Region Desk Ops"
description: "Niagara Region live services: NRT transit schedules and real-time buses, waste collection, open data and Region news"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Niagara Region Desk Ops

Niagara Region live services: NRT transit schedules and real-time buses, waste collection, open data and Region news.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/niagara-region-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `niagara-region`, `transit`, `gtfs`, `waste`, `open-data` |
| Related skills | [`niagara-cities-desk-ops`](../../bundled/productivity/productivity-niagara-cities-desk-ops.md), [`transit`](../../bundled/productivity/productivity-transit.md), [`traffic`](../../bundled/productivity/productivity-traffic.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Niagara Region Desk Ops

Region-level live services for Niagara (Ontario) through the
`niagara-region-desk` plugin (toolset `niagara-region`): Niagara Region
Transit GTFS schedules + GTFS-Realtime vehicles, waste-collection guidance,
Niagara Open Data (CKAN) search, and Region news. Read-only; no API key.

## When to Use

- "When is the next bus from the Welland terminal / East Main + City Hall?"
- "Where is route 60 right now?" / live buses near a point
- "Is it garbage Week A or B in Welland?" / "When is my collection day?"
- "Find datasets about X in Niagara open data"
- Region news/notices for a brief

## Tools and CLI

| Need | Tool | CLI |
|---|---|---|
| Feed health + counts | `region_status` | `eva niagara-region status [--json]` |
| Routes | `transit_routes(query?, limit?)` | `eva niagara-region routes [--json]` |
| Stops near a point | `transit_stops_near(lat, lon, radius_km?)` | `eva niagara-region stops --lat .. --lon .. [--json]` |
| Next departures | `transit_next(stop_id?/stop_name?, limit?)` | `eva niagara-region next ... [--json]` |
| Route stops in order | `transit_route_detail(route)` | `eva niagara-region route ... [--json]` |
| Live vehicles | `transit_realtime(lat?, lon?, radius_km?, route?)` | `eva niagara-region realtime ... [--json]` |
| Waste guidance | `waste_lookup(address/municipality)` | `eva niagara-region waste ... [--json]` |
| Open data | `opendata_search(query, org?)` | `eva niagara-region opendata ... [--json]` |
| Region news | `region_news(limit?)` | `eva niagara-region news [--json]` |

## Procedure

1. **Transit next:** resolve the stop (`transit_stops_near` from geocoded
   coords, or name search), then `transit_next`. Times are America/Toronto;
   the plugin evaluates calendar.txt + calendar_dates.txt service days
   (including after-midnight 24:xx trips). Quote route + headsign + time.
2. **Realtime:** filter by point/radius or route; report vehicle count,
   `distance_km`, bearing/speed and position age. Positions are decoded
   GTFS-RT — quote `timestamp_iso`/`age_seconds` so staleness is visible.
   Trip-update and alert feeds are health-reported only: never invent
   delays from them.
3. **Waste:** the Region's per-address lookup is a JS widget with no
   verifiable keyless endpoint (verified 2027-01-02), so `waste_lookup`
   returns guide-based rules: Week A (Fort Erie, Niagara-on-the-Lake,
   Pelham, St. Catharines, Thorold, Wainfleet, West Lincoln) vs Week B
   (Grimsby, Lincoln, Niagara Falls, Port Colborne, Welland) garbage weeks,
   green bin weekly, curb by 7 a.m. — always pair with the official
   address finder link and label it guide-based.
4. **Open data:** search CKAN with org filters (e.g. `niagara-region`,
   `city-of-st-catharines`); report dataset title, org, resources and URL.

## Caveats

- Static GTFS is cached 24 h (setting `cache_ttl_seconds`); the primary
  feed is an HTTP IP host (`68.71.24.110`) — the plugin allow-lists it
  explicitly; the historic mirror may reset, in which case status says so.
- Feed service dates roll periodically (check `region_status` feed_info
  for the active range) — departures outside the range cannot be promised.
- Community/ok JSON: GTFS-RT vehicle decode is minimal-protobuf; fields
  beyond lat/lon/bearing/speed/timestamp/route/trip may be absent.

## Verify

- `eva niagara-region status --json` — 99 routes / ~1,900 stops when fresh.
- `eva niagara-region stops --lat 42.9922 --lon -79.2484 --radius-km 2 --json` — Welland centre stops.
- `eva niagara-region realtime --lat 42.9922 --lon -79.2484 --radius-km 25 --json` — live vehicles with ages.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/niagara-region-desk/tests -q`
