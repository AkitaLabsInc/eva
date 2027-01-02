---
title: "Iptv Guide Ops — Find free public live TV channels via IPTV-org directory"
sidebar_label: "Iptv Guide Ops"
description: "Find free public live TV channels via IPTV-org directory"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Iptv Guide Ops

Find free public live TV channels via IPTV-org directory.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/iptv-guide-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `iptv`, `live-tv`, `television`, `streaming`, `m3u`, `iptv-org`, `media` |
| Related skills | [`youtube-content`](../../bundled/media/media-youtube-content.md), [`audio-pro-ops`](../../bundled/media/media-audio-pro-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# IPTV Guide Ops

Search the IPTV-org directory of free, publicly-listed live internet TV channels with the
`iptv-guide` plugin (toolset `iptv-guide`: `iptv_status`, `iptv_search`, `iptv_countries`,
`iptv_channel`, `iptv_streams`; CLI `eva iptv status|search|countries|channel|streams`).
The plugin returns **stream links only** — it never fetches, proxies, validates or plays
video, and never contacts a stream URL.

## When to Use

- The user wants to find free live TV channels by name, topic or country ("news channels
  in Canada", "BBC News streams", "kids channels in the US").
- The user has an IPTV-org channel id (e.g. `CBCNewsNetwork.ca`, `BBCNews.uk`, `Fox.us`)
  and wants every listed feed/stream link, quality and label.
- The user wants to know which countries/categories IPTV-org covers, or what is cached.
- The user wants stream URLs to open in their own player (VLC, mpv, Kodi, etc.).

Do not use for paid/DRM services, radio-only stations, program schedules/EPG, or
downloading/recording video. For video-platform transcripts or summaries use
`youtube-content`; for audio production use `audio-pro-ops`.

## Tools and CLI

- `iptv_status` (no args, no network) — sources, settings, cache state/age
  (`metadata`, `global_playlist`, `country_playlists`), dataset counts, notes, disclaimer.
- `iptv_search` — args: `query?` (all words must match channel name or id),
  `country?` (two-letter code, `GB` accepted for `UK`), `category?` (IPTV-org id: `news`,
  `sports`, `music`, `kids`, `documentary`, `movies`, `general`, ...), `limit` (1–50,
  default 20), `refresh?`. Returns channels grouped by channel id with `stream_count`,
  `matched`/`streams_matched`/`returned`/`truncated`, `cache`, `notes`, `disclaimer`.
  Provide at least one of `query`, `country`, `category`.
- `iptv_countries` — args: `limit` (1–250, default 100), `refresh?`. Sorted by name;
  `channel_count` is filled only for country playlists already cached locally.
- `iptv_channel` — args: `channel_id?` (optionally `@feed`) or `name?` (exact, cleaned
  name), `country?`, `refresh?`. Returns channel metadata and every listed stream
  (`stream_url`, `quality`, `feed`, `source_notes`, plus `http_user_agent` /
  `http_referrer` when IPTV-org lists custom headers). Exact-name ambiguity adds
  `other_matches`.
- `iptv_streams` — args: `channel_id?` or `query?`, `country?`, `category?`, `limit`
  (1–50, default 20), `refresh?`. Flattens matching stream entries with channel info per
  stream; useful when the user wants several links at once.

CLI equivalents (add `--json` for machine-readable output):

```bash
eva iptv status
eva iptv search --query "bbc news" --country UK --limit 10
eva iptv search --country CA --category news --json
eva iptv countries --limit 50
eva iptv channel --id CBCNewsNetwork.ca
eva iptv channel --name "BBC News" --country UK
eva iptv streams --channel-id BBCNews.uk --limit 10
```

`--channel-id` also accepts `--id`. CLI errors print `✗ ...` with exit status 1.

## Workflow

1. Check `iptv_status` if cache/dataset state matters.
2. Resolve channels with `iptv_search` (country-scoped searches are cheaper than global
   ones) or `iptv_countries` for country codes.
3. Get links with `iptv_channel` (one channel, all feeds) or `iptv_streams` (multiple
   channels/streams). Use `iptv_search` rows' `channel_id` — e.g. `CBCNewsNetwork.ca`,
   `BBCNews.uk`, `Fox.us`.
4. Present the links with quality/labels and the caveats below. If a link carries
   `http_user_agent` / `http_referrer`, tell the user their player may need those headers.
   If an exact name matches several channels, mention `other_matches`.

## Data Source and Caching

- Source: IPTV-org public data (`https://iptv-org.github.io/`), keyless, verified
  2027-01-02. Lightweight API metadata: `api/countries.json` (~19 KB, 250 countries),
  `api/categories.json` (~2.9 KB, 31 categories). M3U playlists: global `iptv/index.m3u`
  (~2.5 MB, 11,137 entries; 11,123 http/https kept, 14 `rtmp`/`srt` skipped) and
  per-country `iptv/countries/<cc>.m3u` (e.g. `us` ~347 KB / 1,553 entries, `ca` ~63 KB /
  264, `uk` ~76 KB / 301). The multi-MB `api/channels.json` (~7.9 MB) and
  `api/streams.json` (~3.8 MB) are **not** downloaded.
- IPTV-org uses country code `UK` (not ISO `GB`); the plugin aliases `GB` → `UK`.
  Per-country playlist availability varies; a valid code with no published playlist
  returns HTTP 404, cached as an empty `not_found` playlist with an explanatory note.
- Parsed JSON caches live in the plugin data directory for the profile: `meta.json`
  (~22 KB), `global.json` (~3.5 MB when used), `playlists/<CC>.json`, `manifest.json`.
  TTL is `cache_ttl_hours` (default 24, clamp 1–720). Expired entries refetch on next use;
  if a refresh fails, stale cache is served with `cache.state="stale_fallback"` and a
  warning. `refresh=true` forces refetch.
- `language` is always `null` (M3U carries no per-channel language). Results are grouped
  by channel id; `iptv_channel`/`iptv_streams` expand all feeds of that channel in the
  loaded playlist (global vs country playlist can differ in feed count).
- `category` must be an IPTV-org category id; invalid country/category return a ToolError
  with `reason` (`invalid_country`, `invalid_category`, `invalid_query`, `not_found`,
  `network_error`, `http_error`, `invalid_response`, `response_too_large`,
  `adult_filtered`).
- Adult (`xxx`) entries are filtered unless `include_adult=true` or `category=xxx` is
  requested explicitly.

## Legality, Safety and Coverage Caveats

- **Say this when handing over links:** IPTV-org only indexes publicly available stream
  links; many are unofficial, geo-restricted, offline, low quality or change without
  notice. The plugin does not verify that a stream plays — the user should try it in a
  player and treat availability as best-effort, not guaranteed.
- Respect broadcaster rights, terms of service and local law. Do not redistribute,
  rebroadcast, record or publicly perform content without permission.
- Never fetch, proxy, relay, download or screen-scrape the stream URLs; return links only.
  Never present a stream as official/authorized unless the user's own source says so.
- Some entries include custom HTTP headers (`http_user_agent`, `http_referrer`); note
  them as player hints, not guarantees.
- Adult content is filtered by default; keep `include_adult` false unless the user
  explicitly wants it and it is appropriate for them.

## Verify

Offline test suite (fake fetcher + monkeypatched `urlopen`, temporary data dir):

```bash
cd /srv/eva-agent
timeout 300 uv run --with pytest --no-project python -m pytest \
  /srv/eva-market/plugins/iptv-guide/tests -q
```

Runtime checks:
- `iptv_status` shows sources, cache TTL and cached counts without network; `cache.dir` is
  the profile's plugin data directory.
- `eva iptv status --json` reports `settings`, `cache` and `dataset`; a warm run after
  `search` shows `metadata`/`global_playlist`/`country_playlists` fresh with entry counts.
- Force a refresh with `refresh: true` (tool) or `--refresh` (CLI) if IPTV-org data looks
  stale; if a country returns no results, check the `cache.state`/notes for a 404 playlist.
- Endpoint spot-check (2027-01-02): `curl -sI https://iptv-org.github.io/api/countries.json`
  → 200; `countries/us.m3u` → 200; `countries/gb.m3u` → 404 (use `uk.m3u`).
