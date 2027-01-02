---
title: "Lobby Desk Ops — Look up US federal lobbying disclosures (Senate LDA)"
sidebar_label: "Lobby Desk Ops"
description: "Look up US federal lobbying disclosures (Senate LDA)"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Lobby Desk Ops

Look up US federal lobbying disclosures (Senate LDA).

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/lobby-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `lobbying`, `lda`, `senate`, `money-in-politics`, `due-diligence`, `research` |
| Related skills | [`charity-desk-ops`](../../bundled/research/research-charity-desk-ops.md), [`entity-desk-ops`](../../bundled/research/research-entity-desk-ops.md), [`filings-watch-ops`](../../bundled/research/research-filings-watch-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`legal-brief`](../../optional/research/research-legal-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Lobby Desk Ops

US federal lobbying disclosures through the `lobby-desk` plugin: the Senate
Office of Public Records (OPR) Lobbying Disclosure Act (LDA) REST API v1 at
&lt;https://lda.gov/api/v1/>. Search LD1 registrations and LD2 quarterly /
mid-year / year-end reports, inspect one filing's lobbyists, issues and
self-reported amounts, and look up lobbying firms — for money-in-politics due
diligence, background research and journalism.

The API is **keyless**: all tools work without a key (live 2027-01-02). An
optional free key (`lda_api_key` setting or `LDA_API_KEY` env, header
`Authorization: Token <key>`) raises the throttle from 15 to 120 requests per
minute. `lda.senate.gov` is retired — the plugin uses `lda.gov` only.

## When to Use

- "Who lobbies for Google?", "what did Acme Corp disclose lobbying on?", "did
  firm X lobby on climate issues?" → `lobby_search` (`query` + `match`).
- "List 2025 quarterly reports filed by a registrant", "show no-activity or
  amendment filings for 2024" → `lobby_search` (`year`, `filing_type`).
- "Who were the lobbyists on filing &lt;uuid>, what issues did they list, what
  income/expenses were reported?" → `lobby_detail`.
- "Find the lobbying firm Covenant Government Affairs / its House id / contact"
  → `lobby_registrants`.

Not for: state or local lobbying registries, FARA (foreign agents), campaign
finance contributions (FEC), or legal/compliance advice. Not a substitute for
reading the official filing on lda.gov.

## Tools (`eva lobby …`)

All four tools live on the `lobby-desk` toolset. The plugin uses only stdlib
`urllib`, HTTPS GET only, contacts only `lda.gov`, and never echoes the
optional key (redacted from errors). Keyless calls send no `Authorization`
header; a 401/403 with a configured key returns `auth_required` explaining
that the key was rejected and can be cleared for anonymous access.

### `lobby_status`

Arguments: none. No network. Returns `{ok, plugin, version, toolset, tools,
verified_on, keyless, key_required, auth_required, auth_configured,
auth_source, auth, source, endpoints, coverage, limits, rate_limits,
timeout_seconds, attribution, caveats, notes}`. `auth` has `mode` (`anonymous`
or `token`), `key_setting`, `key_env_var`, rate limits and the register URL.
`caveats` is the money-in-politics caveat list; `notes` records the 2027-01-02
live probes (page_size cap, ordering, 15/min throttle, 50 filing-type codes,
`lda.senate.gov` sunset).

### `lobby_search`

Arguments (all optional, but `page > 1` needs at least one of `query`, `year`,
`filing_type`):

- `query` — name text, 1–150 chars. How it is sent depends on `match`.
- `match` — `any` (default), `client`, `registrant` or `lobbyist`.
  - `client` → `client_name=<query>` (one request)
  - `registrant` → `registrant_name=<query>` (one request)
  - `lobbyist` → `lobbyist_name=<query>` (one request)
  - `any` → **three requests** (`client_name`, `registrant_name`,
    `lobbyist_name`), merged by filing UUID and sorted newest-posted first;
    `total_results` is `null` and `api_counts` gives each field's API total
    (`client`, `registrant`, `lobbyist`), which can overlap — treat the sum as
    an upper bound on unique filings.
- `year` — filing year, 2019 through the current year (local validation; the
  API itself also serves older years, e.g. 2008).
- `filing_type` — an LDA code, upper-cased and validated against the 50 live
  constants: `RR` registration, `RA` registration amendment, `Q1`–`Q4`
  quarterly reports, `Q1Y`/`Q2Y`… no-activity, `1T`/`2T`… termination,
  `1A`/`2A`… amendment, `MM` mid-year, `YY` year-end and `@` termination
  amendment variants. The plugin validates against all 50 codes published by
  the API's `/constants/filing/filingtypes/` endpoint.
- `limit` — 1–25, default 10 (sent as `page_size`; the API caps page_size at
  25).
- `page` — 1–100, default 1. The API rejects an explicit `page` parameter
  (even `page=1`) unless at least one filter is present (live 2027-01-02:
  `/filings/?page=1` → HTTP 400; `/filings/?page_size=2` → 200), so the plugin
  omits `page` for an unfiltered first page and rejects `page > 1` without
  `query`, `year` or `filing_type` locally.

Calls `GET /api/v1/filings/?page=&page_size=&ordering=-dt_posted&filing_year=&filing_type=&<name field>=`
(`page` is omitted for an unfiltered first page) and returns `{ok, query,
match, year, filing_type, limit, page, count,
total_results, has_more, api_counts, results, notes, attribution,
fetched_at}`. Each result is:

```json
{
  "id": "4f33e46d-4018-4899-8926-c03bb9977ae2",
  "client_name": "FUSE INTEGRATION, INC.",
  "client_id": 63333,
  "registrant_name": "COVENANT GOVERNMENT AFFAIRS, LLC",
  "registrant_id": 401109030,
  "filing_year": 2025,
  "filing_period": "first_quarter",
  "filing_period_label": "1st Quarter (Jan 1 - Mar 31)",
  "filing_type": "RR",
  "filing_type_label": "Registration",
  "income": null,
  "expenses": null,
  "dt_posted": "2025-01-01T12:03:08-05:00",
  "url": "https://lda.gov/filings/public/filing/4f33e46d-4018-4899-8926-c03bb9977ae2/print/"
}
```

- Ordering is always `ordering=-dt_posted` (newest posted first). The API's
  default is oldest first; the plugin overrides it.
- `income`/`expenses` are parsed without inventing precision (`"100000.00"` →
  `100000`; null stays null). `null` means **not reported**, never zero.
- `url` is the official print-view document on lda.gov.
- Errors: `invalid_query`, `invalid_match`, `invalid_year`,
  `invalid_filing_type`, `invalid_limit`, `invalid_page`, `auth_required`,
  `invalid_request` (HTTP 400), `rate_limited` (with `retry_after`),
  `not_found`, `http_error`, `network_error`, `invalid_response`,
  `response_too_large`.

### `lobby_detail`

Argument: `id` — the filing UUID returned by `lobby_search` in `id` (validated
as a UUID locally; the API answers malformed ids with 404, so local validation
gives a clearer error).

Calls `GET /api/v1/filings/{filing_uuid}/`. Returns `{ok, id, client,
client_id, client_description, client_state, client_country, registrant,
registrant_id, house_registrant_id, registrant_description, year, period,
period_label, type, type_label, income, expenses, expenses_method,
expenses_method_label, lobbyists, lobbyist_count, issues, issue_count,
posted_by, dt_posted, termination_date, foreign_entities,
affiliated_organizations, conviction_disclosures, url, api_url, notes,
attribution, fetched_at}`.

```json
{
  "id": "4f33e46d-4018-4899-8926-c03bb9977ae2",
  "client": "FUSE INTEGRATION, INC.",
  "registrant": "COVENANT GOVERNMENT AFFAIRS, LLC",
  "year": 2025,
  "period": "first_quarter",
  "type": "RR",
  "income": null,
  "expenses": null,
  "lobbyists": ["JOHN ROBERTI", "JANE Q DOE JR"],
  "issues": [
    {
      "code": "BUD",
      "name": "Budget/Appropriations",
      "description": "FY26 defense appropriations and authorizations"
    }
  ],
  "url": "https://lda.gov/filings/public/filing/4f33e46d-4018-4899-8926-c03bb9977ae2/print/"
}
```

- `client` / `registrant` are names; ids and descriptions sit alongside.
  `house_registrant_id` is the House clerk's registrant id when present.
- `lobbyists` flattens `lobbying_activities[].lobbyists[].lobbyist` into
  de-duplicated names (first + middle + last + suffix, as filed — often
  uppercase). `issues` de-duplicates `(general_issue_code, description)` pairs.
- `notes` flags: no income/expenses reported (typical for LD1 registrations and
  no-activity `*Y` filings); self-reported amounts; amendment filings (codes
  containing `A`, including `*AY` and `@` termination amendments) that may
  supersede earlier filings; no-activity filings (codes ending in `Y`).
- `foreign_entities` (`{name, country, contribution, ownership_percentage}`),
  `affiliated_organizations` (`{name, url}`) and `conviction_disclosures`
  (`{lobbyist, date, description}`) are normalized defensively from the
  OpenAPI schema; they were empty in the live probe.
- `url` is `filing_document_url` with a fallback to the canonical
  `https://lda.gov/filings/public/filing/<uuid>/print/`; `api_url` is the API
  resource URL.
- Errors: `invalid_id`, `not_found` (404 from the API, including malformed
  UUIDs), `auth_required`, `rate_limited`, `http_error`, `network_error`,
  `invalid_response`.

### `lobby_registrants`

Arguments: optional `query` (registrant name filter, 1–150 chars), `limit`
(1–25, default 10), `page` (1–100, default 1).

Calls `GET /api/v1/registrants/?page=&page_size=&registrant_name=`. Returns
`{ok, query, limit, page, count, total_results, has_more, results, notes,
attribution, fetched_at}`. Each registrant:

```json
{
  "id": 320510,
  "name": "GOOGLE CLIENT SERVICES LLC",
  "house_registrant_id": 39479,
  "description": null,
  "city": "Washington",
  "state": "DC",
  "country": "US",
  "contact_name": "JOHN CONNELL",
  "dt_updated": "2026-07-30T16:36:39.620866-04:00",
  "url": "https://lda.gov/api/v1/registrants/320510/"
}
```

`url` is the API resource URL (there is no verified public registrant page).
Clients (`/api/v1/clients/`, which nest the registrant) are not wrapped by a
tool; use `lobby_search` with `match: client` for client filings. Errors:
`invalid_query`, `invalid_limit`, `invalid_page`, `rate_limited`,
`http_error`, `network_error`, `invalid_response`.

## CLI

```text
eva lobby status [--json]
eva lobby search [query] [--match any|client|registrant|lobbyist]
                  [--year YYYY] [--filing-type CODE] [--limit N] [--page N] [--json]
eva lobby detail <filing_uuid> [--json]
eva lobby registrants [query] [--limit N] [--page N] [--json]
```

Failures exit `1` with `✗ …`; success exits `0`. The `lobby` root was checked
statically (2027-01-02) against Eva built-ins and all eva-market plugin CLI
roots; no conflict, so no `lobby-desk` alias is needed.

## Money-in-Politics Due-Diligence Caveats (read before relying on figures)

- **Self-reported, not verified.** Filings are submitted by lobbyists and
  registrants under the Lobbying Disclosure Act; the Senate OPR publishes them
  but does not audit accuracy or completeness. Always read the official filing
  document (`url`) before quoting a figure, client, issue or lobbyist.
- **Amendments supersede.** Registrations (`RR`) and reports are frequently
  amended (`RA`, `1A`–`4A`, `MA`, `YA`, termination amendments like `1@`).
  Several filings can describe the same registrant/client/period. The plugin
  does not deduplicate or resolve amendments — check `type`, `year`, `period`
  and posting dates, and prefer the latest amendment when they conflict.
- **Null is not zero.** LD1 registrations and no-activity (`*Y`) reports carry
  no amounts. LD2 reports disclose **either** income **or** expenses depending
  on the filer's method (expenses may be adjusted; see `expenses_method`).
  Never present `null` as `$0`, and never add income and expenses together as
  if both were reported.
- **Amounts are banded/estimated.** LDA reports use reporting thresholds and
  filers may round; treat figures as approximations, not audited accounting.
- **Scope is U.S. federal LDA only.** Not state or local lobbying registries,
  not FARA foreign-agent filings, not campaign finance (FEC). A person or firm
  absent here may still be registered elsewhere.
- **Filing types carry meaning.** `Y` = no activity, `T` = termination,
  `A`/`@` = amendment, `MM`/`YY` = mid-year/year-end (not quarterly). Check
  `filing_type` before comparing counts across periods or filers.
- **`match: any` is approximate.** Merged totals come from per-field queries
  that can overlap; `total_results` is `null` by design and `api_counts` is
  per-field. Don't report a single "total filings" number from it.
- **Time lag and coverage.** Filings appear as OPR posts them; a year with zero
  results may simply not be posted yet (2027 had 0 on 2027-01-02). The API
  accepted years before 2019 (2008 → 94,010 filings) but the plugin validates
  2019–current.
- **Rate limits.** Anonymous 15 requests/minute (900/hour) per IP; 120/minute
  (7,200/hour) with a key; HTTP 429 carries Retry-After. `match: any` costs 3
  requests; `page_size` is capped at 25; `page > 1` and any explicit `page`
  without a filter are rejected (the API requires a filter whenever `page` is
  sent).
- **Not legal advice or a compliance/lobbying-law determination.** Consult
  counsel and verify official records. Usage is subject to the LDA API Terms of
  Service.

## Verify

```bash
eva lobby status --json
eva lobby search --year 2025 --limit 5 --json
eva lobby search "Google" --match client --year 2025 --json
eva lobby search "Google" --match any --year 2025 --json
eva lobby search --year 2025 --filing-type Q1 --limit 5 --json
eva lobby detail 4f33e46d-4018-4899-8926-c03bb9977ae2 --json
eva lobby registrants "Google" --json
# offline tests (no network):
cd /srv/eva-agent && PY=/srv/eva-home/installs/c4b83665aad36203/environments/287b8834ab3840bbada057fcf608c3c9/venv/bin/python3.14; timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --python "$PY" python -m pytest /srv/eva-market/plugins/lobby-desk/tests -q
```

Live probe (2027-01-02 UTC, from this host):

- `GET https://lda.gov/api/v1/` → HTTP 200 JSON endpoint index (filings,
  contributions, registrants, clients, lobbyists, constants).
- `lda.senate.gov` did not resolve (DNS). The OpenAPI at
  `https://lda.gov/api/openapi/v1/` (bare `/api/openapi/v1` → 301) states the
  old host was deprecated 2026-01-09 and sunset 2026-07-31, successor
  `https://lda.gov/api/v1/`.
- `GET /api/v1/filings/?filing_year=2025&page_size=2` → HTTP 200
  `{count:109259, next:"…page=2&page_size=2", previous:null, results:[…]}` with
  the 30-key Filing object (`filing_uuid`, `filing_type:"RR"`,
  `filing_type_display:"Registration"`, `filing_year:2025`,
  `filing_period:"first_quarter"`, `filing_document_url:"…/print/"`,
  `income:null`, `expenses:null`, `dt_posted:"2025-01-01T12:03:08-05:00"`,
  nested `registrant`/`client`, `lobbying_activities` with `general_issue_code`
  and `lobbyists[].lobbyist{first_name,last_name,…}`, plus empty
  `conviction_disclosures`, `foreign_entities`, `affiliated_organizations`).
- `GET /api/v1/filings/4f33e46d-4018-4899-8926-c03bb9977ae2/` → HTTP 200, same
  30-key shape as list rows. Unknown UUID → HTTP 404 `{"detail":"No Filing
  matches the given query."}`; malformed UUID → HTTP 404 `{"detail":"Not
  found."}`.
- Filters live: `filing_type=Q1` (2025) → 19,912; `client_name=Google` → 90;
  `lobbyist_name=Roberti` → 283; `registrant_name=COVENANT` → 3;
  `filing_type=ZZ` → HTTP 400 `{"filing_type":["Select a valid choice. ZZ is
  not one of the available choices."]}`.
- Years live: 2019 → 80,047; 2008 → 94,010; 2027 → 0.
- **Paging/ordering live:** `page_size=100` returned 25 rows (cap 25); default
  order for 2025 filings was oldest-first (`2025-01-01T12:03:08-05:00`), and
  `ordering=-dt_posted` returned newest-first (`2026-12-29T16:09:27-05:00`).
  `GET /filings/` and `/filings/?page_size=2` → 200 (count 2,005,868), while
  `/filings/?page=1` with no filter → HTTP 400 ("You must pass at least one
  query string parameter to filter the results…"); `filing_year=2025&page=1`
  → 200. An explicit `page` requires a filter, so unfiltered first-page
  searches omit `page`.
- `GET /api/v1/registrants/?registrant_name=Google&page_size=3` → HTTP 200
  `{count:1, results:[{id:320510, url, house_registrant_id:39479,
  name:"GOOGLE CLIENT SERVICES LLC", city:"Washington", state:"DC", country:
  "US", contact_name:"JOHN CONNELL", dt_updated, …}]}`; unfiltered
  `page_size=2` → count 17,622. `GET /api/v1/clients/?client_name=Google`
  → count 71, rows with nested `registrant`.
- `GET /api/v1/constants/filing/filingtypes/` → 50 `{value, name}` pairs (the
  OpenAPI parameter enum lists only 7 and years 2021–2027; live accepts the
  full list and earlier years).
- Anonymous burst (~15 requests/min) → HTTP 429 `{"detail":"Request was
  throttled. Expected available in 8 seconds."}`; OpenAPI documents 15/min
  (900/hour) anonymous, 120/min (7,200/hour) with `Authorization: Token
  <key>`, 429 with Retry-After, default page size 25, and the requirement of a
  query filter to paginate Filings beyond page 1.
- `https://lda.gov/filings/public/filing/4f33e46d-4018-4899-8926-c03bb9977ae2/print/`
  → HTTP 200 `text/html` (the official document returned as `url`).
