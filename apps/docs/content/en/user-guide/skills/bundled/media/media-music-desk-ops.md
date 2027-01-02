---
title: "Music Desk Ops — MusicBrainz metadata and release-group discovery with cover URLs"
sidebar_label: "Music Desk Ops"
description: "MusicBrainz metadata and release-group discovery with cover URLs"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Music Desk Ops

MusicBrainz metadata and release-group discovery with cover URLs.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/music-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `music`, `musicbrainz`, `cover-art-archive`, `metadata`, `discovery`, `mbid` |
| Related skills | [`movie-desk-ops`](../../bundled/media/media-movie-desk-ops.md), [`podcast-scout-ops`](../../bundled/media/media-podcast-scout-ops.md), [`radio-dial-ops`](../../bundled/media/media-radio-dial-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Music Desk Ops

Look up music metadata with the `music-desk` plugin (toolset `music-desk`:
`music_status`, `music_search`, `music_artist`, `music_releases`; CLI
`eva music status|search|artist|releases`). Sources: **MusicBrainz Web Service v2**
(keyless) and **Cover Art Archive** image URLs (constructed only — never fetched).

## When to Use

- The user asks who an artist is, their MBID, type, country, area, active years, aliases
  context or external links (official site, discogs, allmusic, etc.).
- The user wants to search MusicBrainz for artists, releases or recordings.
- The user wants a discography / release-group list for an artist, or release groups
  matching a title, with first-release dates and cover-art URLs.
- The user asks what rate limit, User-Agent or attribution terms apply to MusicBrainz.

Do not use for audio playback, streaming availability, lyrics, audio analysis or
downloading cover images (use `audio-pro-ops` for transcription/speech, `podcast-scout-ops`
for podcasts). MusicBrainz metadata is community-maintained: it is not a review source and
may be incomplete or wrong; cross-check important facts.

## Tools and CLI

| Need | Tool | Arguments |
| --- | --- | --- |
| Sources, rate limit, attribution | `music_status` | none (no network) |
| Search artists / releases / recordings | `music_search` | `query` (1-200 chars, required), `entity` = `artist`\|`release`\|`recording` (default `artist`), `limit` 1-25 (default 10) |
| Artist + discography + links | `music_artist` | `mbid` (artist UUID, required) |
| Release groups + cover URLs | `music_releases` | `query` (1-200 chars, required), `limit` 1-25 (default 10) |

Normalized `music_search` results (`{ok, query, entity, limit, count, total, results,
notes, attribution, fetched_at}`; `total` is MusicBrainz's reported match count):

```
artist:    {entity, mbid, name, type, country, area, life_span, disambiguation, score}
release:   {entity, mbid, title, artist, type, date, country, status, track_count, disambiguation, score}
recording: {entity, mbid, title, artist, type, date, country, length_ms, video, disambiguation, score}
```

- Release searches automatically send `inc=artists` so `artist` is populated.
- `artist` is built from MusicBrainz `artist-credit` names plus joinphrases (e.g.
  `"Miles Davis & John Coltrane"`).
- `music_artist` returns `{ok, mbid, name, sort_name, type, country, area, life_span,
  disambiguation, url_rels, release_groups, release_groups_count, release_groups_note,
  attribution, fetched_at}`. `url_rels` is `[{type, url}]` (capped at 25). `release_groups`
  items are `{mbid, title, type, secondary_types, date, disambiguation, cover_url}`, sorted
  by first-release date (undated last) and capped at 25 — MusicBrainz's
  `inc=release-groups` lookup itself returns at most 25.
- `music_releases` returns `{ok, query, limit, count, total, results, notes, attribution,
  fetched_at}`; each result is `{mbid, title, artist, primary_type, secondary_types,
  first_release_date, disambiguation, score, cover_url}`.
- `cover_url` is **always constructed** as
  `https://coverartarchive.org/release-group/{mbid}/front-500` and may return 404 when no
  cover art exists. The plugin never requests the image.
- MBIDs are validated as UUIDs (`8-4-4-4-12` hex) and lowercased; invalid MBIDs return
  `ToolError` with `details.reason = "invalid_mbid"`.
- Other `ToolError` reasons: `invalid_query`, `invalid_limit`, `invalid_entity`,
  `invalid_mbid`, `not_found`, `rate_limited`, `service_busy`, `http_error`,
  `network_error`, `response_too_large`, `invalid_response`, `invalid_url`,
  `internal_error`. Handlers return `ToolError` values, never raise.

CLI (add `--json` for machine-readable output; errors print `✗ …` and exit 1):

```bash
eva music status
eva music search "Miles Davis"
eva music search "Kind of Blue" --entity release --limit 5
eva music search "So What" --entity recording --limit 5
eva music artist 561d854a-6a28-4aa7-8c99-323e6ce46c2a
eva music releases "Kind of Blue" --limit 5
```

The CLI root `music` was checked statically on 2027-01-02 against Eva's built-in commands
and eva-market plugin CLI roots and does not conflict; no `eva music-desk` fallback alias
is needed.

## Rate Limit and User-Agent Etiquette

MusicBrainz API terms require a **meaningful `User-Agent` with contact information** and
ask clients to average **at most one request per second**. The plugin:

- sends `user_agent` (setting, default `Eva Music Desk/0.1 (contact@example.invalid)`; set a
  real contact URL/email for wider deployment — `music_status` shows the value in use);
- paces every request at least **1.1 s** apart using a module-level monotonic timestamp;
- makes one upstream request per tool call (no hidden fan-out);
- uses a per-request timeout of 15 s (clamp 5-60 via `request_timeout_seconds`) and a 4 MiB
  response cap;
- retries HTTP **429 and 502/503/504** up to 3 times (4 attempts total), waiting
  `max(1.2 * attempt, Retry-After)` seconds capped at 6 s (1.2 s, 2.4 s, 3.6 s when no
  longer `Retry-After` is given). 400/404 are not retried.

Don't loop `music_search` over many queries in quick succession — each call is paced, so
fan-out is slow and impolite. Prefer one focused search, then a lookup by MBID.

## Live Verification (2027-01-02) and Caveats

- Verified HTTP 200 shapes:
  - `/ws/2/artist/?query=Miles+Davis&fmt=json&limit=2` → `{count, offset, artists: [...]}`
  - `/ws/2/release/?query=Kind+of+Blue&fmt=json&limit=2&inc=artists` → `{count, offset,
    releases: [...]}`
  - `/ws/2/recording/?query=So+What&fmt=json&limit=2` → `{count, offset, recordings: [...]}`
  - `/ws/2/release-group/?query=Kind+of+Blue&fmt=json&limit=2` → `{count, offset,
    release-groups: [...]}`
  - `/ws/2/artist/561d854a-6a28-4aa7-8c99-323e6ce46c2a?inc=release-groups+url-rels&fmt=json`
    → artist with `relations` and `release-groups`
- Cover Art Archive verified: `/release-group/8e8a594f-2175-38c7-a871-abb68ec363e7` (Miles
  Davis, *Kind of Blue*) metadata HTTP 200 JSON `{images: [...]}`; `/front-500` HTTP 200
  `image/jpeg` (50220 bytes); a release group without art returns HTTP 404; malformed MBID
  returns HTTP 400.
- **Caveat — intermittent 503:** MusicBrainz regularly answers HTTP 503
  `{"error": "The MusicBrainz web server is currently busy. Please try again later."}` with
  `Retry-After: 1` and `X-RateLimit-Zone: global`, even at ~1 request/second and under the
  per-window limits (`X-RateLimit-Limit: 400` for search, `2000` for lookup/browse). Retries
  usually succeed within ~3-7 s; if all attempts fail the tool returns `ToolError` with
  `reason: "service_busy"` and `status: 503`. Tell the user MusicBrainz is busy and retry
  later rather than hammering.
- AIC-style blocks do not apply here; however the default contact in the User-Agent is a
  placeholder (`contact@example.invalid`) — replace it via the `user_agent` setting in
  long-running deployments.

## Attribution and Licensing

- **MusicBrainz:** core data is **CC0** (public domain dedication); supplementary data is
  **CC BY-NC-SA 3.0** (non-commercial, share-alike, attribution). Attribute MusicBrainz
  (https://musicbrainz.org) and cite the MBID in outputs.
- **Cover Art Archive:** all images are **copyrighted by their respective copyright
  owners**; the archive states this explicitly. Do not assume reuse rights; the plugin
  returns `cover_url` only and never downloads or embeds images. Confirm rights with the
  user's use case before reusing cover art.
- Metadata is user-contributed: disambiguate same-name artists using `disambiguation`,
  `area`, `type`, `life_span` and `score`; a score of 100 does not guarantee the exact match
  the user meant.

## Workflow

1. Call `music_status` when the user asks about limits/etiquette/attribution, or if calls
   fail with `service_busy`.
2. For an artist name, use `music_search` with `entity="artist"`; pick the best match using
   `disambiguation`, `country`, `type`, `life_span` and `score`; note the MBID.
3. Use `music_artist` with that MBID to get biography-level fields (area, life span,
   external links) and release groups (capped at 25, sorted by date, each with
   `cover_url`). Mention that the list is capped.
4. For a specific album, use `music_releases` (release-group search) and/or `music_search`
   with `entity="release"` (individual releases with country/status/track count).
5. For tracks, use `entity="recording"`; `length_ms` is milliseconds and `video` indicates
   a video recording.
6. Present MBID, source attribution (MusicBrainz, core data CC0) and, for cover links, the
   caveat that Cover Art Archive images belong to their owners and the URL may 404.
7. On `service_busy`, back off and retry once after a few seconds, or report the outage
   honestly; do not fabricate metadata.

## Verify

Offline test suite (fake fetcher + monkeypatched `urlopen`, including UA, pacing, Retry-After
and 503 retry tests):

```bash
cd /srv/eva-agent
timeout 300 uv run --with pytest --no-project python -m pytest \
  /srv/eva-market/plugins/music-desk/tests -q
```

Runtime checks:
- `eva music status --json` reports both sources, `rate_limit.min_interval_seconds: 1.1`,
  `max_attempts: 4`, `timeout_seconds: 15`, the configured `user_agent`, attribution and
  `verified_on: "2027-01-02"` without network.
- Live spot-checks on 2027-01-02: artist/release/recording/release-group searches and the
  artist lookup returned HTTP 200; Cover Art Archive metadata and `front-500` returned
  200 (jpeg) for *Kind of Blue*, 404 when no art exists and 400 for a bad MBID. MusicBrainz
  503 "web server is currently busy" responses were observed intermittently and retried;
  one smoke call needed more than 3 attempts, so the retry budget is 4 attempts.
- Plugin smoke run on 2027-01-02: `music_search` (artist/release/recording), `music_artist`
  (Miles Davis, 25 release groups with cover URLs), and `music_releases` returned normalized
  results with attribution; no cover-art image requests were made.
