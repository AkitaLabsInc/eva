---
title: "Wec Desk Ops — WEC / Le Mans official info via wec-desk"
sidebar_label: "Wec Desk Ops"
description: "WEC / Le Mans official info via wec-desk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Wec Desk Ops

WEC / Le Mans official info via wec-desk.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/wec-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `wec`, `motorsport`, `le-mans`, `endurance`, `racing`, `news`, `standings`, `results`, `research` |
| Related skills | [`sports-desk-ops`](../../bundled/research/research-sports-desk-ops.md), [`news-radar`](../../bundled/research/research-news-radar.md), [`event-scout-ops`](../../bundled/media/media-event-scout-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# WEC Desk Ops

FIA World Endurance Championship (WEC / Le Mans) free information through the
`wec-desk` plugin. All data comes from official `fiawec.com` HTML pages parsed
with stdlib `urllib` + `html.parser`; no API key, no JS renderer.

## When to Use

- "When is the next WEC race / the 2027 calendar?" → `wec_races`, then
  `wec_race` for the chosen event.
- "Latest WEC news / what happened at Le Mans?" → `wec_news` (+ `wec_race`
  for a specific event page's summary and session schedule).
- "Who leads the championship / standings?" → `wec_standings`.
- "What was the result of the last race / Hypercar classification?" →
  `wec_results`.
- Confirming what this plugin can and cannot fetch → `wec_status` (no network).

Not for: live timing or lap-by-lap timing (paid FIAWEC+ / official app service
and not bypassed), OpenWEC API data (proprietary license — never call it),
betting advice, other series (ELMS, IMSA, 24H Le Mans standalone site), ticket
purchases, or anything requiring a login.

## Tools (`wec-desk` toolset, CLI `eva wec …`)

All tools are read-only, keyless, HTTPS-only, with a 15 s default timeout
(`request_timeout_seconds`, clamp 1-120), descriptive User-Agent and 4 MiB
response cap. Call `wec_status` first when unsure.

### `wec_status`

No arguments, **no network**. Returns `{ok, plugin, version, toolset, tools,
verified_on, keyless, sources, endpoints, availability, limits, limitations,
attribution, robots_url, terms_urls, notes}`. Sources verified live 2027-01-02:
official news HTML, race pages (JSON-LD), race navigation links, standings
HTML tables, results HTML table; `openwec_api.used=false`.

### `wec_news`

Arguments: `limit` 1-15 (default 10). Parses headline links from
`https://www.fiawec.com/en/news/` in page order (page 2 fetched only when
needed). Returns `{ok, source, url, limit, count, pages_fetched, results,
fetched_at, attribution, note, notes}`. Each result is `{title, url}` — the
official index HTML has **no dates or summaries**, so open the article for
those. Never invent a date for a news item.

### `wec_races`

Arguments: optional `query` (name/slug/country code filter), `limit` 1-30
(default 20). There is no working `/en/calendar` page (HTTP 404); this parses
the current-season race links from the official site navigation
(`/en/race/<slug>` with day, month, country code). Verified 9 races for 2027.
Returns `{ok, source, url, season, query, limit, total, matched, count,
results, fetched_at, attribution, note, notes}`. Each result is `{name, url,
date, country_code, slug}`. `name` is derived from the slug and `date` from the
nav day/month + slug year — treat them as index hints and call `wec_race` for
the official title, circuit, description and session schedule.

### `wec_race`

Arguments: `race` — slug like `qatar-1812km-2027`, `/en/race/<slug>`, or the
full `https://www.fiawec.com/en/race/<slug>` URL (strictly validated; other
hosts/schemes/queries rejected). Parses `<title>`, `<h1>`, meta description
and schema.org `SportsEvent` JSON-LD. Returns `{ok, source, url, slug, name,
full_name, title, date, end_date, start_timestamp, end_timestamp, date_text,
circuit, address, description_short, schedule, fetched_at, attribution, note,
notes}`.

- `date_text` is the page's printed range (e.g. "From 25 to 27 March 2027");
  JSON-LD `date`/`end_date` can include build-up days (e.g. 2027-03-23 →
  2027-03-27) and may differ from the printed range. Report both if it matters.
- `schedule` is `[{name, start, end}]` from the page's session sub-events.
- Unknown slug → `ToolError` with `details.reason="http"`, `details.status=404`.

### `wec_standings`

No arguments. Parses the server-rendered HTML tables on
`https://www.fiawec.com/en/page/manufacturers-classification`. Returns
`{ok, source, url, season, count, tables, fetched_at, attribution, note,
notes}`. Each table: `{title, headers, rounds, row_count, rows}`; rows are
`{pos, name, number?, round_points, total_points}`. At verification the
default season was 2026 with four tables: Hypercar manufacturers, Hypercar
drivers, LMGT3 teams, LMGT3 drivers; `round_points` keeps raw cell text such
as `"36 +1"`. The season/category selectors are JavaScript live components and
are **not switchable** — only the default season rendered in HTML is returned.

### `wec_results`

No arguments. Parses the server-rendered table on
`https://www.fiawec.com/en/page/resultats-1`. Returns `{ok, source, url,
season, event, session, category, table_title, headers, count, results,
fetched_at, attribution, note, notes}`; each result is `{pos, number, team,
laps, total_time, gap, interval, avg_kmh, best_lap, on}`. The selectors are
JavaScript live components: the tool returns the page's default selection
(2026 / event selector `ITALY` / `RACE` / `HYPERCAR`, `Hypercar - Final` at
verification). `event` is the selector's country label because the HTML lacks
the full event name — do not present it as an official event title. For other
sessions/races, point the user to the official results page.

## Typical workflows

1. **Calendar question**: `wec_races()` → pick slug → `wec_race(race=slug)` →
   answer with full title, printed date range, circuit and session schedule;
   link the official URL.
2. **News roundup**: `wec_news(limit=10)` → summarize headlines and link each
   URL. No dates available from the index; say so if asked.
3. **Standings/result snapshot**: `wec_standings()` / `wec_results()` → quote
   the default season/selection explicitly (e.g. "2026 standings, Hypercar
   manufacturers") and caution that the site's selectors cannot be changed via
   this plugin.
4. **What can you do?**: `wec_status()` → report sources, availability and the
   OpenWEC / live-timing limitations verbatim rather than overclaiming.

CLI equivalents: `eva wec status [--json]`, `eva wec news [--limit N]
[--json]`, `eva wec races [query] [--limit N] [--json]`, `eva wec race <slug|url>
[--json]`, `eva wec standings [--json]`, `eva wec results [--json]`.

## Honest limitations

- **OpenWEC API** (`https://api.openwec.com`) is proprietary ("all rights
  reserved, no use without agreement") and is never called. Do not call it or
  suggest bypassing its license.
- **No free official WEC timing/results JSON API was verified.** Live timing
  is a FIAWEC+ subscription / official app feature and is not bypassed.
- `/en/calendar`, `/en/standings` and `/en/results` return HTTP 404. The
  calendar comes from nav race links (current season only; slug-derived names);
  standings/results come from `/en/page/...` HTML tables (default selection only).
- The news index HTML has no dates or summaries.
- `robots.txt` allows the full public site (`User-agent: *` / `Allow: /`,
  verified 2027-01-02). Keep volume low: one request per call (news at most 2
  pages; everything else 1). No caching, telemetry or subprocesses.
- Site redesigns break HTML parsers; errors report `bad_upstream_response`.
  Always cite the official `fiawec.com` URL and note the data is unofficial
  parsing of official pages (no FIA/ACO/WEC endorsement).

## Error reasons

`invalid_arguments` (bad slug/query/limit) · `http` (includes `status`; 404 =
unknown race slug) · `network` (DNS/timeout/connection) · `too_large` ·
`bad_upstream_response` (HTML/JSON shape changed or missing) · `error`
(unexpected). Tool handlers return `ToolError`; CLI failures exit 1 with `✗`.
