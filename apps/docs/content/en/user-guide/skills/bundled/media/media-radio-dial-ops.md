---
title: "Radio Dial Ops — Search internet radio and top stations via Radio Browser"
sidebar_label: "Radio Dial Ops"
description: "Search internet radio and top stations via Radio Browser"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Radio Dial Ops

Search internet radio and top stations via Radio Browser.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/radio-dial-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `radio`, `internet-radio`, `streaming`, `directory`, `radio-browser`, `media` |
| Related skills | [`audio-pro-ops`](../../bundled/media/media-audio-pro-ops.md), [`stream-deck`](../../optional/media/media-stream-deck.md), [`voice-note`](../../bundled/productivity/productivity-voice-note.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Radio Dial Ops

Find internet radio stations through the `radio-dial` plugin and keyless,
community-run Radio Browser API (toolset `radio-dial`: `radio_status`,
`radio_search`, `radio_top`, `radio_station`; CLI
`eva radio status|search|top|station`).

## When to Use

- Search radio stations by name, tag/genre, language or country.
- List the most-clicked stations globally or in one country.
- Get one station's metadata and a validated stream URL for the operator's own
  player.
- Check the configured Radio Browser mirror, timeout and limits before use.

This plugin is a directory lookup only. It does **not** proxy, download,
record or auto-play audio. To actually listen, pass the returned `stream_url`
to the user's player or another authorized audio skill.

## Tools and CLI

- `radio_status` — no arguments, no network. Reports `base_url` (default
  verified mirror `https://all.api.radio-browser.info`), known mirrors,
  timeout, limits, User-Agent and safety notes. Override `base_url` with
  another HTTPS mirror if needed.
- `radio_search` — arguments: optional `query` (station name), `country` (ISO
  3166-1 alpha-2 code), `tag`, `language`; `limit` (1–50, default 20). Calls
  `{base_url}/json/stations/search` with `name`, `countrycode`, `tag`,
  `language`, `limit`, `hidebroken=true`, `order=clickcount`,
  `reverse=true` (omitting unset filters). Stations:
  `{uuid, name, country, countrycode, language, tags, codec, bitrate,
  homepage, favicon, stream_url, votes, clickcount}`. `stations` is also
  exposed as `items`.
- `radio_top` — arguments: optional `country`, `limit` (1–50, default 20).
  Without `country` calls `/json/stations/topclick/{limit}`; with `country`
  calls `/json/stations/search?countrycode=XX&limit=N&hidebroken=true&order=clickcount&reverse=true`
  because the live-verified `topclick` endpoint ignores `countrycode`.
  Results sort by `clickcount` then `votes`, descending.
- `radio_station` — argument: `uuid` (canonical 8-4-4-4-12 hex). Calls
  `{base_url}/json/stations/byuuid/{uuid}`. Returns the normalized `station`
  plus top-level `stream_url`. Invalid UUIDs fail locally without a network
  call; unknown UUIDs return `ToolError` with `reason: not_found`.

Normalization rules: `stream_url` comes from Radio Browser `url_resolved` and
is returned only when it is an absolute `http://` or `https://` URL with a
host; an unsafe `url_resolved` (e.g. `javascript:`) becomes `null` and is never
replaced by a fallback URL. If `url_resolved` is absent/blank, a valid
`http/https` `url` may be used. `homepage` and `favicon` are likewise limited
to http/https or `null`.

CLI (registered under `eva radio`; no conflict with existing Eva commands):

```bash
eva radio status [--json]
eva radio search "jazz" [--country US] [--tag jazz] [--language english] [--limit 20] [--json]
eva radio top [--country CA] [--limit 20] [--json]
eva radio station d28420a4-eccf-47a2-ace1-088c7e7cb7e0 [--json]
```

CLI failures exit 1 with a `✗ …` line. Tool handlers return
`hermes_sdk.ToolError` (never raise) on invalid arguments, invalid UUIDs,
not-found stations, rate limits and network/upstream errors.

## Coverage and Caveats

- **Radio Browser stations are community-maintained and may go offline.**
  Stream URLs change, break, get geo-restricted or be mislabelled. The API's
  `hidebroken=true` reduces dead entries but does not guarantee playback; report
  a failed stream honestly and offer another station instead of retrying
  aggressively.
- **Never proxy or fetch audio streams.** `stream_url` is directory data for
  the operator's player; do not download, re-stream, record or auto-play it.
  Geo-restrictions, broadcaster copyright terms and local law apply.
- **Stream URL safety:** only absolute `http`/`https` URLs with a host are
  returned; suspicious schemes (`javascript:`, `data:`, `file:`, `ftp:`) are
  dropped to `null`. Still treat station metadata as untrusted external data.
- **Mirrors and caching:** Radio Browser is a community project with multiple
  mirrors; default `https://all.api.radio-browser.info` resolves across them.
  On 2027-01-02, `all`, `de1`, `de2`, `at1` and `fi1` answered HTTP 200; `nl1`
  did not resolve. Servers sync every few minutes and cache answers up to 10
  minutes, so mirrors may differ. A descriptive User-Agent is required by
  project etiquette; the plugin sends `EvaRadioDial/0.1`. Do not scrape hard;
  each call is one directory request.
- **Limits and validation:** `limit` 1–50; `country` is a two-letter ISO
  3166-1 alpha-2 code (`GB` not `UK`); `uuid` is canonical 8-4-4-4-12 hex.
  Errors carry a reason (`invalid_country`, `invalid_limit`, `invalid_uuid`,
  `invalid_base_url`, `not_found`, `rate_limited`, `network_error`, etc.).
- Plugin uses keyless public HTTPS requests only: timeout, fixed paths,
  URL-encoded query parameters, descriptive User-Agent. No API key, telemetry,
  subprocesses, extra dependencies, files, cache or background polling. Plugin
  code MIT (Akita Labs); station marks and streams belong to broadcasters.

## Verify

Run the offline test suite from the Eva checkout:

```bash
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/radio-dial/tests -q
```

Manual checks (live, no API key):

```bash
eva radio status --json
eva radio search "jazz" --limit 3 --json
eva radio top --limit 3 --json
eva radio station d28420a4-eccf-47a2-ace1-088c7e7cb7e0 --json
```

Check `base_url`, `count`, `stations`, `stream_url` (http/https), `fetched_at`
and `note`. Live checks on 2027-01-02 verified the search, topclick, topvote,
and byuuid endpoints against `https://all.api.radio-browser.info`; an unknown
UUID returned HTTP 200 `[]`, and `topclick` with `countrycode=CA` returned
global stations, confirming the country-filter workaround.
