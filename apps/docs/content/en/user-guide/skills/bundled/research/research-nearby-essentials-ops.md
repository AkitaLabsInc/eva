---
title: "Nearby Essentials Ops — Find nearby hospitals, pharmacies, AEDs and essentials via OpenStreetMap Overpass"
sidebar_label: "Nearby Essentials Ops"
description: "Find nearby hospitals, pharmacies, AEDs and essentials via OpenStreetMap Overpass"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Nearby Essentials Ops

Find nearby hospitals, pharmacies, AEDs and essentials via OpenStreetMap Overpass.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/nearby-essentials-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `nearby`, `openstreetmap`, `overpass`, `emergency`, `accessibility`, `travel`, `research` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`charge-map-ops`](../../bundled/research/research-charge-map-ops.md), [`disaster-desk-ops`](../../bundled/research/research-disaster-desk-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Nearby Essentials Ops

Nearby public-infrastructure lookup through the `nearby-essentials` plugin
(OpenStreetMap Overpass API, keyless). Answers "what hospital / pharmacy / AED /
public toilet / drinking water / playground / charger is near here?" for any
lat/lon worldwide, including places where commercial map coverage is thin.

## When to Use

- Travel and unfamiliar neighbourhoods: nearest hospital, clinic, pharmacy,
  public toilets, drinking water, playground, shelter or bicycle repair station.
- Caribbean and other coverage-gap destinations: find mapped infrastructure and
  be explicit where OSM coverage is sparse; zero results does not mean none exist.
- Emergency-adjacent lookups: locate a nearby AED (`aed`) or hospital, but **call
  local emergency numbers first** — this plugin is not an emergency service and
  cannot confirm an AED is present, accessible or working.
- Accessibility and trip planning: check `wheelchair` tags, addresses, phone and
  opening hours before heading out (verify by phone or official site).
- EV charging and micromobility: `charging_station`, `bicycle_repair`.

Not for: live occupancy, reservation, dispatch, turn-by-turn navigation, or
geocoding a place name (use `maps` to get lat/lon first). Not for emergencies:
call local emergency services.

## Tools (`eva nearby …`)

All three tools live on the `nearby-essentials` toolset. Keyless; stdlib `urllib`
only; requests go to `overpass-api.de` (and, only on primary failure, the
`overpass.kumi.systems` mirror) over HTTPS.

### `nearby_status`

No arguments, no network. Returns endpoints, policy/rate-limit notes, timeout,
radius/limit bounds, category list and attribution:
`{ok, plugin, version, keyless, sources: {primary, fallback}, policy, categories,
category_count, timeout_seconds, attribution, caveats, notes}`.

### `nearby_categories`

No arguments, no network. Returns
`{ok, count, categories: [{id, label, osm_tags, note}], attribution, caveats,
notes}` for the 12 supported categories:

| id | OSM tag | notes |
| --- | --- | --- |
| `hospital` | `amenity=hospital` | hospital campuses; urgent-care clinics may be `clinic` |
| `clinic` | `amenity=clinic` | doctors' offices may instead be `amenity=doctors` |
| `pharmacy` | `amenity=pharmacy` | community pharmacies |
| `aed` | `emergency=defibrillator` | verified OSM tag; `emergency=aed` had 0 uses on Taginfo 2027-01-02 |
| `fire_station` | `amenity=fire_station` | |
| `police` | `amenity=police` | |
| `toilets` | `amenity=toilets` | access/fee details vary |
| `drinking_water` | `amenity=drinking_water` | |
| `playground` | `leisure=playground` | |
| `charging_station` | `amenity=charging_station` | no live occupancy/power guarantee |
| `shelter` | `amenity=shelter` | bus/weather shelters etc.; check tags/description |
| `bicycle_repair` | `amenity=bicycle_repair_station` | public repair stands |

### `nearby_search`

Arguments:

- `lat` (−90..90) and `lon` (−180..180) — required, validated numeric degrees.
- `category` — required, one id from the table above (single category; invalid
  values return `ToolError` with `reason: "invalid_category"`).
- `radius_m` — 100..5000, default from `default_radius_m` setting (700).
- `limit` — 1..50, default from `default_limit` setting (20).

The Overpass QL query is built only from validated numbers and the allowlisted
tag filter — no caller-supplied names or URLs. It asks Overpass for at most 50
candidates (`out center 50`), sorts by Haversine distance and trims to `limit`.
Returns:

```json
{
  "ok": true,
  "query": {"lat": 43.6532, "lon": -79.3832, "category": "pharmacy", "radius_m": 500, "limit": 20},
  "count": 9,
  "candidates": 9,
  "results": [
    {
      "osm_type": "node",
      "osm_id": 1907371546,
      "name": "Shoppers Drug Mart",
      "category": "pharmacy",
      "lat": 43.6549,
      "lon": -79.3805,
      "address_short": "Toronto",
      "phone": null,
      "opening_hours": null,
      "wheelchair": null,
      "website": null,
      "osm_url": "https://www.openstreetmap.org/node/1907371546",
      "distance_m": 268.5
    }
  ],
  "endpoint": "https://overpass-api.de/api/interpreter",
  "fallback_used": false,
  "http_attempts": 1,
  "attribution": "© OpenStreetMap contributors · ODbL 1.0 · https://www.openstreetmap.org/copyright",
  "caveats": ["..."],
  "note": "..."
}
```

- Ways and relations use their Overpass `center` point; elements without
  coordinates are skipped. `name` falls back to `brand` then `operator`; an
  unnamed result is still valid.
- `address_short` joins `addr:housenumber` + `addr:street` (or `addr:full`),
  `addr:city`, `addr:postcode`. `website` is kept only for `http(s)` URLs.
- `distance_m` is great-circle (Haversine) metres from the query point, rounded
  to 0.1 m. Empty results are normal (`count: 0`), not an error.
- Errors return `ToolError` with `reason`: `invalid_args`, `invalid_category`,
  `network`, `rate_limited` (HTTP 429), `busy` (HTTP 5xx, including 504),
  `bad_request`, `upstream_error`, `too_large` or `bad_upstream_response`.

## Overpass Usage Policy and Caveats

- **Shared community service, no keyless quota.** Follow the Overpass usage
  policy: keep radii small (500–1500 m for walkable searches), one query at a
  time, no polling, loops or bulk harvesting, and cache/reuse results. Do not
  hammer the endpoint on retries.
- Each search makes at most **2 HTTP requests**: primary
  `POST https://overpass-api.de/api/interpreter` (form field `data=<QL>`) plus
  one attempt to `https://overpass.kumi.systems/api/interpreter` only if the
  primary fails (network, timeout, 429 or 5xx). `nearby_status` reports whether
  the fallback is enabled (`use_mirror_fallback`, default true).
- Defaults: User-Agent `Eva Nearby Essentials/0.1`; QL timeout 25 s; HTTP
  timeout 25 s (`request_timeout_seconds`, 5–60); 8 MiB response cap.
- On HTTP 429 or 504, wait and retry later with a smaller radius or fewer calls;
  do not immediately repeat the same query.
- Live probe 2027-01-02: primary returned HTTP 200 for a 500 m pharmacy query
  around Toronto (43.6532, −79.3832), 9 elements. The kumi.systems mirror
  returned HTTP 504 "server is probably too busy" at probe time, so treat it as a
  best-effort fallback, not a guaranteed second path.

## Attribution (ODbL)

- Data is **© OpenStreetMap contributors**, available under the **Open Database
  License (ODbL) 1.0** — https://www.openstreetmap.org/copyright. Attribute
  OpenStreetMap and contributors whenever presenting results, and note that
  derived databases must be shared alike (ODbL). Do not imply OpenStreetMap
  endorses the user's use.
- Every `nearby_search` result carries `attribution` and each place has an
  `osm_url`; include the attribution and link when answering.
- Plugin code is MIT.

## Data Quality, Gaps and Safety

- OSM is crowd-sourced: coverage varies widely by neighbourhood and country,
  especially in the Caribbean, rural areas and recent developments. A missing
  result is not evidence that no hospital/pharmacy/AED exists; try a larger
  radius (up to 5000 m), a related category (`clinic` vs `hospital`) or an
  official directory.
- `phone`, `opening_hours`, `wheelchair` and `website` may be missing or stale;
  always confirm before travelling, especially for hours and accessibility.
- An `aed` result means OSM has a defibrillator tagged there — not that it is
  accessible right now, maintained or working. In an emergency, call local
  emergency services immediately and follow dispatcher instructions.
- Dense areas or large radii can have more than 50 matches; only the 50
  candidates returned by Overpass are ranked, so some nearby places may be
  omitted. Narrow the radius for completeness.
- Overpass data reflects the last map update (`osm3s.timestamp_osm_base` in raw
  responses), not live status; charging stations can be broken/occupied and
  shelters may be closed.

## Verify

```bash
eva nearby status --json
eva nearby categories --json
eva nearby search --lat 43.6532 --lon -79.3832 --category pharmacy --radius-m 500 --limit 5 --json
eva nearby search --lat 43.6532 --lon -79.3832 --category aed --radius-m 500 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/nearby-essentials/tests -q
```

Live probe 2027-01-02: search around Toronto returned 9 pharmacies within 500 m
in ~0.6 s; `aed` category maps to `emergency=defibrillator` (Taginfo count
~183,701; `emergency=aed` count 0).
