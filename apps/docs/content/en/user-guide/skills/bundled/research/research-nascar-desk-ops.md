---
title: "Nascar Desk Ops — NASCAR Cup/Xfinity/Trucks schedules, race results and driver standings from cf.nascar.com cacher JSON"
sidebar_label: "Nascar Desk Ops"
description: "NASCAR Cup/Xfinity/Trucks schedules, race results and driver standings from cf.nascar.com cacher JSON"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Nascar Desk Ops

NASCAR Cup/Xfinity/Trucks schedules, race results and driver standings from cf.nascar.com cacher JSON.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/nascar-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `nascar`, `motorsports`, `racing`, `schedule`, `results`, `standings`, `research` |
| Related skills | [`sports-desk-ops`](../../bundled/research/research-sports-desk-ops.md), [`news-radar`](../../bundled/research/research-news-radar.md), [`event-impact`](../../optional/research/research-event-impact.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# NASCAR Desk Ops

Keyless NASCAR national series data through the `nascar-desk` plugin: season schedules,
race results from the weekend feed, and driver points standings from NASCAR's public
cacher JSON on `cf.nascar.com`.

## When to Use

- "When is the next NASCAR race / what is the 2027 Cup schedule?"
- "Who won the last Cup race / show me the results of race 5601."
- "Show me the Cup / Xfinity / Trucks standings."
- Race-weekend questions: schedule, TV/radio, laps/distance, winner, full finishing order,
  points earned, laps led.
- Checking whether a race has been run and certified before quoting results.

Not for: live timing or live leaderboards (not implemented), practice/qualifying
results, stage-by-stage results, owner standings, NASCAR news (no news tool — the
nascar.com RSS feed returned HTTP 403), or series other than Cup / Xfinity / Trucks.

## Tools (toolset `nascar-desk`)

- `nascar_status` — sources, series ids, endpoints, limits, verified notes, caveats and
  omissions. **No network.**
- `nascar_schedule` — `series`: `cup` (default, id 1), `xfinity` (id 2, O'Reilly Auto
  Parts Series), `trucks` (id 3); aliases `1`/`2`/`3`, `truck`, `oreilly`. `season`:
  optional year; omitted = current calendar year, falling back to the latest published
  schedule with a `note`. Returns `{ok, series, series_label, series_id, season, count,
  races, source, source_url, fetched_at, note?}`. Each race:
  `{race_id, name, track?, date_scheduled?, tv?, radio?, laps?, distance?, status?}`
  where `status` = `completed` (schedule row `inspection_complete=true`),
  `pending_results` (date passed, not certified) or `upcoming`.
- `nascar_race` — `series`, optional `race_id`, `latest` flag, optional `season`,
  optional `limit` (1–100). With `race_id`, season is inferred (current year then prior
  years) unless `season` is given. With `race_id` omitted (or `latest=true`), picks the
  latest completed race, falling back to the previous season with a `note` before the
  new season starts. Returns `{ok, series, series_label, series_id, season, race_id,
  name, track?, date_scheduled?, tv?, radio?, laps?, distance?, status,
  results_provisional, winner?, count, total, results, source, source_url, fetched_at,
  note?}`. Each result: `{finish, driver, number?, team?, manufacturer?, start?,
  laps_led?, status?, points?}` sorted by finish. `status` = `completed`,
  `provisional` (results present but `inspection_complete=false`), `pending_results`
  or `scheduled`. An unrun race returns `results: []` — not an error.
- `nascar_standings` — `series`, optional `season`, `limit` (1–100, default 20). Reads
  `points-feed.json` (fallback `final/{series_id}-drivers-points.json`). Returns
  `{ok, series, series_label, series_id, season, kind: "drivers", count, total,
  standings, source, source_url, fetched_at, note?}`. Each row: `{position, driver,
  driver_id?, points?, behind_leader?, wins?, top_5?, top_10?, poles?, starts?,
  laps_led?, dnf?, playoff_points?, playoff_rank?}` (`behind_leader` = absolute value
  of upstream negative `delta_leader`).

## Race Weekend Workflow

1. **Early week / planning** — `nascar_schedule(series="cup")` for the current season.
   Confirm `race_id`, track, `date_scheduled`, TV/radio, laps and distance. Dates in
   early-season files can be placeholders (`T00:00:00`); treat times as tentative.
2. **After the race** — `nascar_race(series="cup", race_id=..., season=...)`, or
   `nascar_race(series="cup", latest=true)` (the common case). Read:
   - `winner` and the sorted `results` (finish, driver, car number, team, manufacturer,
     start, laps led, finishing status, points);
   - `status` and `results_provisional`: quote results as official only when `status` is
     `completed` and `results_provisional` is false. If `provisional`, say so and re-check
     later — penalties/appeals can change classifications.
   - `results: []` with `status: "scheduled"` means the race has not run yet; with
     `pending_results`, the race date passed but no results are posted yet.
3. **Championship picture** — `nascar_standings(series="cup")`:
   - With no `season`, it shows the current season once it has started, otherwise the
     most recent completed season with a `note`. On 2027-01-02 that is the 2026 final
     with a note that the 2027 season has not started (first race 2027-02-13).
   - Read `note` before presenting numbers; for an explicit not-yet-started season the
     tool returns an empty list with a note instead of the previous season's data.
   - Use `limit` for a top-N slice; `total` is the full field size (57 Cup drivers in
     2026 including part-timers).
4. **News / context** — `nascar_news` is not available. Use `web_search` / `news-radar`
   for headlines, and cross-check any claims against the schedule/results/standings
   tool output.
5. **Series switch** — the same calls accept `series="xfinity"` or `series="trucks"`.
   Xfinity is the O'Reilly Auto Parts Series (formerly Xfinity) but the key stays
   `xfinity` (series_id 2).

## Normalized Examples

```
nascar_schedule(series="cup") →
{"ok": true, "series": "cup", "series_id": 1, "season": 2027, "count": 40,
 "races": [{"race_id": 5697, "name": "Wheatley Vodka Clash",
            "track": "Daytona International Speedway",
            "date_scheduled": "2027-02-13T00:00:00", "tv": "FS1", "radio": "MRN",
            "laps": 70, "distance": 175, "status": "upcoming"}, ...],
 "source_url": "https://cf.nascar.com/cacher/2027/1/race_list_basic.json", ...}

nascar_race(series="cup", race_id=5601, season=2026, limit=3) →
{"ok": true, "season": 2026, "race_id": 5601,
 "name": "NASCAR Cup Series Championship Race", "track": "Homestead-Miami Speedway",
 "status": "completed", "results_provisional": false, "winner": "Ryan Blaney",
 "count": 3, "total": 40,
 "results": [{"finish": 1, "driver": "Ryan Blaney", "number": "12",
              "team": "Team Penske", "manufacturer": "Ford", "start": 9,
              "laps_led": 7, "status": "Running", "points": 71}, ...], ...}

nascar_standings(limit=2) →  (on 2027-01-02)
{"ok": true, "season": 2026, "kind": "drivers", "count": 2, "total": 57,
 "note": "The 2027 cup season has not started yet (first race 2027-02-13T00:00:00); showing 2026 final driver standings.",
 "standings": [{"position": 1, "driver": "Kyle Larson", "driver_id": 4030,
                "points": 2501, "behind_leader": 0, "wins": 3, "top_5": 15,
                "top_10": 21, "poles": 2, "starts": 36, "laps_led": 1238,
                "dnf": 4, "playoff_points": 0, "playoff_rank": 1}, ...]}
```

## Endpoints (live-verified 2027-01-02)

- Schedule: `GET https://cf.nascar.com/cacher/{season}/{series_id}/race_list_basic.json`
  — 2027 Cup returned 40 races (race 5697 Wheatley Vodka Clash, Daytona, 2027-02-13);
  2027 Xfinity 33, Trucks 25; 2026 40/33/25; 2025 Cup 41.
- Race results: `GET https://cf.nascar.com/cacher/{season}/{series_id}/{race_id}/weekend-feed.json`
  — `weekend_race[0].results`; 2026 races 5601/5639/5670 returned 40/38/35 rows with
  `inspection_complete=true`; unrun 2027 race 5697 returned `results: []`.
- Standings: `GET https://cf.nascar.com/cacher/{season}/{series_id}/points-feed.json`
  and `.../final/{series_id}-drivers-points.json` (identical for completed seasons).
- Dead/omitted: per-race `race_results.json`, `stage_results.json`,
  `standings.json` and `driver_standings.json` returned HTTP 403 AccessDenied;
  `https://www.nascar.com/feed/` returned HTTP 403 (Cloudflare).

## Caveats and Quirks (live-verified 2027-01-02)

- **Unofficial public cacher endpoints.** `cf.nascar.com/cacher/...` is undocumented,
  has no SLA, and can change shape or disappear. Missing keys return **HTTP 403
  AccessDenied** from the CDN, not 404; the plugin surfaces these as `ToolError`
  reason `not_found` with `details.status = 403`.
- **Unstarted-season standings trap.** `2027/1/points-feed.json` and
  `2027/1/final/1-drivers-points.json` returned the **2026** final payload
  byte-for-byte on 2027-01-02 (Kyle Larson, 2,501 points, 36 starts). The plugin
  checks the season schedule first: an explicit not-yet-started season returns an
  empty list and a note, and an omitted season falls back to the previous completed
  season with a note. Never bypass this guard or assume a standings file is for the
  season in its path.
- **Provisional results.** `weekend-feed.json` results may be unofficial until NASCAR
  marks inspection complete (`inspection_complete=true`). `status: "provisional"` /
  `results_provisional: true` means results exist but are not certified; post-race
  penalties, disqualifications and appeals can change results and standings later.
- **No live timing.** No live leaderboard/lap-by-lap data. A live feed exists at
  `/cacher/live/series_{id}/{race_id}/live-feed.json` but is not used by this plugin.
- **Dates.** Timestamps have no timezone suffix and are compared as UTC. Early-season
  dates can be placeholders (`T00:00:00`); broadcasters, start times and even rounds
  can change or be postponed. `date_scheduled` is what the schedule file says, not a
  guarantee.
- **Off-season / latest.** `nascar_race(latest=true)` before the new season starts
  returns the previous season's last completed race and adds a `note` saying so. If
  the newest season has a past-dated race with no results yet, that race is returned
  with `status: "pending_results"` rather than an older race.
- **Standings coverage.** Drivers only (no owner standings, no stage results, no
  practice/quali). Standings include part-time drivers; use `starts` to filter.
- **News omitted.** `www.nascar.com/feed/` returned HTTP 403 (Cloudflare challenge)
  on 2027-01-02; no clean official RSS was verified. Use `web_search` instead.
- **Error reasons.** `invalid_series`, `invalid_season`, `invalid_race_id`,
  `invalid_limit`, `not_found`, `http`, `network`, `bad_upstream_response`,
  `too_large`, `invalid_url`, `internal_error`. Handlers return `ToolError` (never
  raise); CLI prints `✗ …` and exits 1.

## CLI

```
eva nascar status [--json]
eva nascar schedule [--series cup|xfinity|trucks] [--season YEAR] [--json]
eva nascar race [--series cup|xfinity|trucks] [--race-id N | --latest]
                [--season YEAR] [--limit N] [--json]
eva nascar standings [--series cup|xfinity|trucks] [--season YEAR]
                     [--limit N] [--json]
```

## Settings (`plugins.entries.nascar-desk.settings`)

- `request_timeout_seconds` (default 20, range 5–120) — per-request HTTP timeout.
- No API key. No cache: each call is live. Read-only HTTPS GETs to `cf.nascar.com`
  only; tool arguments never carry URLs. No telemetry, subprocesses, extra deps or
  disk writes.

## Verify

- `eva nascar status --json` — series ids, endpoints, limits, caveats (no network).
- `eva nascar schedule --season 2027 --json` — expect Cup, 40 races, race 5697
  Wheatley Vodka Clash at Daytona, 2027-02-13.
- `eva nascar race --latest --limit 5 --json` — on 2027-01-02 expect 2026 race 5601
  (Homestead-Miami), winner Ryan Blaney, with a note about no completed 2027 race.
- `eva nascar race --race-id 5601 --season 2026 --json` — expect 40 results, status
  `completed`.
- `eva nascar standings --json` — on 2027-01-02 expect 2026 final standings with a
  note that the 2027 season has not started; top row Kyle Larson 2,501.
- `eva nascar standings --season 2027 --json` — expect `standings: []` and a note
  (never the 2026 data).
- Offline tests: `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/nascar-desk/tests -q`.
