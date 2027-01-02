---
title: "Nature Desk Ops — Identify biodiversity nearby with iNaturalist"
sidebar_label: "Nature Desk Ops"
description: "Identify biodiversity nearby with iNaturalist"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Nature Desk Ops

Identify biodiversity nearby with iNaturalist.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/nature-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `nature`, `biodiversity`, `inaturalist`, `citizen-science`, `wildlife`, `research` |
| Related skills | [`wiki-desk-ops`](../../bundled/research/research-wiki-desk-ops.md), [`scholar-desk-ops`](../../bundled/research/research-scholar-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Nature Desk Ops

Keyless biodiversity observations, taxa and observation detail through the
`nature-desk` plugin and the iNaturalist public API v1. Use it to see what has
been observed near a point, resolve a taxon name to an iNaturalist taxon, or
read one observation's detail and photos.

## When to Use

- "What birds/plants/insects have been seen near &lt;place> recently?" — resolve
  the place to lat/lon first (`maps`), then `nature_nearby`.
- "What is the scientific name / taxon id for &lt;common name>?" — `nature_taxon`.
- "Show me details/photos for iNaturalist observation &lt;id>" — `nature_observation`.
- Checking whether a species has observations nearby, or gathering a short
  recent-sightings list for a walk, trip or local survey.

Not for: official species-at-risk lists, biosecurity or invasive-species
determinations, emergency/navigation use, or authoritative identification.
iNaturalist is citizen science, not an official survey; verify with local
experts, field guides or official authorities.

## Tools (toolset `nature-desk`)

All tools are keyless; `nature_status` makes no network request.

### `nature_status`

No arguments. Returns `{ok, plugin, version, keyless, verified_on, sources,
coverage, limits, settings, timeout_seconds, user_agent, attribution, licence,
caveats, notes}`. Use it to confirm endpoints, radius/limit caps, licence
notes and caveats without calling the API.

### `nature_nearby`

Arguments:
- `lat` (-90..90), `lon` (-180..180) — required.
- `radius_km` — 0.1–50, default 5. iNaturalist's `radius` parameter is in
  **kilometres** (confirmed in the live Swagger spec).
- `taxon_name` — optional scientific or common name filter, e.g.
  `Cardinalis cardinalis` or `monarch`.
- `quality` — `research` (default), `casual`, `needs_id`, or `all`. `all`
  omits the upstream `quality_grade` filter; never send `quality_grade=all`
  upstream (verified: it returns zero results).
- `limit` — 1–25, default from `default_nearby_limit` (15).

Returns `{ok, plugin, lat, lon, radius_km, taxon_name, quality, limit, count,
total_results, results, source, verified_on, attribution, caveats}`. Each
result:

```json
{
  "id": 423097529,
  "observed_on": "2027-01-01",
  "common_name": "Mallard",
  "scientific_name": "Anas platyrhynchos",
  "iconic_taxon": "Aves",
  "place_guess": "South Riverdale, Toronto, ON, Canada",
  "lat": 43.6338623072,
  "lon": -79.3281924651,
  "user": "stef_osteoglossidae",
  "url": "https://www.inaturalist.org/observations/423097529",
  "photo_url": "https://static.inaturalist.org/photos/780419964/medium.jpg",
  "quality_grade": "research",
  "licence": null,
  "obscured": false
}
```

- `common_name` is `taxon.preferred_common_name`; `scientific_name` is
  `taxon.name`. Common names vary by locale.
- `photo_url` is the first photo upgraded from `square` to `medium` (max
  500 px) by replacing only the size qualifier; non-HTTPS/missing photos are
  null.
- `licence` is the observation's upstream `license_code` (`cc-by`, `cc-by-nc`,
  `cc0`, …) or `null` when no licence was chosen (all rights reserved).
- `obscured: true` means coordinates were obscured for a sensitive taxon.

### `nature_taxon`

Arguments: `query` (taxon name or exact numeric taxon id, 1–256 chars);
optional `limit` (1–20, default from `default_taxon_limit`, 10).

Returns `{ok, plugin, query, limit, count, total_results, results, source,
verified_on, attribution, notes}`. Each result is `{id, name, common_name,
rank, observations_count, iconic_taxon, url}` with
`url = https://www.inaturalist.org/taxa/{id}`. Upstream matches names starting
with the query (or an exact numeric id), ranked by `observations_count`.

### `nature_observation`

Arguments: `id` (positive integer observation id).

Returns normalized detail `{id, species_guess, taxon, observed_on, place_guess,
description_short, description_truncated, photos, url, licence, quality_grade,
lat, lon, user, obscured, source, verified_on}`. `taxon` is `{id, name,
common_name, rank, iconic_taxon}` or null. `description_short` strips HTML and
is capped at 1000 chars; `photos` is a list of `{url, licence, attribution}`
(medium HTTPS URLs). Unknown ids return `ToolError` `reason: "not_found"`
(upstream answers HTTP 200 with an empty `results` list).

Errors across tools: `invalid_coordinate`, `invalid_radius`, `invalid_quality`,
`invalid_taxon`, `invalid_query`, `invalid_limit`, `invalid_id`, `rate_limit`
(HTTP 429), `network`, `http`, `not_found`, `too_large`,
`bad_upstream_response`.

## CLI

```text
eva nature status [--json]
eva nature nearby LAT LON [--radius-km N] [--taxon NAME] [--quality research|casual|needs_id|all] [--limit N] [--json]
eva nature taxon QUERY [--limit N] [--json]
eva nature observation ID [--json]
```

CLI failures exit `1` with `✗ …`; success exits `0`. `eva nature` prints usage.
Static inspection of the Eva CLI inventory found no conflicting `nature`
command; if one ever appears, the root can fall back to `nature-desk`.

## Citizen-Science and Licence Caveats

- **IDs can be wrong or tentative.** Observations are public submissions and
  identifications are community consensus. `species_guess` is the observer's
  guess, not an ID. `needs_id` records are explicitly unresolved; even
  `research` grade is a community quality signal, not proof. Treat species-level
  IDs as provisional unless independently verified.
- **Licences vary per observation and per photo.** Each observer selects an
  observation licence (CC0, CC BY, CC BY-NC, etc.) or none; `licence: null`
  means **no open licence (all rights reserved)**. Each photo has its own
  `licence` and `attribution`; photos on `inaturalist-open-data` are
  open-licensed, photos on `static.inaturalist.org` are not. **Never claim all
  iNaturalist data is openly licensed** — check each record's `licence` and
  photo `licence` before reuse, and preserve attribution.
- **Locations may be obscured.** Sensitive taxa can have `obscured: true` and
  reduced coordinate precision; `place_guess` is free text.
- **Coverage is uneven.** Observation density varies by place, season,
  observer effort and taxon; absence of records is not absence of the species.
- **Rate limits.** iNaturalist throttles at 100 req/min and asks callers to
  keep ≤60/min and &lt;10,000/day. Each tool call makes one request; back off on
  HTTP 429 (`rate_limit`).

## Live-Verified Endpoints (2027-01-02)

Docs: https://api.inaturalist.org/v1/docs/ (Swagger at `/v1/swagger.json`).

- `GET https://api.inaturalist.org/v1/observations?lat=&lng=&radius=&per_page=&order_by=observed_on&taxon_name=&quality_grade=`
  returned `{total_results, page, per_page, results}` with `id`, `observed_on`,
  `species_guess`, `place_guess`, `location` (`"lat,lon"`), `geojson`,
  `quality_grade`, `obscured`, `license_code`, `photos[]` (`url`,
  `license_code`, `attribution`) and `taxon{id, name,
  preferred_common_name, iconic_taxon_name, rank}`. `radius` is kilometres.
  `quality_grade` allows `research|casual|needs_id`; omitting it returns all
  grades; `quality_grade=all` returned zero results.
- `GET https://api.inaturalist.org/v1/observations/{id}` returns the same
  wrapper; unknown id → HTTP 200 `results: []`; non-numeric id → HTTP 422.
- `GET https://api.inaturalist.org/v1/taxa?q=&per_page=` returned
  `{total_results, page, per_page, results}`; `/v1/taxa/{id}` also works.
- `GET https://api.inaturalist.org/v1/places?q=` is **404** (`Cannot GET
  /v1/places`); `/v1/places/autocomplete?q=` works keyless (listed in status,
  not exposed as a tool).
- Photo size variants (`square`, `thumb`, `small`, `medium`, `large`,
  `original`) were verified reachable by replacing only the size qualifier;
  `medium.jpg` returned HTTP 200.

## Verify

```bash
eva nature status --json
eva nature nearby 43.6532 -79.3832 --radius-km 5 --limit 5 --json
eva nature nearby 43.6532 -79.3832 --taxon "Cardinalis cardinalis" --quality research --json
eva nature taxon "northern cardinal" --limit 5 --json
eva nature observation 423202590 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv \
  uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 \
  python -m pytest /srv/eva-market/plugins/nature-desk/tests -q
```

Attribution: iNaturalist — https://www.inaturalist.org (observations and photos
© their contributors; licences vary per record).
