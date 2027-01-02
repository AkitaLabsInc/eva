---
title: "College Desk Ops"
sidebar_label: "College Desk Ops"
description: "US college data via the College Scorecard API: search, detail, costs, admissions, earnings and debt, with caveats"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# College Desk Ops

US college data via the College Scorecard API: search, detail, costs, admissions, earnings and debt, with caveats.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/college-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `college`, `scorecard`, `education`, `research`, `civic-data` |
| Related skills | [`fact-check`](../../bundled/research/research-fact-check.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`essay-review`](../../bundled/productivity/productivity-essay-review.md), [`campaign-desk-ops`](../../bundled/research/research-campaign-desk-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# College Desk Ops

US college data through the `college-desk` plugin: College Scorecard institution-level
search and detail (cost, admissions, size, earnings, completion, federal debt and Pell
rates). Descriptive data, not a ranking or enrollment advice.

## When to Use

- "What does College Scorecard show for &lt;school> — tuition, admission rate, earnings,
  completion, debt?"
- Finding a school's Scorecard `id` by name, state and ownership type.
- Comparing a short list of schools on sticker tuition, admissions selectivity, size,
  median earnings, completion and federal debt.
- Building a source-backed brief or fact-check on a higher-education claim.

Not for: rankings or "best school" verdicts, program-level (major) outcomes (this plugin
requests only institution-level fields), net-price calculators, admissions chances for a
specific student, or live tuition quotes — verify with the school's official site,
financial aid office and College Navigator (https://collegescorecard.ed.gov/).

## Tools (toolset `college-desk`)

- `college_status` — endpoint, key readiness (personal key vs DEMO_KEY fallback),
  limits, verified field lists, live-verification notes and caveats. **No network.**
- `college_search` — `GET https://api.data.gov/ed/collegescorecard/v1/schools`.
  - `query` optional school name text (1–200 chars, sent as `school.name`).
  - `state` optional 2-letter USPS state/territory code (`school.state`).
  - `ownership` optional `public` → `school.ownership=1`, `private_nonprofit` → `2`,
    `private_forprofit` → `3` (codes `1`/`2`/`3` are also accepted by the store).
  - `limit` 1–20 (default 10, sent as `per_page`; local clamp at 20).
  - `page` zero-indexed 0–100 (default 0, sent as `page`; the API's
    `metadata.page` was `0` for the first page in live probes).
  - At least one of `query`, `state`, `ownership` is required
    (`invalid_arguments` otherwise).
  - Always sends the verified field list explicitly as `fields=`.
- `college_detail` — one school by numeric `id` (1–99,999,999, e.g. `166027`).
  Uses the live-verified id filter `GET /v1/schools?id=<id>&fields=...` (not the
  path-style endpoint; see below). Unknown ids become a `ToolError` with reason
  `not_found`.

Tool arguments never carry URLs or credentials. Only `https://api.data.gov` is contacted.

## Normalized Response

`college_search` returns `{ok, fetched_at, source, endpoint, query, state, ownership,
ownership_code, limit, page, requested_page, total, per_page, retrieved, skipped, count,
schools, source_url, api_key_source, note, caveats}`. Each school:

```json
{"id": 166027, "name": "Harvard University", "city": "Cambridge", "state": "MA",
 "zip": "02138", "ownership": "private_nonprofit", "ownership_code": 2,
 "url": "https://www.harvard.edu/", "size": 7601, "admission_rate": 0.0365,
 "tuition_in_state": 64796, "tuition_out_state": 64796,
 "median_earnings": 121957, "completion_rate": 0.9708}
```

Missing values are always present as `null`, never zero; entries without an `id` are
skipped and counted in `skipped`. `url` comes from `school.school_url`, normalized to
`https://` when the API returns a bare host (live value was `www.harvard.edu/`).

`college_detail` returns `{ok, fetched_at, source, endpoint, id, retrieved, total,
school, source_url, api_key_source, note, caveats}`. `school` has the search fields plus:

```json
{"locale": 12, "sat_average": 1553, "attendance_cost": 89279,
 "median_debt_completers": 17559, "pell_grant_rate": 0.1993,
 "retention_rate": 0.983}
```

Field mapping: `size` ← `latest.student.size`; `admission_rate` ←
`latest.admissions.admission_rate.overall`; `tuition_in_state/out_of_state` ←
`latest.cost.tuition.*`; `median_earnings` ←
`latest.earnings.10_yrs_after_entry.median`; `completion_rate` ←
`latest.completion.completion_rate_4yr_150nt`; `attendance_cost` ←
`latest.cost.attendance.academic_year`; `median_debt_completers` ←
`latest.aid.median_debt.completers.overall`; `pell_grant_rate` ←
`latest.aid.pell_grant_rate`; `retention_rate` ←
`latest.student.retention_rate.four_year.full_time`; `sat_average` ←
`latest.admissions.sat_scores.average.overall`.

`source_url` is the exact request URL with `api_key=REDACTED`; the key is never
returned in results or errors. `api_key_source` is `settings`, `env`, or `demo`.

## Important Endpoint Quirks (live-verified 2027-01-02)

- **Path-style detail is 404**: `GET https://api.data.gov/ed/collegescorecard/v1/schools/166027?api_key=DEMO_KEY`
  returned HTTP 404 with an HTML error page ("An Error Occurred: Not Found") on
  2027-01-02, as did `/v1/schools/999999999`. The working detail request is the id
  filter: `GET /v1/schools?id=166027&fields=...` (HTTP 200, one result). An unknown id
  through `?id=` (e.g. `?id=999999999`) returned HTTP 404. Do not "fix" this back to a
  path URL.
- **`metadata.page` is zero-indexed**: the first page returned `metadata.page: 0`
  (with `per_page: 2`). The plugin sends `page` as given and reports `page` from
  metadata plus `requested_page`.
- **Fields come back flat**: without `keys_nested=true`, the API returns dotted keys
  such as `"latest.cost.tuition.in_state"` at the top level of each result; the plugin
  requests only verified field names.
- **Verified field list**: `college_status.fields.search` and `.detail` list the exact
  fields requested. Every listed field appeared in live 200 responses (missing values
  are simply omitted upstream and normalize to `null`).
- **Ownership codes**: `1` public, `2` private nonprofit (observed for Harvard),
  `3` private for-profit per the Scorecard data dictionary. A live filter probe used
  `school.ownership=1`; code 3 was not separately observed live.

## Caveats and Rate Limits (live-verified 2027-01-02)

- **Historical cohorts, not today**: Scorecard outcomes describe past cohorts and lag
  the present. `latest.*` is the most recent available data for each metric, and
  different metrics may come from different data years (College Scorecard docs).
- **Not a ranking**: figures are institution-reported U.S. Department of Education
  data; they do not measure program quality, fit, or value for a particular student.
- **Null is not zero**: small cohorts, privacy suppression or non-reporting omit
  fields. A null `admission_rate` often means open admissions or no reported admissions
  data.
- **Metric definitions**: `admission_rate` is overall (all applicants), not by
  residency, program or aid status. Tuition fields are published sticker tuition for
  the latest year, not net price after grants; `attendance_cost` is total cost of
  attendance before aid. `median_earnings` covers students who received federal aid and
  were working 10 years after entry, excluding non-recipients, non-workers and many
  graduate outcomes. `completion_rate` is the share of first-time full-time students
  completing within 150% of normal time. `median_debt_completers` is cumulative federal
  loan debt among completers with loans; `pell_grant_rate` is the share of
  undergraduates receiving Pell grants.
- **Verify decisions** with the school's official site, financial aid office and
  College Navigator (https://collegescorecard.ed.gov/).
- **DEMO_KEY is low-limited**: live probes worked with `api_key=DEMO_KEY`; api.data.gov
  documents DEMO_KEY limits of 30 requests per IP per hour and 50 per IP per day, while
  personal keys default to 1,000 requests per hour (College Scorecard docs). A
  plugin-level follow-up call on 2027-01-02 hit HTTP 429 ("You have exceeded your rate
  limit. Try again later or contact us for assistance: https://api.data.gov:443",
  `Retry-After` ~24,310 s). HTTP 429 becomes a `ToolError` with reason `rate_limited`;
  the plugin never retries or sleeps.
- **Verified endpoints/shapes**: `GET /v1/schools?school.name=Harvard&per_page=2&
  fields=...` (200, metadata total 1), `school.state=RI` (200, total 23),
  `school.state=MA&school.ownership=1` (200), `?id=166027&fields=...` (200, one
  result), unknown name (200, total 0, results []), plugin-level `college_search` and
  `college_detail` end-to-end calls (200, normalized as above), and the 429 path.
- **Not live-probed** (handled generically): ownership filter values 2 and 3,
  401/403/400 bodies, and 429/404 bodies from the plugin before quota exhaustion.
  `status.unverified` lists these too.

Error reasons: `rate_limited`, `auth_failed`, `not_found`, `bad_request`, `http`,
`network`, `bad_upstream_response`, `too_large`, `upstream_error`, `missing_api_key`,
`invalid_query`, `invalid_state`, `invalid_ownership`, `invalid_limit`, `invalid_page`,
`invalid_id`, `invalid_arguments`.

## CLI

```
eva college status [--json]
eva college search [--query Harvard] [--state MA]
                   [--ownership public|private_nonprofit|private_forprofit]
                   [--limit N] [--page N] [--json]
eva college detail --id 166027 [--json]
```

CLI errors print `✗ …` and exit 1 (missing `--id`, no search filters, bad options,
HTTP 429, unknown id). Use `--json` for the full normalized payload.

## Settings (`plugins.entries.college-desk.settings`)

- `scorecard_api_key` (secret, default empty; env `SCORECARD_API_KEY`) — College
  Scorecard key. `COLLEGE_SCORECARD_API_KEY` is also accepted as an env alias.
  Precedence: setting → `SCORECARD_API_KEY` → `COLLEGE_SCORECARD_API_KEY`.
- `allow_demo_key` (bool, default true) — when no key is configured, fall back to
  `DEMO_KEY`; set false to return `missing_api_key`.
- `request_timeout_seconds` (int, default 20, range 1–120) — per-request timeout.

## Disclosure

Read-only HTTPS GET with stdlib `urllib`, timeout, `urlencode` and a descriptive
User-Agent to `https://api.data.gov` only. The API key is sent only as the `api_key`
query parameter to that host and is redacted from `source_url` and every error message.
No cache, database, telemetry, subprocesses or background polling; no retries.

## Verify

- `eva college status --json` — key readiness, DEMO_KEY fallback, field lists, limits,
  caveats and the path-style 404 note (no network).
- `eva college search --query Harvard --state MA --json` — expect `schools` with
  Harvard `id: 166027`, or a clear `rate_limited` error when DEMO_KEY is exhausted.
- `eva college detail --id 166027 --json` — check normalized cost, admissions,
  earnings, completion, debt and Pell fields; unknown id → `✗ … No school found …`.
- Offline tests: `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --python "$PY" python -m pytest /srv/eva-market/plugins/college-desk/tests -q`.
