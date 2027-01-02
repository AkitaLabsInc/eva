---
title: "Campaign Desk Ops"
sidebar_label: "Campaign Desk Ops"
description: "US campaign finance via the OpenFEC API: candidates, committees, totals and itemized contributions, with FEC caveats"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Campaign Desk Ops

US campaign finance via the OpenFEC API: candidates, committees, totals and itemized contributions, with FEC caveats.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/campaign-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `fec`, `openfec`, `campaign-finance`, `elections`, `research`, `civic-data` |
| Related skills | [`fact-check`](../../bundled/research/research-fact-check.md), [`news-radar`](../../bundled/research/research-news-radar.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`charity-desk-ops`](../../bundled/research/research-charity-desk-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Campaign Desk Ops

US campaign finance data through the `campaign-desk` plugin: OpenFEC candidates,
committees, committee totals and itemized Schedule A contributions. Civic data — not
voting advice, endorsement, or legal/tax advice.

## When to Use

- "Who is running for &lt;office> in &lt;state> in 2026, and what is their FEC id?"
- Finding a candidate's FEC committees and their principal campaign committee.
- Reviewing a committee's cycle totals (receipts, disbursements, cash on hand).
- Looking at itemized Schedule A receipts for a committee (who gave how much, when,
  reported employer/occupation/city/state).
- Gathering source data for a fact-check or election coverage brief.

Not for: voting recommendations or predicting outcomes, state/local-only races not
reported to the FEC, lobbying/foreign-agent data, legal conclusions about a
contribution, or live election-night results. For claim verification use `fact-check`
and the official FEC filings at https://www.fec.gov/data/.

## Tools (toolset `campaign-desk`)

- `campaign_status` — endpoint, key readiness (personal key vs DEMO_KEY fallback),
  rate-limit behavior, limits, live-verification notes and caveats. **No network.**
- `campaign_candidates` — `GET https://api.open.fec.gov/v1/candidates/`.
  - `query` optional name text (1–100 chars, sent as `q`).
  - `state` optional 2-letter USPS state/territory code (`US` for president).
  - `office` optional: `house` → `H`, `senate` → `S`, `president` → `P` (codes
    `H`/`S`/`P` are also accepted by the store).
  - `cycle` optional even year 1980–2030 (two-year cycle named for its ending year,
    e.g. 2024 or 2026).
  - `limit` 1–20 (default 10; sent as `per_page`; local clamp at 20).
  - At least one of `query`, `state`, `office`, `cycle` is required
    (`invalid_arguments` otherwise).
- `campaign_committee` — exactly one of:
  - `candidate_id` (H/S/P + 8 letters/digits, e.g. `P80000722`): lists committees via
    `GET /v1/candidate/{id}/committees/`. `limit` 1–50 (default 20).
  - `committee_id` (C + 8 digits, e.g. `C00703975`): detail via
    `GET /v1/committee/{id}/`, plus (unless `include_totals=false`) totals via
    `GET /v1/committee/{id}/totals/`. `cycle` picks the totals row; omit it for the
    newest row. A missing totals row or a totals 404 yields `totals: null` with a
    `totals_note` instead of failing the detail.
- `campaign_contributions` — `GET https://api.open.fec.gov/v1/schedules/schedule_a/`.
  - `committee_id` required (C + 8 digits).
  - `cycle` optional even year 1980–2030; **default 2026**, sent as
    `two_year_transaction_period`.
  - `limit` 1–25 (default 10; sent as `per_page`; local clamp at 25).

Tool arguments never carry URLs or credentials. Only `https://api.open.fec.gov` is
contacted.

## Normalized Response

`campaign_candidates` returns `{ok, fetched_at, source, endpoint, query, state, office,
cycle, limit, retrieved, skipped, count, pagination, candidates, source_url,
api_key_source, note, caveats}`. Each candidate:

```json
{"candidate_id": "P80000722", "name": "BIDEN, JOSEPH R JR", "party": "DEM",
 "party_full": "DEMOCRATIC PARTY", "office": "P", "office_full": "President",
 "state": "US", "district": "00", "cycles": [1988, 2008, 2020, 2024, 2026],
 "election_years": [1988, 2008, 2020, 2024], "active_through": 2024,
 "has_raised_funds": true, "last_file_date": "2023-09-05",
 "url": "https://www.fec.gov/data/candidate/P80000722/"}
```

Missing values are `null`; entries without a `candidate_id` are skipped and counted in
`skipped`.

`campaign_committee` returns `{ok, fetched_at, source, mode, candidate_id,
committee_id, cycle, limit, retrieved, skipped, count, pagination, committees, committee,
totals, totals_note, source_url, totals_source_url, api_key_source, note, caveats}`.

- Candidate mode: `mode: "candidate"`, `committee: null`, `totals: null`; each committee
  is `{committee_id, name, type, type_code, designation, designation_code,
  candidate_ids, cycles, party, state, url}`.
- Committee mode: `mode: "committee"`, `committee` holds `{committee_id, name, type,
  type_code, designation, designation_code, candidate_ids, cycles, party, state, url,
  treasurer_name, affiliated_committee_name, filing_frequency, email}`,
  `committees: [committee]`, and `totals` is:

```json
{"cycle": 2024, "receipts": 1175189365.41, "disbursements": 1175214805.8,
 "cash_on_hand": 1762056.63, "individual_contributions": 613557356.86,
 "coverage_start_date": "2023-01-01T00:00:00",
 "coverage_end_date": "2024-12-31T00:00:00"}
```

`cash_on_hand` prefers `last_cash_on_hand_end_period` and falls back to
`cash_on_hand_end_period`.

`campaign_contributions` returns `{ok, fetched_at, source, endpoint, committee_id,
cycle, limit, retrieved, skipped, count, pagination, contributions, source_url,
api_key_source, note, caveats}`. Each itemized receipt:

```json
{"contributor_name": "AMALGAMATED BANK", "employer": null, "occupation": null,
 "amount": 3506.2, "date": "2024-12-31", "city": "NEW YORK", "state": "NY",
 "receipt_type": null, "is_individual": false, "entity_type": "ORG",
 "amendment_indicator": "N", "sub_id": "4051220251193566101"}
```

- `contributor_name` falls back to `contributor_first_name + contributor_last_name`
  when `contributor_name` is empty.
- `receipt_type` falls back through `receipt_type`, `receipt_type_desc`,
  `receipt_type_full`.
- `amount` and `date` map from `contribution_receipt_amount` and
  `contribution_receipt_date`; `employer`/`occupation`/`city`/`state` map from the
  `contributor_*` fields.
- `pagination` exposes `count`, `is_count_exact`, `page`, `pages`, `per_page`; live
  Schedule A returned `is_count_exact: false` with a multi-million count.

`source_url` is the exact request URL with `api_key=REDACTED`; the key is never
returned in results or errors. `api_key_source` is `settings`, `env`, or `demo`.

## Caveats and Rate Limits (live-verified 2027-01-02)

- **Self-reported and amendable**: FEC filings are filed by campaigns and committees
  and can be amended later; totals and receipts can change. OpenFEC data are updated
  nightly per FEC docs.
- **Reported, not verified**: contributor names, employers and occupations are as
  filed; the FEC does not verify them. A large or odd-looking receipt is a lead for
  verification, not proof of wrongdoing.
- **Itemized only**: Schedule A rows are itemized receipts. Unitemized small-dollar
  contributions appear only in committee totals. Rows may include refunds, transfers,
  memo entries, conduits and non-individual receipts — inspect `receipt_type`,
  `entity_type` and `is_individual`.
- **Cycle scoping and candidate ids**: totals and contributions cover the requested
  two-year cycle, not a candidate's whole career. Candidate ids are per office (a
  person who ran for another office has another id), and a candidate can have several
  committees across cycles.
- **Capped slices**: results are capped by `limit` and are a slice of OpenFEC's default
  ordering, not a ranked or exhaustive list. Schedule A `pagination.count` may be
  inexact.
- **Civic data, not advice**: do not turn these figures into voting advice,
  endorsements or legal/tax conclusions. Verify material claims against official FEC
  filings (https://www.fec.gov/data/) and the filing images.
- **DEMO_KEY is low-limited**: live probes on 2027-01-02 worked with `api_key=DEMO_KEY`
  and then returned HTTP 429 `{"error":{"code":"OVER_RATE_LIMIT","message":"You have
  exceeded your rate limit of 40 calls per hour for the DEMO_KEY, 1000 calls per hour
  for a personal key, or 120 calls per minute for an upgraded key. ..."}}` with
  `Retry-After` (~24,300 s observed) and `X-Ratelimit-Limit: 10` headers. HTTP 429 is
  returned as a `ToolError` with reason `rate_limited`; the plugin never retries or
  sleeps. Wait for the window to reset or configure a personal key (free at
  https://api.data.gov/signup/).
- **Verified endpoints/shapes**: `/v1/candidates/?q=Biden&per_page=2` (200; `q`, plus
  documented `state`, `office`, `cycle`, `per_page`), `/v1/candidates/search/?q=Biden`
  (200; same plus `principal_committees`; not used by the plugin),
  `/v1/candidate/P80000722/` (200), `/v1/candidate/P80000722/committees/` (200),
  `/v1/committees/?candidate_id=P80000722` (200), `/v1/committee/C00703975/` (200),
  `/v1/committee/C00703975/totals/?cycle=2024` (200), and
  `/v1/schedules/schedule_a/?committee_id=C00703975&two_year_transaction_period=2024&per_page=1`
  (200). Plugin-level calls after the limit was reached confirmed the graceful
  `rate_limited` path live.
- **Not live-probed** (handled generically): state/office/cycle filter combinations
  (documented by OpenFEC), 401/403/400/404 response bodies, and totals with
  `include_totals=false` (by design it makes one fewer request). `status.unverified`
  lists these too.

Error reasons: `rate_limited`, `auth_failed`, `not_found`, `bad_request`, `http`,
`network`, `bad_upstream_response`, `too_large`, `upstream_error`, `missing_api_key`,
`invalid_query`, `invalid_state`, `invalid_office`, `invalid_cycle`,
`invalid_candidate_id`, `invalid_committee_id`, `invalid_limit`, `invalid_arguments`.

## CLI

```
eva campaign status [--json]
eva campaign candidates [--query Biden] [--state NY] [--office house|senate|president]
                        [--cycle 2026] [--limit N] [--json]
eva campaign committees --candidate-id P80000722 [--limit N] [--json]
eva campaign committees --committee-id C00703975 [--cycle 2024] [--no-totals] [--json]
eva campaign contributions --committee-id C00703975 [--cycle 2024] [--limit N] [--json]
```

CLI errors print `✗ …` and exit 1 (missing `--committee-id`, bad arguments, HTTP 429,
upstream failure). Use `--json` for the full normalized payload.

## Settings (`plugins.entries.campaign-desk.settings`)

- `openfec_api_key` (secret, default empty; env `OPENFEC_API_KEY`) — OpenFEC key. The
  runtime also accepts `FEC_API_KEY` and `OPENSFEC_API_KEY` from the profile env/secrets
  store. Precedence: setting → `OPENFEC_API_KEY` → `FEC_API_KEY` → `OPENSFEC_API_KEY`.
- `allow_demo_key` (bool, default true) — when no key is configured, fall back to
  `DEMO_KEY`; set false to return `missing_api_key`.
- `request_timeout_seconds` (int, default 20, range 1–120) — per-request timeout.

## Disclosure

Read-only HTTPS GET with stdlib `urllib`, timeout, `urlencode` and a descriptive
User-Agent to `https://api.open.fec.gov` only. The API key is sent only as the `api_key`
query parameter to that host and is redacted from `source_url` and every error message.
No cache, database, telemetry, subprocesses or background polling; no retries.

## Verify

- `eva campaign status --json` — key readiness, DEMO_KEY fallback, limits, caveats (no
  network).
- `eva campaign candidates --query Biden --limit 5 --json` — expect `candidates` or a
  clear `rate_limited` error when DEMO_KEY is exhausted; configure a key if you need
  reliable volume.
- `eva campaign committees --candidate-id P80000722 --json`, then
  `eva campaign committees --committee-id <id> --cycle 2024 --json` — check `totals`
  and `totals_note`.
- `eva campaign contributions --committee-id <id> --cycle 2024 --limit 10 --json` —
  check normalized receipts and `pagination.is_count_exact`.
- Offline tests: `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --python "$PY" python -m pytest /srv/eva-market/plugins/campaign-desk/tests -q`.
