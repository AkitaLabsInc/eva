---
title: "Podcast Scout Ops — Discover podcasts and recent episodes via Apple and RSS"
sidebar_label: "Podcast Scout Ops"
description: "Discover podcasts and recent episodes via Apple and RSS"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Podcast Scout Ops

Discover podcasts and recent episodes via Apple and RSS.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/podcast-scout-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `podcast`, `discovery`, `rss`, `itunes`, `apple-podcasts`, `podcast-index`, `media` |
| Related skills | [`podcast-cut`](../../optional/media/media-podcast-cut.md), [`podcast-studio`](../../optional/media/media-podcast-studio.md), [`radio-dial-ops`](../../bundled/media/media-radio-dial-ops.md), [`youtube-content`](../../bundled/media/media-youtube-content.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Podcast Scout Ops

Discover podcasts and recent episodes through the `podcast-scout` plugin (toolset
`podcast-scout`: `podcast_status`, `podcast_search`, `podcast_episodes`,
`podcast_trending`; CLI `eva podcast status|search|episodes|trending`). The
keyless Apple iTunes Search API is the primary discovery source, episode lists
come from publisher RSS feeds, and Podcast Index is an optional enhancement for
merged search results and trending.

## When to Use

- Find podcasts by topic, title, host or publisher and get their RSS `feed_url`,
  artwork, genres and episode count.
- List the latest episodes of a podcast from its RSS feed (or from an Apple
  Podcasts collection id that resolves to a public feed).
- Check whether Podcast Index credentials are configured before promising merged
  search or trending results.
- Show trending podcasts when Podcast Index API credentials are available.

Not for downloading, streaming or transcribing audio. This plugin never fetches
enclosure/audio, artwork or episode URLs; it returns them as metadata so another
tool (e.g. `audio-pro`) can work with them explicitly.

## Tools and CLI

```
eva podcast status [--json]
eva podcast search QUERY [--limit N] [--json]
eva podcast episodes FEED_URL [--limit N] [--json]
eva podcast episodes --id PODCAST_ID [--limit N] [--json]
eva podcast trending [--limit N] [--json]
```

- `podcast_status()` — no network. Reports `itunes_keyless: true`,
  `podcast_index_configured`, each provider's endpoints/notes,
  `credential_source` (`settings`, `env`, `mixed`, `partial` or `none`; never the
  values), limits and attribution. `settings` includes timeouts/defaults only.
- `podcast_search(query, limit?)` — queries
  `GET https://itunes.apple.com/search?media=podcast&entity=podcast&term=&limit=`
  (`limit` 1–25, default `default_search_limit`). If Podcast Index key + secret
  are configured, also queries `GET /api/1.0/search/byterm?q=&max=` and merges,
  deduping by canonical feed URL. Returns `{ok, query, limit, count, results,
  providers, attribution, terms_urls, notes}`; each result is `{id, title,
  artist, feed_url, artwork, genres, episode_count, source}` where `source` is
  `apple`, `podcastindex` or `apple+podcastindex`. Missing Podcast Index
  credentials add a clear note, not an error; a Podcast Index failure keeps
  Apple results. If Apple fails and Podcast Index is configured, Podcast Index
  results are returned with a note.
- `podcast_episodes(feed_url? | podcast_id?, limit?)` — pass exactly one of
  `feed_url` (from search) or numeric Apple `podcast_id` (resolved with
  `GET https://itunes.apple.com/lookup?id=&entity=podcast`). Fetches the RSS
  feed and parses it with `xml.etree.ElementTree`; `limit` 1–25, default
  `default_episodes_limit`. Returns `{ok, feed_url, podcast_title, count, limit,
  total_items, skipped_items, episodes, resolved_via, attribution, notes}`. Each
  episode is `{title, published, duration_seconds, episode_url, audio_url,
  description_short}` sorted newest-first by parseable `pubDate` (undated items
  last in feed order). `published` is UTC ISO 8601 or null; `duration_seconds`
  accepts `itunes:duration` as seconds, `MM:SS` or `HH:MM:SS`; `episode_url` is
  the item link and `audio_url` the enclosure URL (http/https only);
  `description_short` is tag-stripped plain text truncated near 240 chars.
- `podcast_trending(limit?)` — `GET /api/1.0/podcasts/trending?max=` with
  Podcast Index auth. Returns `{ok, source, limit, count, results, attribution,
  terms_url, notes}` where each result has the search keys plus `trend_score`.
  Without both credentials returns `ToolError` reason `missing_key` with setup
  guidance; search/episodes still work without keys.

Tools return `hermes_sdk.ToolError` (never raise) with `details.reason`:
`invalid_query`, `invalid_url`, `invalid_id`, `invalid_arguments`, `missing_key`,
`auth`, `not_found`, `no_feed`, `http`, `network`, `too_large`,
`bad_upstream_response`, `unsupported_feed` or `error` (HTTP errors also carry
`details.status`). CLI failures print `✗ …` and exit 1; `--json` emits the same
payloads the tools return.

## Settings and Keys

- `request_timeout_seconds` (int, 15, 1–120); `default_search_limit`,
  `default_episodes_limit`, `default_trending_limit` (10, 1–25).
- Apple iTunes Search needs **no key**.
- Podcast Index is optional and needs both key and secret:
  `podcast_index_api_key` + `podcast_index_api_secret` settings, or
  `PODCASTINDEX_API_KEY` + `PODCASTINDEX_API_SECRET` environment variables (a
  non-empty setting wins). Register at &lt;https://api.podcastindex.org/>.
- Never ask the user to paste a key/secret into chat and never echo one. Check
  `podcast_status()` (or `eva podcast status --json`) for `credential_source`
  and `podcast_index_configured`; status, errors and results never include the
  credential values.
- Podcast Index requests send `User-Agent`, `X-Auth-Key`,
  `X-Auth-Date` (UTC epoch seconds, int) and
  `Authorization = sha1(api_key + api_secret + date)` (lowercase hex) only to
  `api.podcastindex.org`.

## Feed and SSRF Safety

- Feed URLs normally come from Apple/Podcast Index results, but `feed_url` is
  accepted directly from the caller, so validate before fetching: absolute
  `http://` or `https://` with a hostname, no `user:pass@` credentials, no
  whitespace/control characters, max 2048 chars. `file:`, `ftp:`, `javascript:`,
  protocol-relative, relative and hostless URLs are rejected (`invalid_url`)
  before any request.
- Every request uses stdlib `urllib` with a descriptive
  `User-Agent: EvaPodcastScout/0.1 (+https://github.com/AkitaLabsInc/eva-market)`,
  `request_timeout_seconds`, and a 4 MiB body cap (`MAX_BODY_BYTES` for JSON,
  `MAX_FEED_BYTES` for RSS). Oversized responses return `too_large`.
- RSS is parsed with `xml.etree.ElementTree.fromstring`; only `<rss><channel>`
  RSS 2.0 is accepted (Atom returns `unsupported_feed`, malformed XML/HTML
  returns `bad_upstream_response`). Nothing from the feed is executed or
  resolved, and enclosure/audio/link URLs are filtered to http/https metadata.
- Never fetch audio, artwork, episode or enclosure URLs from this plugin.
- Private/restricted/deleted feeds are reported honestly: HTTP 401/403 →
  `http` ("not public"), 404 → `not_found`, other HTTP → `http` with status.

## Verified Endpoints and Caveats (2027-01-02)

- **Apple iTunes Search**: `GET https://itunes.apple.com/search?media=podcast&entity=podcast`
  returned HTTP 200 (`text/javascript`) with `wrapperType: track`, `kind:
  podcast`, `collectionId`, `feedUrl`, artwork URLs, `genres` and `trackCount`.
  `entity=podcastEpisode` **search and lookup also answered HTTP 200 with episode
  rows on 2027-01-02** (`wrapperType: podcastEpisode`, `kind: podcast-episode`,
  `episodeUrl`, `trackTimeMillis`, `feedUrl`), but Apple has not always supported
  episode search, so `podcast_episodes` deliberately parses RSS instead.
  `GET /lookup?id=ID&entity=podcast` resolves the podcast row and `feedUrl`.
- **RSS feeds**: live feeds were 1.6 MB and 3.5 MB (under the 4 MiB cap), served
  `application/rss+xml`, used `itunes:duration` as integer seconds and
  `HH:MM:SS`, RFC 2822 `pubDate`, enclosure URLs and HTML in descriptions —
  hence HTML stripping, tolerant duration/date parsing and the size cap.
- **Podcast Index**: OpenAPI spec version 1.12.1 (fetched 2027-01-02 from
  &lt;https://podcastindex-org.github.io/docs-api/pi_api.json>) documents base
  `https://api.podcastindex.org/api/1.0`, endpoints `/search/byterm` (q, max),
  `/podcasts/trending` (max, ...), `/episodes/bypodcastguid` (guid, max) and
  `/episodes/byid` (id), plus the auth headers above (3-minute timestamp
  window). Live unauthenticated probes returned HTTP 403 for vague/fake
  User-Agents and HTTP 401 (`Authorization header value either not set or
  blank`) for the descriptive one. **Authenticated 200 responses were not
  live-probed without credentials**; normalization follows the OpenAPI schema
  and tolerates missing fields.
- Terms of Service v2.0 (effective 2026-10-04): free for lawful use including
  commercial; no re-exposing/proxying the API as a public service; no bulk
  scraping; keep credentials confidential; identifying User-Agent required and
  browser impersonation prohibited. Attribution: Podcast Index
  (&lt;https://podcastindex.org>).
- Apple Search API terms (&lt;https://performance-partners.apple.com/search-api>):
  metadata/artwork are promotional Store content; attribute Apple Podcasts, keep
  official store links proximate, do not use artwork/previews as generic stock
  or independent entertainment, and do not bulk-cache. Attribution: Apple
  Podcasts Search API (iTunes Search API).
- Directory metadata can be stale or incomplete; episode counts/durations are
  publisher-supplied; feeds may change, expire or be private. `podcast_index`
  is optional — never imply trending is unavailable-by-bug when keys are absent.

## Verify

1. `eva podcast status --json` (or `podcast_status`): expect `itunes_keyless:
   true`, `keyless: true`, limits `*_limit_max: 25`; `podcast_index_configured`
   matches whether both Podcast Index values are set (source `settings`/`env`/
   `mixed`), and no secret values appear in output.
2. `eva podcast search "history" --limit 3 --json` (or `podcast_search`): expect
   normalized results with `https://...` `feed_url` and `source: "apple"` (plus
   `"apple+podcastindex"`/`"podcastindex"` rows only when keys are configured).
3. `eva podcast episodes <feed_url> --limit 3 --json` (or `podcast_episodes`):
   expect `podcast_title`, `count <= 3`, newest-first episodes with nulls where
   the feed omits fields; confirm the command did not contact the audio host.
   Try `--id <apple id>` to verify lookup resolution.
4. Without Podcast Index credentials, `podcast_trending` must return
   `missing_key` (CLI exit 1 with `✗` and settings/env guidance). With both
   configured, `limit` is capped at 25 and results include `trend_score`.
5. Offline regression suite (from `/srv/eva-agent`):
   `timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/podcast-scout/tests -q`.
   It uses an injected fake fetcher and monkeypatched `urlopen`; no network or
   keys are needed.
