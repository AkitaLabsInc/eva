---
title: "Carib Open Data Ops — Search Caribbean open-data portals with provenance"
sidebar_label: "Carib Open Data Ops"
description: "Search Caribbean open-data portals with provenance"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Carib Open Data Ops

Search Caribbean open-data portals with provenance.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/carib-open-data-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Open Data`, `Caribbean`, `Datasets`, `Research`, `Provenance` |
| Related skills | [`fact-check`](../../bundled/research/research-fact-check.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Carib Open Data Ops

Search Caribbean government open-data portals through the `carib-open-data` plugin
(toolset `carib-open-data`, CLI `eva carib …`). Every result carries its portal id so
the answer can cite where a dataset came from. Portals without a confirmed public API are
honestly link-only: you get a search link, not invented results.

## When to Use

- "Find datasets about water quality / census / tourism in Jamaica or Barbados."
- "What does Trinidad and Tobago's open-data portal have on X?" (link-only by default)
- "Where can I download data on X from a CARICOM country?"
- Before promising a dataset exists: search first, then fetch detail for the resource list.

## Tools

| Need | Tool | Notes |
|---|---|---|
| Registry / adapter status | `carib_status` | No network; shows verified flags and settings |
| Portal list with notes | `carib_portals` (`include_disabled`) | Includes verification notes per portal |
| Search one or all portals | `carib_search` (`query`, `portal?`, `limit`) | Normalized results + `portal_links` + `errors` |
| Dataset detail / files | `carib_dataset` (`portal`, `id`) | CKAN, DKAN, Drupal JSON:API, ArcGIS Hub; link-only errors |

CLI: `eva carib status|portals|search|dataset` (all support `--json`; `search` takes
`<query> [--portal ID] [--limit N]`, `dataset` takes `<portal> <id>`).

## Portal Status (probed 2027-01-02)

| Id | Portal | Adapter | Live status |
|---|---|---|---|
| `jm` | data.gov.jm | `dkan` | Verified: `/api/1/search?fulltext=...` and metastore dataset item endpoints returned 200. |
| `bb` | geoportal-bds-lsdept.hub.arcgis.com | `arcgis` | Verified: Hub Search API v1 (`/api/search/v1/collections/dataset/items`) and DCAT-US feed returned 200 (10 datasets). |
| `tt` | data.gov.tt | `link_only` | Standard CKAN path returned 404; Next.js frontend. Overridable to `ckan` if a public API is confirmed. |
| `bs` | bahamasopendata.com | `link_only` | `/export` redirects home; no API found. |
| `caricom` | statistics.caricom.org | `link_only` | Directory page; no confirmed API. |

`drupal_jsonapi` is implemented best-effort for `/jsonapi/node/{bundle}` and is not
live-verified. Do not claim a portal is searchable when `carib_status` marks it link-only.

## Settings

- `portals_json` — per-portal overrides, e.g. `{"tt":{"adapter":"ckan","api_base":"https://data.gov.tt"}}`.
- `allowed_hosts` — extra hostnames allowed for overridden `api_base` values (HTTPS only).
- `timeout_seconds` — per-request timeout, default 20 (max 60).

## Procedure

1. **Check the registry** with `carib_status` when the question names a country you have
   not queried this session; note which portals are searchable and which are link-only.
2. **Search** with `carib_search(query, portal?, limit?)`. Read `count`, `portals_searched`,
   `results`, `portal_links` and `errors`. If `errors` is non-empty, say which portal
   failed rather than treating it as "no data".
3. **Normalize the answer**: each result is `{portal, id, title, url, formats, updated,
   licence, description}` (plus publisher/tags where available). Cite the portal id, title
   and URL. Never merge two portals' counts into one total without saying so.
4. **Get detail** with `carib_dataset(portal, id)` before naming download formats or
   files. Resources come from the portal's own metadata; open the landing URL to verify.
5. **Link-only portals**: give the `portal_links` URL and say the portal has no confirmed
   search API through this plugin. Do not fabricate datasets for it.
6. **Check the licence** passed in `licence` before telling the user data is free to
   reuse; some portals publish custom or restrictive terms (Barbados Geoportal datasets
   often carry Government of Barbados copyright terms).

## Licences and Attribution

- Datasets remain under each portal's and publisher's licence; `licence` is passed
  through as published (DKAN `license`, CKAN `license_title`/`license_id`, ArcGIS
  `license`/`licenseInfo`).
- Cite the portal name, dataset title and landing URL; include the licence field when it
  is present. Do not assume an open licence when the field is empty.

## Rate Limits and Caching

- Responses are fetched live; no cache or background polling. Search fans out to every
  searchable portal, so prefer `portal: "jm"` / `"bb"` when you know the country.
- Keep `limit` small (10 or less) and avoid repeated identical searches in one turn.
- Per-request timeout and a 6 MB body cap protect the host; redirects are refused.
- If a portal returns HTTP 429, wait before retrying and tell the user the source is
  rate-limiting; do not hammer it.

## Verification

- The answer names the portal id (or portal name) and URL for every dataset claim.
- Link-only portals are described as link-only, never as searched.
- `errors` from `carib_search` are disclosed; an empty result with portal errors is not
  reported as "no datasets exist".
- No tool argument is used as a URL; only allowlisted registry bases are contacted.
