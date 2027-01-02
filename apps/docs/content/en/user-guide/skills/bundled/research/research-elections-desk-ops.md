---
title: "Elections Desk Ops — US Civic voter info, polling places and contests"
sidebar_label: "Elections Desk Ops"
description: "US Civic voter info, polling places and contests"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Elections Desk Ops

US Civic voter info, polling places and contests.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/elections-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `elections`, `voting`, `google-civic`, `representatives`, `civic`, `united-states`, `research` |
| Related skills | [`campaign-desk-ops`](../../bundled/research/research-campaign-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Elections Desk Ops

U.S. election and voter information through the `elections-desk` plugin (toolset
`elections-desk`, CLI `eva elections …`). Source: Google Civic Information API v2,
`https://www.googleapis.com/civicinfo/v2` (docs:
&lt;https://developers.google.com/civic-information>).

## When to Use

- Listing elections Google Civic covers (`elections_list`, max 50 per call).
- Looking up election-day polling places, early vote sites, drop-off locations,
  contests/candidates/referenda and election administration contacts for a U.S.
  residential address (`elections_voter_info`).
- Looking up elected officials and their offices/phones/URLs for an address via
  the **legacy** Representatives endpoint (`elections_representatives`).
- Checking key/availability status and Elections Canada link-only references
  (`elections_status`).

Not for: official election results or live tallies, voter registration status,
legal advice about eligibility, or non-U.S. voter logistics (Elections Canada has
no verified keyless JSON API — link-only). Not for representation data as a
primary source, since Google turned that API down (see below).

## API Key Requirement (important)

Google Civic requires an API key sent as the `key` query parameter on every call.

- Enable the Civic Information API and create a key in Google Cloud Console
  (&lt;https://console.cloud.google.com/apis/credentials>; see
  &lt;https://developers.google.com/civic-information/docs/using_api>).
- Configure `google_civic_api_key` (stored in the profile `.env` as
  `GOOGLE_CIVIC_API_KEY`) or environment variable `GOOGLE_CIVIC_API_KEY`.
  Resolution order: setting → environment → profile secret.
- Without a key, all data tools return a `ToolError` with
  `details.reason="missing_key"` before any request. `elections_status` is offline.
- Keyless upstream calls were verified live 2027-01-02 to return HTTP 403
  `"Permission denied on the service."`; invalid keys return HTTP 400
  `API_KEY_INVALID`. A rejected valid-format key returns `invalid_key`; other
  denials return `permission_denied`. The key is never returned by tools,
  logged, or included in errors/source URLs (which are rebuilt without `key`).

## Tools

| Tool | Arguments | Use |
|---|---|---|
| `elections_status` | none | Source, key readiness, live-verification notes, availability/deprecation summary, Elections Canada links. No network. |
| `elections_list` | `limit?` (1-50, default 20) | Elections as `{id, name, election_day, ocd_division_id}`; `id` is a string. |
| `elections_voter_info` | `address` (required), `election_id?` | Normalized `election`, `other_elections`, `normalized_address`, `mail_only`, `polling_locations`, `early_vote_sites`, `drop_off_locations`, `contests`, `election_officials`, `voting_links`, `counts`. |
| `elections_representatives` | `address` (required) | Legacy `officials` (with `offices`, `phones`, `urls`, `emails`, `addresses`, `channels`) plus `offices`/`divisions`. **Deprecated upstream.** |

CLI (all accept `--json`):

```bash
eva elections status
eva elections list [--limit 20]
eva elections voter-info --address "1600 Pennsylvania Ave NW, Washington, DC 20500" [--election-id 2000]
eva elections representatives --address "1600 Pennsylvania Ave NW, Washington, DC 20500"
```

## Voting Logistics Caveats (say these when advising)

- **The official local election office always prevails.** Google Civic data is a
  convenience lookup aggregated from official sources and partners — it can be
  stale, incomplete, or wrong, and it is not an official ballot, registration
  record, or result. Before voting, confirm registration, polling place, hours,
  early-voting dates, drop-box rules and mail-ballot deadlines with the state or
  local election office (URLs and contacts are in `election_officials` and
  `voting_links`).
- **Empty lists are ambiguous.** Polling locations, early vote sites, drop-off
  locations and contests are only populated "during supported elections."
  Empty results can mean Google has no data for that address/election, not that
  no contest or site exists. Never infer "no election" or "no polling place"
  from an empty array alone.
- **Multiple elections need disambiguation.** If `elections_voter_info` is called
  without `election_id` and several elections apply, Google lists alternatives in
  `other_elections`; if two occur on the same day it may return no
  locations/contests until a second query passes one election's `election_id`.
  Always surface `other_elections` and recommend or perform a follow-up query.
- **Mail voting is jurisdiction-specific.** `mail_only` (bool) means voters in
  the precinct vote only by mail (possibly with drop-off), not that mail voting
  is available elsewhere. `voting_links` collects absentee/ballot/location-finder
  URLs from administration bodies; rules, deadlines and drop boxes change late.
- **U.S.-focused coverage.** The service targets U.S. residential addresses.
  Non-U.S., military/overseas or malformed addresses may return errors or empty
  data. Do not "fill in" missing locations or candidates — report what came back
  or point to the official lookups.
- **Do not use for suppression, targeting or anything unlawful.** Google's terms
  and quota (commonly 25,000 queries/day; check the Cloud console) apply.

## Availability and Deprecation (be honest)

- **Elections + voter info are the supported methods.** Google's current v2
  reference (last updated 2025-04-30) lists `electionQuery` (GET `/elections`)
  and `voterInfoQuery` (GET `/voterinfo`), plus Divisions `search`
  (GET `/divisions`). The `voterInfoQuery` reference was last updated 2024-06-26.
- **Representatives API was turned down on 2025-04-30.** Google announced
  (April 2024, reminded March 2025) that `representativeInfoByAddress` and
  `representativeInfoByDivision` would be shut down; a May 2025 group post
  confirmed "The Representatives API has been turned down", and an April 2026
  reply repeated it. The legacy reference URL now 404s. `elections_representatives`
  calls the old endpoint for compatibility, normalizes the legacy response shape,
  and appends this context to 403/404/400 errors; expect it to fail unless Google
  restores/serves the method. Prefer other representation-data providers.
- **Keyed success is unverified here.** Keyless `/elections`, `/voterinfo` and
  `/representatives` returned HTTP 403 `"Permission denied on the service."` and
  `key=INVALID_TEST_KEY` returned HTTP 400 `API_KEY_INVALID` on 2027-01-02.
  No valid key was configured on the test host, so normalizers follow the
  official docs/legacy schema rather than a live keyed capture.
- **Elections Canada is link-only.** No clean keyless JSON API was verified:
  `FindED?L=e&PAGEID=20` returned HTTP 503 (retry-after 3600) maintenance HTML;
  official results are HTML plus CSV downloads
  (&lt;https://www.elections.ca/res/rep/off/ovrGE45/home.html>, raw-data index
  `.../content.aspx?section=res&dir=rep/off/45gedata&document=index&lang=e`),
  and `open.canada.ca` CKAN API requests were WAF-rejected from this host.

## Normalization Notes

- `elections_list` validates `limit` 1-50 (invalid → `invalid_limit`), preserves
  Google's order, normalizes ids to strings, and reports `count`, `total`
  (before limit) and `truncated`.
- `elections_voter_info` validates `address` (blank → `missing_address`, >500
  chars → `invalid_address`) and `election_id` (digits 1-20 only; blank omitted;
  invalid → `invalid_election_id`). Locations normalize to
  `{name, address:{formatted, location_name, line1..3, city, state, zip},
  polling_hours, notes, voter_services, start_date, end_date, latitude,
  longitude, sources}`. Contest `level[]` → `levels`, `special` "Yes"/"No" →
  bool/null, candidates/refenda are extracted defensively, malformed children
  skipped, non-list top-level fields noted not fatal.
- `elections_representatives` normalizes `officials` with clean `phones`/`urls`/
  `emails` lists, `offices` with resolved `official_names` (dropping
  out-of-range indices), and `divisions` maps; non-list `officials`/`offices` is
  `invalid_response`.
- Error reasons: `missing_key`, `missing_address`, `invalid_address`,
  `invalid_election_id`, `invalid_limit`, `invalid_key`, `permission_denied`,
  `unauthorized`, `not_found`, `invalid_request`, `rate_limited`, `http_error`,
  `network_error`, `response_too_large`, `invalid_response`, `invalid_url`,
  `internal`.

## Verification (2027-01-02)

- **Docs — live:** `https://developers.google.com/civic-information` (68,953
  bytes) and `.../docs/v2.md` (last updated 2025-04-30) returned HTTP 200;
  `.../elections/voterInfoQuery.md` returned HTTP 200 (31,220 bytes), and the
  legacy `representativeInfoByAddress` reference returned HTTP 404.
- **Keyless — live:** `/elections`, `/voterinfo?address=...&electionId=2000` and
  `/representatives?address=...` all returned HTTP 403 JSON with `code: 403`,
  `status: PERMISSION_DENIED`, `message: "Permission denied on the service."`,
  detail `reason: ACCESS_DENIED`, service `civicinfo.googleapis.com`.
- **Invalid key — live:** `?key=INVALID_TEST_KEY` returned HTTP 400
  `INVALID_ARGUMENT` / `API_KEY_INVALID` ("API key not valid. Please pass a valid
  API key.").
- **Elections Canada — live:** `FindED?L=e&PAGEID=20` → HTTP 503 maintenance;
  `ovrGE45/home.html` → HTTP 200; raw CSV `table_tableau11.csv` → HTTP 200
  (48,201 bytes); `open.canada.ca` CKAN request → HTML "Request Rejected" WAF.
- `elections_status` reports all of this plus current limits and caveats without
  network access.

## Settings

- `google_civic_api_key` — secret, env alias `GOOGLE_CIVIC_API_KEY`; required for
  all API calls.
- `timeout_seconds` — default 20 (1-60); per-request HTTP timeout.
