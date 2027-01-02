---
title: "Canada Transit Desk Ops"
sidebar_label: "Canada Transit Desk Ops"
description: "Canadian transit GTFS schedules and live vehicles for 17 agencies: TTC, STM, MiWay, TransLink, Calgary, Edmonton and more"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Canada Transit Desk Ops

Canadian transit GTFS schedules and live vehicles for 17 agencies: TTC, STM, MiWay, TransLink, Calgary, Edmonton and more.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/canada-transit-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `canada`, `transit`, `gtfs`, `gtfs-rt`, `ttc`, `stm`, `translink`, `buses` |
| Related skills | [`canada-cities-desk-ops`](../../bundled/productivity/productivity-canada-cities-desk-ops.md), [`niagara-region-desk-ops`](../../bundled/productivity/productivity-niagara-region-desk-ops.md), [`transit`](../../bundled/productivity/productivity-transit.md), [`traffic`](../../bundled/productivity/productivity-traffic.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Canada Transit Desk Ops

GTFS schedules + GTFS-Realtime vehicles for 17 Canadian agencies through
the `canada-transit-desk` plugin (toolset `canada-transit`), generalized
from the Niagara engine: static feeds cached per agency (24 h),
calendar service-day evaluation in each feed's timezone, keyless
protobuf vehicle decode where feeds are open.

## When to Use

- "When's the next bus/streetcar at St Clair + Yonge (TTC)?"
- "Where are the ETS buses near Whyte Ave right now?"
- "Is STM realtime working?" / agency feed health questions
- "Stops near me in Victoria/Kamloops/Regina…"

## Tools and CLI

| Need | Tool | CLI |
|---|---|---|
| Agency verification | `transit_status(agency?)` | `eva canada-transit status [--agency A] [--no-probe] [--json]` |
| Routes | `transit_routes(agency, query?)` | `eva canada-transit routes AGENCY [--json]` |
| Stops near point | `transit_stops_near(agency, lat, lon, radius_km?)` | `eva canada-transit stops AGENCY --lat .. --lon .. [--json]` |
| Next departures | `transit_next(agency, stop, limit?)` | `eva canada-transit next AGENCY STOP [--json]` |
| Route stop sequence | `transit_route_detail(agency, route)` | `eva canada-transit route AGENCY ROUTE [--json]` |
| Live vehicles | `transit_realtime(agency, lat/lon/radius/route?)` | `eva canada-transit realtime AGENCY [--json]` |

Agency keys: `ttc`, `stm`, `miway`, `brampton`, `translink`, `calgary`,
`ets`, `rtc`, `bctransit-victoria`, `bctransit-kamloops`, `london`,
`regina`, `barrie`, `sarnia`, `milton`, `yellowknife`, `whitehorse`.

## Realtime reality (verified 2027-01-02)

- **Keyless decoded:** ttc (1,392 vehicles), ets (299), miway (182),
  brampton (166), london (100, http-only endpoint), sarnia (88)
- **Free API key required:** stm (`stm_api_key`/`STM_API_KEY` header),
  translink (`translink_api_key`/`TRANSLINK_API_KEY` param) — missing
  key → labelled `key_missing`, never invented positions; keys never echoed
- **Health-only:** rtc (no RT published), regina (alerts only),
  milton (its tmix RT serves Sarnia data — not claimed), yellowknife,
  whitehorse (TransLoc JSON, not GTFS-RT)
- **Header-only at probe:** calgary + BC Transit vehicle feeds returned
  empty protobufs while trip updates/alerts answered — reported empty,
  recheck via status before quoting
- **Licence-gated:** barrie (city form+CAPTCHA — deliberately not
  bypassed; status says `licence_gated`)

## Procedure

1. `transit_status --agency X` first for anything realtime: read its
   verification state before promising live positions.
2. Resolve stops via `transit_stops_near` (geocode first) or name/id
   search, then `transit_next` (feed timezone + service days handled;
   after-midnight trips included).
3. Realtime: filter by point/radius or route; always quote position
   age/timestamp from the result.

## Caveats

- Static caches are per-agency 24 h (`cache_ttl_seconds`); STM's zip is
  ~74 MB — first `status` per agency downloads it.
- London RT is plain-http only (https resets) — allow-listed http host.
- Live page: http://127.0.0.1:9140/canada-transit (agency grid).

## Verify

- `eva canada-transit status --agency ttc --no-probe --json`
- `eva canada-transit realtime ttc --limit 3 --json` — decoded vehicles.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/canada-transit-desk/tests -q`
