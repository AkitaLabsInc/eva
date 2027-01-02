---
title: "Sports Desk Ops — Keyless sports scores, standings and teams"
sidebar_label: "Sports Desk Ops"
description: "Keyless sports scores, standings and teams"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Sports Desk Ops

Keyless sports scores, standings and teams.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/sports-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `sports`, `scores`, `standings`, `teams`, `schedules`, `espn`, `mlb`, `nhl`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Sports Desk Ops

Keyless sports scores, schedules, standings and teams through the `sports-desk`
plugin (toolset `sports`): ESPN's public site API as the primary source, with a
live-verified fallback host (`site.web.api.espn.com`) when the primary host is
blocked, plus MLB StatsAPI and the NHL API for MLB/NHL data.

## When to Use

- "What was the score of the Knicks game?" / "Who won last night?"
- "What games are on today / on 2027-01-02?"
- "Show the NFL standings" / "Where is Arsenal in the Premier League table?"
- "List the teams in MLS / all 30 MLB clubs."
- "What's the schedule for next weekend's fixtures?"
- "Did the game go to overtime / get postponed?" (check `status` and
  `status_detail`; `final`, `live`, `upcoming`, `postponed`, `canceled`,
  `delayed`, `suspended` or `other`).

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `sports_status` | none | `{ok, plugin, keyless, timeout_seconds, supported_leagues, leagues, sources, standings_limit, verified_notes, notes}`. No network call. |
| `sports_scoreboard` | `league` (friendly key), `date` optional `YYYY-MM-DD` (default today, UTC) | `{ok, league, label, date, source, count, games, note}`. Each game: `{league, id, date, status, status_detail, name, home, away, venue?}`; `home`/`away` are `{name, abbr, score}` or null for events without competitors. |
| `sports_standings` | `league`, `limit` optional 1-400 (default 100) | `{ok, league, label, source, season, groups, count, total_rows, truncated, limit, note}`. Group: `{name, abbr, rows}`; row: `{team, abbr, id, stats}` (`stats` maps stat name to display value). |
| `sports_teams` | `league` | `{ok, league, label, source, count, teams, note}`. Team: `{id, name, abbr, location, nickname, slug}` (MLB fallback adds `league`, `division`). |

## League Keys

| Key | ESPN path |
| --- | --- |
| `nfl` | `football/nfl` |
| `nba` | `basketball/nba` |
| `wnba` | `basketball/wnba` |
| `mlb` | `baseball/mlb` |
| `nhl` | `hockey/nhl` |
| `mls` | `soccer/usa.1` |
| `epl` | `soccer/eng.1` |
| `laliga` | `soccer/esp.1` |
| `champions` | `soccer/uefa.champions` |
| `ncaaf` | `football/college-football` |
| `ncaab` | `basketball/mens-college-basketball` |
| `ufc` | `mma/ufc` |
| `f1` | `racing/f1` |
| `golf` | `golf/pga` |

- **Data shape.** Team sports return proper `home`/`away` sides; individual
  sports (UFC, F1, golf) may have `home`/`away` null and carry the event title
  in `name`. If a league has not published standings or teams (for example golf,
  UFC, F1 teams), empty lists are returned with a note.
- **Season/date handling.** `sports_scoreboard` accepts `YYYY-MM-DD`; omitting
  `date` defaults to today UTC. Off-season or off-day dates return `games: []`
  with an explanatory `note` instead of an error.
- **Standings cap.** Standings cap at `limit` rows across groups; `total_rows`
  and `truncated` report what was left out.

## Sources, Licence and Caveats

- **ESPN public site API (primary, keyless, unofficial).**
  Scoreboard: `https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/scoreboard?dates=YYYYMMDD`.
  Teams: `https://site.api.espn.com/apis/site/v2/sports/{sport}/{league}/teams`.
  Standings: `https://site.api.espn.com/apis/v2/sports/{sport}/{league}/standings`.
- **Host fallback.** On 2027-01-02 UTC, `site.api.espn.com` answered HTTP 403
  (`Access Denied`) from the build host while `site.web.api.espn.com` answered
  200 for scoreboard, teams and `/apis/v2` standings. The plugin tries
  `site.api.espn.com` first and falls back to `site.web.api.espn.com` on HTTP
  403, 429, 5xx, network errors or invalid responses, noting the fallback in
  `note`.
- **Standings path correction.** `/apis/site/v2/.../standings` returned HTTP 404
  even from a remote fetcher. Live standings are served from
  `/apis/v2/.../standings`.
- **MLB StatsAPI (fallback for MLB, keyless).**
  `https://statsapi.mlb.com/api/v1/schedule?sportId=1&date=YYYY-MM-DD&hydrate=team,linescore`,
  `https://statsapi.mlb.com/api/v1/teams?sportId=1`, and
  `https://statsapi.mlb.com/api/v1/standings?leagueId=103,104&season=YYYY&standingsTypes=regularSeason&hydrate=division`.
  If the current season has no standings yet (off-season), the fallback retries
  the previous season and says so in `note`.
- **NHL API (fallback for NHL, keyless).**
  `https://api-web.nhle.com/v1/scoreboard/YYYY-MM-DD` (filtered to the requested
  date; the API returns a window of dates) and
  `https://api-web.nhle.com/v1/standings/YYYY-MM-DD`. NHL team lists in the
  fallback are derived from that day's standings (32 active teams).
- **Tennis is not exposed in 0.1.0.** The ATP and WTA scoreboards returned 200
  with tournament-grouped events (no home/away game shape) on 2027-01-02; they
  are left out deliberately.
- **Unofficial API caveat.** ESPN's site API is public but not a documented
  contract: endpoints, hosts and shapes can change without notice. Scores may
  lag the source, and ESPN can rate-limit or block hosts. Treat results as
  informational; no betting, safety or official decisions should rest on them.
- **No keys.** Nothing is read from environment variables or secrets; the only
  setting is `request_timeout_seconds` (default 20, range 5-120).
- **Licence.** Plugin code is MIT (Akita Labs). Data belongs to its providers
  (ESPN, MLB Advanced Media, NHL); no logos or assets are bundled.

## Verify

- `eva sports status --json` shows `keyless`, supported leagues, sources and
  `verified_notes` (no network).
- `eva sports scores --league nfl --date 2027-01-02 --json` returns normalized
  games; an off-season date returns `games: []` with a note.
- `eva sports standings --league nfl --limit 5 --json` returns grouped rows.
- `eva sports teams --league mlb --json` returns normalized teams.
- Error paths exit 1 with `✗ ...`.
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/sports-desk/tests -q`
