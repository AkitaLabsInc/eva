---
title: "Housing Desk Ops — US HUD fair market rents and income limits by state"
sidebar_label: "Housing Desk Ops"
description: "US HUD fair market rents and income limits by state"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Housing Desk Ops

US HUD fair market rents and income limits by state.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/housing-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `housing`, `hud`, `fmr`, `income-limits`, `affordability`, `rent`, `united-states`, `research` |
| Related skills | [`census-desk-ops`](../../bundled/research/research-census-desk-ops.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`market-desk`](../../bundled/research/research-market-desk.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Housing Desk Ops

U.S. HUD Fair Market Rents (FMR) and Income Limits through the `housing-desk` plugin
(toolset `housing-desk`, CLI `eva housing …`). Source: HUD USER API,
`https://www.huduser.gov/hudapi/public/fmr` and `/il` (docs:
&lt;https://www.huduser.gov/portal/dataset/fmr-api.html>).

## When to Use

- Getting HUD Fair Market Rents for a state, metro area or county (studio through
  4-bedroom, normalized as `br0`..`br4` in USD).
- Getting HUD income limits (median family income plus 30%/50%/80% limits for
  households of 1-8 persons) for a state or HUD area.
- Finding which cities/counties/metro areas exist in a state by name
  (`housing_search`) or listing HUD state/territory codes.
- Adding housing-cost or affordability context to a local market, policy or
  business analysis.

Not for: actual rental listings or asking rents, tenant/landlord legal advice,
eviction or voucher eligibility decisions, or non-U.S. housing costs.

## Token Requirement (important)

Every HUD data call needs a HUD USER access token (free account) sent as
`Authorization: Bearer <token>`.

- Create a token at &lt;https://www.huduser.gov/hudapi/public/login> after
  registering for the Datasets API.
- Configure the plugin setting `hud_api_token` (stored in the profile `.env` as
  `HUD_API_TOKEN`) or environment variable `HUD_API_TOKEN`. Resolution order:
  setting → environment → profile secret.
- Without a token, `housing_fmr`, `housing_income_limits` and `housing_search`
  with a `state` return a `ToolError` with `details.reason="missing_key"` before
  any request. `housing_status` and `housing_search` without `state` work offline.
- A rejected token returns `details.reason="unauthorized"` (HTTP 401
  `{"error":"Unauthenticated"}`). The token is never returned by tools, logged,
  or included in errors/source URLs; error text redacts it.
- Verified live 2027-01-02: keyless `GET /hudapi/public/fmr/statedata/CA?year=2026`
  and `/hudapi/public/il/statedata/CA` both returned HTTP 401
  `{"error":"Unauthenticated"}`; valid-token success shapes are docs-only here
  because no HUD token was configured on the host.

## Tools

| Tool | Arguments | Use |
|---|---|---|
| `housing_status` | none | Source, endpoints, token configured/source, limits and caveats. No network. |
| `housing_fmr` | `state` (2-letter code, required), `year?` (e.g. 2026) | State FMRs: areas with `area_type` (`metro`/`county`), code, names, `small_area`, `fmr_percentile`, `rents: {br0,br1,br2,br3,br4}`. |
| `housing_income_limits` | `state` (2-letter code, required), `year?` | State income limits: areas with `median_family_income` and `limits: {extremely_low_30, very_low_50, low_80}`, each mapping household size `"1"`..`"8"` to USD (or `null`). |
| `housing_search` | `state?`, `query?`, `year?`, `limit?` | With no `state`: built-in HUD state/territory code list (56 codes, no network). With `state`: that state's FMR areas filtered by case-insensitive words (`limit` 1-200, default 100). |

CLI (all accept `--json`):

```bash
eva housing status
eva housing fmr CA [--year 2026] [--limit 20]
eva housing income-limits CA [--year 2026] [--limit 20]
eva housing search [--state CA] [--query "Los Angeles"] [--year 2026] [--limit 100]
```

## Procedure

1. Check `housing_status` when token state or endpoint details are unclear; if
   `key_configured` is false, tell the user to set `hud_api_token` /
   `HUD_API_TOKEN` rather than guessing data.
2. Resolve the state code (2 letters; includes `DC`, `PR`, `AS`, `GU`, `MP`, `VI`).
   `housing_search` with no state lists codes/names.
3. For area names/codes, call `housing_fmr` (optionally filter with
   `housing_search(state=..., query=...)`), then match `counts`/`areas` to the
   question. `year` is optional; omit for HUD's latest and report the returned
   `year` the data actually carries.
4. For affordability checks, pair `housing_fmr` rent with
   `housing_income_limits` for the same area/year; do not mix metro and county
   rows or different years silently.
5. Always state the data year and which HUD area (state summary vs metro vs
   county/town) the numbers describe.

## Affordability Caveats (state these when advising)

- **FMRs are not market rents.** HUD FMRs are gross-rent estimates (rent plus a
  utility allowance) used to set payment standards for Section 8 Housing Choice
  Vouchers and other HUD programs. They are not asking rents, listings, or a
  guarantee of what a unit costs; actual rent can be higher or lower.
- **Percentile and geography matter.** Most FMRs are 40th-percentile rents for
  standard-quality units; HUD designates some areas at the 50th percentile, and
  Small Area FMRs can vary by ZIP code. Metro-area rows and county/town rows
  overlap and may differ — use the right geography, and note New England town
  rows (`town_name`).
- **Vintage matters.** FMR area definitions and amounts update annually (by HUD
  fiscal year) and can be revised; always report the returned `year` and check
  HUD's official tables for decisions. FMRs exclude most non-rent costs (e.g.
  some utilities handled via allowances); do not treat them as all-in living costs.
- **Income limits are program ceilings, not affordability standards.** HUD
  limits (extremely low 30%, very low 50%, low 80% of Area Median Family Income)
  gate eligibility for specific HUD-assisted programs. They are not a general
  definition of "affordable", a poverty measure, or tax/benefit law.
- **MFI is not median household income.** HUD's source field `median_income` is
  the area Median Family Income (MFI); it can differ substantially from median
  household income, especially in areas with many non-family households.
- **Household size and program rules decide eligibility.** Limits are published
  for 1-8 persons; larger households need the administering agency's rules, and
  actual eligibility depends on income exclusions, assets, utility allowances,
  preferences and local program policy. HUD's "extremely low" limit includes
  statutory adjustments and is not always simply 30% of MFI.
- **State summaries are broad.** `il/statedata` can return a statewide summary
  or several HUD areas; for a specific county/metro decision, confirm the local
  area limits (other HUD tables such as HOME/HTF/MTSP/HERA special/CDBG differ
  and are not returned here).
- **Attribution:** data is from HUD USER (U.S. Department of Housing and Urban
  Development); this plugin is not endorsed by HUD. Not financial, legal or
  tenancy advice.

## Normalization Notes

- FMR `br0` = HUD `Efficiency` (studio); `br1`..`br4` = `One-Bedroom` ..
  `Four-Bedroom`; HUD string amounts like `"925.0"` are parsed to numbers.
  Missing fields become `null`. `smallarea_status` becomes boolean `small_area`;
  county rows use `town_name` + `county_name` to form `name`.
- Income limits accept HUD's documented `very_low`/`extremely_low`/`low` maps
  with `il50_pN`/`il30_pN`/`il80_pN` keys, flat `il*_pN` fields, and array
  variants `VeryLow`/`ExtVeryLow`/`Low` with `l1`..`l8`. Output always has all
  three tiers with household-size keys `"1"`..`"8"` (`null` where unpublished).
- Error reasons: `missing_key`, `invalid_state`, `invalid_year`, `invalid_limit`,
  `invalid_query`, `unauthorized`, `forbidden`, `not_found`, `invalid_request`,
  `rate_limited`, `http_error`, `network_error`, `response_too_large`,
  `invalid_response`, `invalid_url`, `internal`.

## Verification (2027-01-02)

- **Docs — live:** `https://www.huduser.gov/portal/dataset/fmr-api.html`
  returned HTTP 200 (217,850 bytes after an initial HTTP 202 empty response) and
  documents the base URL, endpoints (`fmr/listStates`, `fmr/statedata/{state}`,
  `il/statedata/{state}`), optional `year`, `Authorization: Bearer`, response
  codes and FMR/IL response structures.
- **Keyless auth — live:** `/hudapi/public/fmr/statedata/CA?year=2026` and
  `/hudapi/public/il/statedata/CA` returned HTTP 401
  `{"error":"Unauthenticated"}` (application/json, `x-ratelimit-limit: 60`).
  `Bearer`, invalid bearer and `Basic` headers all produced the same 401 body.
- **Keyed success — documented only:** no HUD token was configured on the test
  host, so authenticated responses were not live-verified. Normalizers follow
  the documented shapes; `il/statedata` is parsed defensively (flat state
  summary or metroareas/counties arrays) because the docs list the endpoint
  without a separate response example.
- `housing_status` reports these verified notes plus current limits/caveats
  without touching the network.

## Settings

- `hud_api_token` — secret, env alias `HUD_API_TOKEN`; required for data calls.
- `timeout_seconds` — default 20 (1-60); per-request HTTP timeout.
