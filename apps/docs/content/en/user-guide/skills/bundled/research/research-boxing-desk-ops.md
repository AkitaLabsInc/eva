---
title: "Boxing Desk Ops — Boxing schedule, results and boxer cards via Boxerbook"
sidebar_label: "Boxing Desk Ops"
description: "Boxing schedule, results and boxer cards via Boxerbook"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Boxing Desk Ops

Boxing schedule, results and boxer cards via Boxerbook.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/boxing-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `boxing`, `sports`, `schedule`, `results`, `boxerbook`, `research` |
| Related skills | [`fight-desk-ops`](../../bundled/research/research-fight-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Boxing Desk Ops

Professional boxing viewing guide through the `boxing-desk` plugin: upcoming cards,
recent results and boxer profiles from the Boxerbook API (`https://boxerbook.com/v1`,
OpenAPI 3.1 at `/v1/openapi.json`).

## When to Use

- "What boxing cards are on this weekend / in the next 30 days, and where can I watch?"
  (`boxing_schedule`)
- "Who fought recently and how did they win?" / "Show me boxing results from the last
  two weeks." (`boxing_results`)
- "Find boxer &lt;name> — record, division, country." (`boxing_boxer` with `query`, works
  without a key)
- "Full boxer card: nickname, stance, height, reach, rating, next fight." (`boxing_boxer`
  with a configured key, or `id`/slug)
- "Is the Boxerbook key configured, what are the rate limits and caveats?"
  (`boxing_status`, offline)

Not for: live round-by-round scoring, betting odds or advice (Boxerbook forecasts and
market consensus are not returned), news (no verified keyless feed — no `boxing_news`
tool), arbitrary historical date ranges, amateur boxing, or MMA/wrestling (use
`fight-desk-ops`).

## Tools (toolset `boxing-desk`)

- `boxing_status` — source, key readiness, rate limits, verified endpoints, coverage,
  division-code map, verification list and caveats. **No network.**
- `boxing_schedule` — `when` `today|tonight|weekend|30d` (default `30d`), optional
  `country` (ISO 3166-1 alpha-2, e.g. `US`, `GB`), `division` (Boxerbook code e.g.
  `hea`, `wel`, `w_fea`), `limit` 1–25 (default 10). `GET /v1/schedule?when=&country=&
  division=`. Bouts normalized to `{date, start_utc, fighters: [{name, record, country}],
  title, division, weight_class, scheduled_rounds, main_event, status, venue, city,
  country, promoter, broadcaster, broadcasts, url, event_id, event_url}` plus `when`,
  `from`, `to`, `truncated`, `total_bouts`, `events_total`, `attribution`, `as_of`.
- `boxing_results` — `days` 1–14 (default 2), optional `country`/`division`, `limit`
  1–25 (default 10). `GET /v1/results?days=&country=&division=`. Bouts normalized to
  `{date, fighters, winner, outcome (a|b|draw|nc), result, method, round, time, title,
  division, weight_class, confirmation, sources (first 5), sources_total, url,
  event_id}` plus `days`, `from`, `to`, `truncated`, `total_results`.
- `boxing_boxer` — `query` (name, 2–80 chars) or `id` (numeric id or slug), not both;
  `limit` 1–25 caps candidates (default 10).
  - `query` **without** a key: `GET /v1/boxers/search?q=` (keyless). Returns
    `detail_limited: true`, `boxer` = best match with basic fields `{id, slug, name,
    nickname: null, record, record_detail: null, division, weight_class, country,
    stance: null, height: null, reach: null, profile_url}` and `candidates`.
  - `query` **with** a key: search then `GET /v1/boxers/{id}`; returns the full card,
    `detail_limited: false`, `source_urls: [search_url, card_url]`.
  - `id` **without** a key: `ToolError` reason `key_required` before any network call.
  - `id` **with** a key: `GET /v1/boxers/{id}`; full card `{id, slug, name, nickname,
    record ("W-L-D"), record_detail {w,l,d,ko?}, record_source, bouts_without_result,
    division, weight_class, country, sex, stance, height_cm, reach_cm, height, reach,
    birth_date, profile_url, next_fight, last_result, rating, attribution, as_of}`.

Tool arguments never carry URLs. Only `https://boxerbook.com/v1` is contacted.

## Key Story

- **Keyless** (60 requests/min and 50/day UTC per IP, shared per address): schedule,
  results, boxer name search, status, rankings. Lists max 50 rows / 1,000 deep; the
  schedule/results window is capped at 400 bouts and sets `truncated: true` when bouts
  may have been dropped.
- **Key required**: `GET /v1/boxers/{id}`, `/v1/boxers/{id}/bouts`, `/v1/bouts/{id}`,
  `/v1/events/{id}`, `/v1/bouts/{id}/model-data`. Without a key the API answers **HTTP
  401 `application/problem+json`** with `title: "API key required"`, `limit: "nokey"`.
- Configure the optional key as `boxerbook_api_key` in
  `plugins.entries.boxing-desk.settings` (secret) or `BOXERBOOK_API_KEY` in the profile
  `.env`; the setting wins. Free keys for personal, non-commercial and testing use:
  `https://boxerbook.com/developers/account`. Apps and websites need a paid plan
  (Boxerbook's 401 body on 2027-01-02 quoted an App plan at $19/month, 10,000
  requests/day, 3-day trial). The key is sent only as `Authorization: Bearer <key>` and
  is redacted (`***`) from every error message and response.
- HTTP 429 becomes `ToolError` reason `rate_limited` with `limit=` and `Retry-After`
  when present; the plugin never retries or sleeps. HTTP 401 with no key →
  `key_required`; with a key → `auth_failed`.

## Live-Verified Endpoints (2027-01-02)

- `GET /v1/openapi.json` → 200, OpenAPI 3.1.0.
- `GET /v1/status` → 200 (`bouts 207536`, `boxers 37255`, `rating_run.as_of 2026-12-28`).
- `GET /v1/schedule?when=weekend` → 200; `?when=30d` → 200 with 15 events / 65 bouts
  (2027-01-02..2027-01-31). **`start_utc` is absent on many events** (only listed when
  the source gives a time) and **`broadcasts` can be `[]`** — the plugin returns
  `start_utc: null` / `broadcaster: null` rather than guessing. `division` can be
  `"other"` (unclassified) → `weight_class: null`. Broadcast rows may carry
  `partner: true` affiliate links and `segment`/`included`.
- `GET /v1/results?days=2` → 200, 0 bouts; `?days=14` → 200, 69 bouts
  (from 2026-12-20 to 2027-01-02). Rows carry `winner: a|b|draw|nc`, `method`, `round`,
  `time`, `confirmation` (e.g. `single_source`, `reciprocal`) and `sources[]`.
- `GET /v1/boxers/search?q=inoue` → 200, 7 results with `id, slug, name, country,
  division, record, url`.
- `GET /v1/boxers/1218` without a key → 401 problem+json, `limit: "nokey"`.
- `GET /v1/rankings/hea` → 200 keyless (not exposed as a tool).
- **Not live-tested with a valid key**: `/v1/boxers/{id}` success body, `/bouts`, 
  `/events/{id}`, `/bouts/{id}`. Their shapes come from the OpenAPI schema and
  `boxing_status.unverified` says so.

## Important Quirks

- **No arbitrary date ranges**: Boxerbook schedule only accepts `when=today|tonight|
  weekend|30d`, and results only `days=1..14` (UTC calendar days ending today). The
  plugin validates these; pass `country` or `division` to narrow instead.
- **Division codes**: the OpenAPI does not publish the full code list. Observed live/in
  docs: `hea`, `lig`, `ban`, `smid`, `lfly`, `wel`, `w_fea`; unclassified bouts carry
  `other`. `weight_class` is a convenience mapping (`boxing_status.division_names.map`);
  the `division` code is authoritative and unknown codes return `weight_class: null`.
- **Display order**: `fighters[0]` is the better-known boxer first per Boxerbook's
  `display` array; `winner`/`outcome` map back to side `a`/`b` before display ordering.
- **Sources**: the plugin returns the first 5 result sources and `sources_total`; the
  live API returned up to 8 (sanctioning body, schedule trackers, Wikipedia, etc.).
- **Records**: search/schedule records are strings like `"19-0-0"`; the keyed boxer card
  returns `{w,l,d,ko}` normalized to `record: "33-0-0"` plus `record_detail`.

## Caveats

- Sanctioning bodies vary (WBC, WBA, IBF, WBO, The Ring, regional); `title` is source
  wording, not independent confirmation of a title bout.
- Records may lag or omit bouts without a known result (`bouts_without_result`).
- Results carry `confirmation` (`single_source` vs `reciprocal`) and sources; treat
  single-source results as provisional — commissions can correct records later.
- Schedule `start_utc` is UTC, `date` is the local card date; broadcasters and times
  change; `partner: true` links are affiliate links (Boxerbook may earn a commission).
- Keyless daily quota is shared per IP; a 429 `limit=day` means wait until the UTC day
  resets or configure a key.
- Boxerbook data terms apply (`https://boxerbook.com/terms#data`); attribution is in
  every response. **Nothing here is betting advice.**

Error reasons: `key_required`, `auth_failed`, `rate_limited`, `forbidden`,
`not_found`, `bad_request`, `http`, `upstream_error`, `network`, `bad_upstream_response`,
`too_large`, `invalid_limit`, `invalid_when`, `invalid_country`, `invalid_division`,
`invalid_days`, `invalid_query`, `invalid_id`, `invalid_arguments`.

## CLI

```
eva boxing status [--json]
eva boxing schedule [--when today|tonight|weekend|30d] [--country US] [--division hea] [--limit 10] [--json]
eva boxing results [--days 2] [--country US] [--division hea] [--limit 10] [--json]
eva boxing boxer [--query TEXT | --id ID] [--limit 10] [--json]
```

CLI errors print `✗ …` and exit 1 (missing options, invalid filters, unknown boxer,
missing key for `--id`, HTTP errors). Use `--json` for the full normalized payload.

## Settings (`plugins.entries.boxing-desk.settings`)

- `boxerbook_api_key` (secret, default empty; env `BOXERBOOK_API_KEY`) — optional
  Boxerbook key for boxer lookup by id/slug and full card fields. Precedence: setting →
  `BOXERBOOK_API_KEY` env/secret store.
- `request_timeout_seconds` (int, default 20, range 1–120) — per-request timeout.

## Disclosure

Read-only HTTPS GET with stdlib `urllib`, timeout, `urlencode` and a descriptive
User-Agent to `boxerbook.com` only. No cache, database, telemetry, subprocesses, retries
or background polling; tool arguments never carry URLs. The optional key is sent only
as an Authorization header and redacted from errors. No keyless boxing news feed was
verified, so no `boxing_news` tool exists.

## Verify

- `eva boxing status --json` — key readiness (no key → `auth.key_configured: false`),
  keyless limits, verified endpoints, caveats (no network).
- `eva boxing schedule --when 30d --limit 3 --json` — expect bouts with `date`,
  `fighters`, `title`/`division`/`weight_class`, `venue`/`city`/`country`; `start_utc`
  or `broadcaster` may be `null` when Boxerbook does not list them.
- `eva boxing results --days 14 --limit 3 --json` — expect winners, results, method,
  confirmation and sources.
- `eva boxing boxer --query "Naoya Inoue" --json` — keyless basic card
  (`detail_limited: true`); with a key configured, nickname/stance/height/reach appear.
- `eva boxing boxer --id 1218` with no key → `✗ … needs a Boxerbook API key …`.
- Offline tests: `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 python -m pytest /srv/eva-market/plugins/boxing-desk/tests -q`.
