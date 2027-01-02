---
title: "Safety Feed Ops — Verified open-data public-safety incident feeds: Seattle Fire 911 dispatch and SFPD incident reports"
sidebar_label: "Safety Feed Ops"
description: "Verified open-data public-safety incident feeds: Seattle Fire 911 dispatch and SFPD incident reports"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Safety Feed Ops

Verified open-data public-safety incident feeds: Seattle Fire 911 dispatch and SFPD incident reports.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/safety-feed-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `safety`, `911`, `incidents`, `open-data`, `seattle`, `san-francisco`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`civic-311-ops`](../../bundled/research/research-civic-311-ops.md), [`transit`](../../bundled/productivity/productivity-transit.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Safety Feed Ops

Public-safety incident feeds from verified open city data through the `safety-feed`
plugin: Seattle Fire Department 911 dispatches and San Francisco Police Department
incident reports.

## When to Use

- "What fire/EMS calls has Seattle Fire dispatched recently?" (default last 6 hours,
  optionally filtered by dispatch type such as `fire` or `Aid Response`).
- "What police incidents were reported recently in San Francisco?" (48-hour max window;
  the SFPD feed lags, so check the reported feed freshness).
- Looking for a recent cluster of incidents of a type in one of these two cities.
- Checking which city safety datasets are supported and how fresh they are before
  promising incident data.

Not for: live dispatch or emergencies (see Ethics), other cities (only `seattle` and
`sf` are verified — do not promise Chicago, Toronto, etc.), private scanner audio,
police-blotter speculation about named people, or fire/EMS data for San Francisco
(that feed is SFPD only; Seattle is Seattle Fire only). For weather hazards use
`weather-alerts` / `hazard-watch-ops`; for 311 service requests use `civic-311-ops`.

## Ethics and Privacy (read first)

- **Not live emergency dispatch and not for emergencies — call 911.** These are
  delayed open-data publications, not a real-time lifesaving service.
- **Public open data only.** No private scanner audio, no API credentials, no
  subscription feeds.
- **No personal identification / no PII amplification.** Only the published public
  fields are returned; do not try to identify callers, victims, suspects or residents,
  and do not combine these records with other data to profile individuals. Do not use
  for surveillance or harassment.
- **Delayed and redacted.** Feeds lag, omit calls, may be revised and are incomplete.
  SFPD deliberately maps locations to nearby intersections for anonymity; treat SF
  `address` as approximate, never as an exact site or household. Seattle publishes
  addresses as provided by the city.
- Report the dataset, city, window (`since_hours`), `fetched_at` and any lag caveat
  with every claim. Never state or imply that "nothing happened" from an empty window.

## Tools (toolset `safety-feed`)

- `safety_status` — verified feed status, coverage, update cadence/lag notes, filter
  limits, timezone and ethics/disclaimer. **No network.**
- `safety_sources` — supported city datasets, endpoints, portals, aliases, field
  mappings and verification notes. **No network.**
- `safety_incidents` — live Socrata query for one verified city.
  - `city` required: `seattle` or `sf` (aliases such as `sea`, `san-francisco`,
    `sfgov` resolve; anything else returns a `ToolError` with reason `unknown_city`).
  - `since_hours` 1–48 (default 6). Clamped by the store; computed in UTC and converted
    to Pacific wall-clock time for the SoQL `$where` filter.
  - `type` optional case-insensitive substring filter on the normalized `type`:
    Seattle dispatch `type` (e.g. `fire`, `MVI`) or SF `incident_category` (e.g.
    `Assault`, `Larceny Theft`). Null/blank means no filter. Sent as a parameterized
    SoQL `contains(lower(field), '...')` literal with single quotes doubled — never
    interpolate it raw. Max 80 characters.
  - `limit` 1–25 (default 20). Fetches `min(max(limit*4, 20), 100)` rows so SF's
    multiple offense rows per `incident_number` still leave up to `limit` unique items;
    deduplicated by incident id and sliced to `limit`.

## Supported Sources (live-verified 2027-01-02)

| Key | Dataset | API endpoint | Portal |
| --- | --- | --- | --- |
| `seattle` | Seattle Real Time Fire 911 Calls (Seattle Fire Department), `kzjm-xkqj` | `https://data.seattle.gov/resource/kzjm-xkqj.json` | https://data.seattle.gov/Public-Safety/Seattle-Real-Time-Fire-911-Calls/kzjm-xkqj |
| `sf` | Police Department Incident Reports: 2018 to Present (SFPD), `wg3w-h783` | `https://data.sfgov.org/resource/wg3w-h783.json` (redirects to `data.sf.gov`) | https://data.sf.gov/Public-Safety/Police-Department-Incident-Reports-2018-to-Present/wg3w-h783 |

- **Seattle (`seattle`)**: published fields `address`, `type`, `datetime`, `latitude`,
  `longitude`, `report_location`, `incident_number`. Socrata metadata says updated
  every 5 minutes; at check time the newest dispatch was ~6 minutes old. Covers Seattle
  Fire Department fire/EMS dispatches only — not Seattle police and not every 911 call.
  `status` is `null` (the dataset has no status column).
- **San Francisco (`sf`)**: published fields include `incident_number`, `incident_id`,
  `incident_datetime`, `incident_category`, `incident_description`, `resolution`,
  `intersection`, `latitude`, `longitude`, `data_as_of`, `data_loaded_at`. Metadata lists
  daily publishing; on 2027-01-02 around 08:00 PST the newest published incident was
  `2026-12-31T23:35` local with `data_as_of` `2027-01-01T09:36:45` local — expect a lag
  of a day or more. Covers SFPD police incident reports (2018–present), not fire/EMS
  or live CAD. One `incident_number` can appear on several rows (multiple offense
  codes); the plugin keeps the first row per id. `address` is `intersection` (mapped by
  the city to a nearby intersection for anonymity) and `status` is the published
  `resolution` (e.g. `Cite or Arrest Adult`, `Open or Active`).
- Only these two datasets are verified. Do not guess endpoints for other cities; ask
  for a live verification and a code change instead.

## Normalization and Time Handling

Each incident is returned as:

```json
{"city": "seattle", "id": "F270000637", "type": "Water Job Minor",
 "address": "5320 S Wallace St", "datetime": "2027-01-02T07:48:00.000",
 "lat": 47.497833, "lon": -122.266984, "status": null,
 "source": "Seattle Fire Department Real-Time Fire 911 Dispatch",
 "source_url": "https://data.seattle.gov/resource/kzjm-xkqj.json"}
```

- Keys are always present; missing address/coordinates/status are `null` (coordinates
  fall back to GeoJSON `report_location`/`point`; invalid or out-of-range coordinates
  become `null`, never invented).
- `source_url` is the dataset API endpoint. Returned order is newest first; malformed
  rows without a parseable timestamp are counted in `skipped`; duplicates in
  `deduplicated`; rows outside the window/filter in `filtered_out`.
- **Timestamps are naive local Pacific wall-clock time** (`America/Los_Angeles`) with
  no UTC offset in either feed. Do not label them UTC or silently shift them. The
  plugin computes the cutoff from UTC now minus `since_hours` and converts it to
  Pacific wall clock for the SoQL `$where` (`datetime > 'YYYY-MM-DDTHH:MM:SS'`).
- Response includes `fetched_at` (UTC), `query` (the exact SoQL where/order/limit),
  `request_url`, `timezone`, `latest_incident_at`, `feed_latest_incident_at`,
  `feed_data_as_of`, `feed_data_loaded_at` and `feed_latest_queried`.
- **Empty window honesty**: if no rows match the window, the plugin makes one extra
  one-row query (`$limit=1`, with the same type filter if any) and reports
  `feed_latest_incident_at`, `feed_data_as_of`/`feed_data_loaded_at` and a note such as
  "No matching incidents in the last 6h window. Newest matching item in the feed
  overall: … (feed may lag)." Quote that; never turn an empty window into "all clear".
  If that follow-up fails, the main result still succeeds and the note says the
  latest-item check failed.

## Caveats

- **Coverage is narrow**: two city datasets, fire/EMS in Seattle and police reports in
  SF. No national, state or other-city coverage.
- **Lag and revisions**: Seattle is near real time (~5-minute refresh); SFPD can lag
  a day or more and is published daily. Feeds may omit calls, revise rows or be
  unavailable; upstream HTTP/network/JSON failures come back as `ToolError` (reasons
  include `http`, `rate_limited`, `network`, `bad_upstream_response`, `too_large`).
- **SFPD location anonymization**: intersections are approximate by design — do not
  describe them as exact addresses. Multiple offense rows are collapsed to one item
  per `incident_number`, so the retained `type` is one of the published offenses, not
  necessarily the only one.
- **Not official advice.** For emergencies call 911; for official records contact the
  Seattle Fire Department or SFPD. Data belongs to the City of Seattle (public domain
  per Socrata metadata) and the City and County of San Francisco (PDDL per Socrata
  metadata).

## CLI

```
eva safety status [--json]
eva safety sources [--json]
eva safety incidents --city seattle|sf [--since-hours N] [--type TEXT] [--limit N] [--json]
```

CLI errors print `✗ …` and exit 1 (e.g. missing `--city`, unknown city, upstream
failure). `status`/`sources` make no network request.

## Settings (`plugins.entries.safety-feed.settings`)

- `request_timeout_seconds` (default 15, range 1–120) — per-request timeout for Socrata
  calls. No API keys or other settings.

## Disclosure

Read-only HTTPS GET requests with stdlib `urllib`, timeout, `urlencode` and a
descriptive User-Agent to the two fixed Socrata endpoints only; tool arguments never
carry URLs. No API keys, credentials, files, cache, database, telemetry, subprocesses
or background polling. No scanner audio and no personal identification.

## Verify

- `eva safety status --json` — verified feeds, lag notes, ethics (no network).
- `eva safety sources --json` — dataset endpoints and field mappings (no network).
- `eva safety incidents --city seattle --since-hours 6 --limit 5 --json` — expect
  recent dispatch rows and the exact `$where`/`$order`/`$limit` in `query`.
- `eva safety incidents --city sf --since-hours 48 --limit 5 --json` — note
  `feed_data_as_of` and the lag caveat; a short window usually returns `count: 0` with
  `feed_latest_queried: true` and the newest published incident.
- `eva safety incidents --city seattle --type fire --since-hours 24 --json`.
- `eva safety incidents --city chicago --json` — expect `✗ … Unknown or unverified city …` exit 1.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/safety-feed/tests -q`.
