---
title: "Holiday Desk Ops — Nager.Date public holidays, next dates and long weekends"
sidebar_label: "Holiday Desk Ops"
description: "Nager.Date public holidays, next dates and long weekends"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Holiday Desk Ops

Nager.Date public holidays, next dates and long weekends.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/holiday-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `holidays`, `calendar`, `travel`, `planning`, `long-weekend`, `nager-date`, `research` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`event-scout-ops`](../../bundled/media/media-event-scout-ops.md), [`flight-desk-ops`](../../bundled/productivity/productivity-flight-desk-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Holiday Desk Ops

Public holidays through the keyless Nager.Date API v3 via the `holiday-desk`
plugin (toolset `holiday`): supported countries, year lists, upcoming holidays
and long-weekend suggestions. No API keys; the only setting is
`request_timeout_seconds` (default 20, range 5-120).

## When to Use

- "When are the public holidays in Canada in 2027?" / "Is July 1 a holiday in X?"
- Travel planning: pick dates that avoid closures, or find a long weekend / bridge
  day for a trip.
- Scheduling around another country's holidays for calls, shipping, payroll,
  launches or content calendars.
- Near-term reminders: what public holidays are coming up worldwide or in one
  country in the next week/year.
- Not an official legal source: Nager.Date is community-maintained, so legal,
  payroll, visa and travel decisions need an official government/embassy check.

## Tools

| Tool | Arguments | Returns |
| --- | --- | --- |
| `holiday_status` | none | `{ok, plugin, keyless, source, api_base, coverage, limits, timeout_seconds, sources, caveats, verified, verified_notes, notes}`. No network call. |
| `holiday_countries` | `query?` (name substring or exact code), `limit?` (1-200, default 200) | `{ok, service, query, limit, count, matched, total, countries, source, request_url, note?}`; each country is `{code, name}`, sorted by name. |
| `holiday_list` | `country` (ISO2, required), `year?` (2020-2035, default current UTC year) | `{ok, service, country, year, count, regional_count, holidays, source, request_url, note?}`; each holiday is `{date, name, local_name?, global?, types?, counties?}`, sorted by date. |
| `holiday_next` | `country?` (ISO2; omit for worldwide), `limit?` (1-10, default 10) | `{ok, service, scope, country, limit, count, total, holidays, source, request_url, note?}`; each row adds `country_code` and `country_name?`, sorted by date/country/name. |
| `holiday_long_weekend` | `country` (ISO2, required), `year?` (2020-2035, default current UTC year) | `{ok, service, country, year, count, long_weekends, source, request_url, note?}`; each suggestion is `{start_date, end_date, day_count, need_bridge_day, bridge_days}`, sorted by start date. |

- **Country codes.** ISO 3166-1 alpha-2, validated `^[A-Za-z]{2}$` and upper-cased;
  use `holiday_countries` to discover codes (available data includes territories and
  dependencies). `holiday_countries` lists 205 codes on 2027-01-02 but caps at 200
  per call — use `query` for specific countries.
- **Years.** `holiday_list` and `holiday_long_weekend` enforce 2020-2035 even though
  Nager.Date answered 200 for 2019 and 2036 during probes. Omit `year` for the
  current UTC year.
- **Global vs regional.** In `holiday_list`, `global=false` rows are regional/local
  holidays valid only in the listed `counties` (ISO 3166-2 subdivision codes, e.g.
  `CA-ON`); `global=true` rows are nationwide. `types` can include `Public`, `Bank`,
  `School`, `Authorities`, `Optional`, `Observance` — filter for the use case.
  `regional_count` counts `global=false` rows, and a `note` flags them.
- **Next holidays.** Without `country`, `holiday_next` reads
  `NextPublicHolidaysWorldwide`, which covers **today through the next 7 days
  inclusive** (8 calendar dates observed on 2027-01-02), and can therefore come
  back empty on quiet weeks. With `country`, it reads
  `NextPublicHolidays/{country}`, which returned roughly the next year of upcoming
  rows. Both are sorted client-side (upstream order is not guaranteed) and capped
  at 10. `country_name` is resolved best-effort from `AvailableCountries` and is
  omitted if that extra call fails.
- **Long weekends.** Normalized from `{startDate, endDate, dayCount,
  needBridgeDay, bridgeDays}`; `bridge_days` lists the working days Nager suggests
  taking off. Treat them as suggestions and confirm office/school closures.
- **Errors.** Handlers return a `ToolError` (never raise) with `details.reason`
  (`invalid_country`, `invalid_year`, `invalid_limit`, `invalid_query`, `not_found`,
  `provider_error`, `rate_limited`, `http_error`, `network_error`,
  `invalid_response`, `internal_error`) and `details.status` when upstream answered.
  Unknown countries: `PublicHolidays` and `LongWeekend` return 404, while
  `NextPublicHolidays/XX` returned HTTP 500 with an empty body — the plugin checks
  `AvailableCountries` to return `not_found` for unknown codes and `provider_error`
  if a known country still fails.
- **CLI.** `eva holiday status|countries|list|next|long-weekend`; failures exit 1
  with `✗ …`; `--json` prints the full payload.

## Planning Workflow

1. **Confirm the country code** with `holiday_countries` (name substring or exact
   code) rather than guessing ISO codes for territories.
2. **For a year view**, call `holiday_list(country, year)`; rely on `global=true`
   rows for nationwide closures and check `counties`/`types` before assuming a
   regional row applies to the user's city, employer or school.
3. **For near-term planning**, use `holiday_next` (worldwide for a quick scan,
   per country for a specific destination); remember the worldwide window is only
   about a week.
4. **For leave planning**, call `holiday_long_weekend(country, year)` and check
   each `bridge_days` date against the user's actual working calendar; weekends and
   bridge days are not universal across offices.
5. **Confirm sensitive dates.** Recheck the specific date, locality and substitute
   day on the official government calendar (or embassy page for visa appointments)
   before booking, signing or promising anything. Cite that Nager.Date supplied the
   list and when you checked it.

## Caveats

- **Community-maintained, not official.** Nager.Date is an open-source project;
  dates can lag, move, appear early or be missing, and substitutes for
  weekend-falling holidays are not modelled. Verify legal, payroll, travel and visa
  decisions officially.
- **Coverage varies.** `AvailableCountries` returned 205 entries on 2027-01-02 (not
  the ~110 sometimes quoted); national coverage is better than regional/local
  coverage, and some countries or years are sparse. Some codes are territories or
  dependencies.
- **Regional data is partial.** `global=false` rows list their `counties`, but local
  holidays missing from the dataset cannot be flagged. `types` rows (Bank, School,
  Optional, Observance, Authorities) are not public holidays for everyone.
- **Dates are local calendar dates** (`YYYY-MM-DD`); no time zones, observed
  substitutes or multi-day closures are encoded.
- **Next-window semantics.** `NextPublicHolidaysWorldwide` is unsorted and covers
  today..+7 days inclusive (82 rows, 59 countries on 2027-01-02); per-country next
  returned about a year ahead (CA through 2028-01-01). A quiet or empty worldwide
  result is normal outside holiday periods.
- **v3 vs v4.** Nager's website now advertises a v4 API at
  `https://nagerholidays.com/api/v4/Holidays/{CountryCode}/{Year}`; this plugin uses
  only the briefed `https://date.nager.at/api/v3` endpoints, which answered 200 on
  2027-01-02 (`/Version` reported Nager.Date 2.46.0).
- **Network behaviour.** Stdlib `urllib` only; HTTPS GETs to `date.nager.at/api/v3/`
  with `User-Agent: EvaHolidayDesk/0.1 (contact@example.invalid)`, per-request
  timeout, 4 MiB cap. No keys, telemetry, subprocesses or disk writes.

## Verify

- `eva holiday status --json` — endpoints, limits, probe notes (no network call).
- `eva holiday countries canada --json`
- `eva holiday list CA --year 2027 --json`
- `eva holiday next --limit 5 --json` and `eva holiday next --country CA --limit 3 --json`
- `eva holiday long-weekend CA --year 2027 --json`
- Error paths exit 1 with `✗ ...` (e.g. unknown country `XX` or year `2036`).
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/holiday-desk/tests -q`
