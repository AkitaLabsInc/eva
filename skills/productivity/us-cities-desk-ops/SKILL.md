---
name: us-cities-desk-ops
description: "30 major US cities in one assistant: status, city hall info, news, recreation, permits, open data and read-only 311 lookup."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [us, municipalities, nyc, chicago, open-data, socrata, permits, 311]
    category: productivity
    related_skills: [us-transit-desk-ops, canada-cities-desk-ops, permits-desk-ops, morning-brief]
---

# US Cities Desk Ops

Thirty US municipalities through the `us-cities-desk` plugin (toolset
`us-cities`): new-york, los-angeles, chicago, houston, phoenix,
philadelphia, san-antonio, san-diego, dallas, austin, san-francisco,
seattle, denver, washington-dc, boston, atlanta, miami, minneapolis,
detroit, portland, las-vegas, nashville, baltimore, milwaukee,
albuquerque, charlotte, columbus, indianapolis, san-jose, jacksonville.
Live info/news, recreation + permit deep links with live datasets,
unified open-data search, read-only 311 lookup. **Never submits
requests or logs into account portals.**

## Tools and CLI

| Need | Tool | CLI |
|---|---|---|
| Reachability + portals | `us_status` | `eva us-cities status [--json]` |
| City hall contact | `city_info(city)` | `eva us-cities info CITY [--json]` |
| City news | `city_news(city, limit?)` | `eva us-cities news CITY [--json]` |
| Recreation portals | `city_recreation(city)` | `eva us-cities recreation CITY [--json]` |
| Permits + datasets | `city_permits(city, query?)` | `eva us-cities permits CITY [--json]` |
| Open data search | `city_opendata(city, query)` | `eva us-cities opendata CITY QUERY [--json]` |
| 311 lookup (read-only) | `city_311(city, id/query)` | `eva us-cities three11 CITY [--id ID \| --query TEXT] [--json]` |
| All-city digest | `us_digest(limit?)` | `eva us-cities digest [--json]` |

**CLI spelling:** the 311 subcommand is `three11` (the SDK rejects
all-numeric CLI words — proven, documented in the plugin). The tool is
`city_311`.

## Portals (verified 2027-01-02)

- **Socrata (8):** New York, Los Angeles, Chicago, Dallas, Austin,
  San Francisco, Seattle, Miami — uniform catalog search per domain
- **CKAN (5):** Houston, San Antonio, Boston, Milwaukee, San Jose
- **ArcGIS Hub (15):** Phoenix, Philadelphia, San Diego, Denver, DC,
  Atlanta, Minneapolis, Detroit, Portland, Las Vegas, Nashville,
  Baltimore, Charlotte, Columbus, Indianapolis
- **None (2):** Albuquerque (directory page), Jacksonville (ArcGIS
  REST maps only) — deep links only, labelled
- **Permits records verified:** Chicago `ydr8-5enu`, Austin
  `3syk-w9eu`, Seattle `76t5-zqzr` (no date field — no `$order`)

## 311 modes (read-only)

- **SF:** Open311 keyless read side + Socrata `vw6y-z8j6` fallback
- **NYC:** Socrata 311 dataset `erm2-nwe9`
- **Chicago / Boston:** Open311 (answers keyless at probe; set
  `open311_api_key` for quota — https-only, never sent over http,
  never echoed) + Socrata/CKAN dataset fallback
- Others: `unavailable` with deep link — say so, don't invent status

## Procedure

1. `us_status` for the matrix (homepage reachability ≠ API health —
   16/30 homepages reachable at verification, 28/30 APIs searchable;
   many city sites bot-wall probes, e.g. NYC Akamai 403).
2. Info/news parsed live; nulls stay null. Recreation = portal links.
3. Permits: live dataset records first (bounded), portal deep link for
   filing. (Deep NYC/Chicago permit search lives in permits-desk.)
4. 311: id lookup exact; text query is a bounded recent-window search —
   quote status + dates from the result.

## Caveats

- `socrata_app_token` setting raises Socrata quotas (header only).
- Miami's Socrata resource DNS was intermittent at verification.
- Live page: http://127.0.0.1:9140/us-cities (after webapps update).

## Verify

- `eva us-cities status --json` — summary counts by portal type.
- `eva us-cities three11 san-francisco --query graffiti --json` — live hits.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/us-cities-desk/tests -q`
