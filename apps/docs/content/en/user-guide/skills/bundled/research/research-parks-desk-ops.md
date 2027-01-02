---
title: "Parks Desk Ops — US and Canadian public-lands planner: NPS, RIDB, Parks Canada links"
sidebar_label: "Parks Desk Ops"
description: "US and Canadian public-lands planner: NPS, RIDB, Parks Canada links"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Parks Desk Ops

US and Canadian public-lands planner: NPS, RIDB, Parks Canada links.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/parks-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `US`, `Canada`, `Parks`, `Camping`, `NPS`, `Recreation.gov`, `RIDB`, `Parks Canada`, `Research` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`maps`](../../bundled/productivity/productivity-maps.md), `ontario-campsites` |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Parks Desk Ops

Plan US and Canadian public-lands visits through the `parks-desk` plugin: NPS API v1
for US national parks, campgrounds and alerts, Recreation.gov RIDB for federal
recreation areas and facilities, and a link-only Parks Canada registry. Toolset
`parks-desk`, CLI `eva parks status|search|detail|alerts|campgrounds`.

## When to Use

- "Find national parks or campgrounds in California / near Yosemite."
- "What are the current NPS alerts for Yosemite or for a state?"
- "Tell me about a park: hours, fees, contact, activities."
- "Find campgrounds with flush toilets / reservations in a state."
- "What Parks Canada parks or campsites exist in Canada?" (link-only registry)
- "Is my NPS or Recreation.gov API key configured?"

Do **not** use for Ontario provincial parks (separate `ontario-campsites` plugin),
private campgrounds, or live reservations (this plugin is read-only and never books).

## Tools

| Need | Tool | Notes |
|---|---|---|
| Provider status / keys | `parks_status` | No network; NPS/RIDB configured flags, Parks Canada link-only note, timeout, attribution |
| Search parks / areas | `parks_search(query?, state?, country?, source?, limit?)` | `country='us'` (default) queries NPS parks and/or RIDB recreation areas; `source` `all`/`nps`/`ridb`; `limit` 1–25. `country='ca'` returns link-only registry entries |
| Park/area detail | `parks_detail(source, id)` | `source='nps'` with parkCode (`yose`); `source='ridb'` with numeric recreation-area or facility id (tries `/recareas/{id}` then `/facilities/{id}`) |
| Alerts | `parks_alerts(country?, state?, park_code?, limit?)` | US: NPS alerts, requires `state` or `park_code`; `limit` 1–25. `country='ca'` returns a link-only note, no fake alerts |
| Campgrounds | `parks_campgrounds(query?, state?, country?, source?, limit?)` | NPS campgrounds + RIDB campground-like facilities filtered locally; `limit` 1–25. `country='ca'` returns links |

CLI: `eva parks status`; `eva parks search [--query] [--state] [--country us|ca] [--source all|nps|ridb] [--limit]`;
`eva parks detail <nps|ridb> <id>`; `eva parks alerts [--country] [--state] [--park-code] [--limit]`;
`eva parks campgrounds [--query] [--state] [--country] [--source] [--limit]`. All support `--json`.

## Keys Setup

Free keys are required for both US providers. The plugin reads settings first, then
the environment (and secrets), and never echoes a key in output or errors.

- **NPS**: set `nps_api_key` in plugin settings or `NPS_API_KEY` in the environment.
  Get a free key at &lt;https://www.nps.gov/subjects/developer/get-started.htm>. It is
  sent as the `api_key` query parameter.
- **Recreation.gov RIDB**: set `ridb_api_key` or `RIDB_API_KEY`. Get a key at
  &lt;https://ridb.recreation.gov/docs>. It is sent in the `apikey` header (the live
  Swagger declares it as a header, not a query parameter).
- **Parks Canada**: no key; link-only.

A key missing for an explicitly selected source (or `source='all'` when neither US
provider is configured) returns a `missing_key` tool error with setup instructions.
Check `parks_status` first if unsure: `providers.nps.configured` and
`providers.ridb.configured` are booleans, and `key_source` says `settings`, `env` or
`secrets` (never the key). `timeout_seconds` (5–60, default 20) controls HTTP timeouts.

## Endpoint Verification (2027-01-02)

- **NPS API v1 — key required, live-verified.**
  - Keyless `GET https://developer.nps.gov/api/v1/parks?stateCode=CA&limit=2` (and
    `/campgrounds`, `/alerts`) returned **HTTP 403** `application/json`:
    `{"error":{"code":"API_KEY_MISSING","message":"An API key was not provided..."}}`.
  - `DEMO_KEY` returned **HTTP 200** for `/parks`, `/campgrounds` and `/alerts`, which
    verified the shapes: envelope `{total, limit, start, data:[...]}`. Parks have
    `fullName`, `parkCode`, `description`, `latitude`, `longitude`, `states`, `url`,
    `activities`, `contacts`, `operatingHours`, `entranceFees`. Campgrounds have
    `name`, `parkCode`, `reservationUrl`, `addresses`, `campsites.totalSites`,
    `amenities` (camelCase keys such as `toilets`, `potableWater`, `showers`).
    Alerts have `parkCode`, `title`, `category`, `description`, `url`.
  - `DEMO_KEY` quickly hit **HTTP 429** `{"error":{"code":"OVER_RATE_LIMIT",...}}`;
    use a real key and keep calls modest. `/parks/{id}` and `/campgrounds/{id}` paths
    returned 404; detail uses `/parks?parkCode=` and `/campgrounds?id=`.
  - `/alerts?stateCode=CA&limit=3` returned 200, so state-wide alert lookups work.
- **Recreation.gov RIDB API v1 — key required, live-verified.**
  - Keyless `GET https://ridb.recreation.gov/api/v1/recareas?limit=2` and
    `/facilities?limit=2` returned **HTTP 401** `{"error":"Unauthorized Access"}`.
  - The path in the original brief, `/recreationareas`, returned **HTTP 404** on
    2027-01-02; the live Swagger path is **`/recareas`**.
  - Parameters, header and shapes were read from the live Swagger document
    &lt;https://ridb.recreation.gov/shared/swagger/ridb.yaml>: `apikey` **header**,
    `query`, `limit` (1–50), `offset`, `state` (comma-delimited 2-letter codes),
    `full` (`true`/`false`); detail by `/recareas/{id}` or `/facilities/{id}` with
    `full=true`. Responses are `{RECDATA:[...], METADATA:{RESULTS:{CURRENT_COUNT,
    TOTAL_COUNT}, PARAMETERS:{...}}}`. RecArea fields: `RecAreaID`, `RecAreaName`,
    `RecAreaDescription`, `RecAreaReservationURL`, `RecAreaLatitude`,
    `RecAreaLongitude`, `RECAREAADDRESS`, `ACTIVITY`, `LINK`. Facility fields:
    `FacilityID`, `FacilityName`, `FacilityTypeDescription`, `FacilityDescription`,
    `FacilityReservationURL`, `FacilityLatitude`, `FacilityLongitude`,
    `FACILITYADDRESS`, `RECAREA`, `CAMPSITE`. Authenticated calls were **not**
    exercised from this host (no RIDB key), so treat this as schema-verified but not
    response-verified.
- **Parks Canada — link-only, live-verified.**
  - Open Government Canada CKAN
    `https://open.canada.ca/data/api/3/action/package_search?q=parks%20canada&rows=50`
    returned 200 (1,215 matches); the Parks Canada organization (`pc`) has 600
    datasets (visitation, attendance, master fee list, performance data, cadastral
    boundaries, monitoring). `q=campground` filtered to `organization:pc` returned 8
    unrelated vegetation/monitoring datasets. **No clean national park / campground
    registry API or dataset was found.**
  - `country='ca'` therefore returns two `source='parks_canada'`, `link_only=true`
    entries: &lt;https://www.pc.gc.ca/en/pn-np> and &lt;https://reservation.pc.gc.ca/>.
  - Direct probes of those sites from this host were inconclusive (pc.gc.ca timed
    out; reservation.pc.gc.ca returned an Azure WAF 403). Do not claim live Canadian
    campsite availability from this plugin.

## Procedure

1. **Check status** when keys/capabilities are uncertain: `parks_status`.
2. **Search**: use `parks_search` with `state` (e.g. `"CA"`) and/or `query`; set
   `source` explicitly when you only want one provider. Read `providers` and `notes`
   to see which sources answered or were skipped. For Canada, use `country="ca"` and
   present the result as link-only.
3. **Detail**: for NPS pass the **parkCode** (e.g. `"yose"`), not the UUID `id`.
   For RIDB pass the numeric id; the tool tries recreation area then facility and
   reports `type`. RIDB `hours` is `null` because the verified schema has no structured
   hours.
4. **Alerts**: `parks_alerts(state="CA")` or `parks_alerts(park_code="yose")`.
   At least one filter is required; `total` shows whether more alerts exist beyond
   `limit`. For `country="ca"` relay the link-only note and official links.
5. **Campgrounds**: `parks_campgrounds(query="yosemite", state="CA")`. NPS returns
   `sites` (totalSites) and `amenities_short` from the amenities map. RIDB facilities
   are filtered locally to type/name containing `camp` over up to 50 rows per query;
   check `providers.ridb.scanned` and the note before claiming completeness.
6. **Report** the source (`nps`, `ridb`, `parks_canada`), the park code or id, state,
   the source URL when present, and any caveat from `notes`. For RIDB include the
   local-filter caveat when relevant.

## Data Caveats and Attribution

- **Data vintage/availability**: NPS and RIDB are live read-only snapshots and may lag
  closures, road conditions, fee changes or reservation status. Always tell the user
  to confirm on the official park page / Recreation.gov before travelling. NPS
  `lastIndexedDate` and RIDB `LastUpdatedDate` exist in the source but are not
  reproduced in every normalized row; absence of a recent date is not a guarantee.
- **NPS**: U.S. National Park Service data. Check NPS terms/branding before reuse;
  do not imply NPS endorsement.
- **RIDB / Recreation.gov**: federal agency data served through Recreation.gov; cite
  Recreation.gov/RIDB and respect its terms. RIDB can contain non-NPS federal lands
  (USFS, BLM, etc.), so do not label every RIDB result "national park".
- **Parks Canada**: links only. Content is © His Majesty the King in Right of Canada,
  Open Government Licence – Canada where applicable. Never fabricate Canadian
  campground availability, fees or alerts.
- **Keys**: never print, quote or log `nps_api_key`, `ridb_api_key`, or the request
  URL that contains `api_key`.

## Verification

- Every park/campground claim names its source (`nps`, `ridb` or `parks_canada`) and
  the id/parkCode or URL.
- If `missing_key` is returned, say which key is unset and where to set it; do not
  claim there are no results.
- If `notes` mentions skipped providers or local filtering, pass that qualification on.
- For RIDB detail, mention that `hours` is null because RIDB does not publish
  structured hours in the verified schema; do not invent opening hours.
- For Canada, say clearly that the plugin returns official links only and no
  machine-readable park/campground data was verified.
- Empty results: check state spelling (2-letter), query, source and limit before
  concluding nothing exists.
