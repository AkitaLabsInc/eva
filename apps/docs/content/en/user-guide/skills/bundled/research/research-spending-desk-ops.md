---
title: "Spending Desk Ops — Track US federal awards and spending via USAspending"
sidebar_label: "Spending Desk Ops"
description: "Track US federal awards and spending via USAspending"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Spending Desk Ops

Track US federal awards and spending via USAspending.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/spending-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `spending`, `usaspending`, `federal`, `contracts`, `grants`, `procurement`, `transparency`, `research` |
| Related skills | [`statcan-desk-ops`](../../bundled/research/research-statcan-desk-ops.md), [`filings-watch-ops`](../../bundled/research/research-filings-watch-ops.md), [`tender-watch-ops`](../../bundled/research/research-tender-watch-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Spending Desk Ops

US federal spending transparency through the `spending-desk` plugin: the keyless
USAspending API v2 (U.S. Department of the Treasury). Search federal prime
awards (contracts and grants), rank awarding-agency totals for a date range, and
pull one award's normalized detail — for research, background checks, market
mapping and cited briefs.

## When to Use

- "Who won federal contracts for X?", "How much did the Department of Defense
  obligate last quarter?", "What federal grants went to New York in 2025?"
- Checking a named recipient's federal award history (`spending_search` with
  `recipient`), or keyword/description searches (`query`).
- Comparing awarding agencies over a date range, e.g. before a policy or market
  brief (`spending_by_agency`).
- Pulling one award's obligation, awarding agency, place of performance,
  NAICS/PSC or CFDA number for a note (`spending_detail`).
- Building a source-linked list of top awards in a period (no filters returns
  the highest-amount awards for the window).

Not for: subawards (prime awards only), outlays (money actually paid), budget
authority, state/local spending, or political conclusions about whether
spending is "good" or "wasteful". The data records obligations as reported.

## Tools (`eva spending …`)

All four tools live on the `spending-desk` toolset. The plugin is keyless, uses
only stdlib `urllib`, and contacts only `api.usaspending.gov`; `usaspending.gov`
award/page URLs are returned as links and never fetched. Dates default to the
last 90 days; the earliest search start date is 2007-10-01.

### `spending_status`

Arguments: none. No network. Returns `{ok, plugin, version, toolset, keyless,
verified_on, source, endpoints, award_type_codes, coverage, limits,
timeout_seconds, attribution, caveats, notes}`. `limits` includes
`default_limit` 10, `max_limit` 25, `default_agency_limit` 10,
`max_agency_limit` 15, `max_query_chars` 200, `default_window_days` 90 and
`earliest_start_date` `2007-10-01`. `caveats` is the plain-language list of
obligations/subaward/lag caveats; `notes` holds live-verification findings
(2027-01-02).

### `spending_search`

Arguments: all optional — `query` (keywords, 1–200 chars), `recipient`
(recipient-name text), `agency` (toptier awarding agency name as USAspending
shows it, e.g. `Department of Defense`), `award_type` = `contracts` (default) |
`grants` | `both`, `state` (2-letter USPS place-of-performance code),
`start_date` / `end_date` (`YYYY-MM-DD`; end defaults to today UTC, start to 90
days before end; earliest `2007-10-01`), `limit` (1–25, default 10).

- Maps to `POST /api/v2/search/spending_by_award/` with `fields` `Award ID`,
  `Recipient Name`, `Award Amount`, `Awarding Agency`, `Awarding Sub Agency`,
  `Start Date`, `End Date`, `Description`, `recipient_id`, `award_id`; filters
  `award_type_codes` `["A","B","C","D"]` (contracts) or
  `["02","03","04","05"]` (grants); `time_period`; optional `keywords`
  (`[query]`), `recipient_search_text` (`[recipient]`), `agencies`
  `[{type:"awarding",tier:"toptier",name}]`,
  `place_of_performance_locations` `[{country:"USA",state}]`; `page: 1`,
  `sort: "Award Amount"`, `order: "desc"`.
- **USAspending rejects mixed contract+grant codes in one request (HTTP 422)**,
  so `award_type: "both"` makes two requests (contracts then grants), merges
  rows by amount descending and trims to `limit` (setting `has_next` when
  trimmed; note explains this).
- Returns `{ok, query, recipient, agency, award_type, state, start_date,
  end_date, limit, count, has_next, results, notes, api_messages, attribution,
  fetched_at}`. Each result:

```json
{
  "award_id": "HT940216C0001",
  "detail_id": "CONT_AWD_HT940216C0001_9700_-NONE-_-NONE-",
  "recipient": "HUMANA GOVERNMENT BUSINESS INC",
  "amount": 51274827023.03,
  "agency": "Department of Defense",
  "sub_agency": "Defense Health Agency",
  "description_short": "IGF::OT::IGF",
  "start_date": "2016-08-01",
  "end_date": "2025-12-31",
  "url": "https://www.usaspending.gov/award/CONT_AWD_HT940216C0001_9700_-NONE-_-NONE-"
}
```

- `count` is the number of returned rows — the API returns **no total match
  count**; `has_next` comes from `page_metadata.hasNext`. Zero matches return
  `count: 0`, `results: []` and a note (not an error). With no query, recipient
  or agency filter, the note says results are the highest-amount awards in the
  period.
- `description_short` is clipped to 240 chars; full text lives in detail.
- Errors: `invalid_query`, `invalid_recipient`, `invalid_agency`,
  `invalid_award_type`, `invalid_limit`, `invalid_state`, `invalid_date`,
  `invalid_date_range`, `not_found`, `rate_limited`, `http_error`,
  `network_error`, `invalid_response`, `response_too_large`.

### `spending_by_agency`

Arguments: `award_type` (`contracts` default | `grants` | `both`), optional
`start_date` / `end_date`, `limit` (1–15, default 10).

- Calls `POST /api/v2/search/spending_by_category/awarding_agency/` — the
  category is **in the path** (body-only `/search/spending_by_category/` 404s).
- Returns `{ok, award_type, start_date, end_date, limit, count, has_next,
  spending_level, results, notes, api_messages, attribution, fetched_at}`; each
  result is `{agency, code, amount}`.
- The endpoint reports `spending_level: "transactions"` — obligations summed by
  awarding agency. It provides **no award count** and no outlays. `both` makes
  two requests (each asking up to the API maximum of 100 agencies so an agency
  ranked below the plugin limit within either group is not lost when totals are
  summed), sums per agency matched by `code`, sorts descending and trims to
  `limit`.

### `spending_detail`

Arguments: `award_id` — either the generated `detail_id` from search (e.g.
`CONT_AWD_…` for contracts, `ASST_NON_…` for grants) or a plain Award ID
(PIID/FAIN such as `HT940216C0001` or `NY-2024-057`).

- Generated ids go straight to `GET /api/v2/awards/{id}/`. A plain Award ID is
  first resolved with an `award_ids` filter search (contracts, then grants,
  period 2007-10-01..today) and must match the `Award ID` exactly; the filter is
  case-sensitive, so a lowercase plain id is retried uppercased after the exact
  attempt. If neither yields a match the result is `not_found`.
- Returns `{award_id, detail_id, category, recipient, recipient_uei, amount,
  agency, sub_agency, description, dates, place, naics, psc, cfda, resolved_via,
  url, attribution, fetched_at}`.

```json
{
  "award_id": "HT940216C0001",
  "detail_id": "CONT_AWD_HT940216C0001_9700_-NONE-_-NONE-",
  "category": "contract",
  "recipient": "HUMANA GOVERNMENT BUSINESS INC",
  "amount": 51274827023.03,
  "agency": "Department of Defense",
  "sub_agency": "Defense Health Agency",
  "dates": {"start_date": "2016-08-01", "end_date": "2025-12-31", "last_modified_date": "2026-09-29"},
  "place": {"city": "LOUISVILLE", "state": "KENTUCKY", "state_code": "KY", "country": "UNITED STATES"},
  "naics": {"code": "524114", "description": "Direct Health and Medical Insurance Carriers"},
  "psc": {"code": "Q201", "description": "MEDICAL- MANAGED HEALTHCARE"},
  "cfda": null,
  "resolved_via": "direct",
  "url": "https://www.usaspending.gov/award/CONT_AWD_HT940216C0001_9700_-NONE-_-NONE-"
}
```

- `naics`/`psc` come from `{base_code: {code, description}}` hierarchies with a
  fallback to `latest_transaction_contract_data` for contracts; grants return
  `null` for both and usually carry `cfda: {number, title}` instead. `dates`
  includes `last_modified_date`; `place` has `city`, `state`, `state_code`,
  `country`. `amount` is `total_obligation`.
- Missing awards return `not_found` (with `status: 404` for direct generated-id
  lookups). `spending_detail` requires the trailing slash on the detail URL.

## CLI

```text
eva spending status [--json]
eva spending search [--query TEXT] [--recipient TEXT] [--agency NAME]
                    [--award-type contracts|grants|both] [--state XX]
                    [--start-date YYYY-MM-DD] [--end-date YYYY-MM-DD]
                    [--limit N] [--json]
eva spending by-agency [--award-type contracts|grants|both]
                        [--start-date YYYY-MM-DD] [--end-date YYYY-MM-DD]
                        [--limit N] [--json]
eva spending detail <award_id> [--json]
```

CLI failures exit `1` with `✗ …`; success exits `0`. `eva spending` prints
usage.

## Data Caveats (read before citing)

- **Obligations, not outlays.** `Award Amount` / `total_obligation` is money
  committed by award, not cash paid out, not annual spend and not budget
  authority. A multi-year contract's total obligation can span decades; compare
  `start_date`/`end_date` before treating it as one year's spending.
- **Prime awards only.** `spending_search` stays at `spending_level: "awards"`;
  subawards (prime recipients passing money on) are excluded.
  `spending_by_agency` aggregates transactions by awarding agency and also
  excludes subawards.
- **Source systems and lag.** Contracts come from FPDS; grants/assistance from
  federal assistance systems (FAADS lineage). Figures are agency-reported,
  refresh on a lag, and can be revised as awards are modified or de-obligated.
  Very recent awards may be missing.
- **Agency names must match USAspending's toptier awarding agency name**
  (`Department of Defense`, not `Defense`); partial names can return zero rows
  silently (check the zero-result note rather than concluding no spending).
- **No grand total.** Award search returns `has_next`, not a match count. Do
  not describe `count` as "total awards matching".
- **Mixed award-type codes fail.** Never try to request contracts and grants in
  one API call; use `award_type: "both"` and let the plugin split it.
- **Detail ids.** The detail endpoint only accepts the generated
  `generated_unique_award_id` (`CONT_AWD_…`/`ASST_NON_…`); plain Award IDs work
  through the plugin's resolver but cost an extra search request.
- **No political claims.** Present amounts, recipients and dates as reported;
  do not characterize spending as waste, fraud or political favor without
  independent evidence. Always cite the award URL and retrieval date.

## Verify

```bash
eva spending status --json
eva spending search --recipient "Humana" --award-type contracts --limit 5 --json
eva spending search --query "lockheed" --agency "Department of Defense" --state TX --limit 5 --json
eva spending search --award-type grants --state NY --start-date 2025-10-01 --end-date 2025-12-31 --limit 5 --json
eva spending search --award-type both --start-date 2025-10-01 --end-date 2025-12-31 --limit 3 --json
eva spending by-agency --start-date 2025-10-01 --end-date 2025-12-31 --limit 5 --json
eva spending detail HT940216C0001 --json
eva spending detail CONT_AWD_HT940216C0001_9700_-NONE-_-NONE- --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/spending-desk/tests -q
```

Live probe (2027-01-02 UTC, from this host):

- `POST /api/v2/search/spending_by_award/` with the fields above, contracts
  codes A–D and time period 2025-10-01..2025-12-31 returned HTTP 200
  `{spending_level:"awards", limit:3, results:[3], page_metadata:{page:1,
  hasNext:true,...}, messages:[...]}`. `Award Amount` was a number, dates
  `YYYY-MM-DD`, `award_id` field came back `null`, and each row carried
  `generated_internal_id` plus `internal_id`, `awarding_agency_id`,
  `agency_slug`.
- `keywords: ["lockheed"]` + `agencies: [{type:"awarding",tier:"toptier",
  name:"Department of Defense"}]` + `place_of_performance_locations:
  [{country:"USA",state:"TX"}]` returned filtered results;
  `recipient_search_text:["humana"]` matched "HUMANA GOVERNMENT BUSINESS INC".
  Grants `["02","03","04","05"]` with a NY state filter returned grant rows
  (e.g. Award ID `NY-2024-057`, `ASST_NON_NY-2024-057_069`).
- Sending contracts + grants codes in one request returned **HTTP 422**
  `{"message":"'award_type_codes' must only contain types from one group.", ...}`.
- `POST /api/v2/search/spending_by_category/awarding_agency/` returned HTTP 200
  `{category:"awarding_agency", spending_level:"transactions", results:[{id,
  code, name, agency_slug, amount, total_outlays}], page_metadata, messages}`;
  the body-only `/api/v2/search/spending_by_category/` returned HTTP 404.
- `GET /api/v2/reference/agency/?page=1` returned HTTP 404 (the list is not
  served); `GET /api/v2/references/agency/456/` returned HTTP 200.
- `GET /api/v2/awards/CONT_AWD_HT940216C0001_9700_-NONE-_-NONE-/` and
  `GET /api/v2/awards/ASST_NON_NY-2024-057_069/` returned HTTP 200 with
  `generated_unique_award_id`, `piid`/`fain`, `total_obligation`,
  `period_of_performance`, `place_of_performance`, `awarding_agency`,
  `recipient`, `naics_hierarchy`/`psc_hierarchy` (contracts) or `cfda_info`
  (grants). A missing generated id returned JSON 404 `{detail: "No Award found
  with: …"}`; a **plain Award ID path returned HTML 404**, and the no-slash
  grant path answered HTTP 301 — always use the trailing slash.
- `award_ids: ["HT940216C0001"]` (contracts) / `["NY-2024-057"]` (grants found
  with codes 02–05) each returned the matching row with its
  `generated_internal_id` — the basis of the detail resolver.
