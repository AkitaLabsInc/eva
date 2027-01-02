---
title: "Art Desk Ops — Museum collection discovery via Met, AIC and Cleveland APIs"
sidebar_label: "Art Desk Ops"
description: "Museum collection discovery via Met, AIC and Cleveland APIs"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Art Desk Ops

Museum collection discovery via Met, AIC and Cleveland APIs.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/creative/art-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `art`, `museums`, `met`, `aic`, `cleveland`, `open-access`, `collections` |
| Related skills | [`wiki-desk-ops`](../../bundled/research/research-wiki-desk-ops.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Art Desk Ops

Search museum collections and fetch normalized artwork details through the `art-desk`
plugin (toolset `art-desk`: `art_status`, `art_search`, `art_detail`; CLI
`eva art status|search|detail`). Three keyless open-access sources:

- **Met** — The Metropolitan Museum of Art Collection API (`met`)
- **AIC** — Art Institute of Chicago Artworks API (`aic`)
- **Cleveland** — Cleveland Museum of Art Open Access API (`cleveland`)

The plugin returns metadata and **image URLs only** — it never downloads images, checks
copyright beyond the source's own flag, or stores anything.

## When to Use

- The user wants artworks by artist, motif, period or collection topic (e.g. "Monet
  paintings", "Japanese armor", "blue landscapes").
- The user wants an artwork's title, artist, date, medium, department, classification,
  credit line, dimensions, public-domain status, image URL or museum object page.
- The user wants to compare what the Met, AIC and Cleveland hold for a query.
- The user asks what sources, limits, licensing flags or endpoints the art desk uses.

Do not use for auction results or art-market prices, downloading/editing images, ticketing
or visiting hours (use `event-scout-ops` / `maps`), or deep art-history scholarship (use
`wiki-desk-ops` or `deep-read`). Open-access status is **per object** — never treat a
source as blanket-CC0.

## Tools and CLI

| Need | Tool | Arguments |
| --- | --- | --- |
| Sources, limits, licensing notes | `art_status` | none (no network) |
| Search one or all museums | `art_search` | `query` (1-200 chars, required), `source` = `met`\|`aic`\|`cleveland`\|`all` (default `all`), `limit` 1-25 (default 10) |
| One artwork's details | `art_detail` | `source` = `met`\|`aic`\|`cleveland`, `id` (numeric string from `art_search`) |

`art_search` returns `{ok, plugin, query, source, limit, count, partial, results, sources,
errors, notes, attribution, fetched_at}`. Each result:

```
{source, id, title, artist, date, medium, department, classification,
 public_domain, image_url, object_url}
```

- `id` is always a string (Met `objectID`, AIC `id`, Cleveland `id`).
- `limit` caps **total** results. With `source=all`, sources are queried in order
  `met`, `aic`, `cleveland` and merged round-robin (so one source does not dominate), then
  trimmed to `limit`.
- **Met returns IDs only.** `art_search` fetches `/v1/objects/{objectID}` for at most the
  **top 8** Met hits per call (bounded); the rest are noted in `notes`, and the source meta
  shows `ids_returned`, `returned`, `skipped`, `capped`. `partial` is true when a source
  failed, a Met detail 404 was skipped, or Met's cap applied.
- A source failure (e.g. AIC HTTP 403) is recorded in `errors` / `sources.<name>` and the
  other sources' results are still returned with `partial: true`. If **every** requested
  source fails, the tool returns a `ToolError` (`reason: all_sources_failed` for
  multi-source calls; a single-source call surfaces that source's own reason and status).
- Met detail 404s are skipped with a note; other Met detail errors appear in `errors`.
- `art_detail` returns the normalized fields plus `credit_line`, `dimensions`,
  `classification`, `accession_number`, `license_note`, `image_url`, `object_url`; Met adds
  `artist_bio` and `image_url_full`; Cleveland adds `creators` and `share_license_status`;
  AIC adds `artist_display`, `main_reference_number`, `place_of_origin`.
- Errors are `hermes_sdk.ToolError` values (never raised) with `details.reason` in
  `invalid_query`, `invalid_limit`, `invalid_source`, `invalid_id`, `not_found`,
  `http_error`, `rate_limited`, `network_error`, `response_too_large`,
  `invalid_response`, `invalid_url`, `all_sources_failed` or `internal_error`.

CLI (add `--json` for machine-readable output; errors print `✗ …` and exit 1):

```bash
eva art status
eva art search "Claude Monet" --source met --limit 5
eva art search "Japanese armor" --source all --limit 10
eva art detail met 437980
eva art detail cleveland 135382
```

The CLI root `art` was checked statically on 2027-01-02 against Eva's built-in commands and
eva-market plugin CLI roots and does not conflict; no `eva art-desk` fallback alias is
needed.

## Sources and Live Verification (2027-01-02)

- **Met:** live `/public/collection/v1.1/search?q=Monet&hasImages=true&offset=0&limit=3`
  returned HTTP 200 `{total, objectIDs}`; `/v1/objects/437980` (Van Gogh, *Cypresses*)
  returned HTTP 200 with `isPublicDomain`, `primaryImageSmall`, `objectURL`, `creditLine`,
  `dimensions`, `classification`, `department`; a missing object returned HTTP 404
  `{"message": "ObjectID not found"}`.
  **Important:** the legacy `/public/collection/v1/search` was retired on 2026-10-01 and
  returns **HTTP 410** (with `replacement: /public/collection/v1.1/search`). The plugin
  uses v1.1 only (paginated with `offset` and `limit`, max 500 per request).
- **AIC:** documented endpoints are `/api/v1/artworks/search?q=&limit=&page=&fields=...`
  and `/api/v1/artworks/{id}?fields=...`; image URLs are built from
  `config.iiif_url + "/" + image_id + "/full/400,/0/default.jpg"` (default
  `https://www.artic.edu/iiif/2`) and object URLs from `{website_url}/artworks/{id}`
  (default `https://www.artic.edu`).
  **Live caveat:** on 2027-01-02 every request to `api.artic.edu` and `www.artic.edu` from
  this host returned **HTTP 403 Cloudflare "Just a moment..." bot challenges**, including
  from a real browser. The `fields` parameter and `config.iiif_url` shape follow the
  documented AIC API v1 schema but were **not live-confirmed**. Expect `aic` in `errors`
  with `partial: true` on `source=all`; do not invent AIC results — report the block and
  rely on Met/Cleveland.
- **Cleveland:** live search `?q=Monet&limit=2&has_image=1` returned HTTP 200
  `{info: {total, parameters}, data: [...]}`; detail `/api/artworks/135382` returned HTTP
  200 `{data: {...}}` with `share_license_status: "CC0"`, `images.web.url`, `url`,
  `creators[].description`, `technique`, `department`, `type`, `creditline`,
  `measurements`; a missing id returned HTTP 404 `{"detail": "Artwork not found"}`.
  Search returns full records (heavier payload).

Production code uses the Python standard library only (`urllib`): HTTPS GETs with a
descriptive `User-Agent` (`Eva Art Desk/0.1 ... contact@example.invalid`), a per-request
timeout (default 15 s, clamp 5-60 via `request_timeout_seconds`), a 4 MiB response cap,
no keys, no telemetry, no subprocesses, no disk writes and no image downloads.

## Attribution and Licensing

- **Always cite `object_url`** whenever presenting an artwork; image URLs are references
  only and must not be treated as downloaded assets.
- **Open access varies per object — check the object page before reuse:**
  - **Met:** `isPublicDomain=true` is Met Open Access (CC0); `false` means rights may be
    held by others.
  - **AIC:** `is_public_domain=true` is public domain (AIC publishes those images under
    CC0); otherwise check the object page.
  - **Cleveland:** `share_license_status=CC0` is Open Access; any other value (e.g.
    `Copyrighted`) is not.
- `art_detail` carries a human-readable `license_note` derived from those flags, and
  `public_domain` is `true`/`false`/`null` (unknown). Blanket claims like "all museum
  images are free" are wrong.
- Museum metadata is community/curator-maintained and can change; confirm credit lines,
  dates and dimensions on the object page for scholarly or commercial use.

## Workflow

1. If unsure of limits, timeout or licensing language, call `art_status` (no network).
2. Run `art_search` with a focused query. Prefer `source=met` / `source=cleveland` for
   single-museum questions; use `source=all` for breadth and inspect `partial`, `errors`
   and `notes` before presenting results. Remember Met yields at most 8 enriched hits per
   call.
3. Pick a result's `source` + `id` and call `art_detail` for credit line, dimensions,
   classification and `license_note`.
4. Present title, artist, date, medium, department, `object_url` (and `image_url` if the
   user wants a visual reference), plus public-domain/licence caveat.
5. If AIC returns HTTP 403 Cloudflare, say so plainly and use Met/Cleveland results; never
   fabricate AIC records. If Met returns 410, the plugin would surface it as an error —
   confirm it is still using `/v1.1/search`.

## Verify

Offline test suite (fake fetcher + monkeypatched `urlopen`):

```bash
cd /srv/eva-agent
timeout 300 uv run --with pytest --no-project python -m pytest \
  /srv/eva-market/plugins/art-desk/tests -q
```

Runtime checks:
- `eva art status --json` reports the three sources, `met_detail_fetch_cap: 8`,
  `timeout_seconds: 15`, `verified_on: "2027-01-02"` and licensing notes without network.
- Live spot-checks on 2027-01-02: Met v1.1 search (`q=Monet&hasImages=true`) HTTP 200,
  legacy Met v1 search HTTP 410 (retired 2026-10-01), Met object `437980` HTTP 200 and
  missing object HTTP 404; Cleveland search/detail HTTP 200 and missing id HTTP 404; AIC
  search, detail and website HTTP 403 Cloudflare challenge from this host (real browser
  included), so AIC shapes are documentation-based, not live-confirmed.
- Plugin smoke run on 2027-01-02: `art_search` `met`/`cleveland` returned normalized
  objects; `all` returned `partial: true` with `aic` in `errors` and Met/Cleveland results;
  `art_detail` for Met `437980` and Cleveland `135382` returned full details with license
  notes; AIC detail returned a `ToolError` (HTTP 403).
