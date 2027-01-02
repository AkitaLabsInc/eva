---
title: "Uk Brief Ops — UK government, company, flood and crime lookups"
sidebar_label: "Uk Brief Ops"
description: "UK government, company, flood and crime lookups"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Uk Brief Ops

UK government, company, flood and crime lookups.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/uk-brief-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `UK`, `Government`, `Companies House`, `Floods`, `Crime`, `Research` |
| Related skills | [`fact-check`](../../bundled/research/research-fact-check.md), [`news-radar`](../../bundled/research/research-news-radar.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# UK Brief Ops

Answer UK public-information questions through the `uk-brief` plugin: GOV.UK search,
Companies House company search, Environment Agency flood warnings and UK Police
street-level crime summaries. Toolset `uk-brief`, CLI `eva uk status|gov|company|flood|crime`.
Every result carries its source URL and Open Government Licence v3.0 attribution.

## When to Use

- "What does GOV.UK guidance say about X?" / "Find the official page for X."
- "Look up company X on Companies House" (needs `companies_house_api_key`).
- "Are there flood warnings near Oxford / in England right now?"
- "How much crime is reported near this postcode/point, and of what type?"
- Morning brief or news check touching UK government, business or safety.

## Tools

| Need | Tool | Notes |
|---|---|---|
| Source status / probe | `uk_status(probe?)` | No network by default; shows whether the CH key is configured |
| GOV.UK search | `uk_gov_search(query, limit?)` | Guidance, publications, news, policies; 1–25 results |
| Companies House | `uk_company(query, limit?)` | Requires `companies_house_api_key`; name/number search |
| Flood warnings | `uk_flood(lat?, lon?, radius_km?, min_severity?, limit?)` | England only; `lon` → `long`, `radius_km` → `dist` |
| Street crime summary | `uk_crime(lat, lng, month?, sample_limit?)` | England, Wales & NI; aggregated counts + small sample |

CLI: `eva uk status|gov|company|flood|crime` (all `--json`; `status --probe`;
`crime --lat --lng [--month]`; `flood [--lat --lon] [--radius] [--min-severity]`).

## Endpoint Verification (2027-01-02)

- **GOV.UK search — verified live.** `https://www.gov.uk/api/search.json?q=&count=&fields=...`
  returns JSON with `total` and `results[]`. Use `fields` including
  `content_store_document_type` (requesting `document_type` alone is rejected).
- **Companies House — endpoint verified, key required.** HTTP 401 without credentials is
  expected. Auth is HTTP Basic with the API key as username and a blank password.
- **EA flood-monitoring — verified live.** Parameter names are `min-severity`, `lat`,
  `long`, `dist` (`min_severity` and `limit` return HTTP 400). Covers England only and is
  labelled Beta.
- **UK Police — verified live.** `crimes-street/all-crime?lat=&lng=&date=YYYY-MM` works;
  a London month returns ~1 MB, so results are summarized. Covers England, Wales and
  Northern Ireland — not Scotland.

## Settings

- `companies_house_api_key` — Companies House API key; required by `uk_company` only.
  Missing key → `missing_setting` tool error. Never echoed in results, errors or status.
- `timeout_seconds` — request timeout, default 20 (1–60).
- `default_flood_radius_km` — default flood search radius, 1–100 (20).

## Procedure

1. **GOV.UK**: call `uk_gov_search(query, limit)`. Quote the title, URL and format;
   `updated` is the public timestamp. Descriptions are index snippets — open the URL
   (or use `deep-read`) before relying on page details.
2. **Companies House**: call `uk_company(query, limit)`. Identify the company by
   `company_number` and `status`; use the returned company URL for filings. If the tool
   returns `missing_setting`, tell the user the key must be added to the plugin settings —
   never ask them to paste a key into chat.
3. **Floods**: use `uk_flood` — pass `lat`/`lon` (with optional `radius_km`, default 20)
   when a place is known, or `min_severity: 3` to see warnings/alerts nationwide. Results
   are ordered most severe first (level 1 severe flood warning, 2 flood warning,
   3 flood alert, 4 no longer in force). Cite `severity`, `description`, `area`, `raised`
   and the EA documentation URL. This is not official advice.
4. **Crime**: call `uk_crime(lat, lng, month?)`; when the user gives a month, format it
   `YYYY-MM` and remember data lags one to two months. Report `total`, the top
   `by_category` counts and the `months` covered — never imply a place is "safe" from a
   low count, and note the data excludes Scotland.
5. **Close with attribution** for every answer: "Contains public sector information
   licensed under the Open Government Licence v3.0" with the source URL.

## Licences and Attribution

- Open Government Licence v3.0: https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/
  All tools return `attribution` and `licence_url`; include them (or a short form with the
  source link) in answers.
- Sources: GOV.UK (`https://www.gov.uk/search`), Companies House
  (`https://find-and-update.company-information.service.gov.uk`), Environment Agency
  flood-monitoring (`https://environment.data.gov.uk/flood-monitoring/doc/reference`),
  data.police.uk (`https://data.police.uk/docs/`).
- `uk_flood` passes through EA `meta` (publisher, licence, documentation, version).

## Rate Limits and Caching

- Responses are live; no persistent cache. Avoid repeated identical queries in one turn.
- GOV.UK search: keep `limit` small (≤ 10) and use specific keywords.
- Companies House: the API key has its own rate limit (600 requests per 5 minutes per
  key); a 429 is reported as `rate_limit` — wait and do not retry immediately.
- Police crime responses are large (~1 MB for a central-London month); query a month
  you need instead of looping over months, and rely on the summary.
- EA flood endpoint is a Beta service; avoid hammering it — one check per question is
  enough. If a source fails, report the failure; do not invent values.

## Verification

- Every claim names the source (`GOV.UK`, `Companies House`, `Environment Agency`,
  `data.police.uk`) and the URL or id (company number, flood area id).
- OGL attribution is present whenever GOV.UK, Companies House, EA or police data is used.
- Companies House results are not treated as proof of trading status beyond `status`.
- Flood warnings are described as feed data at `fetched_at`, not official instructions.
- Crime counts are summaries for the stated point/month; Scotland is out of coverage.
