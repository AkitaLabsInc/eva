---
title: "F1 Desk Ops — Formula 1 schedule, results, standings and OpenF1 session data via f1-desk"
sidebar_label: "F1 Desk Ops"
description: "Formula 1 schedule, results, standings and OpenF1 session data via f1-desk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# F1 Desk Ops

Formula 1 schedule, results, standings and OpenF1 session data via f1-desk.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/f1-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `formula-1`, `f1`, `motorsport`, `jolpica`, `openf1`, `standings`, `schedule`, `results` |
| Related skills | [`sports-desk-ops`](../../bundled/research/research-sports-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# F1 Desk Ops

Keyless Formula 1 data through the `f1-desk` plugin (toolset `f1`): Jolpica F1
(Ergast-compatible) for schedules, results, qualifying, standings and season
drivers; OpenF1 for session listings and session data (drivers, latest
positions, last laps, race control, weather). No API keys. Settings:
`request_timeout_seconds` (default 20, 5-120) and
`openf1_min_interval_seconds` (default 0.35, 0-5).

## When to Use

- "What is the F1 schedule for 2027?" / "When is the next race?"
- "Who leads the drivers' or constructors' championship?"
- "What happened in round N of season Y?" / "Show me qualifying for ..."
- "Who drives for which team this season?"
- "What's happening in the current F1 session?" / "Show the latest OpenF1 data."
- Race-weekend briefings: schedule + standings before, results + qualifying
  after, OpenF1 session data for detail.
- Not for official timing/telemetry feeds or live race control during a live
  session on the free OpenF1 tier (live data needs a paid OpenF1 subscription).

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `f1_status` | none | `{ok, plugin, keyless, current_season, current_date, timeout_seconds, openf1_min_interval_seconds, sources, rate_limits, licensing, verified, verified_notes, timing_caveats, notes}`. No network. |
| `f1_schedule` | `season?` (default current year) | `{season, count, races: [{season, round, name, date, time, circuit, circuit_id, locality, country, url, has_sprint, sprint_date, sprint_time}], note?}`. Sorted by round. |
| `f1_standings` | `season?`, `kind?` (`drivers`\|`constructors`, default `drivers`) | `{season, kind, round, count, standings, note?}`. Driver rows: `{position, name, code, number, nationality, team, constructors, points, wins, driver_id}`; constructor rows: `{position, name, nationality, points, wins, constructor_id}`. |
| `f1_race` | `season?`, `round` (1-30) | `{race, results: [{position, position_text, driver, code, number, nationality, team, constructor_id, laps, grid, time, status, points, fastest_lap}], qualifying: [{position, driver, code, number, team, q1, q2, q3}], qualifying_note?}`. A round with no published results returns a `not_found` tool error. |
| `f1_drivers` | `season?` (default current year) | `{season, count, total, truncated, drivers: [{driver_id, name, given_name, family_name, code, number, nationality, date_of_birth, url, team}], note?}`. `team` is filled from driver standings when they exist. |
| `f1_session` | `session_key?` (int or `latest`), `year?`, `meeting_key?` (int or `latest`), `limit?` (1-20, default 10) | **List mode** (no `session_key`): `{year, meeting_key, selection: upcoming\|recent\|meeting, total, count, limit, sessions: [{session_key, session_type, session_name, date_start, date_end, meeting_key, year, circuit_short_name, location, country_name, is_cancelled}], note?}`. **Data mode** (`session_key` or only `meeting_key` supplied): `{session, is_live, is_upcoming, is_cancelled, drivers, positions, last_laps, race_control, race_control_total, weather, notes, request_urls, timing_caveat}`. |

`f1_session` is one tool with two modes (the toolset is capped at six tools):

- **List sessions:** omit `session_key`. Pass `year` (2023-2100, default current
  year) and optionally `meeting_key`, or `meeting_key` alone. Results are ordered
  by date; `selection=upcoming` returns the next sessions (including an ongoing
  one), `selection=recent` returns the most recent when the year is over,
  `selection=meeting` returns that meeting's sessions from the start.
- **Session data:** pass `session_key` (integer or `"latest"`), or pass only
  `meeting_key` (picks an ongoing session, else the meeting's latest). Six
  OpenF1 GETs: session, drivers, position, laps, race_control, weather.
  `drivers` (max 24) are enriched with `position` and `last_lap`;
  `positions` is the latest position sample per driver sorted by position;
  `last_laps` is each driver's last completed lap; `race_control` is the last 15
  messages (`race_control_total` has the full count); `weather` is the latest
  sample.

- **CLI:** `eva f1 status|schedule|standings|race|drivers|sessions|live`;
  errors exit 1 with `✗ ...`; `--json` gives machine-readable output. The CLI
  splits `f1_session`'s modes into `sessions` and `live`.

## Race-Weekend Workflow

1. **Orient** with `f1_status` (current season, rate limits, caveats; no network).
2. **Calendar:** `f1_schedule(season)` → round, date, time (UTC), circuit,
   `has_sprint` and sprint date/time.
3. **Championship context:** `f1_standings(season, kind)` for drivers and
   constructors; check `round` and `note`. Before a season starts expect
   `count=0` with a note (the 2027 tables were empty on 2027-01-02).
4. **Entry list:** `f1_drivers(season)` → numbers, codes, nationalities and teams
   (team comes from standings, so it can be null pre-season or for drivers who
   have not appeared in standings).
5. **OpenF1 session lookup:** `f1_session(year=..., limit=...)` to find the
   `session_key` and `meeting_key` (match circuit/country/date to the Jolpica
   round; OpenF1 uses its own keys and includes pre-season testing). Use
   `meeting_key` to narrow to one Grand Prix weekend.
6. **Session data:** `f1_session(session_key=...)` for drivers, latest
   positions, last laps, race control and weather. Off-season, `session_key="latest"`
   resolves to the last completed session (e.g. the 2026 Abu Dhabi race,
   session 11436, on 2027-01-02) — check `session.date_start`, `is_live` and the
   returned notes before calling it "live".
7. **After the race:** `f1_race(season, round)` → classification plus
   qualifying. If qualifying is unavailable the race results are still returned
   with `qualifying_note`.
8. **Cross-check:** verify consequential results against formula1.com or the
   FIA; both sources are third-party.

## Timing Caveats and Limits

- **Third-party, unofficial.** Jolpica and OpenF1 are not official FIA/F1
  timing or classification. Results are provisional until official publication;
  penalties and appeals can change them.
- **Jolpica F1:** base `https://api.jolpi.ca/ergast/f1/`; `MRData` envelope.
  Unauthenticated rate limit **4 req/s burst, 500 req/hour sustained**; custom
  `User-Agent` required (`EvaF1Desk/0.1 (contact@example.invalid)`); HTTP 429
  when throttled; `limit` max 100. Data is **CC BY-NC-SA 4.0** (non-commercial);
  volunteer-run with no uptime or accuracy guarantee. Season-scoped driver lists
  only (all-time index has 886 entries and is not fetched). Empty season tables
  return HTTP 200 with empty lists; a round with no results returns HTTP 200
  with `Races: []`, which `f1_race` reports as `not_found`.
- **OpenF1:** base `https://api.openf1.org/v1/`. Historical data (2023 onwards)
  is free and keyless; **real-time data (a session in progress or ended under 30
  minutes ago) requires a paid OpenF1 subscription**. Free tier **3 req/s and
  30 req/min**; the plugin spaces OpenF1 requests inside a call by
  `openf1_min_interval_seconds` (default 0.35 s). On the free tier a live
  request can return HTTP 401/403 → tool error `reason=live_restricted`.
  `latest` works off-season but means "last completed session".
- **No car_data.** A single driver's race `car_data` was 33,424 samples
  (5,651,186 bytes) on 2026-12-06, so `f1_session` does not fetch telemetry. It is
  documented in `f1_status` as available upstream (`/car_data?session_key=&driver_number=`).
- **Request budget per call:** `f1_race` up to 2 Jolpica calls (results +
  qualifying); `f1_drivers` up to 2 (drivers + standings); `f1_session` data
  mode 6 OpenF1 calls (or 7 when resolving `meeting_key` first), paced.
- **Network behaviour.** Stdlib `urllib` only; HTTPS to `api.jolpi.ca` and
  `api.openf1.org` only; per-request timeout and 8 MiB response cap; no keys,
  telemetry, subprocesses or disk writes.

## Verify

- `eva f1 status --json` — sources, rate limits, caveats (no network).
- `eva f1 schedule --season 2027 --json` — 24 races at verification.
- `eva f1 standings --season 2026 --kind drivers --json`
- `eva f1 standings --season 2027 --json` — empty with a note off-season.
- `eva f1 race 1 --season 2026 --json` — results + qualifying.
- `eva f1 drivers --season 2026 --json` — includes team from standings.
- `eva f1 sessions --year 2027 --limit 5 --json`
- `eva f1 live --session-key latest --json` — off-season resolves to the last
  completed session and says so; `live --session-key 11436` returns the full
  session-data shape.
- Error paths exit 1 with `✗ ...` (e.g. `eva f1 race 1 --season 2027` before the
  season starts, or a live OpenF1 request on the free tier).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/f1-desk/tests -q`
