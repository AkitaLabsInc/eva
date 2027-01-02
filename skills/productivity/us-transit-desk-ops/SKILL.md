---
name: us-transit-desk-ops
description: "US transit GTFS schedules and live vehicles for 21 agencies: MTA, SEPTA, LA Metro, King County Metro, MBTA, CTA, WMATA and more."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [us, transit, gtfs, gtfs-rt, mta, septa, mbta, wmata, buses, trains]
    category: productivity
    related_skills: [us-cities-desk-ops, canada-transit-desk-ops, transit, traffic]
---

# US Transit Desk Ops

GTFS schedules + GTFS-Realtime vehicles for 21 US agencies through the
`us-transit-desk` plugin (toolset `us-transit`), generalized from the
Canada engine: per-agency cached static feeds (24 h), feed-timezone
service-day evaluation, keyless protobuf decode where open.

## When to Use

- "Live SEPTA/MBTA/King County buses near me?"
- "Next departure at 96th St (MTA) / Park St (MBTA)?"
- "Is CTA/WMATA realtime working?" (key status)
- Agency feed health across US metros

## Tools and CLI

| Need | Tool | CLI |
|---|---|---|
| Agency verification | `transit_status(agency?)` | `eva us-transit status [--agency A] [--no-probe] [--json]` |
| Routes | `transit_routes(agency, query?)` | `eva us-transit routes AGENCY [--json]` |
| Stops near point | `transit_stops_near(agency, lat, lon, radius_km?)` | `eva us-transit stops AGENCY --lat .. --lon .. [--json]` |
| Next departures | `transit_next(agency, stop, limit?)` | `eva us-transit next AGENCY STOP [--json]` |
| Route sequence | `transit_route_detail(agency, route)` | `eva us-transit route AGENCY ROUTE [--json]` |
| Live vehicles | `transit_realtime(agency, lat/lon/radius/route?)` | `eva us-transit realtime AGENCY [--json]` |

Agency keys: `mta-nyc`, `septa-bus`, `septa-rail`, `king-county-metro`,
`la-metro-bus`, `la-metro-rail`, `capmetro`, `mbta`, `cta`, `wmata-bus`,
`wmata-rail`, `bart`, `sf-muni`, `rtd-denver`, `dart-dallas`,
`marta-atlanta`, `valley-metro-phoenix`, `via-san-antonio`,
`mts-san-diego`, `metro-houston`, `trimet-portland`.

## Realtime reality (verified 2027-01-02)

- **Keyless decoded:** mta-nyc bus 2,302 (subway RT has no GPS
  positions — trains placed between stations, labelled-no-position,
  never invented), septa-bus 880, septa-rail 33, king-county-metro 418,
  mbta 461, capmetro 261, rtd-denver 423, marta-atlanta 148,
  via-san-antonio 404 (**http-only** endpoint; https times out)
- **Free key required** (settings, never echoed; missing → `key_missing`
  incl. static for WMATA): `cta_api_key` (?key= param), `wmata_api_key`
  (header; GET-only zips), `sf511_api_key` (SF Muni via 511);
  `mbta_api_key` optional (higher V3 limits)
- **Health-only static:** la-metro-bus/rail (Swiftly 401 at probe —
  recheck status before quoting), bart, dart-dallas (not Des Moines!),
  mts-san-diego (OneBusAway key), metro-houston, trimet-portland
- **Status-only:** valley-metro-phoenix (CKAN static 403 at source)
- **Omitted:** NJ Transit (daily-refresh RT tokens)

## Procedure

1. `transit_status --agency X` before promising realtime — read the
   verification/auth state from the result.
2. Stops via `transit_stops_near` or name; `transit_next` handles
   service days + after-midnight trips in feed timezone.
3. Realtime: quote `age_seconds`/`timestamp_iso` — positions are
   protobuf-decoded with per-vehicle staleness visible.

## Caveats

- Big downloads: CTA zip ~100 MB (cap raised), WMATA bus ~50 MB keyed.
- VIA San Antonio RT is plain-http only (allow-listed single host).
- Live page: http://127.0.0.1:9140/us-transit (after webapps update).

## Verify

- `eva us-transit realtime septa-bus --limit 2 --json` — 1-second-old positions.
- `eva us-transit status --agency cta --no-probe --json` — key_missing labelled.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/us-transit-desk/tests -q`
