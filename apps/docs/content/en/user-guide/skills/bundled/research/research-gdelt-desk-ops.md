---
title: "Gdelt Desk Ops — Global news discovery via the keyless GDELT DOC 2.0 API: query syntax, limits and caveats"
sidebar_label: "Gdelt Desk Ops"
description: "Global news discovery via the keyless GDELT DOC 2.0 API: query syntax, limits and caveats"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Gdelt Desk Ops

Global news discovery via the keyless GDELT DOC 2.0 API: query syntax, limits and caveats.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/gdelt-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `gdelt`, `news`, `research`, `global`, `keyless` |
| Related skills | [`news-radar`](../../bundled/research/research-news-radar.md), [`competitor-news-monitor`](../../bundled/research/research-competitor-news-monitor.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# GDELT Desk Ops

Global news discovery through the `gdelt-desk` plugin: keyless GDELT DOC 2.0 artlist
search (headlines, links, outlet metadata) across worldwide coverage.

## When to Use

- "What is the world's press reporting about &lt;topic> in the last day/week?"
- Finding recent articles about a phrase, theme, domain, language or source country
  before reading or citing them.
- Comparing coverage volume/headlines across countries or outlets (treat counts as
  rough signals, not measurements).
- Building a candidate reading list for `deep-read` or a `news-radar` watch.

Not for: fact-checking (GDELT is an index, not a truth signal), full article text
(only title/link/metadata is returned), paywalled-content access, historical archives
beyond the `timespan` options (max `7d`), or live TV/radio. For current-events
verification use `fact-check` / primary sources.

## Tools (toolset `gdelt-desk`)

- `gdelt_status` — endpoint, live verification notes, query syntax hints, allowed
  timespans/sorts, maxrecords cap, rate-limit behavior, GEO API omission and caveats.
  **No network.**
- `gdelt_search` — live GDELT DOC 2.0 query.
  - `query` required (1–1000 chars, no control characters). Operators belong inside
    this string, separated by spaces.
  - `timespan`: `15min`, `1h`, `24h` (default) or `7d`. Any other value is rejected
    (`invalid_timespan`). Note this plugin's default is 24h; GDELT's own default is
    3 months, so the plugin always sends `timespan` explicitly.
  - `maxrecords`: 1–50 (default 20); capped locally at 50 even if called outside schema
    validation (`max(1, min(n, 50))`).
  - `sort`: `hybridrel` (GDELT relevance/popularity blend, default) or `datedesc`
    (newest first). Other sorts rejected (`invalid_sort`).
  - `country`: optional 3-letter code (e.g. `CAN`), validated `^[A-Za-z]{3}$` and
    appended to the query as ` sourcecountry:CAN` (uppercased). Invalid codes return
    `ToolError` reason `invalid_country`. Blank/None adds nothing. The plugin does not
    validate codes against GDELT's country list.

Sends `GET https://api.gdeltproject.org/api/v2/doc/doc` with `query`, `mode=artlist`,
`format=json`, `maxrecords`, `timespan`, `sort` via `urlencode`; only that fixed host
is contacted. Tool arguments never carry URLs.

## Query Syntax

Operators must be inside the `query` value separated by spaces, not separate URL
parameters. Examples:

| Goal | Query fragment |
| --- | --- |
| Exact phrase | `"climate change"` |
| Either term | `(earthquake OR flood)` — capitalized OR in parentheses; OR blocks cannot be nested |
| Exclude | `-term` or `-domain:example.com` |
| Source country | `sourcecountry:CAN` — restrict to outlets GDELT associates with a country (the plugin's `country` argument appends a 3-letter code this way, without translating it; GDELT docs also describe country names and codes) |
| GKG theme | `theme:ENV_CLIMATECHANGE` |
| Original language | `sourcelang:english` (name or 3-letter code) |
| Domain | `domain:cnn.com`; exact match `domainis:un.org` |
| Tone | `tone>5` or `tone<-5` |

Example combined query: `"climate change" sourcecountry:CAN theme:ENV_CLIMATECHANGE`.
When quoting in shell/JSON, mind nested quotes; use single quotes in shell around a
double-quoted phrase, or let the plugin's `country` argument append `sourcecountry:`.

## Normalized Response

`gdelt_search` returns:

```
{ok, fetched_at, source, query, effective_query, country, timespan, maxrecords, sort,
 retrieved, skipped, duplicates, count, articles, source_url, note, caveats, empty_body}
```

Each article is:

```json
{"title": "Taiwan quake", "url": "https://www.setn.com/news/1965701",
 "domain": "www.setn.com", "seendate": "2027-01-02T13:00:00Z",
 "language": "Chinese", "sourcecountry": "Taiwan",
 "socialimage": "https://img.example.com/a.jpg"}
```

- `title`: HTML tags stripped, HTML entities decoded, whitespace collapsed, capped at
  300 characters (ends with `…`); empty title becomes `(untitled)`.
- `url`: must be a valid `http`/`https` URL with no whitespace; other URLs (e.g.
  `javascript:`) are skipped and counted in `skipped`. Duplicate URLs are dropped and
  counted in `duplicates`.
- `domain`: lower-cased published `domain`, or the URL host when missing.
- `seendate`: GDELT's compact UTC first-seen stamp (`20270102T080000Z`) converted to
  ISO 8601 UTC (`2027-01-02T08:00:00Z`) when parseable; otherwise the raw string is
  kept (or `null` when absent). It is GDELT's indexing time, not guaranteed publication
  time.
- `language` / `sourcecountry`: GDELT's outlet classifications, published as returned
  (e.g. `Turkish`, `Turkey`) — not a claim about the article's content or accuracy.
- `socialimage`: included only when the published value is a valid `http`/`https` URL;
  otherwise the key is omitted.
- `effective_query` is what was actually sent; `query` is what the user passed;
  `source_url` is the exact request URL. `maxrecords` caps the returned list even if
  upstream returns more.

An empty `articles` list can be genuine no-match, a too-narrow query, or upstream
trouble; `empty_body: true` means GDELT returned an HTTP 200 with an empty body, which
is treated as no matching articles. Never invent articles or claim exhaustive coverage.

## Caveats and Rate Limits (live-verified 2027-01-02)

- **Endpoint verification**: a live `GET .../api/v2/doc/doc?query=earthquake&mode=artlist
  &format=json&maxrecords=3&timespan=24H&sort=hybridrel` returned HTTP 200 JSON
  `{"articles": [{url, url_mobile, title, seendate, socialimage, domain, language,
  sourcecountry}, ...]}` on 2027-01-02. Rapid follow-up probes hit HTTP 429 with
  "Please limit requests to one every 5 seconds"; a filtered `sourcecountry`/`15min`
  verification probe could not be completed that day because of the rate limit, so
  those operators follow GDELT's published documentation rather than a fresh live
  probe.
- **Rate limit (plugin 0.1.1)**: GDELT asks for at most one request every 5 seconds.
  HTTP 429 becomes a `ToolError` with reason `rate_limited` and
  `details.retry_after_seconds`. Since 0.1.1 the plugin paces real HTTP calls
  (`min_interval_seconds`, default 5; state in `rate-limit.json` under the plugin
  data dir) and after a 429 stops calling GDELT for an exponential cooldown
  (`rate_limit_cooldown_seconds`, default 60, doubling per consecutive 429, cap
  3600s): during a cooldown `gdelt_search` fails fast (`cooling down after HTTP 429 —
  retry in Ns`) without a network call, and a success clears the strikes. Observed
  2027-01-02: a short burst kept GDELT answering 429 to this host for 25+ minutes
  (tool, CLI and curl alike). When you see rate_limited, do not poll: switch to
  Google News RSS via `osint_news` (`source=google`; `when:1h` works inside the
  query) or `web_search`, and note in the digest footer that GDELT was rate-limited.
- **Not fact-checked**: GDELT indexes news coverage. Headlines can be sensational,
  machine-translated, syndicated or inaccurate. Treat results as leads and verify
  claims against the linked article and independent primary sources.
- **Duplicates, paywalls, link rot**: the plugin dedupes identical URLs, but the same
  story can appear under different URLs/domains. Some links may be paywalled, dead or
  changed. No article body is fetched.
- **Caps and ranking**: `maxrecords` (max 50 here) returns a small ranked slice, not
  all matching coverage. `hybridrel` is a relevance/popularity blend, `datedesc` is
  newest first; counts are not a census of world coverage.
- **GEO 2.0 omitted**: `https://api.gdeltproject.org/api/v2/geo/geo` returned HTTP 404
  on 2027-01-02 (confirmed twice), so `gdelt_geo` is intentionally not implemented.
  Do not promise map/geocoded GDELT results from this plugin; use `maps` or another
  verified source for place data.
- **No cache or background polling**: every search is live. Upstream errors surface
  as `ToolError` (reasons `rate_limited`, `http`, `network`, `bad_upstream_response`,
  `too_large`, `upstream_error`, plus validation reasons `invalid_query`,
  `invalid_timespan`, `invalid_sort`, `invalid_maxrecords`, `invalid_country`).

## CLI

```
eva gdelt status [--json]
eva gdelt search --query QUERY [--timespan 15min|1h|24h|7d]
                 [--max-records N] [--sort hybridrel|datedesc]
                 [--country CAN] [--json]
```

CLI errors print `✗ …` and exit 1 (missing `--query`, bad options, HTTP 429, upstream
failure). Use `--json` for the full normalized payload.

## Settings (`plugins.entries.gdelt-desk.settings`)

- `request_timeout_seconds` (default 15, range 1–120) — per-request timeout for GDELT
  calls.
- `min_interval_seconds` (default 5, range 0–60) — minimum gap between outbound GDELT
  requests (0 disables pacing); shared across sessions via `rate-limit.json` in the
  plugin data dir.
- `rate_limit_cooldown_seconds` (default 60, range 0–3600) — first HTTP 429 cooldown;
  doubles per consecutive 429 up to 3600s; 0 disables the cooldown.

No API keys. `gdelt_status` also reports `rate_limit_state` (strikes and remaining
cooldown) from the state file.

## Disclosure

Read-only HTTPS GET requests with stdlib `urllib`, timeout, `urlencode` and a
descriptive User-Agent to `https://api.gdeltproject.org/api/v2/doc/doc` only. No API
keys, cache, database, telemetry, subprocesses or background polling. No article
bodies are downloaded.

## Verify

- `eva gdelt status --json` — endpoint, syntax, limits, GEO omission, caveats (no network).
- `eva gdelt search --query earthquake --timespan 24h --max-records 5 --json` — expect
  `articles` (or `count: 0` and the caveats); a 429 surfaces as `✗ … rate limited …`
  exit 1, so wait ~5 seconds before retrying.
- `eva gdelt search --query 'climate change' --country CAN --max-records 5 --json` —
  check `effective_query` ends with `sourcecountry:CAN`.
- `eva gdelt search --query '"climate change" (policy OR legislation) theme:ENV_CLIMATECHANGE'
  --timespan 7d --sort datedesc --json`.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/gdelt-desk/tests -q`.
