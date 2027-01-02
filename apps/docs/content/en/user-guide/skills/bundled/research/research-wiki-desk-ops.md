---
title: "Wiki Desk Ops — Wikipedia summaries, search and on-this-day via wiki-desk"
sidebar_label: "Wiki Desk Ops"
description: "Wikipedia summaries, search and on-this-day via wiki-desk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Wiki Desk Ops

Wikipedia summaries, search and on-this-day via wiki-desk.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/wiki-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `wikipedia`, `wikimedia`, `encyclopedia`, `research`, `summaries`, `search`, `on-this-day` |
| Related skills | [`fact-check`](../../bundled/research/research-fact-check.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`arxiv`](../../bundled/research/research-arxiv.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Wiki Desk Ops

Keyless Wikipedia/Wikimedia public knowledge through the `wiki-desk` plugin
(toolset `wiki`): article summaries, search, on-this-day events and random
articles. No API keys; the only settings are `default_language` (default `en`)
and `request_timeout_seconds` (default 20, range 5-120).

## When to Use

- "Who was Albert Einstein?" / "Give me a quick summary of quantum computing."
- "Search Wikipedia for X" / "Which article covers X?"
- "What happened on this day in history?" / "What happened on January 2?"
- "Give me a random Wikipedia article."
- First-pass orientation and definitions before deeper research.
- Not for breaking news, live prices, or primary evidence: Wikipedia is a
  tertiary source.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `wiki_status` | none | `{ok, plugin, keyless, default_language, languages, language_pattern, timeout_seconds, sources, attribution, verified, verified_notes, notes}`. No network call. |
| `wiki_summary` | `title`, `lang?`, `resolve?` (default true), `include_html?` (default false) | `{ok, service, title, description, extract, extract_html?, url, lang, type, pageid, thumbnail, attribution, resolved_from?, note?}`. |
| `wiki_search` | `query`, `lang?`, `limit?` (1-20, default 10) | `{ok, service, lang, query, limit, count, total_hits, results, source, request_url, attribution, note?}`; each result is `{title, description, excerpt, url, pageid?}`. |
| `wiki_on_this_day` | `month?` (1-12), `day?` (1-31), `lang?` | `{ok, service, lang, month, day, date, defaulted_to_today, count, events, source, request_url, attribution, note?}`; each event is `{year, text, pages: [{title, url}]}`. |
| `wiki_random` | `lang?` | Random summary with `service=random` and the same fields as `wiki_summary`. |

- **Titles.** Titles are normalized with underscores and URL-encoded (`C++` ->
  `C%2B%2B`, `AC/DC` -> `AC%2FDC`). If the exact title is missing and
  `resolve=true`, `wiki_summary` searches and uses the first match, setting
  `resolved_from`; `resolve=false` returns a `not_found` tool error instead.
- **Disambiguation.** Pages with `type=disambiguation` are returned with a clear
  `note`; pick a specific article via `wiki_search` before relying on the extract.
- **Search.** Primary is Wikipedia REST search
  (`/w/rest.php/v1/search/page`), with MediaWiki
  `api.php?action=query&list=search` as fallback. Excerpts are plain text (HTML
  snippets stripped). `total_hits` is populated only by the fallback.
- **On this day.** Supply both `month` and `day`, or omit both for today's date
  (UTC); supplying only one is an `invalid_date` error. `source` is
  `wikimedia-feed` or `wikipedia-rest-feed` if the fallback answered.
- **CLI.** `eva wiki status|summary|search|today|random`; errors exit 1 with
  `✗ ...` and `--json` gives machine-readable output.

## Languages

Default is `en` (`default_language` setting); codes are validated against
`^[a-z-]{2,12}$`. Common: `en`, `fr`, `es`, `de`, `pt`, `nl`, `ht`. Any matching
Wikipedia language subdomain is accepted.

On-this-day availability varies by language: on 2027-01-02 UTC the feed answered
200 for `en`, `fr`, `de`, `es`, `pt`, `it`, `zh` and `ru`, and returned 404
("The language you have requested is not yet supported.") for `nl`, `ht` and
`ja`. Summaries and search still work for those languages; `wiki_on_this_day`
returns a `not_found` tool error when the feed is unsupported.

## Attribution and Caveats

- **CC BY-SA 4.0.** Wikipedia text is licensed CC BY-SA 4.0
  (https://creativecommons.org/licenses/by-sa/4.0/). Quote the source URL when
  reusing text; every result carries its article `url` and an `attribution`
  block.
- **Tertiary source.** Wikipedia summarizes other sources and can be incomplete,
  outdated or disputed. Verify numbers, dates and medical/legal/financial claims
  against primary sources; cite the article URL and access date.
- **On-this-day** events are curated highlights, not an exhaustive chronology;
  years and text come from Wikimedia's feed as published.
- **Search busy.** REST search can transiently return HTTP 500 ("Search is
  currently too busy. Please try again later."). The plugin falls back to
  MediaWiki `api.php`; if both fail, report the error and retry later.
- **Endpoint note.** `api.wikimedia.org/core/v1/wikipedia/{lang}/page/{title}/summary`
  returns 404 (not a valid endpoint); summaries use
  `https://{lang}.wikipedia.org/api/rest_v1/page/summary/{title}`.
- **Network behaviour.** Production code uses stdlib `urllib` only: HTTPS GETs
  with `User-Agent: EvaWikiDesk/0.1 (contact@example.invalid)` per Wikimedia
  policy, per-request timeout, 4 MiB response cap. No keys, telemetry,
  subprocesses or disk writes.

## Verify

- `eva wiki status --json` — endpoints, languages, timeout and attribution
  (no network call).
- `eva wiki summary "Albert Einstein" --json`
- `eva wiki search "quantum computing" --limit 3 --json`
- `eva wiki today --month 1 --day 2 --json`
- `eva wiki random --json`
- Error paths exit 1 with `✗ ...` (for example a missing title with
  `--no-resolve`).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/wiki-desk/tests -q`
