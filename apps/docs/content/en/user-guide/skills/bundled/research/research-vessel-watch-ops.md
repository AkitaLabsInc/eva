---
title: "Vessel Watch Ops — AIS vessel lookup and area traffic via MarineTraffic"
sidebar_label: "Vessel Watch Ops"
description: "AIS vessel lookup and area traffic via MarineTraffic"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Vessel Watch Ops

AIS vessel lookup and area traffic via MarineTraffic.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/vessel-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Maritime`, `AIS`, `Vessels`, `MarineTraffic`, `Tracking` |
| Related skills | [`flightradar`](../../bundled/research/research-flightradar.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Vessel Watch Ops

AIS vessel lookup and area traffic through the `vessel-watch` plugin (toolset
`vessel`): `vessel_status`, `vessel_lookup` and `vessel_nearby`, plus the
`eva vessel status|lookup|nearby` CLI. Data comes from the MarineTraffic AIS Data
API (Kpler) at `https://services.marinetraffic.com/api`.

## When to Use

- "Where is the vessel &lt;name>?" or "what's the latest position of IMO 9241061 /
  MMSI 310627000?"
- "Which ships are in this bounding box / near these coordinates?"
- Checking whether a MarineTraffic API key is configured before promising a lookup.
- Following a shipping, port or commodity story with a live AIS lookup
  (`news-radar`, `commodity-watch`).
- Not for port schedules, container tracking, historical tracks or bill-of-lading
  data — this plugin covers current vessel search and recent positions only.

## Prerequisites

- Plugin `vessel-watch` installed and enabled (`eva plugins install vessel-watch
  --enable` once published; or copy the plugin into `$HERMES_HOME/plugins/`).
- **Paid MarineTraffic API key** (40-character hex, Kpler/MarineTraffic AIS plan),
  supplied as the `marinetraffic_api_key` plugin setting or the
  `MARINETRAFFIC_API_KEY` environment/profile secret. Without a key,
  `vessel_status` still works and reports `configured: false`; `vessel_lookup` and
  `vessel_nearby` return `ToolError` with `reason: missing_api_key`.
- For place names, `maps` resolves a place to latitude/longitude; `vessel_nearby`
  takes coordinates or a bounding box directly.

## Quick Reference

| Need | Tool | Arguments |
|---|---|---|
| Key/config status | `vessel_status` | none |
| Vessel by name | `vessel_lookup` | `query: "Queen Mary 2"` (`kind: auto` default) |
| Vessel by IMO/MMSI | `vessel_lookup` | `query: "9241061"` or `"IMO 9241061"`; `"310627000"` or `"MMSI 310627000"` |
| Area traffic | `vessel_nearby` | bbox: `lamin`, `lomin`, `lamax`, `lomax` |
| Traffic near a point | `vessel_nearby` | `lat`, `lon`, `radius_km` (default 25, max 250) |

Useful options:

- `vessel_lookup`: `limit` (default 5, max 50, capped by `max_limit` setting),
  `timespan_minutes` (1–2880; omit for API default 5), `include_position`
  (default true).
- `vessel_nearby`: `limit` (default 25, max 50, capped by `max_limit` setting),
  `timespan_minutes` (1–2880; omit for API default 5).

CLI equivalents:

```
eva vessel status [--json]
eva vessel lookup QUERY [--kind auto|name|mmsi|imo] [--limit N]
                       [--timespan-minutes N] [--no-position] [--json]
eva vessel nearby LAMIN LOMIN LAMAX LOMAX [--limit N] [--timespan-minutes N] [--json]
eva vessel nearby --lat LAT --lon LON [--radius-km KM] [--limit N] [--json]
```

## Procedure

1. **Check the key first.** `vessel_status` (or `eva vessel status`) reports
   `configured`, `api_key_source` and `limits`. Never echo or ask for the key value
   in chat; point the user to the setting or `MARINETRAFFIC_API_KEY`.
2. **Look up one vessel.** Pass the name, 7-digit IMO or 9-digit MMSI to
   `vessel_lookup`. Auto mode detects labels (`IMO 9241061`, `MMSI 310627000`),
   7-digit IMO and 9-digit MMSI; anything else is a name (≥ 3 characters).
   Name searches return active vessels, up to 100 matches, exact matches first.
3. **Mind the call cost.** With `include_position: true` the tool makes one
   `shipsearch` call plus one `exportvessel` call per returned vessel (1 + N).
   Use a small `limit`, or `include_position: false` / `--no-position` when only
   identity is needed.
4. **Read the envelope.** `count` is rows returned; `matched` is the search (or
   positioned-vessel) count before `limit`; `truncated` says more existed. Each
   vessel is normalized: `mmsi`, `imo`, `name`, `flag`, `country`, `type`,
   `ship_id`, `callsign`, `lat`, `lon`, `speed` (knots, converted from
   MarineTraffic's knots × 10), `course`, `heading`, `destination`, `eta`,
   `nav_status`, `last_seen` (UTC string), `position_source` (`TER`/`SAT`/`ROAM`),
   `marinetraffic_url`; `vessel_nearby` adds `distance_km` from the centre.
5. **Area queries.** Give either all four bbox bounds (`lamin < lamax`,
   `lomin < lomax`, no antimeridian crossing) or `lat`+`lon` with optional
   `radius_km`. A radius is turned into a bounding box (box, not circle) before
   the request. Results are sorted nearest first and capped at `limit`; rows with
   no usable position are skipped and counted in `notes`.
6. **Report honestly.** Always quote `last_seen` and say the data is AIS-derived
   and may be stale or incomplete. If `lat`/`lon` are null, say no recent position
   was returned within the timespan rather than guessing. If `found: false` or no
   vessels came back, say "nothing matched / no positions returned", not "the
   vessel is not there". Surface errors with their `reason` (`missing_api_key`,
   `invalid_arguments`, `auth`, `forbidden`, `rate_limited`, `http_error`,
   `network_error`, `provider_error`); never invent positions.

## Settings and Keys

| Setting | Default | Notes |
|---|---|---|
| `marinetraffic_api_key` | `""` | 40-char hex key from a paid Kpler/MarineTraffic plan. Empty → `MARINETRAFFIC_API_KEY` env or profile secret. Never logged, echoed or returned. |
| `request_timeout_seconds` | `15` | Per-request timeout, clamped 5–60. |
| `max_limit` | `25` | Upper bound on results and per-name position lookups, clamped 1–50. |

`vessel_status` exposes only `api_key_source` (`settings.marinetraffic_api_key`,
`env:MARINETRAFFIC_API_KEY`, `secrets:MARINETRAFFIC_API_KEY` or null). Errors
redact the key; the key is placed in the URL path only because MarineTraffic
requires it there.

## Endpoints and Verification

Checked against the published **MarineTraffic AIS Data API Reference**
(OpenAPI 3.0.2, &lt;https://servicedocs.marinetraffic.com/>) on **2027-01-02**:

- Search: `GET /api/shipsearch/{api_key}?shipname=…|mmsi=…|imo=…&protocol=jsono`
  ("Search Vessel"; name search: first 100 active matches, exact first).
- Position: `GET /api/exportvessel/{api_key}?v=6&shipid=…&protocol=jsono`
  (AIS API "Single Vessel Positions"; `mmsi`/`imo` accepted instead of `shipid`).
- Area: `GET /api/exportvessels/{api_key}?v=8&MINLAT=…&MAXLAT=…&MINLON=…&MAXLON=…&
  msgtype=extended&protocol=jsono` (legacy "Vessel Positions in a Dynamic Bounding
  Box"; the spec notes a newer Kpler endpoint requiring CSM access).

What is verified vs not:

- Endpoint paths, query parameters and response field names come from the current
  OpenAPI spec and its examples; unauthenticated invalid-key probes return HTTP
  401 `{"errors":[{"code":"10","detail":"SERVICE KEY NOT FOUND"}]}`.
- **No authenticated live success response was observed** in this environment (no
  valid key); offline tests are fixture-based against the spec shapes. If a live
  call behaves differently, report the provider error instead of working around it.
- Not implemented: global `/exportvessels` v9 dump, custom-area endpoint (needs a
  preconfigured area), port-name queries (port calls require a MarineTraffic port
  id; no port-name lookup endpoint is documented).

## Coverage Caveats (AIS Gaps, Paid API)

- **Paid API, plan limits.** MarineTraffic AIS API is a paid commercial service.
  Call frequency is contract-specific, with a hard technical cap of 100 total
  requests/minute per key. Don't poll in tight loops; prefer small `limit`s and
  cache what you report.
- **AIS is not complete.** Terrestrial and satellite receiver coverage is uneven;
  remote/ocean areas, low-power transponders and some fleets are thinly covered.
  Positions can be stale (check `last_seen`), missing, or wrong; MMSI/IMO can be
  shared or misreported. An empty result never proves a vessel is absent.
- **Speed/course quirks.** `speed` is converted from knots × 10; base stations
  report 0 speed/course; heading `-1`/`511` means unavailable (normalized to null).
  `destination` is crew-entered and often stale or generic.
- **Radius is a bounding box.** `vessel_nearby` with `radius_km` queries a box
  around the point and measures `distance_km` from the centre; it is not a true
  circle and rejects antimeridian/polar cases. For exact regions pass a bbox.
- **Legacy area endpoint.** The bbox query uses a documented legacy service; plan
  entitlements or a future retirement can make it fail — surface the error.
- **No scraping, no fallback.** Only the documented MarineTraffic API is called;
  no website scraping, no other AIS provider, no subprocesses, no telemetry.
- **Not for safety or operations.** Nothing here is for navigation,
  search-and-rescue, safety, dispatch, insurance or legal decisions.

## Pitfalls

- **Don't echo keys.** `vessel_status` output and errors are key-free; keep it that
  way in replies and logs.
- **No key on a Seaway/Welland Canal question → use the official queue.**
  SLSMC's order of turn (`seaway-greatlakes.com/vessel-transit/order-of-turn`)
  lists live transits with ATA/ETA per lock, and the `seaway-bridges` skill
  covers bridge lifts; public AIS mirrors (FreighterLog live Seaway schedule,
  BoatNerd passage log) add positions. Attribute mirrors, quote timestamps,
  and never call AIS dots official lock records (see `seaway-bridges`).
- **Name searches can return many matches and cost calls.** Exact matches come
  first; inspect `name`/`mmsi`/`imo` before attributing a position. Use IMO/MMSI
  when the user knows it.
- **Numeric query with the wrong digit count** (8 digits, or 7 digits with
  `kind=mmsi`) is rejected with `invalid_arguments`; ask for IMO (7) or MMSI (9)
  or search by name.
- **`timespan_minutes` too small** returns nothing for slow or sparsely covered
  vessels; raise it (max 2880 = 48 h) before concluding there is no position.
- **`truncated: true`** means more vessels/matches existed than `limit`: report
  "nearest N of M" (or "first N of M") rather than implying that is everything.

## Verification

- `vessel_status` returns `configured: false` and no key when none is set; with a
  key it reports the source (`settings.marinetraffic_api_key`,
  `env:MARINETRAFFIC_API_KEY`, `secrets:MARINETRAFFIC_API_KEY`) and never the key.
- `eva vessel status --json` works without a key; `eva vessel lookup` and
  `eva vessel nearby` exit 1 with `✗ …` when the key is missing.
- `vessel_lookup` output names the query kind/value, `count`/`matched`/`truncated`
  and `last_seen` per vessel; `vessel_nearby` includes `distance_km` sorted
  nearest first.
- Offline test suite:

  ```bash
  cd /srv/eva-agent
  timeout 300 uv run --with pytest --no-project python -m pytest \
    /srv/eva-market/plugins/vessel-watch/tests -q
  ```
