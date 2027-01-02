---
title: "Rail Desk Ops — Rail and transit alerts, TfL arrivals, MTA alerts and Amtraker trains"
sidebar_label: "Rail Desk Ops"
description: "Rail and transit alerts, TfL arrivals, MTA alerts and Amtraker trains"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Rail Desk Ops

Rail and transit alerts, TfL arrivals, MTA alerts and Amtraker trains.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/rail-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Rail`, `Transit`, `TfL`, `London`, `MTA`, `New York`, `Amtrak`, `Amtraker`, `Research` |
| Related skills | [`transit`](../../bundled/productivity/productivity-transit.md), [`traffic`](../../bundled/productivity/productivity-traffic.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Rail Desk Ops

Check rail and transit service through the `rail-desk` plugin: TfL Unified API for
London line alerts and stop arrivals, MTA service alerts (JSON flavor of GTFS-RT)
for New York, Amtraker v3 for active North American train positions, and link-only
notes for VIA Rail and 511 SF Bay. Toolset `rail-desk`, CLI
`eva rail status|alerts|arrivals|trains`.

## When to Use

- "Are there delays on the Victoria line / London Underground right now?"
- "What are the current TfL disruptions across tube, DLR, Overground and Elizabeth line?"
- "When is the next train at Victoria Underground Station (stop 940GZZLUVIC)?"
- "What MTA service alerts affect the F train / subways / LIRR / Metro-North?"
- "Where is Amtrak train 8 right now / what trains are active?"
- "What trains are travelling through / near &lt;place> right now?"
- "Is the TfL app key configured, and which rail sources work keyless?"

Do **not** use for live booking, fares, or official operator guarantees; this plugin
is read-only. VIA Rail real-time data and 511 SF Bay are **not** implemented (see
caveats) — do not imply coverage for them.

## Tools

| Need | Tool | Notes |
|---|---|---|
| Source status / key | `rail_status` | No network; verified sources, optional TfL app_key state, limits, attribution |
| Alerts | `rail_alerts(network?, line?, include_good_service?, limit?)` | `network='tfl'` (default, alias `london`) or `'mta'`; `line` optional (TfL line id / MTA route id); TfL omits Good Service unless `include_good_service=true`; `limit` 1–50 (default 25) |
| Stop arrivals | `rail_arrivals(stop_id, line?, limit?)` | TfL NaPTAN `stop_id` (e.g. `940GZZLUVIC`); optional line filter; sorted by `time_to_station_min`; `limit` 1–20 (default 10) |
| Trains | `rail_trains(provider?, train_num?, limit?, lat?, lon?, radius_km?)` | `provider='amtraker'` only; optional `train_num`/train id filter; `lat`+`lon` enable the near filter (geo-filtered, distance-sorted, `radius_km` default 80 max 500); `limit` 1–25 (default 10) |

CLI: `eva rail status`; `eva rail alerts [--network tfl|london|mta] [--line] [--include-good-service] [--limit]`;
`eva rail arrivals <stop_id> [--line] [--limit]`; `eva rail trains [amtraker] [--train-num] [--limit]`.
All support `--json`.

## Settings

- `timeout_seconds` — per-request timeout, 5–60 (default 20).
- `tfl_app_key` — optional free TfL Unified API `app_key` from
  &lt;https://api-portal.tfl.gov.uk/>; also read from `TFL_APP_KEY` (settings first,
  then env, then secrets). Appended only to TfL requests as `app_key` and never
  echoed in status, results or errors. Keyless TfL works with modest per-IP rate
  limits; the key raises them.

`rail_status` reports `sources.tfl.configured` and `key_source` (never the key).
MTA and Amtraker need no keys.

## Endpoint Verification (2027-01-02)

- **TfL Unified API — verified live, keyless.**
  - `GET https://api.tfl.gov.uk/Line/Mode/tube,dlr,overground,elizabeth-line/Status?detail=true`
    returned **HTTP 200** with 19 lines (modes `tube`, `dlr`, `overground`,
    `elizabeth-line`). Each line has `id`, `name`, `modeName` and `lineStatuses[]`
    with `statusSeverity` (int, e.g. 10 = Good Service, 6 = Severe Delays),
    `statusSeverityDescription`, `reason`, `validityPeriods[{fromDate,toDate}]`.
  - `GET /Line/victoria/Status` and `/Line/victoria/Status?detail=true` returned
    200 (one-line list); `/Line/victoria/Disruption` returned 200 with `Disruption`
    objects (`category`, `description`, `affectedRoutes`, `affectedStops`).
  - `GET /StopPoint/940GZZLUVIC/Arrivals` returned 200 with `Prediction` objects:
    `lineId`, `lineName`, `stationName`, `platformName`, `towards`,
    `destinationName`, `expectedArrival`, `timeToStation` (seconds), `modeName`.
  - TfL enforces per-IP rate limits without an app key; keep calls modest, do not
    loop stop by stop, and reuse responses already in the conversation.
- **MTA service alerts — verified live, keyless JSON.**
  - `GET https://api-endpoint.mta.info/Dataservice/mtagtfsfeeds/camsys%2Fall-alerts.json`
    returned **HTTP 200** (~1.18 MB, 306 entities) covering agencies `MTASBWY`
    (subway), `MTA NYCT`/`MTABC` (bus), `MNR` (Metro-North) and `LI` (LIRR).
    `...%2Fsubway-alerts.json` returned 200 (~0.96 MB, 194 entities).
  - Shape: `{header, entity:[{id, alert:{active_period:[{start,end}],
    informed_entity:[{agency_id, route_id, stop_id?}], header_text/description_text:
    {translation:[{text, language}]}, transit_realtime.mercury_alert:{alert_type,...}}}]}`.
    The plugin picks plain `en` text, strips HTML, treats `active_period` epoch
    seconds as ISO UTC, and does not use protobuf.
  - `https://api.mta.info/` is an HTML single-page app and
    `https://api.mta.info/GTFS/Alerts` returned 403 without a key; the JSON feed on
    `api-endpoint.mta.info` is the one used.
- **Amtraker v3 — verified live, keyless, third-party community.**
  - `GET https://api.amtraker.com/v3/trains` returned **HTTP 200** (~1.09 MB).
    The payload is an object keyed by train number (e.g. `"1"`, `"8"`, `"b5312"`);
    each value is a list of train objects with `routeName`, `trainNum`, `trainID`,
    `lat`, `lon`, `velocity`, `trainState`, `statusMsg`, `updatedAt`, `provider`,
    `origName`/`destName`, plus `stations[]`.
  - Amtraker tracks Amtrak, Brightline and VIA Rail per its `llms.txt`; it is **not**
    official Amtrak/VIA data. Attribution is mandatory: link back to
    &lt;https://amtraker.com>; direct users to amtraker.com for maps/all-trains views.
    `velocity` units are not documented; the tool exposes it as `speed` without a
    unit claim.
- **VIA Rail — verified page, link-only.**
  - `GET https://www.viarail.ca/en/developer-resources` returned 200. It publishes
    only a GTFS schedule ZIP
    (`https://www.viarail.ca/sites/all/files/gtfs/viarail.zip`, link says last
    updated 2026-11-20) under Open Government Licence – Canada v2, with
    `dev@viarail.ca` as contact. **No public JSON or real-time API was found**;
    the plugin does not scrape VIA and exposes no VIA tool.
- **511 SF Bay — skipped.**
  - `GET https://api.511.org/transit/ServiceAlerts?format=json` returned **HTTP 401**
    `The API key is not provided.` with no key. No authenticated response shape was
    verified, so 511 SF Bay is intentionally not implemented.

## Procedure

1. **Check status** if unsure what works: `rail_status`. It reports TfL app_key
   configuration, verified flags, limits and the link-only/skipped sources.
2. **London alerts**: `rail_alerts(network="tfl")` returns disrupted lines only by
   default. Pass `line="victoria"` for one line, or `include_good_service=true` to
   see every line's status. `status_code` is TfL's numeric `statusSeverity`;
   `status_severity`/`description` is `statusSeverityDescription`; `reason` is the
   detailed text. `valid_from`/`valid_to` come from `validityPeriods[0]`.
3. **MTA alerts**: `rail_alerts(network="mta", line="F")` filters alerts whose
   `informed_entity[].route_id` matches the route (case-insensitive). One row per
   alert; `routes` lists all affected route ids and `agencies` the MTA agencies.
   `status_code` is the Mercury `alert_type` (e.g. `Delays`, `Planned - Stops Skipped`);
   `description` is the English header text and `reason` the description text when
   different. `valid_from`/`valid_to` are ISO UTC.
4. **TfL arrivals**: resolve the NaPTAN stop id first (e.g. `940GZZLUVIC` = Victoria
   Underground Station; others can be found on TfL's site). Call
   `rail_arrivals(stop_id="940GZZLUVIC", line="victoria")`; rows are sorted by
   `time_to_station_min` (seconds/60 rounded to 0.1). `expected_arrival` is the
   TfL-provided ISO timestamp. Do not guess a stop id.
5. **Trains**: `rail_trains(train_num="8")` matches `trainNum`, `trainID` (e.g.
   `"1-2"`) or the feed's top-level key. Rows are sorted numerically by train number.
   Include the Amtraker attribution when reporting positions.
   **"Trains near &lt;place>" — built-in near filter:** call `rail_trains` with
   `lat`+`lon` (and optional `radius_km`, default 80, max 500); the plugin
   geo-filters the full feed, sorts by `distance_km`, and reports `matched`
   (pre-limit) plus a `near` block. CLI: `eva rail trains --lat LAT --lon LON
   [--radius-km KM]`. Without lat/lon the plain list is still capped at 25 by
   train number, so regional/VIA trains (e.g. `v72`, `v73`, `64`) need the
   near filter. Worked 2027-01-02 for Welland, ON: Amtrak 64 *Maple Leaf*
   active ~30 km away; VIA Corridor trains ≥60 km; no Welland-station service
   in feed (freight has no public feed). Amtraker's feed includes VIA trains
   (`provider: "Via"`); present those as Amtraker-tracked positions
   (third-party), never as official VIA API data.
6. **Report** network, line/route, time, status/reason and source. For TfL/MTA list
   the fetched time; for trains include `last_updated` and remind that Amtraker is
   third-party.

## Coverage and Caveats

- **TfL**: keyless works but has modest rate limits; register a free `app_key` for
  higher limits. Only London modes listed above (tube, DLR, Overground, Elizabeth
  line) are queried; buses, trams, cable car, river and National Rail are not.
  Arrivals cover stops TfL returns for that NaPTAN id. TfL can change line status
  between calls; do not cache stale status across long gaps.
- **MTA**: only service alerts are implemented (no arrivals or train positions);
  the feed is the JSON flavor of GTFS-RT with MTA Mercury extensions and can change
  shape. The all-alerts feed covers subway, bus, LIRR and Metro-North; line ids for
  LIRR/Metro-North may be numeric or branch ids rather than familiar line names.
- **Amtraker**: third-party community tracker — positions can be delayed, missing or
  estimated; do not present as official Amtrak/Brightline/VIA telemetry. Attribution
  to &lt;https://amtraker.com> and the link-back rule apply. `speed` is the source's
  `velocity` with no unit guarantee.
- **VIA Rail**: link-only (GTFS schedule download only); no real-time API verified.
  Do not claim VIA train status or arrivals from this plugin.
- **511 SF Bay**: not implemented (key required, response unverified).
- **Security**: never echo `tfl_app_key`; never print request URLs containing
  `app_key`. Requests are HTTPS-only with fixed hosts, timeouts and a 4 MB cap.

## Verification

- Every alert/arrival/train claim names the source (`tfl`, `mta`, `amtraker`), the
  line/route or stop/train id, and the relevant time (`valid_to`, `expected_arrival`
  or `last_updated`).
- If TfL returns no rows by default, say no disruptions were reported and offer
  `include_good_service=true`; do not say the line is closed.
- For MTA, say whether the row came from the all-alerts feed and that it is an
  alert, not a live train position.
- For Amtraker, always disclose third-party/community status and attribution.
- If asked about VIA or 511 SF Bay, say plainly they are not implemented (VIA links
  only; 511 needs a key and was unverified). Never fabricate their data.
- Empty results: check network, line id, NaPTAN stop id and limit before concluding.
