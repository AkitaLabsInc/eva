---
title: "Parliament Desk Ops — Canadian, UK and US state parliament data lookups"
sidebar_label: "Parliament Desk Ops"
description: "Canadian, UK and US state parliament data lookups"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Parliament Desk Ops

Canadian, UK and US state parliament data lookups.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/parliament-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Canada`, `UK`, `US`, `Parliament`, `Hansard`, `OpenParliament`, `OpenStates`, `Research` |
| Related skills | [`policy-watch-ops`](../../bundled/research/research-policy-watch-ops.md), [`uk-brief-ops`](../../bundled/research/research-uk-brief-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Parliament Desk Ops

Pull legislative data through the `parliament-desk` plugin: Canadian federal politics
(MPs, bills, debates/speeches, votes) from OpenParliament.ca, UK Parliament debates,
divisions and members from the Hansard API, and optional US state bills from OpenStates
v3. Toolset `parliament-desk`, CLI `eva parliament status|members|bills|debates|votes`.
Canada and the UK are keyless; US state bills need a free OpenStates key.

## When to Use

- "Who is the MP for Edmonton Manning / which MPs match a name or riding?"
- "What bills has the Canadian Parliament introduced recently? What is Bill C-2 about and who sponsored it?"
- "What was said in the House of Commons about unions / the economy this week?"
- "How did the House vote on Bill C-44?" / "How did the Commons or Lords vote on defence spending?"
- "Find a UK MP / recent UK debate / division on a topic."
- "What happened to a US state bill in California or New York?" (needs OpenStates key)

Do **not** use for UK bills (not covered — `bills.parliament.uk` is link-only) or
municipal/provincial politics.

## Tools

| Need | Tool | Notes |
|---|---|---|
| Source status / limits | `parliament_status` | No network; verified flags, coverage matrix, settings, limits |
| MPs / members | `parliament_members(country, query?, riding?, house?, limit?)` | `ca` (current MPs, local name/riding filter) or `uk` (Hansard; Commons default or Lords). `limit` 1–25 |
| Bills | `parliament_bills(country, query?, session?, jurisdiction?, limit?)` | `ca` (OpenParliament) or `us` (OpenStates, key + `jurisdiction` required); `uk` returns a clear unsupported error. `limit` 1–25 |
| Debates / speeches | `parliament_debates(country, query?, house?, limit?)` | `ca` (House speeches) or `uk` (Hansard search). `limit` 1–25 |
| Votes / divisions | `parliament_votes(country, query?, house?, limit?)` | `ca` (House votes) or `uk` (Commons/Lords divisions). `limit` 1–20 |

CLI: `eva parliament status`; `eva parliament members [ca|uk] [--query] [--riding] [--house] [--limit]`;
`eva parliament bills [ca|us|uk] [--query] [--session] [--jurisdiction] [--limit]`;
`eva parliament debates [ca|uk] [--query] [--house] [--limit]`;
`eva parliament votes [ca|uk] [--query] [--house] [--limit]`. All support `--json`.

## Endpoint Verification (2027-01-02)

- **OpenParliament.ca — verified live, keyless.** `GET https://api.openparliament.ca/politicians/?format=json`,
  `/bills/?format=json`, `/debates/?format=json`, `/votes/?format=json`, `/speeches/?format=json`
  and `/bills/45-1/C-2/?format=json` returned JSON (HTTP 200). Send `format=json` and
  `API-Version: v1`; list responses are `{objects: [...], pagination: {...}}`.
  - `/politicians/` lists **current MPs** only. `family_name`/`given_name` filters are
    exact and case-sensitive; `name` and `search` did not filter. The plugin therefore
    scans the current list locally for `query`/`riding`.
  - `/bills/` filters include `session` (e.g. `45-1`) and `introduced__gt=YYYY-MM-DD`;
    no keyword filter. Default ordering is not newest-first — sort locally by `introduced`.
  - `/debates/` gives sitting days (`date`, `number`, `most_frequent_word`, `url`);
    `/speeches/?document=/debates/YYYY/M/D/` gives `attribution.en`, `content.en` (HTML),
    `time`, `url`, `procedural`. Latest unfiltered `/speeches/` are mostly committee
    speeches, so House debates are built from `/debates/` + `document=`.
  - `/votes/` items: `date`, `description.{en,fr}`, `result`, `yea_total`, `nay_total`,
    `paired_total`, `bill_url`, `url`. No keyword filter — query matches locally.
- **UK Hansard API — verified live, keyless.** `GET https://hansard-api.parliament.uk/search/debates.json`,
  `/search/divisions.json`, `/search/members.json` and `/debates/debate/{extId}.json`
  returned JSON (HTTP 200). Use the `.json` suffix; query parameters are
  `queryParameters.house=Commons|Lords`, `queryParameters.searchTerm`, `queryParameters.take`,
  `queryParameters.orderBy=SittingDateDesc`. Responses are `{Results: [...], TotalResultCount}`
  (PascalCase). Members: `queryParameters.includeCurrent=true`; with no current match the
  plugin retries with `includeFormer=true`.
- **OpenStates v3 — key required, not exercised authenticated.** Keyless
  `GET https://v3.openstates.org/bills?jurisdiction=ca&per_page=1` returned HTTP 403
  `{"detail":"Must provide API Key as ?apikey or X-API-KEY..."}`. Parameters and fields
  were read from the live `https://v3.openstates.org/openapi.json` (`/bills` takes
  `jurisdiction`, `q`, `per_page`, `page`, `include=sponsorships`; response is
  `{results: [...], pagination: {total_items, max_page, ...}}`; fields include `id`,
  `identifier`, `title`, `first_action_date`, `latest_action_description`, `openstates_url`).
  Send the key in the `X-API-Key` header, never the URL.

## Settings

- `timeout_seconds` — per-request timeout, 1–60 (default 20).
- `openstates_api_key` — free key from &lt;https://openstates.org/account/profile/>;
  also read from the `OPENSTATES_API_KEY` environment variable. Never printed; only
  `configured`/`key_source` appears in status.

## Procedure

1. **Check coverage** when unsure: call `parliament_status`. `coverage.uk.bills` is
   false; `sources.openstates.configured` tells you whether US bills will work.
2. **Members**: for `ca`, pass `query` (name substring) and/or `riding` (riding or
   province substring); both are case-insensitive. For `uk`, pass `query` and optional
   `house` (Commons default, Lords); check `current` on each row — former members only
   appear when no current member matched (`searched_former: true`).
3. **CA bills**: pass `session` (e.g. `45-1`) when you know it — without it the scan is
   limited to bills introduced in the last 730 days. `query` matches title (EN/FR) and
   number locally; selected bills are enriched for `short_title`, `status` and `sponsor`
   (sponsor derived from the sponsor URL slug). Read `matched` vs `count` and `truncated`.
4. **CA debates**: with `query`, up to 5 recent sitting days are scanned locally
   (100 speeches each max); `scanned_sittings` reports how many were read. `topic` is
   null (the API has no speech topic); `most_frequent_word` is the sitting's metadata.
   For full context open `url` on openparliament.ca.
5. **UK debates/divisions**: `searchTerm` is applied server-side; `total`/`matched` and
   `truncated` show whether more results exist. Debate rows have title/date/section only
   (`speaker`/`excerpt_short` null) — follow `url` for `/debates/debate/{id}.json`. Vote
   `result` is Hansard's `TextAfterVote`; when absent it is derived (`result_derived:
   true`) and `passed` is always a derived boolean (ayes > noes).
6. **US bills**: call `parliament_bills(country="us", jurisdiction="ca", query="housing")`.
   Without a key you get a `missing_key` tool error with setup instructions — report
   that US support is optional rather than treating it as a failure of the other tools.
7. **Report** with country, chamber/house where relevant, date, bill number or division
   number, counts, and the source URL. Mention when results are local-window matches or
   derived fields.

## Licences and Attribution

- OpenParliament.ca content comes from Parliament of Canada (© His Majesty the King).
  Link back to `https://openparliament.ca/...` (the tool's `url` fields) and note that
  openparliament.ca is an independent site, not a government site.
- UK Hansard content is Parliamentary material published under the Open Parliament
  Licence; cite "UK Parliament, Hansard" with the debate/division URL.
- OpenStates data is collected from US state legislatures; cite OpenStates and the
  `openstates_url`. Check each state's terms for reuse.
- Never present parliamentary data as legal advice; verify against the official record.

## Rate Limits and Caching

- OpenParliament docs: bursts produce HTTP 429. Requests are sequential and capped; do
  not loop one call per politician/bill/vote. Bill calls can enrich up to 25 detail
  records — keep `limit` small for quick lookups.
- Hansard: no published keyless rate limit, but keep `take` modest and avoid repeated
  identical searches in one turn. Debate detail JSON can be ~100+ KB; fetch it only when
  full text is actually needed.
- OpenStates: free keys are rate-limited; use `query`/`jurisdiction` and `limit` rather
  than paging broadly. A 401/403 is surfaced as `unauthorized` (or `missing_key` when
  absent) — do not retry with the same key.
- Responses are live with no persistent cache; reuse values already returned in the
  conversation.

## Verification

- Every quote/answer names the source (`openparliament`, `hansard`, `openstates`), the
  date, and the record URL.
- CA bills: if `notes` says the window was applied (730 days or a session), say so.
- CA debates: if `query` was used, disclose that matching was local over `scanned_sittings`
  recent sitting days, and that procedural remarks/interjections are skipped.
- UK debates: never imply speaker or excerpt is known from search results — it is null.
- UK votes: disclose `result_derived` and that `passed` is derived when quoting them.
- US bills: if `missing_key`, report that OpenStates is not configured; do not claim
  there are no US bills.
- An empty result never means "no such thing" without checking filters/session/window.
