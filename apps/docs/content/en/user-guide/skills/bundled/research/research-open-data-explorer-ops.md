---
title: "Open Data Explorer Ops — Search public open-data portals for datasets"
sidebar_label: "Open Data Explorer Ops"
description: "Search public open-data portals for datasets"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Open Data Explorer Ops

Search public open-data portals for datasets.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/open-data-explorer-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `open-data`, `datasets`, `ckan`, `socrata`, `arcgis`, `data-gov`, `research` |
| Related skills | [`deep-read`](../../bundled/research/research-deep-read.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`maps-dispatch-ops`](../../bundled/productivity/productivity-maps-dispatch-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Open Data Explorer Ops

Discover public datasets across configured open-data portals with the
`open-data-explorer` plugin (toolset `open-data-explorer`: `odx_status`, `odx_search`,
`odx_dataset`; CLI `eva open-data status|search|dataset`). Results always carry
provenance (portal, dataset URL, formats, licence) so you can cite the source honestly.

## When to Use

- "Where can I find open data on water quality / transit / housing in Canada / Toronto
  / Ontario / the EU / the UK / the US?"
- You need the landing page, available formats and licence of a dataset before
  downloading or citing it.
- You want to search several portals (or one specific configured portal) and list
  candidates with their source portal.
- Use `odx_dataset` only for CKAN portals when you need full metadata/resources.
- Not a bulk downloader: this is discovery/metadata only.

## Prerequisites

- Plugin `open-data-explorer` installed and enabled. No key for CKAN/Socrata/ArcGIS
  portals; the default `data-gov` portal uses `DEMO_KEY` unless `datagov_api_key` or
  `DATA_GOV_API_KEY` is set.

### Built-in portals

| id | Platform | Portal URL |
|---|---|---|
| `open-canada` | CKAN | https://open.canada.ca/data |
| `data-gov-uk` | CKAN | https://data.gov.uk |
| `data-gov` | Data.gov v4 (`X-Api-Key`) | https://catalog.data.gov |
| `data-europa` | CKAN-compatible | https://data.europa.eu |
| `ontario` | CKAN | https://data.ontario.ca |
| `toronto` | CKAN | https://open.toronto.ca |

The `portals` plugin setting (JSON list) can override this list with https URLs or
portal objects (`id`, `name`, `url`, `platform`, `api_base`, `dataset_path`) to add
Socrata or ArcGIS Hub portals, e.g.
`[{"id":"socrata","url":"https://api.us.socrata.com","platform":"socrata"}]`. Only
configured https hosts are ever contacted; `api_base` lets a portal keep its public
`url` for provenance while using a different API host (as the built-in data.gov.uk,
data.europa.eu, Toronto and Data.gov entries do).

## Quick Reference

| Need | Tool | Arguments / Returns |
|---|---|---|
| List portals | `odx_status` | `{count, portals, allowlist_hosts, platforms_supported, settings}` |
| Search | `odx_search` | `query` (required), `portal` (optional), `limit` 1–50 (default 10) |
| CKAN metadata | `odx_dataset` | `portal` + `id` (CKAN only) |

`odx_search` returns `{ok, query, limit, count, truncated, sources, results, provider}`.
Each result: `{id, name, title, description, portal, portal_name, platform,
portal_url, url, formats, license, license_url, organization, tags,
metadata_modified}`. `sources` per portal: `{portal, name, platform, url, contributed,
fetched, total, error}`.

`odx_dataset` returns `{ok, id, name, title, description, description_truncated,
portal, portal_name, platform, portal_url, url, formats, license, license_id,
license_url, organization, metadata_created, metadata_modified, tags, resource_count,
resources, resources_truncated, provider}`; resources are capped at 100.

CLI: `eva open-data status [--json]`,
`eva open-data search QUERY [--portal PORTAL] [--limit N] [--json]`,
`eva open-data dataset PORTAL ID [--json]`.

## Procedure

1. **Check portals.** Call `odx_status` when you are unsure which portal ids exist or
   whether the user overrode `portals`. Default ids: `open-canada`, `data-gov-uk`,
   `data-gov`, `data-europa`, `ontario`, `toronto`.
2. **Search broadly first.** Call `odx_search(query=..., limit=10)` across all portals,
   or pass `portal="ontario"` (id, configured host, or exact configured URL) to narrow.
   Results are merged round-robin across portals and capped at `limit`.
3. **Read provenance.** For each candidate report `title`, `portal`, `url`, `formats`
   and `license` (plus `organization`). Do not claim a dataset exists without checking
   the returned `url`; `license: null` means the portal did not publish one — flag it
   as unknown rather than assuming it is open.
4. **Check partial failures.** If `sources[].error` is non-null, say which portal failed
   and that results from it are missing. If every portal fails the tool returns a
   `ToolError` with `all_sources_failed`; a single selected portal's error is returned
   directly (`not_found`, `http_error`, `network_error`, `rate_limited`, …).
5. **Get details (CKAN).** For a CKAN portal (e.g. `open-canada`, `ontario`, `toronto`,
   `data-gov-uk`, `data-europa`), call `odx_dataset(portal, id)` to list resources and
   download URLs before handing them to the user. For `data-gov`, Socrata or ArcGIS
   portals `odx_dataset` returns `unsupported_platform` — use `odx_search` results.
6. **Cite and respect terms.** Quote the portal and dataset URL; remind the user to
   check the dataset licence and portal terms before reuse or redistribution, and to
   attribute the publisher.

## Security, Privacy and Terms

- **Allowlist**: `portal` selectors are validated against configured base URLs/hosts;
  arbitrary URLs, `http://`, credentials and unknown hosts are refused
  (`portal_not_allowed`). Request URLs are built only from configured `api_base` plus
  fixed paths and urlencoded parameters; redirects are restricted to configured hosts.
- **Network**: read-only HTTPS GETs to configured portal hosts only, via stdlib
  `urllib` with timeout and body cap; no telemetry, subprocesses, background jobs or
  disk writes.
- **Keys**: only the Data.gov v4 endpoint uses a key (`datagov_api_key` /
  `DATA_GOV_API_KEY`, default `DEMO_KEY`), sent as `X-Api-Key` and redacted from errors;
  status shows only the key source.
- **Data**: metadata is as published by the portals and may be stale or incomplete.
  Always check each dataset's licence/terms; do not bulk-harvest (limit max 50, one
  page per portal per call).

## Pitfalls

- **Portal API drift**: default API bases are mapped to working endpoints at build
  time — `data.gov.uk` uses `ckan.publishing.service.gov.uk`, `data.europa.eu` uses
  `/api/hub/search/ckan`, Toronto uses `ckan0.cf.opendata.inter.prod-toronto.ca`, and
  `catalog.data.gov` is no longer CKAN (mapped to Data.gov Catalog API v4). If a portal
  changes again you will see an honest HTTP error; check `odx_status` for the URL in
  use and update the `portals` override or `api_base`.
- **ArcGIS Hub v3 is retired**: v3 `/api/v3/datasets` returns HTTP 410; the plugin
  falls back to Hub OGC Search (`/api/search/v1/collections/all/items`) automatically.
  Formats there come from the item type (e.g. `FEATURE SERVICE`), not file extensions.
- **Data.gov key**: v4 requires `X-Api-Key`; `DEMO_KEY` has low limits — set
  `DATA_GOV_API_KEY` for repeated use. HTTP 429 is reported as `rate_limited`.
- **Formats and licence can be sparse**: Socrata results often have no format list and
  non-CKAN portals may not expose a licence; report them as unknown.
- **CLI name**: it is `eva open-data`, with `--portal` validated against the allowlist.
- **Truncation**: check `truncated` on search; `total` is the portal's reported count
  when available.

## Verification

- `eva open-data status --json` lists the configured portals and `allowlist_hosts`.
- `eva open-data search "water quality" --portal open-canada --json` returns results
  with `portal: "open-canada"`, a `https://open.canada.ca/data/dataset/…` URL,
  `formats` and `license`.
- `eva open-data search "water" --portal https://evil.example` exits `1` with
  `portal_not_allowed`.
- `eva open-data dataset open-canada <id> --json` returns resources and licence fields.
- Offline tests:

  ```bash
  cd /srv/eva-agent
  timeout 300 uv run --with pytest --no-project python -m pytest \
    /srv/eva-market/plugins/open-data-explorer/tests -q
  ```
