---
title: "Flightradar — Track live aircraft with community ADS-B data"
sidebar_label: "Flightradar"
description: "Track live aircraft with community ADS-B data"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Flightradar

Track live aircraft with community ADS-B data.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/flightradar` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Flights`, `Aircraft`, `ADS-B`, `Tracking`, `Opensky` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Flightradar Skill

Answer "what's flying near here?" with live aircraft positions from free community ADS-B
feeds. The `flightradar` plugin exposes five tools in the `flights` toolset and an
`eva flightradar` CLI; this skill covers choosing the right lookup, reading the fields
honestly, and saying plainly what the data cannot prove.

## When to Use

- "What planes are near me / over &lt;place>?" or "what's flying into &lt;airport>?"
- Tracking a specific flight by callsign (`BAW15`), registration (`G-STBG`) or ICAO hex
  (`406947`).
- "Any military aircraft around?" or a bounding-box watch for a region.
- Following up a news event or trip plan with live traffic (`trip-planner`, `news-radar`).

## Prerequisites

- The `flightradar` plugin enabled (`eva plugins list | grep flightradar`; install with
  `eva plugins install flightradar` if missing). No API key is required. Optional keys
  (`EVA_ADSB_LOL_API_KEY`, `EVA_OPENSKY_CLIENT_ID` + `EVA_OPENSKY_CLIENT_SECRET`) only
  raise rate limits. Optional settings: `flight_provider` (`adsb` default, `opensky` or
  `auto`) sets the default `flight_lookup` provider; `opensky_username` +
  `opensky_password` send legacy HTTP Basic auth when no OAuth token is available
  (OpenSky now deprecates Basic auth — prefer OAuth2 client credentials).
- For place names, `maps` resolves a name to latitude/longitude; `flights_near` needs
  coordinates, `flight_airport` takes an IATA/ICAO code directly.

## Quick Reference

| Want | Tool | Notes |
|---|---|---|
| Aircraft around a point | `flights_near` | `lat`, `lon`, `radius_km` (default 50, max 463); nearest first |
| Aircraft in a region | `flights_box` | `lamin`, `lomin`, `lamax`, `lomax`; no antimeridian crossing |
| One aircraft | `flight_lookup` | exactly one of `hex`, `callsign`, `registration`; optional `provider` (`adsb`/`opensky`/`auto`); empty `found:false` is normal |
| Military traffic | `flights_military` | worldwide, or `lat`+`lon`+`radius_km` filter |
| Airport traffic | `flight_airport` | 3-letter IATA (`LHR`) or 4-letter ICAO (`EGLL`) |

CLI equivalents: `eva flightradar near LAT LON`, `box LAMIN LOMIN LAMAX LOMAX`,
`lookup VALUE [--kind hex|callsign|registration] [--provider adsb|opensky|auto]`,
`military [--lat --lon --radius-km]`, `airport CODE`. Add `--json` to any
subcommand for the machine-readable envelope instead of the text table.

## How to Run

Place → tool → read the envelope → check freshness and coverage → report tail and
uncertainty together.

## Procedure

1. **Resolve the place.** Use `maps` for a place name; use an airport code directly with
   `flight_airport` (codes resolve from a bundled OurAirports-derived table of ~3,264
   scheduled-service airports). Small general-aviation fields (e.g. CYCM-class airports)
   are absent from that table by design and `flight_airport` refuses them with guidance —
   fall back to `flights_near` at the airport's coordinates with a 10–15 km radius and
   expect GA/bizjet traffic only, not a scheduled board.
2. **Pick the tool and radius.** 15–50 km suits "near me / around the airport"; 100–250 km
   for a metro region; boxes for rectangles. `source` defaults to `auto` (adsb.lol first
   for points, OpenSky first for boxes). Force a source only when comparing feeds. For
   `flight_lookup`, `provider` defaults to `adsb` (adsb.lol only, original behaviour) or the
   `flight_provider` setting: use `opensky` to query OpenSky state vectors, `auto` to try
   adsb.lol first and fall back to OpenSky on failure. OpenSky hex lookups use `icao24`;
   OpenSky callsign lookups fetch all current state vectors and filter locally (heavier and
   costs more credits); OpenSky has no registration, so `provider='opensky'` with
   `registration` returns `unsupported_lookup`, and `auto` cannot fall back for it.
3. **Read `source` and `source_time` first.** Quote the snapshot time in your answer. If
   `cached` is true, the rows are up to the cache TTL old (default 15 s). `notes` flags
   fallbacks (for example adsb.lol down → OpenSky) and half-configured credentials.
4. **Check counts and truncation.** `count` is what you got; `matched` is what met the
   query before `limit`; `total_reported` is the feed's own raw count. If `truncated` is
   true, say "the nearest N of M" rather than implying that is all traffic.
5. **Read each aircraft.** `callsign` is the flight identifier, `registration` the tail
   number (adsb.lol only), `aircraft_type` the ICAO type code. `alt_baro_ft` is barometric
   altitude (`alt_geom_ft` geometric), `on_ground` covers taxi/ground rows,
   `ground_speed_kt` is knots, `track_deg` is clockwise from true north,
   `vertical_rate_fpm` is ft/min (positive climbing). `seen_pos_seconds` says how stale the
   position is — anything above a few seconds deserves a qualifier. `distance_km` and
   `bearing_deg` are relative to your point / box centre.
6. **Answer with the frame.** Give the location and radius, the snapshot time, the source,
   the list (callsign / type / altitude / distance / heading), and the gaps. A lookup with
   `found:false` means "not currently broadcasting in this feed", not "does not exist".

## Pitfalls

- **Community feeds, not radar.** adsb.lol and OpenSky are volunteer receiver networks.
  Low-altitude, remote, oceanic and some national airspace is thinly covered; absent does
  not mean not there.
- **Not FlightRadar24.** No FlightRadar24 API or data is used (its API is not free); do not
  present these results as FlightRadar24.
- **OpenSky rows are thinner.** They have no registration, aircraft type, category or
  emergency field, and their altitude/speed/vertical rate are converted from metric.
  Don't claim a registration for an OpenSky-sourced row. OpenSky lookups by callsign scan
  all state vectors (no server-side callsign filter); prefer `hex` where possible.
- **OpenSky is community ADS-B, not radar.** Anonymous OpenSky access gets 400 credits per
  day (per IP), costs 1–4 credits per box query, and can return HTTP 429 with
  `X-Rate-Limit-Retry-After-Seconds`; the plugin surfaces `rate_limited` with
  `retry_after_seconds` and does not loop. Optional `opensky_username`/`opensky_password`
  settings send HTTP Basic auth only when no OAuth token is available, but OpenSky's
  current docs deprecate Basic auth (legacy accounts only) — prefer the OAuth2 client
  credentials secrets. Never echo the password.
- **Callsigns are reused and sometimes wrong.** A callsign or hex identifies what is
  broadcasting, not a verified airframe; cross-check callsign with registration when the
  answer matters.
- **Military flag is a database bit.** `military:true` comes from adsb.lol's `dbFlags`
  bit 1; some state/military operators are unflagged and some flagged aircraft are not
  military. OpenSky has no military flag, so `flights_military` is adsb.lol-only.
- **Rate limits are real.** adsb.lol anonymous is 500 requests/day per IP; OpenSky
  anonymous is 400 credits/day. Repeated polling burns quota — rely on the cache, widen
  the interval, or configure the optional keys. `rate_limited` errors include
  `retry_after_seconds`; don't loop.
- **CLI prints tables, not JSON.** `eva flightradar near|airport|box …` take no `--json`
   flag (argparse exits 2) — run them bare and report the table rows, or use the tools
   when you need the JSON envelope (`source_time`, `count`, `matched`).
- **Geographic limits.** `radius_km` maxes at 463 km (250 nm, adsb.lol's point limit);
  `flights_box` does not wrap across the antimeridian — use `flights_near` there.
- **Small GA airports are missing from the bundled table.** It holds ~3,264
  scheduled-service airports; e.g. CYCM (Niagara District Airport,
  St. Catharines/NOTL, 43.1739, -79.0592) returns "No airport matches" — fall
  back to `flights_near` on the airport's coordinates with radius 10–15 km
  (worked 2027-01-02: one Phenom 300 in the pattern, no airline traffic).
- **CLI defaults to text tables; `--json` prints the envelope.** Every
  subcommand (`near|box|lookup|military|airport`) accepts `--json` for the
  machine-readable envelope (errors become `{"ok": false, "error": ...}`
  with exit 1); without it, human tables print. Parse the table or use the
  tools through the gateway.
- **Never operational or safety use.** This is hobbyist crowdsourced data: not for
  navigation, dispatch, emergency response, search-and-rescue, or any safety decision.

## Verification

- Every claim names the snapshot (`source_time`), the feed (`source`) and the radius/box.
- Counts match the envelope: "N shown" equals `count`; if `truncated`, "N of `matched`".
- Lookup claims name the `provider` used and `source` returned; never imply OpenSky covers
  registrations or callsign searches server-side; quote `rate_limit_remaining` when 429
  risk is relevant.
- No registration/type attributed to OpenSky rows; no "aircraft is not there" claim from
  an empty result; no operational or safety framing.
