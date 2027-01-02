---
title: "Country Desk Ops — Country profiles and postal lookups via country-desk"
sidebar_label: "Country Desk Ops"
description: "Country profiles and postal lookups via country-desk"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Country Desk Ops

Country profiles and postal lookups via country-desk.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/country-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `countries`, `postal`, `geography`, `travel`, `business`, `reference`, `research` |
| Related skills | [`travel-safe-ops`](../../bundled/research/research-travel-safe-ops.md), [`holiday-desk-ops`](../../bundled/research/research-holiday-desk-ops.md), [`fx-desk-ops`](../../bundled/research/research-fx-desk-ops.md), [`maps-dispatch-ops`](../../bundled/productivity/productivity-maps-dispatch-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Country Desk Ops

Keyless country profiles and postal lookups through the `country-desk` plugin
(toolset `country`): country status, lookup by code or name, search by name or
region, and postal code lookup. No API keys; the only setting is
`request_timeout_seconds` (default 20, range 5-120).

## When to Use

- "What's Canada's capital, population, currency and calling code?"
- "Which countries border France?" / "What languages are spoken in Curaçao?"
- "Find countries in Africa whose name contains 'guinea'."
- "What places does US ZIP 90210 or Toronto M5V cover?" for shipping, travel
  planning, address pre-fill or market research.
- Pre-trip and business orientation: currency codes, timezones, driving side,
  official names, region/subregion.
- Not an official legal, visa, tax or postal source: both datasets are community
  data; verify official decisions with governments, postal operators and embassies.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `country_status` | none | `{ok, plugin, keyless, timeout_seconds, sources, coverage, limits, caveats, verified, verified_notes, notes}`. No network call. |
| `country_lookup` | `code?` or `name?` (exactly one) | `{ok, service, name, official_name?, codes:{cca2, cca3, ccn3?}, capital[], region, subregion?, population, area_km2, languages[], currencies[{code, name, symbol?}], timezones[], borders[], latlng?, flag_png?, flag_svg?, map_url?, driving_side?, calling_code?, source, source_url}`. |
| `country_search` | `query?` (name substring), `region?` (exact), `limit?` (1-50, default 20) | `{ok, service, query, region, limit, count, total_matched, results, source, source_url, note?}`; each result is `{name, cca2, cca3, capital[], region, subregion?, population}`, sorted by name. |
| `postal_lookup` | `country_code`, `postal_code` | `{ok, service, country, country_code, postal_code, count, places:[{name, state?, state_abbr?, lat?, lon?}], source, source_url, note?}`. |

- **Codes.** `country_lookup` accepts ISO 3166-1 alpha-2 (`CA`), alpha-3 (`CAN`) or
  numeric ccn3 (`124`), case-insensitive. Supply either `code` or `name`, not both.
- **Names.** Exact case- and accent-insensitive match on common or official name
  first (`curacao` finds Curaçao, `United States of America` finds United States),
  then a unique substring. Ambiguous substrings such as `guin` return
  `reason=ambiguous` listing candidates; use a code or fuller name.
- **Search.** `query` matches common and official names case/accent-insensitively.
  `region` is an exact filter: `Africa`, `Americas`, `Antarctic`, `Asia`,
  `Europe`, `Oceania`. Omit both to list countries; cap is 50 (`invalid_limit`
  outside 1-50). `total_matched` is the count before `limit`.
- **Postal.** `country_code` is validated against the embedded 70-code
  Zippopotam.us allowlist (`country_status.coverage.postal_country_codes`).
  `postal_code` is trimmed, uppercased, internal whitespace collapsed and
  URL-encoded; letters, digits, spaces and hyphens allowed, max 16 chars.
  Places are capped at 50 (`note` when truncated); coordinates are floats when
  numeric, omitted otherwise. `source_url` is the exact API URL.
- **Errors.** Handlers return `hermes_sdk.ToolError` (never raise) with
  `details.reason` (`invalid_code`, `invalid_name`, `invalid_input`,
  `invalid_query`, `invalid_region`, `invalid_limit`, `invalid_country`,
  `invalid_postal`, `ambiguous`, `not_found`, `rate_limited`, `http_error`,
  `network_error`, `response_too_large`, `invalid_response`, `invalid_url`,
  `internal_error`) and `details.status` when upstream answered.
- **CLI.** `eva country status|lookup|search|postal`; failures exit 1 with
  `✗ …`; `--json` prints the full payload. `eva country lookup` accepts a
  positional code-or-name (2-3 letters or 3 digits are treated as codes, anything
  else as a name) or explicit `--code` / `--name`.

## Postal Coverage and Formats

70 country codes are supported (AD, AR, AS, AT, AU, BD, BE, BG, BR, CA, CH, CZ,
DE, DK, DO, ES, FI, FO, FR, GB, GF, GG, GL, GP, GT, GU, GY, HR, HU, IM, IN, IS,
IT, JE, JP, LI, LK, LT, LU, MC, MD, MH, MK, MP, MQ, MX, MY, NL, NO, NZ, PH, PK,
PL, PM, PR, PT, RE, RU, SE, SI, SJ, SK, SM, TH, TR, US, VA, VI, YT, ZA).

Formats are whatever Zippopotam stores, not a validation rulebook:

| Country | Working example | Notes |
| --- | --- | --- |
| US | `90210` | 5-digit ZIP; `90210-1234` returns 404. |
| CA | `M5V` | First-3 FSA; `M5V 3L9` returns 404. |
| GB | `SW1A` | Outward code; `SW1A 1AA` returns 404. |
| CZ | `100 00` | Space preserved and encoded as `%20`. |
| JP | `100-0001` | Hyphenated 7-digit code. |
| AU, DE, FR, MX, IN, BR | `2000`, `10115`, `75001`, `06600`, `110001`, `01000-000` | 4-8 digit / hyphenated codes as stored. |

A 404 becomes `reason=not_found`; treat it as "no match in this community
dataset", not proof that a real postal code is invalid.

## Caveats

- **REST Countries community data, not authoritative.** The dataset is
  community-maintained (not an official ISO/UN publication). Verify legal,
  travel, tax, visa and business decisions against official government sources.
- **Legacy API retired (verified 2027-01-02).** `https://restcountries.com/v3.1/*`
  (including `/all?fields=...`, `/alpha/{code}` and `/name/{name}`) returns HTTP
  301 to a static legacy JSON stub that answers HTTP 200 with
  `{"success": false, "errors": [{"code": "countries.version_deprecated", ...}]}`.
  REST Countries v5 (`https://api.restcountries.com/countries/v5`) requires a
  bearer API key (HTTP 401 `general.auth_key_missing`); its documented demo key
  returns one fixed Canada sample object for any query, so it cannot back real
  lookups. This plugin therefore reads the keyless 250-record `countriesV3.1.json`
  dataset from the `restcountries/restcountries` GitHub repository
  (raw.githubusercontent.com, with a cdn.jsdelivr.net mirror fallback; both HTTP
  200 on 2027-01-02). That snapshot was last pushed 2026-06-17, so population
  and other dynamic fields can lag.
- **Zippopotam.us community postal data.** GeoNames-derived, not a postal
  authority; coverage, place names, state names and coordinates vary by country
  and may be incomplete or outdated. Do not use for mail delivery or formal
  address validation. US place names follow USPS "recommended city" convention
  and may differ from local usage.
- **Calling codes are derived best-effort** from the dataset's
  `idd.root` + `suffixes`: single suffix is appended (`+33` for France, `+44`
  for the UK); countries listing many area-code suffixes use the shared root
  (`+1` for US/Canada, `+7` for Russia/Kazakhstan).
- **Network behaviour.** Stdlib `urllib` only; HTTPS GETs to allowlisted hosts
  (raw.githubusercontent.com, cdn.jsdelivr.net, api.zippopotam.us) with
  `User-Agent: EvaCountryDesk/0.1 (contact@example.invalid)`, per-request
  timeout, 8 MiB response cap. No keys, telemetry, subprocesses or disk writes.

## Workflow

1. **Resolve the country** with `country_lookup` using a code when possible
   (`country_search` if unsure of the name). Quote the source URL and note the
   dataset is community data.
2. **Use the profile** for orientation: capital, currencies, timezones,
   driving side, calling code, borders, flags and map link. For travel, pair
   with `travel-safe-ops`, `holiday-desk-ops` and `fx-desk-ops`.
3. **Postal lookups**: confirm the country is in the allowlist, submit the code
   in the stored format (abbreviated for CA/GB), and read all returned places
   rather than assuming a single city.
4. **Verify official decisions** (visas, tax, shipping addresses, legal status)
   with the relevant government, postal operator or embassy; report the lookup
   date and source.

## Verify

- `eva country status --json` — sources, coverage, limits, caveats, probe notes
  (no network call).
- `eva country lookup CA --json` / `eva country lookup Canada --json`
- `eva country search --query guinea --region Africa --limit 5 --json`
- `eva country postal us 90210 --json` / `eva country postal ca M5V --json`
- Error paths exit 1 with `✗ ...` (e.g. `eva country lookup ZZ`, unsupported
  postal country `XX`, `eva country postal us 00000`).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project --with pytest --python /srv/eva-home/installs/c4b83665aad36203/environments/287b8834ab3840bbada057fcf608c3c9/venv/bin/python3.14 python -m pytest /srv/eva-market/plugins/country-desk/tests -q`
