---
title: "Charge Map Ops — Find EV charging stations with OpenChargeMap"
sidebar_label: "Charge Map Ops"
description: "Find EV charging stations with OpenChargeMap"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Charge Map Ops

Find EV charging stations with OpenChargeMap.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/charge-map-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `ev-charging`, `electric-vehicle`, `charging-stations`, `openchargemap`, `maps`, `research` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Charge Map Ops

EV charging station lookup through the `charge-map` plugin (OpenChargeMap API v3,
https://api.openchargemap.io/v3). General geocoding and routing stay in `maps`; trip
planning stays in `trip-planner`.

## When to Use

- "Where can I charge my EV near ...?" — geocode the place with `maps` first, then call
  `charge_nearby` with latitude/longitude.
- Find chargers within a radius (default 25 km, max 100 km), optionally filtered by
  connector: OCM connection type code(s) such as `25` or `25,33`, or a name substring
  such as `Type 2`, `CCS` or `CHAdeMO`.
- Look up one OpenChargeMap POI by its numeric OCM id (e.g. from a `source_url`).
- Check whether the plugin has an API key configured before promising a lookup
  (`charge_status`).

Not for real-time occupancy, reservations, live pricing or payment. Confirm with the
operator's app or website.

## Tools (`eva charge …`)

- `charge_status` — key configured and source (`settings`/`env`/`none`), endpoint,
  timeout/max_results settings, limits and notes. Never returns the key.
- `charge_nearby` — `latitude`, `longitude` (required, decimal degrees), `radius_km`
  (0.1-100, default 25), `connector` (optional type code(s) or name substring), `limit`
  (1-25, default 25, also capped by `max_results`). Returns `stations`:
  `{id, name, operator, operator_id, address, lat, lon, distance_km, connections:
  [{type, type_id, power_kw, voltage, amps, quantity}], usage_cost, status, status_id,
  last_verified, last_status_update, number_of_points, data_provider, data_provider_id,
  data_provider_license, source_url}`, plus `count`, `returned_by_api`, `filtered_out`, `query`, `fetched_at`,
  `attribution`, `note`. An empty list is a normal result, not an error.
- `charge_detail` — `id` (positive OCM POI id). Returns `station` with expanded names
  (operator, connection types, status), `fetched_at`, `attribution`, `note`.

CLI: `eva charge status|nearby|detail` (all support `--json`; `nearby` needs `--lat` and
`--lon`, optional `--radius-km`, `--connector`, `--limit`; `detail` needs `--id`). Errors
exit 1 with `✗ …`. Results are live per call; no cache, no polling.

## API Key, Terms and Attribution

- **A free OpenChargeMap API key is required.** Live probe 2027-01-02: keyless requests
  returned HTTP 403 ("You must specify an API key using the key query parameter or
  x-api-key header."), and an invalid key returned HTTP 403 ("Invalid API key."). Older
  keyless low-volume examples no longer work.
- Get a key: https://openchargemap.org/profile/applications. Configure
  `plugins.entries.charge-map.settings.openchargemap_api_key` or export
  `OPENCHARGEMAP_API_KEY` (setting wins). The key is sent only to `api.openchargemap.io`
  as the `key` query parameter and is never echoed in results/errors. If `charge_status`
  says `key_configured: false`, ask the user for the key; do not invent one.
- Fair usage: OCM asks callers not to repeat duplicate queries, to throttle/debounce and
  to host a mirror for high volume. Do not loop or bulk-poll; call only for the user's
  actual request.
- **Licence/attribution (verified at https://openchargemap.org/about/terms):**
  user-contributed OCM data is CC BY 4.0; imported Data Provider data keeps the
  provider's own licence (mixed, some share-alike or non-commercial). Terms require
  visible Data Provider attribution (including licence terms) to end users. Every
  result carries an `attribution` string and each station a `source_url`
  (`https://openchargemap.org/site/poi/details/<id>`) where the provider and licence
  are listed; include the attribution and source link when presenting results. The
  plugin does not expose OCM's `opendata=true` filter, so treat data as mixed-licence.

## Availability Gaps

- OpenChargeMap is crowd-sourced: coverage is uneven, records can be stale, duplicated
  or wrong, and `last_verified`/`status` only reflect contributor activity.
- No real-time occupancy, live pricing, reservation or payment data. Always tell the
  user to confirm availability, price, access and connector condition in the operator's
  app or website before driving there.
- Default nearby queries use OCM compact mode: `operator` may be null with `operator_id`
  set, and connection `type` may fall back to `OCM connection type <id>`. Use
  `charge_detail` for expanded names.
- Connector name filters switch to non-compact records and filter client-side over up
  to `limit` API results, so a filtered search can return fewer hits; widen the radius
  or drop the filter if nothing matches. Numeric codes are filtered server-side
  (`connectiontypeid`).
- `charge_detail` uses the documented `/v3/poi/?chargepointid=<id>` filter; the current
  v3.1 OpenAPI spec has no `/v3/poi/{id}` path. Endpoints and the key requirement were
  verified live; authenticated response shapes were checked against the published
  OpenAPI schema only (no key was available for a live authenticated call).
- No exact personal data (contact email/phone) is normalized into results.

## Verify

- `eva charge status --json` — key configured/source, endpoint, limits, notes.
- `eva charge nearby --lat 45.0 --lon -75.0 --radius-km 25 --json` — nearby stations
  (requires `openchargemap_api_key` or `OPENCHARGEMAP_API_KEY`).
- `eva charge nearby --lat 45.0 --lon -75.0 --connector 25 --limit 5 --json` — server-side
  connector code filter; `--connector 'Type 2'` tests name filtering.
- `eva charge detail --id <OCM_ID> --json` — expanded single POI.
- Offline tests:
  `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/charge-map/tests -q`
