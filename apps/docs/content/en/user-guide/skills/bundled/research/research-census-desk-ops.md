---
title: "Census Desk Ops — US Census ACS demographics for states/counties"
sidebar_label: "Census Desk Ops"
description: "US Census ACS demographics for states/counties"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Census Desk Ops

US Census ACS demographics for states/counties.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/census-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `census`, `acs`, `demographics`, `statistics`, `united-states`, `research` |
| Related skills | [`statcan-desk-ops`](../../bundled/research/research-statcan-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`market-desk`](../../bundled/research/research-market-desk.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Census Desk Ops

U.S. Census American Community Survey (ACS) 5-year demographics through the
`census-desk` plugin (toolset `census-desk`, CLI `eva census …`). Source:
`https://api.census.gov/data`, dataset `acs/acs5` (Detailed Tables).

## When to Use

- Population, median age, median household income, homeownership/renter share,
  labor force/unemployment, or bachelor's-degree attainment for a U.S. state,
  county or place.
- Comparing states or listing counties/places within a state with their FIPS codes.
- Adding demographic context to market, real-estate, policy or business analysis.
- Not for: ACS 1-year estimates, decennial counts, tracts/block groups (not exposed
  by this plugin), or non-U.S. statistics (`statcan-desk-ops` for Canada).

## API Key Requirement (important)

Since **May 2026** the Census Bureau requires an API key for **all data queries**.
A keyless data request returns HTTP 302 to `missing_key.html` with
`x-datawebapi-keyerror: 1`. Metadata endpoints remain keyless.

- Free key signup: &lt;https://api.census.gov/data/key_signup.html> (activate via the
  email link before use).
- Configure the plugin setting/secret `census_api_key` or `CENSUS_API_KEY`
  (environment / profile `.env`, declared in `optional_env`). Resolution order:
  setting → environment → profile secret.
- Without a key, `census_profile` returns a `key_required` ToolError before making
  a request, and `census_status` reports `key_configured: false`. Never print or
  echo the key; `source_url` omits it and error text redacts it.
- A rejected key returns `invalid_key`; re-check the key and its activation link.

## Tools

| Tool | Arguments | Use |
|---|---|---|
| `census_status` | `probe?: bool` | Source, dataset, available ACS 5-year vintages (2021-2024; 2024 default), key requirement/status, limits and caveats. `probe: true` checks keyless variable metadata and (with a key) a one-row state query. |
| `census_indicators` | none | Static list of the curated indicator keys, estimate/MOE variable codes, units, concepts, education components and derived formulas. No network or key. |
| `census_profile` | `level?: state\|county\|place`, `state?`, `county?`, `place?`, `year?`, `limit?` | ACS 5-year estimates and margins of error as normalized rows. |

`census_profile` geography rules:

- `level="state"` (default): `state` is a 2-letter abbreviation (`CA`) or 2-digit
  FIPS (`06`); omit it for all states (`limit` default 60).
- `level="county"`: `state` required; `county` is a 1-3 digit FIPS code (`61` is
  zero-padded to `061`), omitted for all counties in the state (`limit` default 25).
- `level="place"`: `state` required; `place` is a 1-5 digit FIPS code (`51000` =
  New York city), omitted for all places in the state (`limit` default 25).
- `year` 2021-2024; `limit` 1-100. `matched` is the full row count from the API;
  `truncated` is true when `matched > limit`.

CLI (all accept `--json`):

```
eva census status [--probe]
eva census indicators
eva census profile [--level state|county|place] [--state XX] [--county FFF]
                    [--place PPPPP] [--year YYYY] [--limit N]
```

## Curated Indicators

Base variables (each returns `{value, moe}`):

- `population` — `B01003_001E` / `B01003_001M`
- `median_age` — `B01002_001E` / `B01002_001M`
- `median_household_income` — `B19013_001E` / `B19013_001M`
- `households` — `B25003_001E` / `B25003_001M`
- `owner_occupied` — `B25003_002E` / `B25003_002M`
- `renter_occupied` — `B25003_003E` / `B25003_003M`
- `labor_force` — `B23025_003E` / `B23025_003M`
- `unemployed` — `B23025_005E` / `B23025_005M`
- `adults_25_plus` — `B15003_001E` / `B15003_001M`

Derived locally (`derived: true`, `moe: null` except the sum):

- `bachelors_or_higher` — sum of `B15003_022E`..`025E`; MOE is the approximate
  root-sum-square of the four component MOEs (null if any component is missing).
- `pct_bachelors_or_higher` — `bachelors_or_higher / adults_25_plus * 100`.
- `owner_occupied_pct` / `renter_occupied_pct` — share of `households`.
- `unemployment_rate` — `unemployed / labor_force * 100`.

## Procedure

1. Call `census_indicators` if you need the exact variable codes or definitions.
2. Resolve geography: abbreviations/FIPS are required; to find a county or place
   FIPS, list them first with `census_profile(level="county", state="NY")` (or
   `level="place"`) and read `county`/`place` codes from the rows, then narrow with
   `county="061"` / `place="51000"`. Names are not resolved server-side.
3. Call `census_profile(...)`; read `variables` with `value` and `moe` together.
   Check `notes` on individual entries for suppressed or controlled values.
4. When comparing places, prefer percentages/rates (derived) over raw counts and
   remember the MOEs.

## Caveats (ACS 5-year)

- **Survey estimates, not counts.** ACS 5-year estimates pool five calendar years
  (e.g. 2020-2024 for the 2024 vintage); they carry sampling error and are not
  administrative headcounts. Margins of error are at 90% confidence.
- **Small areas are noisy.** County and place estimates can have MOEs large relative
  to the estimate; avoid over-precise claims or close rankings that fall within MOE.
- **Geography vintage.** Boundaries and place/county definitions follow the vintage
  year; places and counties change between vintages.
- **Special Census codes.** Estimates like `-666666666` (insufficient sample
  observations), `-999999999`, `-888888888` become `value: null` with a note; MOE
  codes `-222222222`, `-333333333` → `moe: null` with a note; `-555555555`
  (controlled estimate) → `moe: 0` with a note. Never average or sum sentinel codes.
- **Derived values** are computed from estimates; only `bachelors_or_higher` has an
  (approximate) MOE. Percentages and rates have no computed MOE.
- **API limits.** Max 50 variables per `get`; this plugin requests 27. Row caps are
  local (`limit` ≤ 100; larger geographies truncate with `matched`/`truncated`).
- **Not endorsed.** Data are from the U.S. Census Bureau Data API, but this product
  is not endorsed or certified by the Census Bureau.

## Verification (2027-01-02)

- **Metadata (keyless) — verified live:** `GET
  https://api.census.gov/data/2024/acs/acs5/variables/B01003_001E.json` and group
  metadata for B01003, B01002, B19013, B25003, B23025, B15003 returned HTTP 200.
  Curated codes/labels were confirmed in the 2024 metadata; ACS 5-year vintages
  2021, 2022, 2023 and 2024 returned metadata, while 2025 and 2026 returned 404
  (hence `available_years = [2021, 2022, 2023, 2024]`, default 2024).
- **Geography syntax — verified live from `examples.json`:** `for=state:*`,
  `for=state:06`, `for=county:*&in=state:06`, `for=place:*&in=state:36`; county
  and place require the parent state in `in=`.
- **Data queries — key-required behavior verified live:** keyless
  `GET /data/2024/acs/acs5?get=NAME,B01003_001E&for=state:*` returned HTTP 302 with
  empty body, `Location: https://api.census.gov/data/missing_key.html` and
  `x-datawebapi-keyerror: 1`; `urllib_fetch` maps this to `reason: key_required`.
- **Data query success shape — documented only:** no API key was configured on this
  host, so a successful keyed data response was not live-verified. The parser
  follows the documented JSON array-of-arrays shape (header row first, string
  values, geography columns at the end).
- **Reachability note:** `api.census.gov` intermittently stalled/timed out during
  probes from this host; `census_status(probe=true)` reports current reachability
  without raising. Retry after a short pause if a network timeout appears.

## Settings

- `census_api_key` — secret; stored in the profile `.env` as `CENSUS_API_KEY`;
  required for `census_profile`. Never echoed, logged, or included in `source_url`.
- `timeout_seconds` — default 20 (1-60); per-request timeout.
