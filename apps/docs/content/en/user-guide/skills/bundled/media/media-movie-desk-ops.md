---
title: "Movie Desk Ops — Movie/TV metadata, trending and ratings via TMDB + OMDb"
sidebar_label: "Movie Desk Ops"
description: "Movie/TV metadata, trending and ratings via TMDB + OMDb"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Movie Desk Ops

Movie/TV metadata, trending and ratings via TMDB + OMDb.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/movie-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `movies`, `tv`, `tmdb`, `omdb`, `ratings`, `trending`, `metadata`, `media` |
| Related skills | [`tv-guide-ops`](../../bundled/media/media-tv-guide-ops.md), [`event-scout-ops`](../../bundled/media/media-event-scout-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Movie Desk Ops

Look up movie and TV metadata from the TMDB v3 API and (optionally) OMDb ratings with the
`movie-desk` plugin (toolset `movie-desk`: `movie_status`, `movie_search`, `movie_detail`,
`movie_trending`, `movie_ratings`; CLI `eva movie status|search|detail|trending|ratings`).
The plugin returns metadata and artwork **URLs only** — it never downloads images, plays
video, checks streaming availability or stores personal data.

## When to Use

- The user asks about a movie or TV show: synopsis, genres, runtime, release/first-air date,
  status, cast, directors/creators, seasons, IMDb id or artwork URLs.
- The user wants to search by title (with an optional year) or look up a title by TMDB id.
- The user wants trending movies, TV shows or mixed trending titles for the day or week.
- The user wants ratings (IMDb score/votes, Rotten Tomatoes, Metacritic) for a movie or
  series from OMDb.
- The user asks whether TMDB/OMDb keys are configured or what limits/endpoints the plugin
  uses.

Do not use for streaming availability or where-to-watch, showtimes/ticket booking (use
`event-scout-ops` for live events), or broadcast TV listings (use `tv-guide-ops`). For
downloading or organizing media files use the relevant file/curation tools.

## Tools and CLI

- `movie_status` (no args, no network) — TMDB/OMDb key readiness and sources, endpoints,
  limits, timeout, attribution and terms notes. Returns `{ok, plugin, version, toolset,
  tools, tmdb_configured, tmdb_key_source, omdb_configured, omdb_key_source, providers,
  endpoints, settings, timeout_seconds, limits, attribution, omdb_attribution,
  terms_urls, notes}`. Key values are never returned.
- `movie_search` — args: `query` (required, ≤200 chars), `year?` (1870–2100), `media`
  (`movie` default | `tv`), `limit` (1–20, default 10). Calls TMDB `/search/movie` or
  `/search/tv`; `year` is sent as `year` for movies and `first_air_date_year` for TV.
  Returns `{ok, source, media_type, query, count, returned_by_api, total_results, skipped,
  results, fetched_at, attribution, terms_url, note}`. Each result is normalized to
  `{tmdb_id, media_type, title, original_title, year, overview_short, poster_url,
  vote_average, popularity}`; `poster_url` is an `image.tmdb.org` w500 URL. `limit` slices
  TMDB's first page of 20.
- `movie_detail` — args: `tmdb_id?` (positive int) or `query?` (resolves the first search
  match first), `media_type` (`movie` default | `tv`). Calls TMDB `/movie/{id}` or
  `/tv/{id}` with `append_to_response=credits,external_ids,recommendations`. Returns
  `{ok, source, media_type, tmdb_id, resolved_from_query, result, fetched_at, attribution,
  terms_url, note}`. Normalized `result`: `{tmdb_id, media_type, title, original_title,
  tagline, overview, genres, runtime, release_date|first_air_date, status, vote_average,
  vote_count, poster_url, backdrop_url, homepage, imdb_id, cast_top, directors|creators,
  seasons?}`. `cast_top` is up to five `{name, character}` entries; `seasons` (TV) lists
  `{season_number, name, episode_count, air_date, poster_url}`. Artwork is URLs only
  (poster w500, backdrop w780, season poster w342).
- `movie_trending` — args: `media` (`movie` default | `tv` | `all`), `window` (`day` |
  `week`, default `week`), `limit` (1–20, default 10). Calls TMDB
  `/trending/{media}/{window}`; items normalize as in `movie_search`. With `media=all`,
  TMDB person entries are skipped and counted in `skipped`.
- `movie_ratings` — args: `title?` or `imdb_id?` (at least one; `imdb_id` wins if both are
  given), `year?` for title lookups. Requires an OMDb key; without one it returns
  `ToolError` with `details.reason="missing_api_key"`. Calls OMDb with `plot=short` and
  returns `{ok, source, lookup_by, query, ratings, fetched_at, attribution, terms_url,
  note}`. Normalized `ratings`: `{title, year, rated, runtime, genres, director, actors,
  imdb_rating, imdb_votes, rotten_tomatoes, metacritic, plot, awards, imdb_id}`. `year` is
  an int for plain years and a string for ranges like `"2010–2015"`; `genres` and `actors`
  are lists; `rotten_tomatoes` is an integer percentage and `metacritic` an integer 0–100;
  OMDb `"N/A"` becomes `null`/`[]`.

All tools return `hermes_sdk.ToolError` (never raise) with `details.reason` in
`missing_api_key`, `invalid_arguments`, `not_found`, `http`, `network`, `too_large`,
`bad_upstream_response` or `error` (`http` errors also carry `details.status`). CLI
equivalents (add `--json` for machine-readable output; errors print `✗ …` and exit 1):

```bash
eva movie status
eva movie search "Inception" --year 2010 --media movie --limit 5
eva movie detail 27205 --media movie
eva movie detail --query "Breaking Bad" --media tv
eva movie trending --media all --window day --limit 10
eva movie ratings --title "Inception" --year 2010
eva movie ratings --imdb-id tt1375666
```

The CLI root `movie` was checked statically on 2027-01-02 against Eva's built-in commands
and eva-market plugin CLI roots and does not conflict; no `eva movie-desk` fallback alias
is needed.

## Keys and Settings

- `tmdb_api_key` (secret) or `TMDB_API_KEY` env var — required for `movie_search`,
  `movie_detail` and `movie_trending` (free key: &lt;https://www.themoviedb.org/settings/api>).
- `omdb_api_key` (secret) or `OMDB_API_KEY` env var — required only for `movie_ratings`
  (key: &lt;https://www.omdbapi.com/apikey.aspx>).
- A non-empty plugin setting takes precedence over the environment variable. Prefer
  keeping secrets in the profile `.env` as `TMDB_API_KEY` / `OMDB_API_KEY`; never echo key
  values back in chat, logs or command output. When a key is missing, tell the user which
  setting or env var to set instead of guessing data.
- `request_timeout_seconds` — per-request HTTPS timeout (1–120, default 15).

## Attribution and Terms

- **TMDB:** every TMDB response carries `attribution` = "This product uses the TMDB API but
  is not endorsed or certified by TMDB." Show that notice wherever TMDB data is presented.
  TMDB's FAQ also asks apps to use the TMDB logo in an About/Credits section and link to
  &lt;https://www.themoviedb.org/>. The TMDB API Terms of Use
  (&lt;https://www.themoviedb.org/documentation/api/terms-of-use>) condition access on
  attribution, prohibit excessive bandwidth use, and forbid caching TMDB content for more
  than six months. This plugin keeps no cache; each call fetches live. TMDB metadata is
  community-maintained and can be incomplete or change (including artwork URLs).
- **OMDb:** ratings data comes from OMDb (&lt;https://www.omdbapi.com/>), whose content is
  contributed and maintained by its users. IMDb, Rotten Tomatoes and Metacritic values are
  third-party and may be stale; confirm on the source sites. Do not imply endorsement by
  OMDb, IMDb, Rotten Tomatoes or Metacritic. OMDb terms are published at
  &lt;https://www.omdbapi.com/>.

## Privacy

- The plugin stores no personal data, files, cache, cookies or database. Each TMDB request
  sends only the search filters or TMDB id you supply plus the `api_key` query parameter
  over HTTPS to `api.themoviedb.org`; each OMDb request sends only the title/id/year filter
  plus `apikey` to `www.omdbapi.com`.
- Keys are never logged or echoed and are redacted from error messages; responses and
  status output never include key values. No telemetry, subprocesses or extra dependencies;
  production uses only the Python standard library (`urllib`, `urlencode`, timeouts).
- Artwork is returned as `image.tmdb.org` URLs only; the plugin never downloads images.
- TMDB responses default to English (`en-US`); no language parameter is exposed.

## Workflow

1. If a call fails with `missing_api_key` or key state matters, run `movie_status` first to
   see which key is configured and where it came from (`settings` or `env`).
2. Use `movie_search` to find a `tmdb_id` and its `media_type`; pass both to `movie_detail`.
   Use `movie_detail` with `query` only when the id is unknown (extra search request).
3. For mixed trending, use `movie_trending` with `media="all"`; remember people are
   filtered out. For movies or TV only, pass `media="movie"` or `"tv"`.
4. Use `movie_ratings` only when the user wants scores; OMDb ratings are optional and may
   lag behind current data.
5. Present the TMDB attribution notice when showing TMDB metadata, and do not describe
   metadata as current availability.

## Verify

Offline test suite (fake fetcher + monkeypatched `urlopen`, temporary data dir):

```bash
cd /srv/eva-agent
timeout 300 uv run --with pytest --no-project python -m pytest \
  /srv/eva-market/plugins/movie-desk/tests -q
```

Runtime checks:
- `movie_status` (or `eva movie status --json`) reports `tmdb_configured` and
  `omdb_configured`, endpoints, `timeout_seconds`, limits and attribution without network.
- Endpoint spot-checks (2027-01-02): TMDB
  `GET https://api.themoviedb.org/3/search/movie?query=Inception` without a key, empty key
  or invalid key returned HTTP 401 (`status_code: 7`, Invalid API key);
  `/trending/movie/week` and `/movie/550?append_to_response=credits,external_ids,recommendations`
  likewise returned 401. OMDb `GET https://www.omdbapi.com/?t=Inception&plot=short`
  without a key returned HTTP 401 (`{"Response":"False","Error":"No API key provided."}`).
  Authenticated HTTP 200 responses were not live-probed without keys — treat documented
  field shapes as schema-based, not live-confirmed.
