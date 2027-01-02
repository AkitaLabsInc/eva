---
title: "Fight Desk Ops — UFC and WWE/AEW/TNA events, cards, news and wrestlers"
sidebar_label: "Fight Desk Ops"
description: "UFC and WWE/AEW/TNA events, cards, news and wrestlers"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Fight Desk Ops

UFC and WWE/AEW/TNA events, cards, news and wrestlers.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/fight-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `ufc`, `mma`, `wrestling`, `wwe`, `aew`, `tna`, `sports`, `research` |
| Related skills | [`boxing-desk-ops`](../../bundled/research/research-boxing-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Fight Desk Ops

Combat-sports viewing guide through the `fight-desk` plugin: UFC events/cards/news from
keyless ESPN endpoints and WWE/AEW/TNA event listings, editorial posts and wrestler
profiles from the keyless, unofficial smackdownonyou.com API.

## When to Use

- "What UFC events are coming up?" / "When is the next UFC Fight Night and where?"
- "Who is fighting on UFC 336?" / "Show me the card for &lt;UFC event>."
- "What WWE/AEW/TNA shows are scheduled in the next 30 days?"
- "Latest UFC / WWE / AEW / TNA news headlines."
- "Roman Reigns profile — billed height, stats, recent matches."
- "Which promotions does fight-desk cover, and what are their official links?"

Not for: boxing (use `boxing-desk-ops` — `boxing_status`, `boxing_schedule`,
`boxing_results`, `boxing_boxer`), live play-by-play, betting odds/predictions,
ticket purchases, or wrestling match cards (smackdownonyou's event detail has no match
card and the plugin does not invent one). Cards change and results may be provisional —
confirm with the promotion's official page before buying tickets or travelling.

## Tools (toolset `fight-desk`)

- `fight_status` — sources, ESPN host note, coverage, limits, verification list and
  caveats. **No network.**
- `fight_events` — `promotion` `ufc|wwe|aew|tna|all` (default `all`), optional
  `from_date`/`to_date` (YYYY-MM-DD), `days` 1–90 (default 30, used when `to_date`
  omitted), `limit` 1–25 (default 10). Window starts at `from_date` (default today UTC)
  and caps at 366 days. UFC: `GET .../mma/ufc/scoreboard?dates=YYYYMMDD-YYYYMMDD&
  limit=1000`. Wrestling: `GET /api/v1/events?promotion=&from=&to=&per_page=100` per
  promotion. Returns normalized events sorted by date (see below).
- `fight_card` — `promotion` `ufc|wwe|aew|tna` + `event`.
  - UFC: ESPN event id (e.g. `600062421`) or a substring of the event name (e.g.
    `Rodriguez` / `UFC 336`). Searches the current UTC year's scoreboard, then the
    previous year if needed. Bouts: `{order, main_event, weight_class, fighters:
    [{name, record, country, winner}], status, state, completed, result, broadcast}`.
    `main_event` is ESPN's `status.featured` flag (not array position).
  - WWE/AEW/TNA: event slug (e.g. `wwe-monday-night-raw-2027-01-04-e8085598c73bd1b1`)
    or a title/slug-token substring. Text search fetches the next 12 months of listings
    (then the previous 12 months if nothing matches) and matches exact title → slug
    tokens → partial title. If several listings match (e.g. a recurring show like `RAW`),
    the earliest upcoming (or most recent past) is returned with `candidates` and
    `match_note`; pass the slug for a specific date. Always returns the dated event
    listing with `bouts: []`, `matches_available: false` and a note — **no match card
    exists in the API**.
- `fight_news` — `promotion` `ufc|wwe|aew|tna|all` (default `all`), `limit` 1–15
  (default 8). ESPN `GET .../mma/ufc/news?limit=N` + smackdownonyou
  `GET /api/v1/posts?category=<promo>&per_page=N`; `all` merges and sorts by date
  descending then trims to `limit`. Items: `{promotion, title, date?, summary_short?,
  url?, source?, category?}`.
- `fight_wrestler` — `promotion` `wwe|aew|tna` (default `wwe`), `query` (name) or
  `slug`, `limit` 1–25 (default 10, recent indexed matches). Query searches
  `/api/v1/wrestlers?promotion=WWE&q=&per_page=10`, picks exact name → name prefix →
  first result, then fetches `/api/v1/wrestlers/{slug}?per_page=<limit>`. Normalized
  `wrestler: {name, promotion, legacy_promotion, nickname, slug, profile_url,
  image_url, bio, facts, current_promotions, promotions, aliases, stats,
  matches_total, recent_matches: [{date, event, promotion, opponents, result, url}],
  official_url, updated_at, source_checked_at}` plus `candidates` and `matched_by`.
- `fight_promotions` — covered promotions with sources and official links; notes boxing
  is not covered. **No network.**

Tool arguments never carry URLs. Only `site.web.api.espn.com` and `smackdownonyou.com`
are contacted.

## Normalized Event Shape

UFC event: `{promotion: "ufc", id, name, date (YYYY-MM-DD UTC), start_utc,
venue, city, region, country, url (ESPN), status, source: "espn"}`.
Wrestling event adds: `{id, slug, promotion, name, date (organizer calendar date),
time_label, time_context, venue, city, country: null, url (smackdownonyou),
official_url (organizer), ticket_url, status, stale, last_verified_at,
source: "smackdownonyou"}`. Missing values are `null`, never invented.

## Live-Verified Endpoints and Quirks (2027-01-02)

- **ESPN host**: the documented `https://site.api.espn.com/apis/site/v2/sports/mma/ufc/...`
  returned **HTTP 403 (Akamai "Access Denied") from this host** on 2027-01-02; the
  identical path on `https://site.web.api.espn.com/apis/site/v2/sports/mma/ufc/...`
  returned **HTTP 200** for both scoreboard and news, so the plugin targets
  `site.web.api.espn.com`. (The site.api JSON was also confirmed separately via web
  extract.) Do not "fix" the host back without testing `site.api.espn.com` from the
  host first.
- **ESPN scoreboard shapes**: `?dates=20270101-20271231&limit=1000` → 200, 10 UFC
  events for 2027; default `/scoreboard` → 200; `?dates=20270110` → 200 with 0 events.
  Event fields used: `id, date, name, shortName, status.type, venues[0].fullName,
  venues[0].address {city, state, country}, links[].href, competitions[]`. Each
  competition: `type.abbreviation` (weight class, e.g. `Middleweight`, `W Flyweight`),
  `status.type {state, description, completed}`, `status.featured` (main event),
  `competitors[] {order, winner, athlete.fullName, athlete.flag.alt, records[0].summary}`,
  `broadcast`. Competitions are NOT main-event-first (the featured bout was last in the
  live card) — use `status.featured`.
- **ESPN news**: `/news?limit=10` → 200, `articles[] {headline, description, published,
  links.web.href}`.
- **smackdownonyou API**: OpenAPI 3.1.0 at `https://smackdownonyou.com/api/openapi.json`.
  `GET /api/v1/events?promotion=wwe&from=2027-01-01&to=2027-12-31&per_page=100` → 200,
  32 WWE events; `aew` → 2; `tna` → 2; past `from/to` ranges also return past events.
  `/api/v1/events/{slug}` → 200 with the same 15 fields and **no matches/bouts field**.
  `/api/v1/wrestlers?promotion=WWE&q=roman&per_page=10` → 200 (3 profiles, including
  historic-promotion matches); `/api/v1/wrestlers/roman-reigns` → 200 with `facts`,
  `stats {scope: "indexed_matches", total: 13, wins: 9, losses: 4, draws: 0, other: 0}`,
  `matches[] {match_date, event, promotion, opponents, result, source_url}`,
  `matches_meta`. `/api/v1/posts?category=aew&per_page=2` → 200; `/api/v1/schedule` →
  200 (7 recurring broadcast entries).
- **No official WWE/AEW/TNA API verified**: official promotion URLs are link-only in
  `official_url` / `events_url`; no HTML scraping.
- **Wrestling dates are calendar dates**: `time_label` is organizer-local as listed and
  `time_context` says it is not a confirmed broadcast time; do not convert to UTC.
- **Wrestling `stale` flag** comes from smackdownonyou's last verification state.

## Caveats

- Cards change (opponents, main events, venues, broadcasters); check the promotion.
- Results may be provisional: ESPN winner/status reflects the feed at fetch time;
  commissions can overturn results.
- smackdownonyou is an unofficial third-party API (magazine/fan) and may change, lag or
  rate-limit without notice. No telemetry/cache/retries; HTTP 429 becomes
  `rate_limited` with `Retry-After` when present.
- Wrestler promotion filter matches legacy or any recorded historic promotion; check
  `current_promotions`. `stats` cover only the indexed match sample, not career totals.
- UFC dates are UTC dates (`start_utc` carries the timestamp); wrestling dates are
  organizer calendar dates.
- No boxing coverage here; use `boxing-desk-ops`.

Error reasons: `invalid_promotion`, `invalid_from_date`, `invalid_to_date`,
`invalid_date_range`, `invalid_days`, `invalid_limit`, `invalid_event`,
`invalid_query`, `invalid_slug`, `invalid_arguments`, `not_found`, `ambiguous_event`,
`rate_limited`, `auth_failed`, `forbidden`, `bad_request`, `http`, `upstream_error`,
`network`, `bad_upstream_response`, `too_large`.

## CLI

```
eva fight status [--json]
eva fight events [--promotion ufc|wwe|aew|tna|all] [--from-date YYYY-MM-DD]
                 [--to-date YYYY-MM-DD] [--days 30] [--limit 10] [--json]
eva fight card --promotion ufc|wwe|aew|tna --event TEXT [--json]
eva fight news [--promotion ufc|wwe|aew|tna|all] [--limit 8] [--json]
eva fight wrestler --promotion wwe|aew|tna [--query TEXT | --slug SLUG] [--limit 10] [--json]
eva fight promotions [--json]
```

CLI errors print `✗ …` and exit 1 (missing options, bad dates, unknown/ambiguous events,
HTTP errors). Use `--json` for the full normalized payload.

## Settings (`plugins.entries.fight-desk.settings`)

- `request_timeout_seconds` (int, default 20, range 1–120) — per-request timeout. No API
  keys are used by fight-desk.

## Disclosure

Read-only HTTPS GET with stdlib `urllib`, timeout, `urlencode` and a descriptive
User-Agent to `site.web.api.espn.com` and `smackdownonyou.com` only. No API keys, cache,
database, telemetry, subprocesses, retries or background polling; tool arguments never
carry URLs. Not affiliated with ESPN, UFC, WWE, AEW, TNA or smackdownonyou.com. Boxing
is covered separately by `boxing-desk`.

## Verify

- `eva fight status --json` — sources, ESPN 403 host note, coverage, limits, caveats (no
  network).
- `eva fight events --promotion ufc --days 60 --limit 3 --json` — expect upcoming UFC
  events with `name`, `date`, `start_utc`, `venue`, `city`, `country`.
- `eva fight events --promotion wwe --days 30 --limit 5 --json` — expect WWE listings
  with `slug`, `time_label`, `official_url`, `stale`.
- `eva fight card --promotion ufc --event "Rodriguez" --json` — expect bouts with
  fighters, records, `weight_class`, `main_event`, `status`.
- `eva fight card --promotion wwe --event <slug> --json` — expect `bouts: []` and
  `matches_available: false`.
- `eva fight wrestler --promotion wwe --query "Roman Reigns" --limit 2 --json` —
  expect profile, stats and recent indexed matches.
- Offline tests: `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/fight-desk/tests -q`.
