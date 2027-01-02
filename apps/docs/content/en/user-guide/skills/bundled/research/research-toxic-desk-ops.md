---
title: "Toxic Desk Ops — EPA Envirofacts TRI sites, releases and Superfund data"
sidebar_label: "Toxic Desk Ops"
description: "EPA Envirofacts TRI sites, releases and Superfund data"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Toxic Desk Ops

EPA Envirofacts TRI sites, releases and Superfund data.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/toxic-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `epa`, `envirofacts`, `tri`, `superfund`, `sems`, `environment`, `toxic`, `research` |
| Related skills | [`air-watch-ops`](../../bundled/research/research-air-watch-ops.md), [`water-watch-ops`](../../bundled/research/research-water-watch-ops.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`disaster-desk-ops`](../../bundled/research/research-disaster-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Toxic Desk Ops

U.S. EPA Envirofacts data through the `toxic-desk` plugin: Toxics Release Inventory (TRI)
facilities, top annual on-site TRI release quantities and EPA SEMS/Superfund sites for a
U.S. state. Keyless, read-only, keyless REST (no API key, no database, no cache).

## When to Use

- "What TRI facilities are in California / near this city?" → `toxic_facilities` (use
  `query` for a facility-name substring).
- "Who released the most toluene / asbestos / nitrate in Texas in 2024?" →
  `toxic_releases` with `chemical` and `year`.
- "Which Superfund / SEMS sites are in New Jersey?" or "any landfill sites?" →
  `toxic_superfund` (optionally with `query`).
- A saved environmental-health briefing or facility due-diligence screen for a state.

Not for: real-time air/water measurements (`air-watch-ops`, `water-watch-ops`), emergency
releases or incidents (`hazard-watch-ops`, `disaster-desk-ops`), or health-risk/medical
interpretation. For health concerns point to a clinician or public-health authority.

## Tools (toolset `toxic-desk`)

| Tool | Arguments | Returns |
|---|---|---|
| `toxic_status` | none (no network) | `{ok, plugin, version, verified_at, checked_at, coverage, limits, verified_tables, unavailable_tables, sources, settings, caveats, disclaimers}`. Verified tables, row caps, lag and exposure caveats. |
| `toxic_facilities` | `state` (2-letter code), optional `query` (name substring), `limit` 1–25 (default 15) | `{ok, fetched_at, source, state, query, count, limit, facilities:[{source:"TRI", id, tri_facility_id, name, state, address?, city?, county?, zip?, lat?, lon?, closed?}], source_url, note}`. |
| `toxic_releases` | `state`, optional `chemical` (substring), `year` (default 2025), `limit` 1–25 (default 15) | `{ok, fetched_at, source, state, year, year_defaulted, chemical, count, limit, releases:[{source:"TRI", facility_id, facility?, city?, county?, state, chemical, medium, total_release, year?, basis?, doc_ctrl_num?}], source_url, note}` sorted highest first. |
| `toxic_superfund` | `state`, optional `query` (site-name substring), `limit` 1–25 (default 15) | `{ok, fetched_at, source, state, query, count, limit, sites:[{source:"SEMS", site_id, epa_id?, name, state, address?, city?, county?, zip?, status?, npl_status_code?, non_npl_status?, lat?, lon?, archived?}], source_url, note}`. |

Handlers return `hermes_sdk.ToolError` (never raise). Reasons: `invalid_state`,
`invalid_year`, `not_found`, `http`, `network`, `too_large`, `bad_upstream_response`,
`error`. `state` is strictly a 2-letter USPS code — `CA`, `NJ`, `PR`, `VI`, `GU`, `AS`,
`MP`, etc. (`California` is rejected).

CLI (all accept `--json`; errors print `✗ …` and exit 1):

```bash
eva toxic status --json
eva toxic facilities CA --query "metal finishing" --limit 10 --json
eva toxic releases CA --chemical toluene --year 2024 --limit 10 --json
eva toxic superfund NJ --query landfill --limit 10 --json
```

## Source (live-checked 2027-01-02)

- `https://enviro.epa.gov/enviro/efservice/` answered **HTTP 301** to
  `https://data.epa.gov/efservice/`. All tools call the documented DMAP-EF REST API at
  `https://data.epa.gov/dmapservice/` directly.
- Verified dmapservice tables (HTTP 200 JSON lists, **1-based** ranges `/1:N`, filters
  `/column/operator/value`, `contains` is a case-insensitive substring):
  - `tri.tri_facility` — state filter `state_abbr`; name filter
    `facility_name/contains/<text>`; fields include `tri_facility_id`, `facility_name`,
    `street_address`, `city_name`, `county_name`, `state_abbr`, `zip_code`,
    `fac_closed_ind`, `pref_latitude`, `pref_longitude`, `fac_latitude`, `fac_longitude`.
  - `tri.tri_reporting_form` — `reporting_year`, `tri_facility_id`, `cas_chem_name`,
    `tri_chem_id`, `doc_ctrl_num`. There is **no `state_abbr` column**; state must come
    from the joined facility.
  - `tri.tri_release_qty` — joins on `doc_ctrl_num`; fields `environmental_medium`,
    `total_release`, `release_na`, `release_range_code`, `release_basis_est_code`.
  - `sems.envirofacts_site` — state filter `fk_ref_state_code` (not `state_code` or
    `state_abbr`), name filter `name/contains/<text>` (not `primary_name`); fields include
    `site_id`, `epa_id`, `name`, `street_addr_txt`, `city_name`, `county_name`, `zip_code`,
    `primary_latitude_decimal_val`, `primary_longitude_decimal_val`, `npl_status_code`,
    `npl_status_name`, `non_npl_status_name`, `archived_ind`.
- **Release join order is strict**: start from `tri.tri_reporting_form` (filters for year
  and chemical), `/join/tri.tri_facility` (state filter), then
  `/join/tri.tri_release_qty` (filters `release_na/equals/0` and
  `total_release/greaterThanEqual/0`), `/sort/tri.tri_release_qty.total_release:desc/1:N`.
  Starting from `tri.tri_facility` and appending `/join/tri.tri_release_qty` fails — the
  tables share no column. Filters bind to the most recently named table.
- Verified reporting years: latest `reporting_year` sorted descending was **2025**; 2024
  returned numeric totals (e.g. CA `CHEMICAL WASTE MANAGEMENT INC` Asbestos (friable)
  RCRA C `4860749.12`; Toluene: `TESLA INC` 13175.9 AIR FUG). Data goes back to 1987.
- Coverage: TRI facility and SEMS rows verified non-empty for CA, DC, PR, VI, GU, AS, MP
  on 2027-01-02; unknown 2-letter codes return `[]`.
- Legacy table names not available on `efservice` (HTTP 404
  `"The table is not available."`): `SEMS_ACTIVE_SITES` (replacement
  `sems.envirofacts_site`), `TRI_REPORTING` (replacement `tri.tri_reporting_form`) and
  `TRI_RELEASE` (replacement `tri.tri_release_qty`). Legacy `TRI_REPORTING_FORM` silently
  ignored a `state_abbr/CA` filter (returned non-CA rows) — never filter state there.
- TRI coordinates are normalized to signed decimal degrees. EPA stores western
  longitudes as positive (`pref_longitude: 121.957778` in San Jose); the plugin returns
  `-121.957778` for US states and PR/VI/AS, while GU/MP stay positive. Legacy DDMMSS
  integers (`373644` → `37.612222`) are the fallback when decimal fields are missing.

## Caveats

- **TRI is self-reported annual data** (facility filings for a reporting year, latest 2025
  on 2027-01-02). EPA publishes in late July and revises through autumn; not real-time.
- **Not exposure or medical advice.** `total_release` is a facility's reported annual
  on-site release for one medium; it excludes off-site transfers (`TRI_TRANSFER_QTY`) and
  does not estimate exposure, toxicity or health risk. For health concerns, refer to a
  clinician or public-health authority.
- **Numeric rows only.** `toxic_releases` excludes `release_na=1` and range-coded rows
  (`total_release` null). No result is not proof of zero releases.
- **Units.** Pounds for most TRI chemicals; dioxin and dioxin-like compounds are reported
  in grams (40 CFR Part 372). Don't compare raw numbers across those groups without
  converting.
- **Facilities include closed sites.** `closed: true` (`fac_closed_ind=1`); listing does
  not prove current operation or releases.
- **SEMS is broader than the NPL.** `status` is `npl_status_name`; non-NPL and archived
  (`archived: true`) records are included. Not every record is an active Superfund cleanup
  site, and statuses change — check EPA's current site page.
- **Coordinates vary in accuracy**; not for precise siting or navigation.
- **Attribution.** Data from U.S. EPA Envirofacts / DMAP-EF; this plugin is not affiliated
  with or endorsed by EPA.

## Workflow

1. `toxic_status` if you need to confirm coverage, limits or current caveats (no network).
2. For facility questions call `toxic_facilities` with the state; add `query` to narrow by
   name. Report `id`, city and coordinates; mention `closed` when true.
3. For release questions call `toxic_releases` with state + optional chemical/year. Report
   the year and note it is self-reported on-site annual data, not exposure or risk.
4. For Superfund questions call `toxic_superfund`; quote `site_id`, `status` and
   `archived`, and note that SEMS includes non-NPL sites.
5. If the user needs risk or health conclusions, present the numbers as reported
   quantities and point to EPA/state regulators and a clinician rather than inventing a
   risk judgment.
