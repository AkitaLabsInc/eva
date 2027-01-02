---
title: "Maps Dispatch Ops — Geocode places and route drives with Mapbox"
sidebar_label: "Maps Dispatch Ops"
description: "Geocode places and route drives with Mapbox"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Maps Dispatch Ops

Geocode places and route drives with Mapbox.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/maps-dispatch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `maps`, `mapbox`, `geocoding`, `directions`, `routing`, `distance`, `travel` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`traffic`](../../bundled/productivity/productivity-traffic.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Maps Dispatch Ops

Mapbox-backed geocoding and driving directions through the `maps-dispatch` plugin
(toolset `maps-dispatch`: `maps_status`, `maps_geocode`, `maps_route`; CLI
`eva maps-dispatch …`). Use it when you need a Mapbox result or the user has a Mapbox
token; the keyless `maps` skill (OpenStreetMap/Nominatim/OSRM) remains the default for
general POI search, turn-by-turn steps and timezones.

## When to Use

- Turn an address or place name into coordinates (`maps_geocode`) and show the
  normalized name/address with lat/lon.
- Get driving distance and estimated duration between two places or `lat,lon` points
  (`maps_route`), e.g. for a trip day, dispatch decision or arrival-time estimate.
- Check whether the Mapbox token is configured (`maps_status`).
- Skip this skill if no Mapbox token is available and OSRM/OSM results are acceptable —
  use the `maps` skill instead.

## Prerequisites

- Plugin `maps-dispatch` installed and enabled.
- A Mapbox access token with geocoding and directions scopes, set as `mapbox_token`
  (plugin setting) or `MAPBOX_TOKEN` / `MAPBOX_ACCESS_TOKEN` (environment / profile
  `.env`). A missing token returns `missing_token`.

## Quick Reference

| Need | Tool | Arguments |
|---|---|---|
| Configuration status | `maps_status` | none; reports `token_source`, never the token |
| Geocode a place | `maps_geocode` | `query` (required), `limit` 1–10 (default 5) |
| Drive distance/time | `maps_route` | `origin`, `destination` — each `lat,lon` or place name |

Returns:

- `maps_geocode`: `{ok, query, count, places, provider}` where each place is
  `{id, name, full_name, address, lat, lon, place_type, relevance}`.
- `maps_route`: `{ok, profile: "driving", origin, destination, distance_km,
  duration_min, distance_m, duration_s, geometry: null, provider}`. Endpoints are
  `{input, name, lat, lon, resolved}` plus `place_id`/`place_type` when geocoded.

CLI: `eva maps-dispatch status [--json]`,
`eva maps-dispatch geocode QUERY [--limit N] [--json]`,
`eva maps-dispatch route ORIGIN DESTINATION [--json]`.

## Procedure

1. **Check status.** Run `maps_status`; if `configured` is false, tell the user to set
   `mapbox_token` or `MAPBOX_TOKEN` — do not invent coordinates.
2. **Resolve places carefully.** Pass `'lat,lon'` with **latitude first** when you
   already have coordinates (e.g. `43.6532,-79.3832`). Otherwise pass the fullest
   address/place name you have (city, region, country) to reduce ambiguity.
3. **Inspect resolved endpoints.** For `maps_route` with place names, read
   `origin.name` / `destination.name` and `place_id`; if they are not the intended
   place, refine the name instead of trusting the top match. A no-match returns
   `place_not_found` naming the endpoint; out-of-range coordinates return
   `invalid_coordinates`.
4. **Read the result.** Report `distance_km` and `duration_min` (rounded from metres and
   seconds) with the resolved endpoints. `geometry` is `null` because the directions
   request uses `overview=false`. Driving profile only, no live traffic.
5. **Present provenance and caveats.** Mapbox results require Mapbox attribution and
   are subject to Mapbox terms; distances/times are estimates and can differ from
   real-world traffic, closures or parking. Confirm endpoints before travel decisions.
6. **Handle errors honestly.** `missing_token`, `auth`, `rate_limited`, `no_route`,
   `place_not_found`, `invalid_coordinates`, `invalid_argument`, `invalid_limit`,
   `http_error`, `network_error` and `invalid_response` are returned as tool errors;
   pass the reason to the user rather than guessing a route.

## Keys, Privacy and Terms

- Token order: plugin setting `mapbox_token` → `MAPBOX_TOKEN` → `MAPBOX_ACCESS_TOKEN`
  → profile declared secret. The token is never logged, returned by status or echoed
  in errors; provider messages are sanitised.
- Query text, coordinates and token go to `api.mapbox.com` only when a tool is called.
- Review Mapbox terms of service, rate/quota limits and required attribution before
  publishing or embedding results. Tokens restricted by URL may reject server-side
  calls.

## Pitfalls

- **Coordinate order**: the tool takes `lat,lon`, but Mapbox's API path uses
  `lon,lat`; the plugin converts. Never pass `lon,lat`.
- **Comma place names**: `"Toronto, ON"` is treated as a place name (the coordinate
  parser only accepts two numbers), which is correct; `"95,10"` is rejected as
  out-of-range rather than geocoded.
- **Top-1 geocoding**: place-name routes use only the first Mapbox match. Ambiguous
  names (Springfield, London) need qualifiers or explicit coordinates.
- **No geometry**: don't promise GeoJSON/turn-by-turn steps from `maps_route`; use the
  `maps` skill (`directions`) if steps are needed.
- **CLI name**: it is `eva maps-dispatch`, not `eva maps`.

## Verification

- `eva maps-dispatch status --json` shows `configured: true` and the expected
  `token_source` (no token value).
- `eva maps-dispatch geocode "Toronto City Hall" --json` returns places with lat around
  43.65 and lon around -79.38.
- `eva maps-dispatch route "43.6532,-79.3832" "45.5017,-73.5673" --json` returns
  `distance_km`, `duration_min` and a `geometry` of `null`.
- Offline tests:

  ```bash
  cd /srv/eva-agent
  timeout 300 uv run --with pytest --no-project python -m pytest \
    /srv/eva-market/plugins/maps-dispatch/tests -q
  ```
