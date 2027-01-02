---
title: "Canada Cities Desk Ops"
sidebar_label: "Canada Cities Desk Ops"
description: "19 Canadian cities in one assistant: status, city hall info, news, recreation, permits and open data (Toronto to Yellowknife)"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Canada Cities Desk Ops

19 Canadian cities in one assistant: status, city hall info, news, recreation, permits and open data (Toronto to Yellowknife).

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/canada-cities-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `canada`, `municipalities`, `toronto`, `montreal`, `calgary`, `edmonton`, `vancouver`, `open-data`, `permits` |
| Related skills | [`canada-transit-desk-ops`](../../bundled/productivity/productivity-canada-transit-desk-ops.md), [`niagara-cities-desk-ops`](../../bundled/productivity/productivity-niagara-cities-desk-ops.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Canada Cities Desk Ops

Nineteen Canadian municipalities through the `canada-cities-desk` plugin
(toolset `canada-cities`): toronto, montreal, mississauga, calgary,
edmonton, quebec-city, yellowknife, whitehorse, brampton, caledon,
milton, regina, vancouver, victoria, kamloops, halton-hills
(Georgetown), london, sarnia, barrie. Live info/news, recreation and
permit deep links with live open datasets, unified open-data search.
**Read-only:** account portals are linked, never logged into.

## When to Use

- "City hall phone/hours for Calgary?" → `city_info`
- "Latest news from Barrie / Regina?" → `city_news` / `canada_digest`
- "Register for programs in Kamloops" → `city_recreation`
- "Search building permits in Edmonton/Toronto by address" → `city_permits`
- "Find open datasets in Vancouver" → `city_opendata`

## Tools and CLI

| Need | Tool | CLI |
|---|---|---|
| Reachability matrix | `canada_status` | `eva canada-cities status [--json]` |
| City hall contact | `city_info(city)` | `eva canada-cities info CITY [--json]` |
| City news | `city_news(city, limit?)` | `eva canada-cities news CITY [--json]` |
| Recreation + facilities | `city_recreation(city)` | `eva canada-cities recreation CITY [--json]` |
| Permits + datasets | `city_permits(city, query?)` | `eva canada-cities permits CITY [--json]` |
| Open data search | `city_opendata(city, query)` | `eva canada-cities opendata CITY QUERY [--json]` |
| All-city digest | `canada_digest(limit?)` | `eva canada-cities digest [--json]` |

Slugs accept forgiving aliases (accents normalized: `Québec`,
`Georgetown`, `toronto.ca`). Unknown city → clean error listing slugs.

## Portals by API type (verified 2027-01-02)

- **CKAN:** Toronto, Montréal, Regina
- **Socrata (SODA):** Calgary (permits `c2es-76ed`), Edmonton (permits
  `24uj-dj8v` daily, 311 `q7ua-agfg`) — bounded address `$where` works
- **Huwise ODS:** Vancouver (`issued-building-permits`; old CKAN 404s)
- **ArcGIS Hub:** Mississauga, Milton, Victoria, London, Barrie, Brampton
- **Special:** Kamloops via BC Transit open-data page; Whitehorse dated
  downloads directory
- **Directory/deep-link only:** Québec City, Yellowknife, Caledon,
  Halton Hills, Sarnia (no verifiable API — honest degradation)

## Procedure

1. Resolve the city slug (aliases accepted). Note `portal_type` from
   status — it tells you which search semantics apply.
2. **Info:** report only live-parsed fields; `null` = unavailable (some
   city sites are JS shells — Toronto contact fields honestly null).
3. **Permits:** prefer live datasets (Socrata records for Calgary/
   Edmonton by street/address; CKAN/Hub permit datasets elsewhere);
   deep-link the application portal for filing.
4. **Recreation:** portal URL + facility highlights only; residents
   register on the city portal.
5. **Digest:** relay per-city failures as labelled — 17/19 reachable
   was the verification baseline, sites fluctuate (bot walls happen).

## Caveats

- Optional `socrata_app_token` setting (header only, never echoed)
  raises Socrata rate limits; without it queries still work, throttled.
- Vancouver's main site 403s bot walls at times; its open-data ODS API
  is the reliable path. London's homepage similarly fluctuates while
  its hub API answers.
- Live page: http://127.0.0.1:9140/canada-cities (Eva webapps server).

## Verify

- `eva canada-cities status --json` — 19 entries with portal types.
- `eva canada-cities permits edmonton --json` — live permit dataset hits.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/canada-cities-desk/tests -q`
