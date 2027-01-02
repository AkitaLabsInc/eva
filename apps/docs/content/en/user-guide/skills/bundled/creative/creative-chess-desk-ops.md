---
title: "Chess Desk Ops — Lichess profiles, ratings, leaderboards and daily puzzles via chess-desk"
sidebar_label: "Chess Desk Ops"
description: "Lichess profiles, ratings, leaderboards and daily puzzles via chess-desk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Chess Desk Ops

Lichess profiles, ratings, leaderboards and daily puzzles via chess-desk.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/creative/chess-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `chess`, `lichess`, `puzzles`, `ratings`, `leaderboard`, `games`, `fun`, `creative` |
| Related skills | [`comics-desk-ops`](../../bundled/creative/creative-comics-desk-ops.md), [`quiz-desk-ops`](../../bundled/creative/creative-quiz-desk-ops.md), [`game-desk-ops`](../../bundled/media/media-game-desk-ops.md), [`brainstormer`](../../bundled/creative/creative-brainstormer.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Chess Desk Ops

Keyless Lichess lookups through the `chess-desk` plugin (toolset `chess`):
public player profiles and ratings, leaderboards, and the daily or a specific
puzzle. No API key, no account actions, no engine analysis. Settings:
`request_timeout_seconds` (default 20, 5-120) and `min_interval_seconds`
(default 1.0, 0-10).

## When to Use

- "What's Magnus Carlsen's Lichess rating?" / "Look up player X on Lichess."
- "Who is top 10 in blitz / bullet / rapid right now?"
- "Give me the daily chess puzzle." / "What's today's Lichess puzzle?"
- "Show me puzzle 7xTqf." / "What's the solution to puzzle X?"
- A quick chess break, a puzzle to open a conversation, a friendly rating
  comparison, or checking when a user was last seen on Lichess.
- Not for: FIDE/OTB ratings, official tournament results, engine evaluation or
  move analysis, playing moves, or managing a Lichess account. Lichess has no
  user-search endpoint here — you need the exact username.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `chess_status` | none (no network) | `{ok, plugin, source, base_url, keyless, coverage, verified_on, timeout_seconds, min_interval_seconds, tools, endpoints, leaderboard_perfs, rate_limits, rate_limit_notes, caveats, verified_notes, no_account_actions, no_engine_analysis}`. |
| `chess_profile` | `username` (2-30 chars: letters, digits, `_`, `-`) | `{username, title?, name?, country?, created_at?, last_seen?, online?, perfs, counts, url, source, fetched_at, notes?}`. `perfs` keys among `bullet`, `blitz`, `rapid`, `classical`, `puzzle`, `correspondence`, each `{rating?, rd?, progress?, games?, provisional?}`. `counts` holds `{games?, rated?, wins?, losses?, draws?, playing?, puzzle?}`. Two requests: user profile + online status. |
| `chess_top` | `perf?` (default `blitz`), `limit?` (1-20, default 10) | `{source, perf, limit, count, players: [{rank, username, title?, rating?, progress?, online?}], fetched_at, note}`. Perfs: `ultraBullet`, `bullet`, `blitz`, `rapid`, `classical`, `chess960`, `crazyhouse`, `antichess`, `atomic`, `horde`, `kingOfTheHill`, `racingKings`, `threeCheck`. |
| `chess_puzzle` | `id?` (omit for the daily puzzle) | `{source, id, rating?, plays?, themes, initial_fen?, initial_ply?, last_move?, solution, moves (same UCI list), solution_first, solution_length, url, game_url?, game?, fetched_at, spoiler_note}`. Unknown id → `not_found` error. |

CLI (all accept `--json`; errors print `✗ …` and exit 1):

```bash
eva chess status --json
eva chess profile DrNykterstein --json
eva chess top --perf blitz --limit 10 --json
eva chess puzzle --json
eva chess puzzle 7xTqf --json
```

## Workflow

1. **Orient** with `chess_status` (no network) for coverage, perf list, rate
   limits and caveats.
2. **Player lookup:** `chess_profile(username)`. Show `title`, country code,
   perfs (with games count) and `last_seen`/`online`. If a perf has `games: 0`
   or `provisional: true`, say the rating is provisional rather than presenting
   it as an established rating.
3. **Leaderboard:** `chess_top(perf="blitz", limit=10)`. Use the camelCase perf
   or lowercase (`ultrabullet` works). There is no `standard` leaderboard — use
   `classical`, `rapid` or `blitz`. There is no correspondence leaderboard.
4. **Puzzle:** `chess_puzzle()` for today's daily, or `chess_puzzle(id="7xTqf")`
   for a specific puzzle. Give the FEN, themes and link first. **Do not reveal
   `solution` or `solution_first` unless the user asks for the answer** — then
   present `solution_first` first and the rest of `solution` only if wanted.
5. **Share:** include the profile or training URL; for puzzles mention the game
   link (`game_url`) as the source game.

## Caveats and Limits

- **Lichess only, not official FIDE.** Ratings are Lichess Glicko-2 as published
  (`rd` = rating deviation; `provisional: true` when Lichess marks the perf
  provisional); they are not FIDE/USCF/OTB Elo. Counts are as published at
  request time; `counts.puzzle` comes from `perfs.puzzle.games` when present.
- **Field naming.** Live Lichess returns `count` (singular) for counts and `prog`
  for rating progress; the plugin normalizes these to `counts` and `progress`.
  `country` is `profile.flag` (e.g. `NO`), only when the user publishes it;
  `name` is `profile.realName` when published.
- **Online status.** `/api/users/status` lists offline users with only id/name;
  `online`, `playing`, `streaming` flags appear only when true. The plugin
  reports `online: false` when the flag is absent. If the status request fails
  (e.g. HTTP 429), the profile still returns with `online` omitted and a note.
- **Leaderboards have no country.** `/api/player/top/{nb}/{perfType}` does not
  return country/federation; don't invent one. `/api/top/...` does not exist
  (HTTP 404). `nb` is capped at 20 by the plugin (100 upstream).
- **Rate limits.** Lichess requires a descriptive User-Agent and asks for one
  request at a time; limits are dynamic and no numeric rate is published. HTTP
  429 means wait about a minute and slow down — never loop retries. The plugin
  sends `EvaChessDesk/0.1 (contact@example.invalid)`, paces requests by
  `min_interval_seconds` (default 1.0), never retries, and returns
  `rate_limited`. `chess_profile` = up to 2 requests, others = 1.
  Shared/cloud IPs can hit 429 quickly (observed on 2027-01-02).
- **Puzzle IDs and links.** IDs are short alphanumeric strings (e.g. `7xTqf`);
  training URLs `https://lichess.org/training/{id}` were verified 200. Game URLs
  `https://lichess.org/{game_id}` are constructed and may return 403 to bare
  automated fetches. Puzzle solutions are UCI moves (e.g. `h6g7`); don't spoil.
- **No engine, no games export, no account actions.** No move analysis, eval
  bars, opening explorer or game download; read-only public GETs only.
- **Network.** Stdlib `urllib` only; HTTPS to `lichess.org/api/` only; per-call
  timeout and 2 MiB response cap; no telemetry, subprocesses or disk writes.

## Source (live-checked 2027-01-02 UTC)

- `GET https://lichess.org/api/user/DrNykterstein` → 200; `title` `GM`,
  `createdAt` 1544100290814, `seenAt` 1798479391880, `count` `{all: 10460, win:
  7217, loss: 2409, draw: 834, rated: 10445}`, perfs include `bullet` 3263
  (9585 games), `blitz` 3196 (614 games, provisional), `rapid` 2500 (0 games,
  provisional). Read profile as `profile: {}` for that account.
- `GET https://lichess.org/api/user/DrNykterstein/perf/blitz` → 200 (documented,
  not exposed as a tool).
- `GET https://lichess.org/api/users/status?ids=DrNykterstein,thibault,...` →
  200; offline entries have only `id`/`name`.
- `GET https://lichess.org/api/player/top/5/blitz` → 200 `users[]` with
  `username`, `perfs.blitz.rating`, `title`, `online`. `/api/top/blitz` → 404.
- `GET https://lichess.org/api/puzzle/daily` → 200; on 2027-01-02 puzzle `7xTqf`,
  rating 1846 at first check (1823 later the same day — puzzle ratings drift),
  themes `middlegame, discoveredCheck, attraction, long, mateIn3,
  sacrifice, kingsideAttack, doubleCheck`, solution
  `["h6g7","g8g7","d4f5","g7g8"]`, game `veyDr3aQ` (blitz, 3+2).
  `/api/puzzle/7xTqf` → 200. Unknown id → HTTP 404 HTML.
- `GET https://lichess.org/training/7xTqf` → 200. `GET https://lichess.org/veyDr3aQ`
  → 403 to a bare curl (anti-bot), so treat `game_url` as a link, not a fetch.

## Verify

- `eva chess status --json` — source, rate limits, caveats (no network).
- `eva chess profile DrNykterstein --json` — title, perfs, counts, online.
- `eva chess top --perf blitz --limit 5 --json` — five ranked players.
- `eva chess puzzle --json` — daily puzzle id, themes, FEN, first move, URL.
- `eva chess puzzle 7xTqf --json` — same puzzle by id.
- `eva chess top --perf standard --json` — exits 1 with `✗ … invalid_perf`
  telling you to use classical/rapid/blitz.
