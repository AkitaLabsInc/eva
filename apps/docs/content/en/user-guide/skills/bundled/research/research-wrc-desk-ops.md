---
title: "Wrc Desk Ops"
sidebar_label: "Wrc Desk Ops"
description: "World Rally Championship calendar, WRC1 standings and rally classifications from the WRC Live Integration widget API"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Wrc Desk Ops

World Rally Championship calendar, WRC1 standings and rally classifications from the WRC Live Integration widget API.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/wrc-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `wrc`, `rally`, `motorsports`, `racing`, `schedule`, `results`, `standings`, `research` |
| Related skills | [`sports-desk-ops`](../../bundled/research/research-sports-desk-ops.md), [`news-radar`](../../bundled/research/research-news-radar.md), [`event-impact`](../../optional/research/research-event-impact.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# WRC Desk Ops

Keyless World Rally Championship data through the `wrc-desk` plugin: season calendars,
WRC1 championship standings (drivers, co-drivers, manufacturers) and rally
classifications from the WRC Live Integration widget API
(`https://p-p.redbull.com/rb-wrccom-lintegration-yv-prod/api`).

## When to Use

- "What is the 2027 WRC calendar / when is Rallye Monte-Carlo?"
- "Who leads the WRC drivers' / co-drivers' / manufacturers' championship?"
- "Show me the results of Rallye Monte-Carlo 2026 / who won the latest rally?"
- Rally-weekend questions: dates, round id, country/location, overall classification,
  winner, times and gaps after stages.
- Finding a round by name or event id to feed into `wrc_rally` or `wrc_standings`.

Not for: live in-stage timing or split times (Rally.TV/subscription only — this plugin
returns post-stage/final classifications), stage-by-stage results or shakedown
schedules, WRC2/WRC3/Junior/Masters standings (not exposed as kinds), WRC news (no
news tool — www.wrc.com returned HTTP 403), or the ERC (only WRC seasons are listed).

## Tools (toolset `wrc-desk`)

- `wrc_status` — source, endpoints, coverage (WRC 2018–2027; latest verified 2027
  seasonId 50, 15 rounds), kinds, limits, dead endpoints (`api.wrc.com`), omissions and
  caveats. **No network.**
- `wrc_schedule` — optional `season` (year, e.g. 2026 or 2027; omitted = current
  calendar year, 2027 on 2027-01-02). Returns `{ok, season, season_id, name, count,
  rallies, source, source_url, fetched_at}`. Each rally:
  `{round?, id, name, country?, location?, slug?, date_start, date_end, status}` where
  `id` is the eventId used by `wrc_rally`, and `status` = `upcoming`, `ongoing` or
  `completed` derived from date-only event-local dates vs the UTC date. Invalid or
  unpublished years → `ToolError` reason `invalid_season`.
- `wrc_standings` — `kind`: `drivers` (default), `co-drivers`, `manufacturers`
  (aliases: `codrivers`, `constructors`, `manufacturer`); optional `season`; `limit`
  1–100 (default 20). Returns `{ok, season, season_id, kind, championship: {id, name,
  type}, count, total, standings, source, source_url, fetched_at, note?}`. Rows:
  `{position, name, points?, country?, manufacturer?, team?}`:
  - drivers: `name` = driver, `country`, `manufacturer`, `team`;
  - co-drivers: `name` **is the co-driver's name** (no `co_driver` key, no team);
  - manufacturers: `name` = entrant, `manufacturer` = make.
- `wrc_rally` — `event_id` (from `wrc_schedule`), `name` substring (e.g. `"Monte"`,
  `"Sardegna"`), or neither for the latest completed rally; optional `season`; `limit`
  1–50 (default 10). Returns `{ok, season, season_id, round?, event_id, rally_id,
  name, country?, location?, date_start?, date_end?, slug?, status,
  results_provisional, count, total, results, source, source_url, fetched_at, note?}`.
  Each result: `{position, driver, co_driver, entry_id?, car?, team?, class?, time?,
  gap?, time_ms?, gap_ms?}` sorted by position. `time` is `H:MM:SS.mmm` from
  `totalTimeMs`; `gap` is `null` for the leader, `+51.8s` under a minute, `+2:02.200`
  or `+3:07:37.400` above a minute. `car` = manufacturer + model; `class` = group
  (e.g. `Rally1`).

## Rally Weekend Workflow

1. **Between rallies / planning** — `wrc_schedule()` for the current season (2027:
   15 rounds from Rallye Monte-Carlo 2027-01-21 → Rally Saudi Arabia 2027-11-28).
   Note the round's `id` (eventId), `date_start`/`date_end` and derived `status`.
   The calendar API does **not** return start times, timezones, shakedown or stage
   schedules — do not invent them; point the user to the event organiser/wrc.com for
   stage timings.
2. **Build-up / shakedown** — the rally appears with `status: "upcoming"` and
   `wrc_rally(event_id=...)` returns `results: []` plus a note that the rally has not
   started. Entries may be empty until close to the event (2027 Monte-Carlo entries
   were `[]` on 2027-01-02).
3. **During the rally (between stages)** — call
   `wrc_rally(event_id=..., limit=10)` again. While the date range includes today the
   rally is `status: "ongoing"`, `results_provisional` is `true`, and the list is the
   **overall classification after the last completed stage** (e.g. top 10 with time and
   gap to leader). Say clearly that it is provisional/latest-after-stage and that
   in-stage split times are not available; re-call after stages rather than presenting
   stale times as live.
4. **After the rally** — `wrc_rally(event_id=..., limit=10)` returns
   `status: "completed"`, `results_provisional: false`, the final classification and
   full `total` (e.g. 48 classified at 2026 Monte-Carlo). Use `limit` up to 50 or `all`
   via repeated calls — the tool caps at 50 rows per call; increase `limit` rather than
   assuming `total` rows are all shown.
5. **Championship impact** — `wrc_standings(kind="drivers")` (or `co-drivers`,
   `manufacturers`). With no `season`, it uses the current season once it has started,
   otherwise the previous completed season with a `note` (on 2027-01-02: 2026 final
   standings, Elfyn EVANS 243 points). Explicit `season=2027` before the season starts
   returns `standings: []` with a note — never present it as a table.
6. **Finding a rally** — `wrc_rally(name="Sardegna")` searches the current calendar
   year first, then earlier seasons, so `"Monte"` resolves to the upcoming 2027 round
   while `"Sardegna"` resolves to 2026 round 13. Pass `season=2026` explicitly when
   you need a historical edition and a name also exists in the current year.
7. **News / context** — `wrc_news` is not available (www.wrc.com HTTP 403; no clean
   feed verified). Use `web_search` / `news-radar` for headlines and cross-check
   against tool output.

## Normalized Examples

```
wrc_schedule() →  (2027-01-02)
{"ok": true, "season": 2027, "season_id": 50, "name": "World Rally Championship",
 "count": 15,
 "rallies": [{"round": 1, "id": 698, "name": "Rallye Monte-Carlo",
              "country": "Monaco", "location": "Monaco", "slug": "2027-wrc-monte",
              "date_start": "2027-01-21", "date_end": "2027-01-24",
              "status": "upcoming"}, ...], ...}

wrc_rally(event_id=635, limit=2) →
{"ok": true, "season": 2026, "round": 1, "event_id": 635, "rally_id": 703,
 "name": "Rallye Monte Carlo", "country": "Monaco",
 "date_start": "2026-01-22", "date_end": "2026-01-25",
 "status": "completed", "results_provisional": false, "count": 2, "total": 48,
 "results": [
   {"position": 1, "driver": "Oliver SOLBERG", "co_driver": "Elliott EDMONDSON",
    "entry_id": 59991, "car": "Toyota GR Yaris Rally1",
    "team": "TOYOTA GAZOO RACING WRT", "class": "Rally1",
    "time": "4:24:59.000", "time_ms": 15899000, "gap": null, "gap_ms": 0},
   {"position": 2, "driver": "Elfyn EVANS", "co_driver": "Scott MARTIN",
    "car": "Toyota GR Yaris Rally1", "time": "4:25:50.800",
    "gap": "+51.8s", "gap_ms": 51800}, ...], ...}

wrc_standings(season=2026, kind="manufacturers") →
{"ok": true, "season": 2026, "kind": "manufacturers", "count": 4, "total": 4,
 "championship": {"id": 335, "name": "FIA World Rally Championship for Manufacturers",
                  "type": "Manufacturer"},
 "standings": [{"position": 1, "name": "TOYOTA GAZOO RACING WRT",
                "manufacturer": "Toyota", "points": 662}, ...]}
```

## Endpoints (live-verified 2027-01-02)

Base: `https://p-p.redbull.com/rb-wrccom-lintegration-yv-prod/api` (backend of the
official wrc.com results/standings widget).

- `GET /seasons.json` — WRC seasons 2018–2027 (2026 seasonId 47, 2027 seasonId 50).
- `GET /season-detail.json?seasonId=50` — 2027: 15 rounds (event 698 Monte-Carlo
  2027-01-21 → event 712 Saudi Arabia 2027-11-25); `seasonId=47` 2026: 13 completed
  rounds (event 635 → event 647).
- `GET /championship-detail.json?championshipId=&seasonId=` and
  `GET /championship-overall-results.json?championshipId=&seasonId=` — 2026 drivers
  (333) 36 rows topped by Elfyn EVANS 243; manufacturers (335) Toyota 662; 2027
  drivers (374) returned `entryResults: []`.
- `GET /events/{eventId}.json`, `.../rallies/{rallyId}/entries.json`,
  `.../rallies/{rallyId}/results.json` — event 635 main rally 703: 66 entries, 48
  classified, leader Oliver SOLBERG `PT4H24M59S`; event 698 main rally 781: empty
  entries/results pre-event. `/live-events.json` returned `[]`.
- **Dead:** `api.wrc.com` (old `/contel-page/83388/calendar/active-season/`,
  `/results-api/...`) — CNAME to `d3lrxhn83kf8hm.cloudfront.net` with no A/AAAA record.
- **Blocked:** `www.wrc.com` HTML and GraphQL feed returned HTTP 403 (Akamai) to
  urllib.

## Caveats and Quirks (live-verified 2027-01-02)

- **Unofficial widget API.** `p-p.redbull.com/rb-wrccom-lintegration-yv-prod/api` is
  undocumented project JSON, not a published developer API; endpoints, ids and shapes
  can change without notice.
- **`api.wrc.com` is dead.** Do not fall back to the 2021-era RallyDataJunkie
  endpoints; they do not resolve from this host. `api.wrc.com/results-api` is unusable.
- **`www.wrc.com` blocks urllib.** HTML and GraphQL return 403, so `wrc_news` is
  omitted (no clean RSS/JSON reachable). Do not promise WRC news from this plugin.
- **No live stage timing.** Results are post-stage/final overall classifications only;
  no splits, no stage-by-stage tables, no live order while cars are on a stage. During
  a rally `status: "ongoing"` / `results_provisional: true` marks the latest completed
  stage classification; times/gaps can change after the next stage.
- **Provisional / amendable.** Even completed classifications can change after
  stewards' decisions, penalties and appeals.
- **Not-yet-started season standings.** 2027 drivers standings were `[]` upstream on
  2027-01-02. Omitted `season` falls back to the previous completed season with a
  `note`; explicit `season=2027` returns an empty list with a note.
- **Kinds are WRC1 only.** Drivers → `type: Drivers`, co-drivers → `type: Codrivers`,
  manufacturers → `type: Manufacturer` preferring "Constructors"/"Manufacturers" over
  the Teams championship. WRC2/WRC3/Junior/Masters are not exposed (rally results do
  carry a `class` field).
- **Missing entry list / results.** A 403/404 on entries or results is tolerated:
  rows keep `entry_id` and `time`/`gap` with `driver`/`co_driver` null plus a note; a
  missing classification returns `results: []` with a note.
- **Dates and calendar.** Dates are date-only event-local dates compared against the
  UTC date; start times/timezones/shakedown/stage schedules are not returned. Rallies
  can be cancelled or moved.
- **Name matching.** `name` is a case-insensitive substring over round names; the
  current season is searched before earlier seasons, so pass `season` for historical
  editions (e.g. `name="Monte", season=2026` for the 2026 Monte Carlo).
- **Error reasons.** `invalid_season`, `invalid_kind`, `invalid_limit`,
  `invalid_event_id`, `invalid_argument`, `invalid_name`, `not_found`, `http`,
  `network`, `bad_upstream_response`, `too_large`, `invalid_url`, `internal_error`.
  Handlers return `ToolError` (never raise); CLI prints `✗ …` and exits 1.

## CLI

```
eva wrc status [--json]
eva wrc schedule [--season YEAR] [--json]
eva wrc standings [--kind drivers|co-drivers|manufacturers] [--season YEAR]
                  [--limit N] [--json]
eva wrc rally [--event-id N | --name TEXT] [--season YEAR] [--limit N] [--json]
```

## Settings (`plugins.entries.wrc-desk.settings`)

- `request_timeout_seconds` (default 20, range 5–120) — per-request HTTP timeout.
- No API key. Read-only HTTPS GETs to `p-p.redbull.com` only, with `urlencode`,
  descriptive User-Agent, timeout and 8 MiB response cap. Per-instance memo of seasons
  within one call only; no disk cache, telemetry, subprocesses, extra deps or writes.
  Tool arguments never carry URLs.

## Verify

- `eva wrc status --json` — base URL, coverage (2018–2027, 2027 = 15 rounds), kinds,
  dead endpoints, caveats (no network).
- `eva wrc schedule --json` — on 2027-01-02 expect 2027, 15 rounds, first round 698
  Rallye Monte-Carlo 2027-01-21, status `upcoming`.
- `eva wrc schedule --season 2026 --json` — expect 13 completed rounds (635 → 647).
- `eva wrc standings --json` — on 2027-01-02 expect 2026 drivers with a note that the
  2027 season has not started; top row Elfyn EVANS 243.
- `eva wrc standings --kind manufacturers --season 2026 --json` — Toyota 662 first.
- `eva wrc rally --event-id 635 --season 2026 --limit 5 --json` — expect 48 total,
  P1 Oliver SOLBERG / Elliott EDMONDSON 4:24:59.000, P2 Elfyn EVANS / Scott MARTIN
  +51.8s.
- `eva wrc rally --json` — on 2027-01-02 expect 2026 Rally Italia Sardegna (event 647)
  with a note that 2027 has no completed rally yet.
- `eva wrc rally --event-id 698 --json` — expect `status: "upcoming"`, `results: []`.
- Offline tests: `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/wrc-desk/tests -q`.
