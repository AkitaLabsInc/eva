---
title: "Tv Guide Ops — TV listings via TVmaze: schedules, search, show details"
sidebar_label: "Tv Guide Ops"
description: "TV listings via TVmaze: schedules, search, show details"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Tv Guide Ops

TV listings via TVmaze: schedules, search, show details.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/tv-guide-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `tv`, `television`, `listings`, `schedule`, `tvmaze`, `media` |
| Related skills | [`youtube-content`](../../bundled/media/media-youtube-content.md), [`audio-pro-ops`](../../bundled/media/media-audio-pro-ops.md), [`podcast-studio`](../../optional/media/media-podcast-studio.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# TV Guide Ops

TV listings, show search and show details through the `tv-guide` plugin and
keyless TVmaze public API (toolset `tv-guide`: `tv_status`, `tv_schedule`,
`tv_search`, `tv_show`; CLI `eva tv status|schedule|search|show`).

## When to Use

- Answer "what's on tonight?" for web/streaming channels in a given country.
- Find a show's TVmaze id, genres, premiere date, status or summary.
- Look up a show's next and most recent episode.
- Check which TVmaze endpoints and limits the plugin uses before relying on it.

Use `youtube-content` for video transcripts and summaries, and other media
skills for podcasts or audio. This plugin is a directory/listing helper, not a
recording, streaming or playback tool.

## Tools and CLI

- `tv_status` — no arguments, no network. Returns TVmaze sources, supported
  ISO 3166-1 alpha-2 country note (US default; **GB**, not UK), timeout, limits
  and web-schedule caveat.
- `tv_schedule` — arguments: `country` (default `US`), optional `date`
  (`YYYY-MM-DD`, default today UTC), optional `genre` (case-insensitive exact
  filter), `limit` (1–50, default 50). Calls
  `https://api.tvmaze.com/schedule/web?date=YYYY-MM-DD&country=XX`. Each item:
  `{show_id, title, episode_title, season, number, airtime, airstamp,
  runtime_min, network, channel, country, summary_short, url}`. `airstamp` is
  normalized to UTC (`...Z`); `network` is the broadcast network or fallback web
  channel name, and `channel` carries the web channel name when present. `items`
  is also exposed as `episodes`.
- `tv_search` — arguments: `query` (required show name), `limit` (1–20, default
  10). Calls `https://api.tvmaze.com/search/shows?q=…`. Each normalized show:
  `{id, name, genres, premiered, status, network, summary_short, url}`;
  `network` falls back to the web channel when no broadcast network is listed.
  Results are in TVmaze relevance order (`results`, also `shows`).
- `tv_show` — argument: `show_id` (positive integer from `tv_search`). Calls
  `https://api.tvmaze.com/shows/{id}?embed=episodes`. Returns `show` details
  plus `next_episode` and `last_episode` when available (from TVmaze episode
  links, otherwise nearest embedded episodes by `airstamp`).

CLI (registered under `eva tv`; no conflict with existing Eva commands):

```bash
eva tv status [--json]
eva tv schedule [--country US] [--date 2027-01-02] [--genre Drama] [--limit 50] [--json]
eva tv search "Severance" [--limit 10] [--json]
eva tv show 44933 [--json]
```

CLI failures exit 1 with a `✗ …` line. Tool handlers return
`hermes_sdk.ToolError` (never raise) for invalid arguments, missing shows,
rate limits and network/upstream failures.

## Coverage and Caveats

- **TVmaze web schedule offers web-channel listings, not a full cable EPG.**
  `tv_schedule` deliberately uses `/schedule/web`: it returns streaming/web
  channels (local web channels for the selected country) and omits broadcast and
  cable networks and global channels unless their country matches. TVmaze's
  `/schedule` endpoint has country-tied network listings, but this plugin does
  not query it; do not present web-schedule results as a complete cable lineup.
- Country coverage varies and an empty list with HTTP 200 is normal. On
  2027-01-02, US returned 2 web listings, while CA and GB returned `[]`. Use
  ISO 3166-1 alpha-2 codes; the UK code is `GB`. `UK` is rejected with a hint.
- `airtime` is TVmaze's published local airtime with no timezone; `airstamp` is
  normalized to UTC when TVmaze supplies a valid timestamp. TVmaze caches
  responses for up to 60 minutes, so recent changes can lag.
- `summary_short` is plain text with HTML stripped and clipped to 240 chars.
- Invalid dates (e.g. 2027-02-30), bad limits, malformed shows and upstream
  errors become `ToolError` with a `reason` (`invalid_country`, `invalid_date`,
  `invalid_limit`, `invalid_show_id`, `invalid_query`, `not_found`,
  `bad_upstream_response`, `rate_limited`, `network_error`, etc.).
- Plugin uses keyless public HTTPS TVmaze requests only: timeout, fixed HTTPS
  URL, URL-encoded parameters, descriptive User-Agent `EvaTvGuide/0.1`. No key,
  telemetry, subprocesses, extra dependencies, files or background polling.
  TVmaze data and terms belong to TVmaze; attribute appropriately.

## Verify

Run the offline test suite from the Eva checkout:

```bash
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/tv-guide/tests -q
```

Manual checks (live, no API key):

```bash
eva tv status --json
eva tv schedule --country US --date 2027-01-02 --limit 5 --json
eva tv search "Severance" --limit 3 --json
eva tv show 44933 --json
```

Check returned `source`, `fetched_at`, `count`, `note` and item fields. A live
2027-01-02 check verified `/schedule/web` (US 200 with 2 episodes; CA/GB 200
with `[]`), `/search/shows?q=severance` (3 results), and
`/shows/44933?embed=episodes` (embedded episodes plus episode links).
