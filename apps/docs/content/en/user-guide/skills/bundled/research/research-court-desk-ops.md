---
title: "Court Desk Ops — Look up US court opinions and dockets via CourtListener"
sidebar_label: "Court Desk Ops"
description: "Look up US court opinions and dockets via CourtListener"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Court Desk Ops

Look up US court opinions and dockets via CourtListener.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/court-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `courts`, `case-law`, `opinions`, `dockets`, `courtlistener`, `legal-research`, `research` |
| Related skills | [`legal-brief`](../../optional/research/research-legal-brief.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`search-scout-ops`](../../bundled/research/research-search-scout-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Court Desk Ops

US court records through the `court-desk` plugin: the CourtListener REST API v4
(Free Law Project) covering U.S. federal and state case-law opinions plus
PACER/RECAP dockets and Supreme Court filings. Search by keyword, inspect a
case's metadata and opinion text excerpt, or look up court ids — for legal
research, background checks and citation discovery.

**A CourtListener API token is required for search and detail.** Live probes on
2027-01-02 show `/search/`, `/opinions/{id}/`, `/dockets/{id}/` and
`/clusters/{id}/` answer HTTP 401 keyless, while the API root and `/courts/`
answer HTTP 200. Set the `courtlistener_api_key` plugin setting or the
`COURTLISTENER_API_KEY` environment variable (create a free token at
&lt;https://www.courtlistener.com/profile/api-token/>). `court_status` and
`court_courts` work without a token.

## When to Use

- "Find cases about X", "what did courts say about Y", "search Ninth Circuit
  opinions on Z" → `court_search` (`type: opinions`, optional `court`,
  `filed_after`/`filed_before`, `order_by`).
- "What is docket 4214664?", "find PACER dockets about X" → `court_search`
  (`type: dockets`) then `court_detail` with `kind: docket`.
- "Summarize / excerpt the opinion in case 6613686", "who were the judges,
  what citations, what did the court hold?" → `court_detail` (`kind: opinion`,
  id = the cluster id returned by `court_search`).
- "What is the court id for the Southern District of New York?", "list federal
  appellate courts" → `court_courts` (`query`, `jurisdiction`).

Not for: legal advice, docket monitoring/alerts, PACER document downloads,
briefs or drafting (`legal-brief`), or state/local court records not indexed by
CourtListener. Not a substitute for checking official court records.

## Tools (`eva court …`)

All four tools live on the `court-desk` toolset. The plugin uses only stdlib
`urllib`, HTTPS GET only, contacts only `www.courtlistener.com`, and never
fetches the `url` it returns. Token: `courtlistener_api_key` setting or
`COURTLISTENER_API_KEY` env (settings wins), sent as `Authorization: Token
<token>`, never echoed. Missing/rejected token → `ToolError` reason
`auth_required` naming both the setting and env var.

### `court_status`

Arguments: none. No network. Returns `{ok, plugin, version, toolset, tools,
verified_on, keyless, key_required, auth_required, auth_configured,
auth_source, auth, source, endpoints, coverage, limits, rate_limits,
timeout_seconds, attribution, caveats, notes}`. `auth` includes
`token_setting`, `token_env_var`, `token_required_for` (`court_search`,
`court_detail`) and `keyless_for` (`court_status`, `court_courts`). `caveats`
is the legal-research caveat list; `notes` records the 2027-01-02 live probes
(HTTP 401 keyless, 5/min throttle, courts filter behavior).

### `court_search`

Arguments: `query` (required, 1–300 chars; keywords, phrases or CourtListener
query operators such as `caseName:miranda`); optional `type`:

- `opinions` (default; API `type=o`) — case-law opinion clusters.
- `dockets` (API `type=r`) — PACER/RECAP federal dockets plus Supreme Court,
  with up to three nested `recap_documents` per docket.

Optional `court` (court id, lowercase letters/digits, e.g. `scotus`, `ca9`,
`nysd`; parent ids include child courts); `filed_after` / `filed_before`
(`YYYY-MM-DD`, validated real dates, `after <= before`); `order_by`:

- `newest` (default) → `dateFiled desc`
- `oldest` → `dateFiled asc`
- `relevance` → `score desc`

`limit` 1–20, default 10 (trims the first API page).

Calls `GET /api/rest/v4/search/?q=&type=o|r&order_by=&court=&filed_after=&filed_before=`.
Returns `{ok, query, type, court, filed_after, filed_before, order_by, limit,
count, total_results, has_more, results, notes, attribution, fetched_at}`. Each
result is:

```json
{
  "id": 6613686,
  "kind": "opinion",
  "case_name": "Foo v. Foo",
  "court": "Hawaii Intermediate Court of Appeals",
  "court_id": "hawapp",
  "date_filed": "2003-01-10",
  "citations": ["101 Haw. 235", "65 P.3d 182"],
  "citation": "101 Haw. 235; 65 P.3d 182",
  "summary_short": "Affirmed in part, reversed in part",
  "docket_number": "24158",
  "docket_id": 63544014,
  "url": "https://www.courtlistener.com/opinion/6613686/foo-v-foo/",
  "source": "CourtListener"
}
```

- For `type: opinions`, `id` is the **cluster id** (`cluster_id`), which is
  what `court_detail` (`kind: opinion`) expects; `docket_id` is included so a
  docket detail can follow. For `type: dockets`, `id` is the `docket_id`, and
  rows add `date_terminated` and `suit_nature` (and have `citations: []`,
  `citation: null`).
- `summary_short` is the search snippet with HTML tags stripped and clipped to
  300 chars (`opinions[].snippet` for case law; `recap_documents[].snippet` →
  `short_description` → `description` for dockets). It is a search highlight,
  **not** the holding.
- `total_results` is the API `count`; for `type: dockets` that count uses
  cardinality aggregation (±6% error above 2,000 results). `has_more` reflects
  the API `next` link.
- Note: `type: opinions` searches **published** statuses only; unpublished /
  errata / separate / in-chambers / relating-to / unknown-status opinions
  require `stat_*` parameters that this plugin does not send. "Not found" is
  not proof a case doesn't exist.
- Errors: `invalid_query`, `invalid_type`, `invalid_court`, `invalid_date`,
  `invalid_date_range`, `invalid_order_by`, `invalid_limit`, `auth_required`,
  `rate_limited` (with `retry_after`), `not_found`, `http_error`,
  `network_error`, `invalid_response`, `response_too_large`.

### `court_detail`

Arguments: `id` (positive int), `kind`:

- `opinion` (default) — `id` is an **opinion-cluster id** as returned by
  `court_search` for opinions (also the id in `/opinion/<id>/` URLs).
- `docket` — `id` is a **docket id** as returned by `court_search` for dockets.

**`kind: opinion`** makes up to **4 authenticated requests**:

1. `GET /clusters/{id}/` — case name, `date_filed`, `judges`, `citations`
   (`{volume, reporter, page}` joined as `"410 U.S. 113"`), `syllabus`,
   `precedential_status`, `citation_count`, `docket_id`, `sub_opinions` URLs.
2. `GET` the first `sub_opinions` URL (`/opinions/{opinion_id}/`) — text taken
   from `html_with_citations` (preferred), else `plain_text`, `html`,
   `html_lawbox`, `html_columbia`, `html_anon_2020`, `xml_harvard`, `xml_scan`;
   HTML stripped, whitespace collapsed, capped at **3,000 chars**.
3. `GET /dockets/{docket_id}/` — `court_id`, `docket_number` (and fallbacks for
   case name / date).
4. `GET /courts/{court_id}/` (keyless, no token sent) — court name + homepage.

Returns `{ok, id, kind, case_name, court, court_id, court_homepage, date_filed,
citations, citation, judges, precedential_status, citation_count, syllabus,
text_excerpt, text_truncated, text_chars, text_source, opinion_id, docket_id,
docket_number, url, notes, attribution, fetched_at}`.

- Steps 2–4 are best-effort: a 429/5xx/404 on a later step adds a `note` and
  leaves the field `null` rather than failing the whole call. Only URLs under
  the CourtListener v4 `opinions/`/`dockets/` paths are ever followed.
- `text_excerpt` is from the first sub-opinion only; a cluster may also hold
  concurrences/dissents that are not included. Prefer the official reporter or
  court PDF when exact text matters.
- `syllabus` is capped at 1,200 chars and often empty for modern cases.
- A 404 on step 1 is `not_found` with a hint that `kind: opinion` expects a
  cluster id, not an individual opinion id.
- **Rate-limit budget:** with the default 5 requests/minute throttle, one
  opinion detail can consume 4 requests. Don't loop; space calls out.

**`kind: docket`** makes up to 2 requests (`/dockets/{id}/` then keyless
`/courts/{court_id}/`) and returns `{ok, id, kind, case_name, court, court_id,
court_homepage, date_filed, date_terminated, docket_number, judges,
nature_of_suit, cause, pacer_case_id, cluster_ids, text_excerpt: null, url,
notes, attribution, fetched_at}`. A docket record carries no opinion text;
`cluster_ids` (parsed from the docket's `clusters` URLs) lets you follow up
with `kind: opinion`. Dockets with no clusters get an explanatory note.

Other errors: `invalid_id`, `invalid_kind`, `auth_required`, `not_found`,
`rate_limited`, `http_error`, `network_error`, `invalid_response`.

### `court_courts`

Arguments: optional `query` (name prefix, 1–100 chars), optional `jurisdiction`
code, `limit` (1–20, default 10), `page` (1–200, default 1). **Keyless.**

Calls `GET /api/rest/v4/courts/?page=&jurisdiction=`. The courts endpoint has no
free-text filter — only `exact`/`iexact`/`startswith`/`istartswith` on
`short_name`, `full_name`, `citation_string`, plus `id`, `jurisdiction`,
`parent_court`, `in_use` and date filters. Therefore a `query` runs **two**
prefix requests (`short_name__istartswith` and `full_name__istartswith`, each
combined with `jurisdiction` if given) and merges by court id. Without a query
one request is made.

Returns `{ok, query, jurisdiction, page, limit, count, total_results,
api_counts, results, notes, attribution, fetched_at}`. Each court:

```json
{
  "id": "scotus",
  "short_name": "Supreme Court",
  "full_name": "Supreme Court of the United States",
  "jurisdiction": "F",
  "jurisdiction_label": "Federal Appellate",
  "citation_string": "SCOTUS",
  "in_use": true,
  "url": "https://www.courtlistener.com/api/rest/v4/courts/scotus/",
  "homepage": "http://supremecourt.gov/"
}
```

- With `query`, `total_results` is `null` and `api_counts` gives each prefix
  query's API total (`short_name`, `full_name`); the merged rows are short-name
  matches first, then full-name matches, de-duplicated.
- The API serves 20 courts per page and ignores `page_size` (verified live), so
  `limit` is capped at 20. `url` is the CourtListener API resource URL;
  `homepage` is the court's own site (`/court/<id>/` on courtlistener.com is a
  404).
- Jurisdiction codes: `F` Federal Appellate, `FD` Federal District, `FB` Federal
  Bankruptcy, `FBP` Federal Bankruptcy Panel, `FS` Federal Special, `S` State
  Supreme, `SA` State Appellate, `ST` State Trial, `SS` State Special, `TRS`
  Tribal Supreme, `TRA` Tribal Appellate, `TRT` Tribal Trial, `TRX` Tribal
  Special, `TS` Territory Supreme, `TA` Territory Appellate, `TT` Territory
  Trial, `TSP` Territory Special, `SAG` State Attorney General, `MA` Military
  Appellate, `MT` Military Trial, `C` Committee, `I` International, `T` Testing.
  Validated locally because the API answers invalid codes, unknown filters and
  comma lists with HTTP 400.
- Errors: `invalid_query`, `invalid_jurisdiction`, `invalid_limit`,
  `invalid_page`, `rate_limited`, `http_error`, `network_error`,
  `invalid_response`.

## CLI

```text
eva court status [--json]
eva court search <query> [--type opinions|dockets] [--court ID]
                       [--filed-after YYYY-MM-DD] [--filed-before YYYY-MM-DD]
                       [--order-by newest|oldest|relevance] [--limit N] [--json]
eva court detail <id> [--kind opinion|docket] [--json]
eva court courts [query] [--jurisdiction CODE] [--limit N] [--page N] [--json]
```

Failures exit `1` with `✗ …`; success exits `0`. The `court` root was checked
statically (2027-01-02) against Eva built-ins and all eva-market plugin CLI
roots; no conflict, so no `court-desk` alias is needed.

## Legal-Research Caveats (read before relying on results)

- **Not legal advice.** No attorney-client relationship. CourtListener is a
  research index; this plugin does not validate holdings, good law or
  precedential weight. For anything consequential, read the opinion, check
  subsequent citator history (affirmed/reversed/overruled) and consult a
  licensed attorney in the relevant jurisdiction.
- **Verify the official docket/opinion.** CourtListener data is aggregated from
  courts, Harvard CAP, Lawbox, Columbia, public.resource.org and its own
  scanning project. It can lag, omit cases or contain OCR errors. Confirm
  against PACER, the court's own docket/website, or an official reporter before
  quoting, filing or citing.
- **Coverage is incomplete.** State trial coverage varies widely; PACER/RECAP
  dockets exist only where someone fetched or donated them, and many dockets
  lack documents. A missing result is not proof of no case.
- **Published-only search.** Default `type: opinions` excludes unpublished and
  other statuses; say "no published cases found" rather than "no cases".
- **Snippet ≠ holding; excerpt ≠ full opinion.** `summary_short` is a keyword
  highlight; `text_excerpt` is capped at 3,000 chars from the first sub-opinion
  only. Read the full opinion via `url` before characterizing the holding.
- **Dockets counts are approximate** (±6% above 2,000 results), and docket
  records don't contain opinion text.
- **Rate limits are tight.** Documented default: 5 requests/minute, 50/hour,
  125/day; live keyless `/courts/` calls hit the same 5/min throttle (HTTP
  429 with Retry-After). One `court_detail kind=opinion` can spend 4 requests.
  Avoid retry loops; batch queries thoughtfully.
- **Privacy.** CourtListener logs search queries per its privacy policy (can be
  disabled in the account profile) and caches results for ten minutes. Don't
  put confidential client information into queries.
- **API v4 is current.** Docs moved to `wiki.free.law`; CourtListener documents
  future v5 identifier changes (`uid`), so re-verify shapes if the API version
  changes.

## Verify

```bash
eva court status --json
eva court courts --json
eva court courts --jurisdiction FD --limit 5 --json
eva court courts "Supreme" --json
# with a token configured:
eva court search "copyright" --court ca9 --limit 5 --json
eva court search "Miranda" --type opinions --order-by newest --json
eva court detail 6613686 --json
# offline tests (no network):
cd /srv/eva-agent && PY=/srv/eva-home/installs/c4b83665aad36203/environments/287b8834ab3840bbada057fcf608c3c9/venv/bin/python3.14; timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --python "$PY" python -m pytest /srv/eva-market/plugins/court-desk/tests -q
```

Live probe (2027-01-02 UTC, from this host):

- `GET https://www.courtlistener.com/api/rest/v4/` → HTTP 200 JSON endpoint
  index; `GET /api/rest/v4/courts/?id=scotus` → HTTP 200
  `{count:1, results:[{id:"scotus", short_name:"Supreme Court", full_name:
  "Supreme Court of the United States", jurisdiction:"F", citation_string:
  "SCOTUS", url:"http://supremecourt.gov/", ...}]}`.
- `GET /api/rest/v4/search/?q=copyright&type=o` keyless → **HTTP 401**
  `{"detail":"Authentication credentials were not provided."}` with
  `WWW-Authenticate: Bearer realm="api"`. `/opinions/1/`, `/dockets/1/`,
  `/clusters/1/` likewise HTTP 401 keyless. Docs show `Authorization: Token
  <token>`; `court_search` and `court_detail` require it.
- Courts filters: `?jurisdiction=F` → count 127; `?jurisdiction=F&jurisdiction=FD`
  → 252; `?parent_court=calctapp` → 6; `?id=nosuchcourt` → count 0, results [];
  `?short_name__istartswith=supreme` → 28; `?short_name__iexact=Supreme%20Court`
  → 1; `?full_name__icontains=supreme` → HTTP 400 unknown filter;
  `?jurisdiction=ZZ` and `?jurisdiction=F,FD` → HTTP 400; `page_size=25`
  ignored (20 rows/page; unfiltered total 3,365).
- Anonymous burst on `/courts/` hit HTTP 429 `{"detail":"Request was throttled.
  Rate limit exceeded: 5/min. Expected available in N seconds."}` after five
  calls. Docs list the default authenticated throttle as 5/minute, 50/hour,
  125/day (expandable via Free Law Project membership).
- Public front end `https://www.courtlistener.com/?q=copyright&type=o&order_by=dateFiled+desc&filed_after=2024-01-01`
  returned 1,483 results dated 2024–2026 and echoed the date as 01/01/2024 —
  ISO `YYYY-MM-DD` works at the search layer. The authenticated `/search/`
  endpoint could not be called keyless, so its response shape was verified from
  the official docs and API client docs (type=o fields `caseName`, `court`,
  `court_id`, `dateFiled`, `citation[]`, `cluster_id`, `docket_id`,
  `opinions[].snippet`, `absolute_url`; type=r fields `caseName`, `court`,
  `court_id`, `dateFiled`, `docketNumber`, `docket_id`, `recap_documents[]`,
  `docket_absolute_url`).
- `https://www.courtlistener.com/court/scotus/` → HTTP 404 (no public court
  page).
