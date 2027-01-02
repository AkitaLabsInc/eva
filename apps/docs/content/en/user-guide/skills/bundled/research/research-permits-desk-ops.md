---
title: "Permits Desk Ops — Search NYC and Chicago building permits via open city data"
sidebar_label: "Permits Desk Ops"
description: "Search NYC and Chicago building permits via open city data"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Permits Desk Ops

Search NYC and Chicago building permits via open city data.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/permits-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `permits`, `construction`, `nyc`, `chicago`, `open-data`, `socrata` |
| Related skills | [`city-services-ops`](../../bundled/research/research-city-services-ops.md), [`civic-311-ops`](../../bundled/research/research-civic-311-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Permits Desk Ops

Municipal building-permit search through the `permits-desk` plugin: NYC DOB Job
Application Filings (`ic3t-wcy2`) and Chicago Building Permits (`ydr8-5enu`) via
Socrata SODA 2.1 JSON (keyless, stdlib urllib only). Use it to find filings and
issued permits, inspect normalized record fields, and list recent activity.

## When to Use

- "What building permits/job filings are active at &lt;address>?" in NYC.
- "Who pulled permits in &lt;neighborhood/borough> recently?" or "what work was
  permitted at …?" in Chicago.
- Checking a filing's type, status, description, estimated cost, applicant/owner
  or contractor, coordinates and dates.
- Reviewing recent filing/permit activity in the last N days (`since_days`).
- Getting an id to verify a record on the official city portal.

Not for: zoning/land-use determinations, code-compliance sign-off, title,
structural safety or legal advice; confirming that work is allowed, complete or
compliant; other municipalities; or historical records outside NYC/Chicago.
The data is a public record and can lag or be amended — verify with the city
department before relying on it.

## Tools (toolset `permits-desk`)

All tools are keyless and make no request in `permits_status`.

### `permits_status`

No arguments, no network. Returns `{ok, plugin, version, keyless, verified_on,
sources, limits, settings, timeout_seconds, user_agent, caveats, notes}`.

### `permits_search`

Arguments:

- `city` (required): `nyc` or `chicago`.
- `query` optional (1–120 chars; `%`, `_`, `\` and control characters rejected):
  - If the query looks like an address (contains a digit or a street suffix such
    as ST/AVE/RD/BLVD/…), it is sent as a SoQL `upper(...) LIKE` substring
    against the address fields (quotes escaped as `''`).
  - Otherwise it is sent as Socrata full-text `$q` (matches applicant/contractor
    names, permit numbers, descriptions and street names).
- `borough` optional (NYC only; rejected with `invalid_request` for Chicago):
  BRONX, BROOKLYN, MANHATTAN, QUEENS, STATEN ISLAND (aliases like `new york`,
  `bk`, `si` accepted).
- `since_days`: 1–365 (omit for `default_since_days`, default 30).
- `limit`: 1–25 (omit for `default_search_limit`, default 10).

Returns `{ok, plugin, city, query, borough, since_days, since_date, limit,
count, matched, returned, truncated, results, source, source_url, verified_on,
notes}`. Each result is:

```json
{
  "city": "nyc|chicago",
  "id": "421846541 | N3013000",
  "type": "SI | PERMIT – EXPRESS PERMIT PROGRAM",
  "status": "APPLICATION PROCESSED - ENTIRE | ACTIVE",
  "address": "160-66 ROCKAWAY BLVD, QUEENS | 2103 N HOYNE AVE",
  "borough": "QUEENS | null",
  "description_short": "first 240 chars of the description",
  "filed_date": "2026-12-31",
  "issue_date": "2027-01-01",
  "cost": 100.0,
  "applicant": "…",
  "contractor": "…",
  "lat": 40.664259,
  "lon": -73.777749,
  "url": "https://data.cityofnewyork.us/… | https://data.cityofchicago.org/…"
}
```

- **NYC** (`ic3t-wcy2`): `id` is the job number (`job__`, e.g. `421846541`).
  `pre__filing_date` and `latest_action_date` are **text in M/D/YYYY form**
  (mixed zero-padding), so Socrata cannot sort/filter them chronologically. The
  plugin builds month `LIKE` patterns (`MM/%/YYYY` and `M/%/YYYY`) covering the
  window, parses dates, filters `since`..today, dedupes observed duplicate rows,
  sorts newest-first and caps the fetched sample at 500 rows; `truncated: true`
  and a note disclose when the returned `limit` cut a larger matched sample.
  `issue_date` comes from `fully_permitted` (often null for unpermitted
  applications). `cost` is `initial_cost` (filing cost, not construction value).
- **Chicago** (`ydr8-5enu`): `id` is the record id (`id`, e.g. `N3013000`);
  the permit number is `permit_` (see `permits_detail`). `issue_date` is ISO
  `issue_date`, `filed_date` is `application_start_date`, `cost` is
  `reported_cost`. `applicant` comes from a contact slot containing APPLICANT
  (falling back to OWNER); `contractor` is the first GENERAL CONTRACTOR slot
  (or any CONTRACTOR). `$q` is combined with the `issue_date >= cutoff` filter,
  which keeps it fast.
- Errors: `invalid_city`, `invalid_query`, `invalid_borough`, `invalid_request`,
  `invalid_since_days`, `invalid_limit`, `rate_limit` (HTTP 429), `bad_request`
  (HTTP 400), `network`, `http`, `not_found`, `too_large`,
  `bad_upstream_response`.

### `permits_detail`

Arguments: `city` (`nyc`|`chicago`) and `id` (1–64 chars; letters/digits/`_`/`-`).

- NYC id may be the job number `job__` or the internal `job_s1_no`; the query
  matches `job__='id' OR job_s1_no='id'`. Duplicate rows (same job/doc/address/
  date) are collapsed and counted in `records_matched`/`duplicate_rows`.
- Chicago id may be the record `id` or the permit number `permit_`; the query
  matches `id='id' OR permit_='id'`.

Returns the full normalized record plus `{ok, plugin, records_matched,
duplicate_rows, source, source_url, verified_on}`:

- NYC extras: `job_number`, `job_s1_no`, `doc`, `job_status`,
  `job_status_descrp`, `latest_action_date`, `signoff_date`, `applicant_name`,
  `applicant_title`, `applicant_license`, `owner`, `owner_type`, `house`,
  `street`, `zip`, `block`, `lot`, `bin`, `bbl`, `community_board`,
  `landmarked`, `building_class`, `existing_dwelling_units`,
  `proposed_dwelling_units`, `total_construction_floor_area`, full
  `description`.
- Chicago extras: `permit_number`, `permit_status`, `permit_milestone`,
  `review_type`, `work_type`, `owner`, full `description`, `contacts` (all
  `contact_N_type`/`contact_N_name` slots present), `street_direction`,
  `community_area`, `ward`.
- Unknown ids → `not_found`; malformed ids → `invalid_id`.

### `permits_recent`

Arguments: `city` and optional `limit` (1–25, default from settings). Latest NYC
job filings (last 90 days via month matching, widening to 365 days if empty and
noting it) or Chicago permits (`$order=issue_date DESC`). Returns `{ok, plugin,
city, limit, count, matched, returned, truncated, results, source, source_url,
verified_on, notes}` with the `permits_search` item shape.

## CLI

```text
eva permits status [--json]
eva permits search CITY [QUERY] [--borough NAME] [--since-days N] [--limit N] [--json]
eva permits detail CITY ID [--json]
eva permits recent CITY [--limit N] [--json]
```

CLI failures exit `1` with `✗ …`; success exits `0`. `eva permits` prints usage.
(Static check found no conflict for the `permits` root; if one ever appears,
the command group can fall back to `permits-desk`.)

## Caveats

- **Public records, not legal advice**: filings and permits can be amended,
  superseded or delayed; statuses/milestones/contacts can lag and do not prove
  work is active, compliant, permitted for the current scope or complete.
- **NYC coverage gap**: `ic3t-wcy2` excludes jobs submitted through DOB NOW
  (separate dataset `w9ak-ipjd`); NYC results are a capped, month-matched sample
  because `pre__filing_date` is text, and duplicate rows are collapsed.
- **Actual columns differ from some docs**: NYC has `pre__filing_date` (double
  underscore), `job__`, `house__`, `zip` — not `pre_filing_date`, `zip_code` or
  `applicant_business_name`; Socrata returns HTTP 400 no-such-column for the
  wrong names. Chicago has `id`, `permit_`, `issue_date`, `work_description`,
  `reported_cost`, `contact_N_name` — not `description`, `issued_date`,
  `estimated_cost` or `contractor_name`.
- `dobrundate` in NYC is a load/batch date, not the filing date; do not use it
  as a recency signal.
- Chicago excludes permits voided or revoked after issuance. Chicago contact
  names may reflect the filer/applicant rather than the current owner or
  contractor; addresses have no zip column and are shown as recorded (no
  geocoding).
- Coordinates/contacts/costs can be missing or stale; `cost` is the recorded
  filing/reported cost, not verified expenditure.
- Only New York City and Chicago are supported.

## Live-Verified Endpoints (2027-01-02)

- NYC `GET https://data.cityofnewyork.us/resource/ic3t-wcy2.json` returned rows
  with `job__`, `job_s1_no`, `doc__`, `borough`, `house__`, `street_name`,
  `zip`, `job_type`, `job_status`, `job_status_descrp`, `pre__filing_date`
  (`12/31/2026`; older rows mixed like `9/9/2020`), `latest_action_date`,
  `fully_permitted`, `initial_cost`, `job_description`,
  `applicant_s_first_name/last_name`, `owner_s_business_name`,
  `gis_latitude/gis_longitude`. `/api/views/ic3t-wcy2.json` metadata lists ~3.09M
  rows; `$order=pre__filing_date DESC` is lexicographic; `pre_filing_date` is
  rejected as no-such-column; both `$q=` and `upper(...) LIKE` work with the
  month clause. Latest `pre__filing_date` observed: 2026-12-31.
- Chicago `GET https://data.cityofchicago.org/resource/ydr8-5enu.json` returned
  rows with `id`, `permit_`, `permit_status`, `permit_milestone`, `permit_type`,
  `application_start_date`, `issue_date` (ISO, latest `2027-01-01`),
  `street_number`, `street_direction`, `street_name`, `work_type`,
  `work_description`, `reported_cost`, `latitude`, `longitude` and
  `contact_1..15_type/contact_1..15_name` (e.g. `OWNER`, `WEB APPLICANT`,
  `GENERAL CONTRACTOR`). `issue_date >= '…'`, `$order=issue_date DESC`, address
  concatenation `upper(street_number || ' ' || street_direction || ' ' ||
  street_name) LIKE` and `$q` with the date filter all returned HTTP 200.

## Verify

```bash
eva permits status --json
eva permits search nyc "ROCKAWAY" --since-days 30 --limit 5 --json
eva permits search chicago "ALLPRO" --since-days 30 --limit 5 --json
eva permits detail nyc 421846541 --json
eva permits detail chicago N3013000 --json
eva permits recent nyc --limit 5 --json
eva permits recent chicago --limit 5 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --no-project --with pytest --python \
  /srv/eva-home/installs/c4b83665aad36203/environments/287b8834ab3840bbada057fcf608c3c9/venv/bin/python3.14 \
  python -m pytest /srv/eva-market/plugins/permits-desk/tests -q
```

Confirm any result on the official portals: https://data.cityofnewyork.us/d/ic3t-wcy2
(NYC DOB Job Application Filings) and https://data.cityofchicago.org/d/ydr8-5enu
(Chicago Building Permits).
