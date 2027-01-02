---
title: "Motogp Desk Ops — MotoGP schedule, results, standings and riders via motogp-desk"
sidebar_label: "Motogp Desk Ops"
description: "MotoGP schedule, results, standings and riders via motogp-desk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Motogp Desk Ops

MotoGP schedule, results, standings and riders via motogp-desk.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/motogp-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `motogp`, `moto2`, `moto3`, `motorsport`, `pulselive`, `standings`, `schedule`, `results` |
| Related skills | [`sports-desk-ops`](../../bundled/research/research-sports-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# MotoGP Desk Ops

Keyless MotoGP, Moto2 and Moto3 data through the `motogp-desk` plugin (toolset
`motogp`), using the public Pulselive JSON API behind motogp.com
(`https://api.motogp.pulselive.com`). No API keys. Setting:
`request_timeout_seconds` (default 20, 5-120).

## When to Use

- "What is the MotoGP calendar for 2027?" / "When is the next Grand Prix?"
- "Who is leading the MotoGP / Moto2 / Moto3 championship?"
- "Show the race or qualifying results for the Thai GP."
- "Who rides for Aprilia this season?" / "List the 2026 MotoGP grid."
- MotoGP race-weekend briefings: schedule + standings before, classification
  after, session list to see what ran.
- Not for live lap timing: MotoGP's live timing is a paid subscription and is
  not bypassed by this plugin. Not for MotoE (only MotoGP/Moto2/Moto3).

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `motogp_status` | none | `{ok, plugin, keyless, current_season, current_date, timeout_seconds, sources, classes, coverage, rate_limits, verified, verified_notes, timing_caveats, notes}`. No network. |
| `motogp_schedule` | `season?` (default current year) | `{season, season_uuid, count, grand_prix_count, test_count, events: [{event_uuid, name, short_name, sponsored_name, circuit, location, country, country_iso, date_start, date_end, status, test}], note?}`. Sorted by start date; test events are included and flagged. |
| `motogp_results` | `event?` (name substring or `event_uuid`; default latest finished non-test GP), `season?`, `class?` (`MotoGP`\|`Moto2`\|`Moto3`, default `MotoGP`), `session?` (default `race`) | `{season, class, event, event_uuid, sessions: [{session_uuid, type, label, number, date, status}], session, session_uuid, session_type, session_label, count, classification: [{position, rider, number, nationality, country_iso, team, manufacturer, time, gap, gap_prev, best_lap, laps, points, status, top_speed, average_speed}], file, note?, classification_note?}`. |
| `motogp_standings` | `season?`, `class?` (default `MotoGP`) | `{season, season_uuid, class, category_uuid, official, count, standings: [{position, rider, rider_id, number, nationality, country_iso, team, manufacturer, points, wins, podiums, sprint_wins}], note?}`. Empty off-season standings return `count=0` with a note. |
| `motogp_riders` | `season?`, `class?` (default `MotoGP`) | `{season, class, source: riders-directory\|world-standings, count, riders: [{rider_id, name, first_name, surname, nickname, number, nationality, country_iso, team, manufacturer, class, season, in_grid, current, position?, points?}], available_classes, directory_seasons, note?}`. |

- **Class names** accept `MotoGP`, `Moto2`, `Moto3` (case-insensitive; `™` is
  stripped). Categories map to stable UUIDs verified on 2027-01-02: MotoGP
  `e8c110ad-64aa-4e8e-8a86-f2f152f6a942`, Moto2 `549640b8-fd9c-4245-acfd-60e4bc38b25c`,
  Moto3 `954f7e65-2ef2-4423-b949-4961cc603e45`.
- **Event matching:** `event` is matched against name, short name, sponsored
  name, circuit, location and country (case-insensitive). Multiple matches
  return `reason=ambiguous_event` with the candidates; pass the `event_uuid`
  to disambiguate.
- **Sessions:** `session` accepts `race`, `sprint`, `qualifying`/`q`,
  `practice`, `warmup`, or a `session_uuid` from the event's `sessions` list.
  When several sessions of the same kind exist (Q1/Q2, Moto2's two RAC
  sessions), the last by date/number is chosen.
- **CLI:** `eva motogp status|schedule|results|standings|riders`; errors exit 1
  with `✗ ...`; `--json` gives machine-readable output. `eva motogp results
  [event]` takes an optional positional event.

## Race-Weekend Workflow

1. **Orient** with `motogp_status` (coverage, limits, caveats; no network).
2. **Calendar:** `motogp_schedule(season)` → `event_uuid`, dates, circuit,
   country, status and `test` flag. Note that pre-season tests appear as
   `test: true` events; in January 2027 the calendar listed only tests.
3. **Championship context:** `motogp_standings(season, class)` for rider
   standings. Check `official` and `count`; before a season starts expect
   `count=0` and a `session_not_found` note.
4. **Session list / classification:** `motogp_results(event, season, class,
   session="race")` returns the event's `sessions` plus the selected
   classification. Use the returned `session_uuid` values from `sessions` to
   request `sprint`, `qualifying`, `practice` or `warmup` explicitly.
5. **Qualifying:** `motogp_results(..., session="qualifying")` picks Q2 when Q1
   and Q2 exist; `time` and `best_lap` carry the best lap, `points` is null.
   Sprint classifications carry `time`, `gap`, `laps` and sprint `points`.
6. **Riders:** `motogp_riders(season, class)` uses the live directory for the
   current career step (2027 at verification); for older seasons it derives the
   list from world standings and sets `source=world-standings` with a note.
7. **Cross-check:** verify consequential results against motogp.com; the
   Pulselive API is unofficial and classifications are provisional.

## Timing Caveats and Limits

- **Unofficial endpoint.** `api.motogp.pulselive.com` is the public JSON API
  used by motogp.com, not a documented or supported MotoGP/Dorna contract; it
  can change or disappear without notice. Observed rate-limit headers:
  `x-ratelimit-limit: 1000, 1000;w=60` (1000 requests per 60-second window),
  `x-ratelimit-remaining`, `x-ratelimit-reset`; no API key was requested.
- **No live timing.** Live lap timing is a paid MotoGP subscription and is not
  bypassed; only published results, classifications, standings and the rider
  directory are returned.
- **Standings endpoint trap.** `/motogp/v1/results/standings` is HTTP 410 Gone
  ("Use /motogp/v2/results/world-standings"). The v2 endpoint requires
  `season=<season_uuid>`, `category=<category_uuid>` and `type=rider`; the
  parameter is **`season`, not `seasonUuid`** — passing `seasonUuid` is silently
  ignored and returns the latest table for every season. The plugin uses
  `season` and verifies 2025/2026 leaders differ as expected.
- **Classification endpoint.** Correct path is
  `/motogp/v1/results/session/{session_uuid}/classification?test=false|true`
  (`test=true` for test events; verified on the 2027 Valencia test). The plural
  `/results/classifications` does not exist (HTTP 400).
- **Riders directory.** `/motogp/v1/riders` ignores `seasonUuid` and returns
  only each rider's `current_career_step` (55 riders: 25 MotoGP, 30 Moto2, 0
  Moto3 on 2027-01-02, all season 2027). Historical seasons fall back to world
  standings, so fields like `first_name`/`surname` are null there.
- **Off-season.** On 2027-01-02 the 2027 calendar had 5 test events and no
  Grands Prix, and 2027 world standings returned HTTP 404
  `session_not_found`. `motogp_results` with no event returns `not_found` for
  2027 ("only pre-season tests"); request a test event by name or `event_uuid`
  to inspect it. Missing classifications return `count=0` with a note.
- **Request budget per call:** `motogp_schedule` 2 GETs (seasons, events);
  `motogp_results` 4 (seasons, events, sessions, classification);
  `motogp_standings` 2 (seasons, world-standings); `motogp_riders` 1 for the
  current directory or up to 3 when falling back to standings.
- **Network behaviour.** Stdlib `urllib` only; HTTPS to
  `api.motogp.pulselive.com` only; `User-Agent:
  EvaMotoGpDesk/0.1 (contact@example.invalid)`; per-request timeout and 4 MiB
  response cap; no keys, telemetry, subprocesses or disk writes.

## Verify

- `eva motogp status --json` — source, classes, coverage, caveats (no network).
- `eva motogp schedule --season 2026 --json` — 29 events (tests flagged).
- `eva motogp schedule --season 2027 --json` — only pre-season tests, with note.
- `eva motogp results thailand --season 2026 --class MotoGP --session race --json`
- `eva motogp results thailand --season 2026 --session qualifying --json` — Q2.
- `eva motogp standings --season 2026 --class MotoGP --json` — 33 riders.
- `eva motogp standings --season 2027 --json` — empty with an off-season note.
- `eva motogp riders --season 2027 --class MotoGP --json` — directory, 25 riders.
- `eva motogp riders --season 2026 --class MotoGP --json` — standings fallback.
- Error paths exit 1 with `✗ ...` (unknown season, unknown event, invalid class,
  no Grand Prix in 2027 yet).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/motogp-desk/tests -q`
