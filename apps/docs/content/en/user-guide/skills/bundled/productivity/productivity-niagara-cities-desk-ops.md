---
title: "Niagara Cities Desk Ops"
sidebar_label: "Niagara Cities Desk Ops"
description: "All 12 Niagara municipalities in one assistant: city hall info, news, recreation, permits and open data per city"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Niagara Cities Desk Ops

All 12 Niagara municipalities in one assistant: city hall info, news, recreation, permits and open data per city.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/niagara-cities-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `niagara`, `municipalities`, `welland`, `st-catharines`, `niagara-falls`, `thorold`, `port-colborne`, `city-services` |
| Related skills | [`niagara-region-desk-ops`](../../bundled/productivity/productivity-niagara-region-desk-ops.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Niagara Cities Desk Ops

One assistant surface for the 12 Niagara municipalities via the
`niagara-cities-desk` plugin (toolset `niagara-cities`): Welland,
St. Catharines, Niagara Falls, Thorold, Port Colborne, Fort Erie,
Niagara-on-the-Lake, Grimsby, Lincoln, Pelham, Wainfleet, West Lincoln.
Live city-hall info, news, recreation pointers, permit datasets and
open-data search. **Read-only**: account-based portals (recreation
registration, permit applications, service-request forms) are deep-linked,
never logged into or submitted to.

## When to Use

- "What's the phone/hours for Welland City Hall?" → `city_info`
- "Latest news from Thorold / St. Catharines?" → `city_news` / `cities_digest`
- "Where do I register for swimming lessons in Port Colborne?" → `city_recreation`
- "Search building permits in St. Catharines" → `city_permits`
- "Find open datasets from Niagara Falls" → `city_opendata`

## Tools and CLI

| Need | Tool | CLI |
|---|---|---|
| Reachability matrix | `cities_status` | `eva niagara-cities status [--json]` |
| City hall contact | `city_info(city)` | `eva niagara-cities info CITY [--json]` |
| City news | `city_news(city, limit?)` | `eva niagara-cities news CITY [--json]` |
| Recreation + facilities | `city_recreation(city)` | `eva niagara-cities recreation CITY [--json]` |
| Permits + datasets | `city_permits(city)` | `eva niagara-cities permits CITY [--json]` |
| Open data search | `city_opendata(city, query)` | `eva niagara-cities opendata CITY QUERY [--json]` |
| All-city digest | `cities_digest(limit?)` | `eva niagara-cities digest [--json]` |

City slugs: `welland`, `st-catharines`, `niagara-falls`, `thorold`,
`port-colborne`, `fort-erie`, `niagara-on-the-lake`, `grimsby`, `lincoln`,
`pelham`, `wainfleet`, `west-lincoln` (aliases like `NOTL` accepted).

## Procedure

1. **Resolve the city** (slug/alias). Unknown city → the tool errors with
   the supported list; relay it, don't guess.
2. **Info:** report only parsed live fields (address, hours, phone, email,
   URL). `null` means the parse found nothing — say unavailable rather
   than filling from memory. Contacts are parsed live, never hardcoded.
3. **Recreation:** give the official registration portal URL from
   `city_recreation` plus facility highlights where an ArcGIS layer
   answered (e.g. Welland Municipal_Facilities). Booking happens on the
   city portal/account — prepare details, never submit.
4. **Permits:** prefer open datasets (e.g. St. Catharines "Building
   Permits Public", nightly CKAN/ArcGIS) for searches; deep-link the
   city's permit search/application page for filing steps.
5. **Digest:** report per-city items with dates; per-city failures are
   labelled in the result — relay them, don't smooth them over.

## Caveats

- Niagara-on-the-Lake's site was unreachable at verification (2027-01-02:
  no DNS on www host, cert mismatch on apex) — its CKAN data still works;
  `city_info` may return nulls there. Check `cities_status` first when a
  city answer looks empty.
- News sources vary (RSS vs listing scrape); dates are the publisher's —
  quote them, especially when the latest item is old.
- Recreation/permit portals require resident accounts; this skill is
  discovery + deep links only.

## Verify

- `eva niagara-cities status --json` — 11/12 reachable at verification.
- `eva niagara-cities info welland --json` — live contact fields.
- `eva niagara-cities digest --json` — dated items across cities.
- Offline tests: `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/niagara-cities-desk/tests -q`
