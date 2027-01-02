---
title: "Launch Desk Ops — Rocket launch schedules, details and recent launches via Launch Library 2"
sidebar_label: "Launch Desk Ops"
description: "Rocket launch schedules, details and recent launches via Launch Library 2"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Launch Desk Ops

Rocket launch schedules, details and recent launches via Launch Library 2.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/launch-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `space`, `launches`, `rockets`, `launch-library`, `thespacedevs`, `schedule`, `countdown`, `research` |
| Related skills | [`space-weather-ops`](../../bundled/research/research-space-weather-ops.md), [`nasa-sky-ops`](../../bundled/research/research-nasa-sky-ops.md), [`flightradar`](../../bundled/research/research-flightradar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Launch Desk Ops

Track upcoming and recent rocket launches with the `launch-desk` plugin (toolset
`launch-desk`: `launch_status`, `launch_upcoming`, `launch_detail`,
`launch_previous`; CLI `eva launch status|upcoming|detail|previous`). Data comes
from The Space Devs **Launch Library 2 (LL2)** v2.3.0 — keyless, no account, no
booking or video playback.

## When to Use

- The user asks what rocket launches are coming up, when the next SpaceX/Falcon 9
  or other launch is, or wants a launch schedule for the coming days.
- The user wants launches filtered by provider (e.g. "SpaceX", "Rocket Lab") or
  country/location (e.g. "US", "Japan", "Cape Canaveral").
- The user asks for details about a specific launch: mission, rocket configuration,
  pad and coordinates, launch window, status, livestream links, program, failure
  reason or weather concerns.
- The user asks what launched recently (last launches, recent successes/failures).
- The user asks about LL2 rate limits, the configured LL2 base, or attribution.

Do not use for aircraft tracking (`flightradar`), satellite passes/astronomy
(`nasa-sky-ops`), space weather (`space-weather-ops`) or booking tickets for a
viewing event (`event-scout-ops`).

## Tools and CLI

- `launch_status` (no args, no network) — resolved base URL and source
  (`production` or `ll2_base_url`), `is_dev`, production/development rate-limit
  notes, timeout, endpoints, limits, attribution and verification notes. Returns
  `{ok, plugin, version, toolset, tools, base_url, base_source, is_dev,
  production_base_url, development_base_url, timeout_seconds, rate_limit,
  endpoints, settings, limits, attribution, docs_url, tutorials_url, notes}`.
- `launch_upcoming` — args: `limit` (1–15, default 10), `provider?` (≤80 chars,
  matched locally against provider name/abbrev), `country?` (≤80 chars, matched
  locally against pad country codes/names, location name and provider country).
  Calls `GET {base}/launches/upcoming/?limit=<n>&format=json` (default response
  mode, **not** `mode=list`, so provider/rocket/pad/mission are present). With a
  filter active it requests `limit=50` and slices matches to `limit`. Returns
  `{ok, source, base_url, base_source, is_dev, query, count, returned_by_api,
  api_limit, matched, filtered_out, skipped, total_upcoming, results,
  fetched_at, attribution, docs_url, note, notes}`. Each result: `{id, name,
  net_utc, net_timestamp, window_start_utc, window_end_utc, status,
  status_abbrev, provider, provider_abbrev, rocket, pad, location, country,
  provider_country, mission_name, mission_type, mission_description_short,
  orbit, livestream_url, image_url, webcast_live, last_updated, url, slug}`.
  `net_utc` is UTC ISO-8601 and `net_timestamp` is Unix seconds for countdowns.
  List responses usually have `livestream_url: null`; call `launch_detail` for
  stream links.
- `launch_detail` — arg: `id` (LL2 launch id/UUID from `launch_upcoming`; numeric
  legacy ids also accepted). Calls `GET {base}/launches/{id}/?format=json`.
  Returns `{ok, source, base_url, base_source, is_dev, id, result, fetched_at,
  attribution, docs_url, note, notes}`. `result` extends the upcoming fields
  with `net_precision`, `status_description`, `provider_type`,
  `provider_country_code`, `rocket_family`, `rocket_variant`,
  `rocket_manufacturer`, `pad_country`, `pad_country_code`, `pad_latitude`,
  `pad_longitude`, `mission_description`, `program`, `livestream_urls`,
  `info_urls`, `infographic_url`, `failreason`, `probability`,
  `weather_concerns` and `launch_designator`. `livestream_url` is the
  highest-priority (lowest priority number) stream URL. Unknown ids return
  ToolError `reason: not_found`.
- `launch_previous` — arg: `limit` (1–10, default 10). Calls
  `GET {base}/launches/previous/?limit=<n>&format=json`. Returns `{ok, source,
  base_url, base_source, is_dev, query, count, returned_by_api, skipped,
  total_previous, results, fetched_at, attribution, docs_url, note, notes}`;
  most recent first, results normalized like `launch_upcoming`.

CLI mirrors the tools and accepts `--json`:

```text
eva launch status [--json]
eva launch upcoming [--limit N] [--provider TEXT] [--country TEXT] [--json]
eva launch detail ID [--json]
eva launch previous [--limit N] [--json]
```

`eva launch` was checked against `eva --help` and the plugin registry on
2027-01-02: no top-level `launch` command conflicts. If a future plugin claims
`launch`, re-register the CLI root as `launch-desk`. CLI failures print `✗ …` and
exit 1.

## Workflow

1. Call `launch_upcoming` with a small `limit` (default 10) and optional
   `provider`/`country` filters. Report `net_utc` explicitly as UTC and say the
   time is provisional — launch NET times slip frequently.
2. For a countdown, compute from `net_timestamp` (Unix seconds) against the
   current time, or from `net_utc`; never assume a local timezone. Check
   `status` (e.g. "Go for Launch", "To Be Confirmed") and `net_precision`
   (`MIN`, `DAY`, …) before presenting a time as exact; `window_start_utc` /
   `window_end_utc` bound the launch window.
3. Pass the `id` to `launch_detail` when the user wants mission details, pad
   coordinates, program, stream links or failure reasons.
4. Use `launch_previous` for "what launched recently"; remember post-flight
   statuses/times can be revised.
5. Always include the LL2 attribution when presenting launch data.

## Caveats

- **Attribution:** "Launch data provided by The Space Devs Launch Library 2
  (https://thespacedevs.com/llapi)." Show it wherever LL2 data is presented. LL2
  is community-maintained; official operator schedules and webcasts prevail, and
  mission text/links can be incomplete or change.
- **Rate limits:** production LL2 allows about **15 requests per hour**
  anonymously (verified live 2027-01-02: `/api-throttle/` returned
  `your_request_limit: 15`, `limit_frequency_secs: 3600`; no `X-RateLimit-*`
  headers were present). HTTP 429 becomes ToolError `reason: rate_limited` with
  `details.status: 429`. Do not poll in tight loops; `launch_upcoming` with a
  filter uses one request (`limit=50`).
- **Base override / development API:** default base is production
  `https://ll.thespacedevs.com/2.3.0`. Setting `ll2_base_url` to
  `https://lldev.thespacedevs.com/2.3.0` uses the development API (no strict rate
  limit, data can lag — live on 2027-01-02, `lldev` had 85 upcoming vs 495 on
  production). Only HTTPS URLs on `ll.thespacedevs.com` or
  `lldev.thespacedevs.com` with a numeric version path are accepted; invalid
  values fall back to production with a note in `launch_status`.
- **`mode=list` caution:** LL2's `mode=list` omits provider, rocket, pad and
  mission fields; this plugin intentionally uses the default response mode.
- **Filters are local:** `provider` and `country` do not filter server-side. With
  a filter, up to 50 upcoming launches are fetched and matched locally, then
  sliced to `limit`; `matched` and `filtered_out` show the effect, so a narrow
  provider filter can return fewer than `limit` results even when more launches
  exist further in the schedule.
- **Schedule slips:** `net_utc`/`net_timestamp` can change at any time. A launch
  marked "Go for Launch" can slip or scrub; re-query before a countdown or
  telling the user a launch is happening "now". `webcast_live` reflects LL2's
  snapshot, not a guarantee that a stream is live.

## Privacy

- Keyless: no account, API key, files, cache, cookies or personal data. Requests
  send only limit/id/filter parameters plus a descriptive User-Agent over HTTPS to
  `ll.thespacedevs.com` or `lldev.thespacedevs.com`.
- No telemetry, subprocesses or extra dependencies; production uses only the
  Python standard library (`urllib`, `urlencode`, timeouts).
- Image/infographic/stream links are returned as URLs only and never downloaded.

## Verify

Offline tests (fake fetcher + monkeypatched `urlopen`; no network):

```bash
cd /srv/eva-agent
timeout 300 uv run --with pytest --no-project python -m pytest \
  /srv/eva-market/plugins/launch-desk/tests -q
```

Live endpoint checks (2027-01-02):

- `GET https://ll.thespacedevs.com/2.3.0/launches/upcoming/?limit=3&mode=list&format=json`
  → HTTP 200, `count: 495`; `mode=list` items carried only minimal fields
  (id, name, net, status, net_precision, window_start/end, image, url, slug).
  Default mode (no `mode=list`) included `launch_service_provider`, `rocket`,
  `pad`, `mission`, `window_start/end`, `webcast_live`, `last_updated`, `url`.
- `GET https://ll.thespacedevs.com/2.3.0/launches/{id}/?format=json` → HTTP 200
  with `vid_urls` (priority/source/url), `info_urls`, `mission.orbit`,
  `rocket.configuration` (full_name, families, manufacturer), `pad` (name,
  latitude, longitude, country, location.name), `program`, `failreason`,
  `probability`, `weather_concerns`. Unknown id → HTTP 404
  `{"detail": "No Launch matches the given query."}`.
- `GET https://ll.thespacedevs.com/2.3.0/launches/previous/?limit=2&format=json`
  → HTTP 200, `count: 7722`, most recent first (2026-12-28 then 2026-12-27 at
  check time).
- `GET https://ll.thespacedevs.com/2.3.0/api-throttle/` → HTTP 200
  `{"your_request_limit": 15, "limit_frequency_secs": 3600, ...}`.
- `GET https://lldev.thespacedevs.com/2.3.0/launches/upcoming/?limit=1&mode=list&format=json`
  → HTTP 200, `count: 85` (development data differs).
- Runtime: `launch_status` reports the resolved base, `rate_limit`, timeout and
  attribution without any network call; `eva launch status --json` mirrors it.
