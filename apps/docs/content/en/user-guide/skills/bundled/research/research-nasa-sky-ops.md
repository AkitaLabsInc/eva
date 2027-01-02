---
title: "Nasa Sky Ops — Fetch NASA APOD, near-Earth objects and Mars photos"
sidebar_label: "Nasa Sky Ops"
description: "Fetch NASA APOD, near-Earth objects and Mars photos"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Nasa Sky Ops

Fetch NASA APOD, near-Earth objects and Mars photos.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/nasa-sky-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `nasa`, `space`, `astronomy`, `apod`, `asteroids`, `neo`, `mars`, `rovers` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`arxiv`](../../bundled/research/research-arxiv.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# NASA Sky Ops

NASA Open API lookups through the `nasa-sky` plugin (toolset `nasa-sky`):
`nasa_apod` (Astronomy Picture of the Day), `nasa_neos` (near-Earth objects for up to
7 days) and `nasa_mars` (Mars rover photos), plus `nasa_status`. CLI:
`eva nasa status|apod|neos|mars`.

## When to Use

- "What's today's NASA Astronomy Picture of the Day?" or a specific date's APOD.
- "Which asteroids are passing near Earth this week?" / close-approach summaries.
- "Show Curiosity / Perseverance photos from sol N."
- Checking which NASA API key source is active (including whether `DEMO_KEY` is in use).
- Not for general space news, launch schedules or live sky charts — use web search
  or an astronomy source for those.

## Prerequisites

- Plugin `nasa-sky` installed and enabled.
- Optional NASA API key from &lt;https://api.nasa.gov>: setting `api_key` (default
  `DEMO_KEY`) or `NASA_API_KEY` (env / profile `.env`). Leaving `api_key` at `DEMO_KEY`
  lets `NASA_API_KEY` take over. `DEMO_KEY` is shared and rate-limited.

## Quick Reference

| Need | Tool | Arguments |
|---|---|---|
| Config/key status | `nasa_status` | none |
| APOD (today) | `nasa_apod` | no args |
| APOD (a date) | `nasa_apod` | `date: YYYY-MM-DD` (1995-06-16 … today UTC) |
| NEO range | `nasa_neos` | `start_date`, `end_date` (optional, ≤ 7-day window) |
| Rover photos | `nasa_mars` | `rover` (`curiosity` default), `sol` (optional), `limit` 1–25 |

CLI: `eva nasa status [--json]`, `eva nasa apod [--date DATE] [--json]`,
`eva nasa neos [--start-date DATE] [--end-date DATE] [--json]`,
`eva nasa mars [--rover ROVER] [--sol N] [--limit N] [--json]`.

## Procedure

1. **Check status.** `nasa_status` reports `api_key_source` and `demo_key`. If the user
   plans repeated or scheduled calls, note that `DEMO_KEY` will likely hit HTTP 429;
   suggest a free key in `api_key` or `NASA_API_KEY`.
2. **APOD.** Omit `date` for today; otherwise pass `YYYY-MM-DD` within range. Read
   `title`, `media_type`, `url` (image URL or video embed), `hdurl` (may be null for
   videos), `thumbnail_url`, `copyright` and `explanation` (clipped to 4000 chars,
   `explanation_truncated`). Credit the copyright owner when present.
3. **NeoWs.** Choose a range of at most 7 days. If both dates are omitted the tool uses
   today (UTC); a single date makes a one-day range. Read `element_count` (NASA total),
   `returned` (≤ 50) and `truncated`. Objects are sorted by close-approach epoch and
   carry `hazardous`, diameters in km, miss distance (km and lunar), relative velocity
   (km/h), `orbiting_body` and `nasa_url`. `dates` holds per-day counts from the full
   response.
4. **Mars photos.** Pick the rover (`curiosity`, `opportunity`, `spirit`,
   `perseverance`) and an optional sol (0–100000); omitting `sol` queries without a sol
   filter. `limit` caps photos returned (1–25, default 10). Each photo has `id`, `sol`,
   `earth_date`, `camera`, `camera_full_name`, `img_src` and `rover`.
5. **Report honestly.** If the API returns an error or rate limit, say so with the
   reason (`rate_limited`, `http_error`, `auth`, `invalid_date`, `invalid_sol`,
   `invalid_limit`, `invalid_rover`, `invalid_response`). Do not fabricate an APOD,
   asteroid or photo entry.

## Keys and Settings

| Setting | Default | Notes |
|---|---|---|
| `api_key` | `DEMO_KEY` | NASA Open API key; non-demo setting wins over env |
| `request_timeout_seconds` | `20` | 5–120 |

`nasa_status` shows only `api_key_source` (`settings.api_key`, `env:NASA_API_KEY`,
`secrets:NASA_API_KEY`, `default:DEMO_KEY`); the key is never logged or returned, and
error messages redact it.

## Pitfalls

- **DEMO_KEY rate limits**: shared DEMO_KEY has low hourly/daily limits; HTTP 429 is
  reported as `rate_limited`, not retried in a loop. Don't schedule frequent polling
  without a real key.
- **APOD date bounds**: earliest APOD is 1995-06-16; future dates are rejected
  (`invalid_date`) — use UTC for "today".
- **NeoWs 7-day cap**: windows longer than 7 days are rejected locally; the result list
  is capped at 50 objects per call even when `element_count` is larger (check
  `truncated`). For a bigger sweep, call successive 7-day windows.
- **`hazardous` is not an impact prediction**: "potentially hazardous" is NASA's size/
  miss-distance flag; never present it as an imminent threat or safety advice.
- **Mars `sol` vs Earth date**: this tool uses `sol` (Mars days since landing); the
  API's `earth_date` filter is not exposed. `limit` covers the first photos page only
  (up to 25).
- **Media terms**: NASA imagery/media may be subject to NASA media usage guidelines;
  honour APOD `copyright` and third-party credits.

## Verification

- `eva nasa status --json` shows `api_key_source` and `demo_key` (never a key value).
- `eva nasa apod --json` returns `ok: true` with a title and media URL.
- `eva nasa neos --start-date 2026-12-30 --end-date 2026-12-31 --json` returns
  `start_date`/`end_date`, `element_count`, `returned` and normalized `objects`.
- `eva nasa mars --rover curiosity --sol 1000 --limit 2 --json` returns at most two
  normalized photos.
- Offline tests:

  ```bash
  cd /srv/eva-agent
  timeout 300 uv run --with pytest --no-project python -m pytest \
    /srv/eva-market/plugins/nasa-sky/tests -q
  ```
