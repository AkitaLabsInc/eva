---
title: "Ipsc Desk Ops — IPSC news, rules pages, results and match calendar"
sidebar_label: "Ipsc Desk Ops"
description: "IPSC news, rules pages, results and match calendar"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Ipsc Desk Ops

IPSC news, rules pages, results and match calendar.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/ipsc-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `ipsc`, `shooting`, `practical-shooting`, `sports`, `results`, `calendar`, `news`, `research` |
| Related skills | [`sports-desk-ops`](../../bundled/research/research-sports-desk-ops.md), [`event-scout-ops`](../../bundled/media/media-event-scout-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# IPSC Desk Ops

IPSC practical shooting information through the `ipsc-desk` plugin: official
news and page search from the `ipsc.org` WordPress REST API, official Level
III+ match-result links from the federation's legacy results listing, and
upcoming matches from the independent `ipsc-calendar.com` aggregator. Keyless,
read-only, stdlib `urllib` + `html.parser`/JSON only.

## When to Use

- "Latest IPSC news / rule updates?" → `ipsc_news`.
- "What does the rulebook say about divisions / power factor / equipment?" →
  `ipsc_page(query=...)` to find the relevant official page/FAQ, then open the
  linked page (and rulebook PDF) for authoritative text.
- "Results from a recent IPSC match / last month's Level III results?" →
  `ipsc_results` (links to the official result pages; this plugin does not
  return scores or stage results itself).
- "Find IPSC matches near me / in Canada / in 2027" → `ipsc_calendar`.
- Confirming coverage, sources and caveats → `ipsc_status` (no network).

Not for: PractiScore data (no documented public API — never scrape it),
scoring.services data (independent analysis/import platform, not an official
federation API — link-out only, never call it as an IPSC API), live scoring,
match registration/payment, member lookups, or judging rules from memory when
the official rulebook PDF is available.

## Tools (`ipsc-desk` toolset, CLI `eva ipsc …`)

All tools are read-only, keyless, HTTPS-only, 15 s default timeout
(`request_timeout_seconds`, clamp 1-120), descriptive User-Agent, 4 MiB cap.
Call `ipsc_status` when unsure what is covered.

### `ipsc_status`

No arguments, **no network**. Returns `{ok, plugin, version, toolset, tools,
verified_on, keyless, sources, endpoints, availability, limits, caveats,
attribution, terms_urls, notes}`. Records that the WordPress REST API, official
match results listing and ipsc-calendar.com were verified live 2027-01-02;
`scoring_services.used=false` and `practiscore.used=false`.

### `ipsc_news`

Arguments: `limit` 1-15 (default 10). Calls
`https://ipsc.org/wp-json/wp/v2/posts` (`per_page`, `_fields`, `orderby=date`,
`order=desc`). Returns `{ok, source, url, limit, count, returned_by_api,
skipped, results, fetched_at, attribution, note, notes}`. Each result:
`{id, title, date, excerpt_short, url}`. `date` is UTC (from `date_gmt`);
`title`/`excerpt_short` are rendered HTML stripped to plain text and truncated
(240 chars, trailing `…`). Open `url` for the full post.

### `ipsc_page`

Arguments: `query` required (1-100 chars), `limit` 1-10 (default 5). Calls
`https://ipsc.org/wp-json/wp/v2/pages?search=<query>` and returns `{ok,
source, url, query, limit, count, returned_by_api, skipped, results,
fetched_at, attribution, note, notes}`. Each result: `{title, url,
excerpt_short}`.

- WordPress search matches **page content as well as titles**, so results can
  be tangential (a "rules" query returned anti-doping education pages first at
  verification; "rulebook" surfaced Rules FAQs and S&O pages). Rephrase the
  query or inspect several results.
- These are editorial pages/FAQs, not a structured rulebook API. Rulebooks are
  PDFs linked from ipsc.org — cite the official PDF/page for rule quotes.

### `ipsc_results`

Arguments: optional `year` (2003 onward; omitted = current year), `limit`
1-15 (default 10). Reads the server-rendered table at
`https://legacy.ipscadmin.org/results/indexnew.php?year=<year>`, the listing
embedded in an iframe on `https://www.ipsc.org/ipsc-match-results/`. Returns
`{ok, source, url, requested_year, year, fallback, limit, count, total_rows,
results, available_years, fetched_at, attribution, note, notes}`. Each result:
`{title, url, date, level}` (`url` is the official
`.../results/matchResult.php?ref=…` page; `level` e.g. `"III"`).

- When `year` is omitted and the current year has no results posted yet, the
  tool automatically falls back one year and says so (`fallback=true`, note
  "No results have been posted yet for YYYY; showing …"). With an explicit
  empty year it returns `count=0` and a note instead.
- Results are Level III+ matches submitted by organizers (within two weeks,
  via WinMSS or the official Match Results Form), newest first; the listing is
  not a complete archive of every club match and can lag.

### `ipsc_calendar`

Arguments: optional `query` (name/city/venue search), optional `country`
(ISO 3166-1 alpha-2 code like `CA`, `US`, or `all`; omitted defaults to
`all`), `limit` 1-25 (default 10). Parses server-rendered match cards from
`https://ipsc-calendar.com/matches` (24 per page; at most 2 pages fetched).
Returns `{ok, source, url, query, country, limit, count, total_matches,
pages_fetched, results, fetched_at, attribution, note, notes}`. Each result:
`{name, date, date_text, location, url, level, disciplines, status, deadline,
meta, country_code}`.

- `date` is `YYYY-MM-DD` or a range `YYYY-MM-DD..YYYY-MM-DD`; `date_text` is
  the card's display text (e.g. "5–6 Jun", "29 Jul – 1 Aug"). Year comes from
  the page title; cross-month/year ranges are handled.
- `level`, `disciplines`, `status` (e.g. "Registration open", "Opens
  tomorrow", "Registration closed"), `deadline` and `meta` (price, rounds,
  stages) are card text; some cards lack a level badge (`level: null`).
- Default `country=all` is deliberate: without a country the site geo-guesses
  one from the request IP.
- `ipsc-calendar.com` is an **independent aggregator** (its About page says it
  merges registration platforms, the official calendar, national federations
  and club sites), not ipsc.org. Registration happens on the organizer's own
  platform — always tell the user to verify date/registration on the organizer
  or official IPSC calendar before travelling or paying.

## Typical workflows

1. **Rules/division question**: `ipsc_page(query="handgun divisions")` (try
   shorter terms if needed) → open the official page URL → quote the page and
   point to the official rulebook PDF; never present a FAQ excerpt as rule text
   without checking the linked page.
2. **Results lookup**: `ipsc_results(year=2026, limit=10)` → list date, title,
   level and official result URL. If the user asks for scores, say the plugin
   only returns official links and they must open the result page.
3. **Match search**: `ipsc_calendar(country="CA", limit=10)` or
   `ipsc_calendar(query="shotgun", country="US")` → list date, name, location,
   status and URL; remind that listing details are third-party and organizer
   confirmation is authoritative.
4. **News**: `ipsc_news(limit=10)` → summarize with dates (UTC) and links.

CLI equivalents: `eva ipsc status [--json]`, `eva ipsc news [--limit N]
[--json]`, `eva ipsc pages <query> [--limit N] [--json]`, `eva ipsc results
[--year N] [--limit N] [--json]`, `eva ipsc calendar [query] [--country CC]
[--limit N] [--json]`.

## Honest limitations and caveats

- **Results are published by match organizers**, not by a federation scoring
  API; legacy.ipscadmin.org is the official listing embedded on ipsc.org.
- **PractiScore has no documented public API** and is not scraped. Do not try
  to scrape PractiScore or invent a PractiScore endpoint.
- **scoring.services** is an independent results/analysis/import platform
  ("não é a federação IPSC nem o sistema oficial" per its own llms.txt) — not
  an official federation API; link out only, never integrate it as official.
- `ipsc-calendar.com` is independent; `ipsc.org` WordPress and the legacy
  results pages are official but are HTML/editorial content that can change.
- Robots: `ipsc.org` disallows only `/wp-admin/`; `legacy.ipscadmin.org`
  allows `/` for reference use (`Content-Signal: search=yes, ai-train=no,
  use=reference`); `ipsc-calendar.com` allows `/` except private paths
  (`/admin`, `/preferences/`, `/unsubscribe/`, `/subscribe/confirm/`, `/go/`,
  `/export/`, `/language`). The plugin only hits allowed public paths, at low
  volume: 1 request per call, up to 2 for `ipsc_results` fallback and
  `ipsc_calendar` page 2.
- HTML/JSON shapes can change; errors report `bad_upstream_response`. No
  affiliation with or endorsement by IPSC.

## Error reasons

`invalid_arguments` (bad query/year/country/limit; country must be ISO alpha-2
or `all`) · `http` (includes `status`) · `network` · `too_large` ·
`bad_upstream_response` · `error`. Tool handlers return `ToolError`; CLI
failures exit 1 with `✗`.
