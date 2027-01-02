---
title: "Dining Inspections Ops — NYC and Chicago restaurant health inspections"
sidebar_label: "Dining Inspections Ops"
description: "NYC and Chicago restaurant health inspections"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Dining Inspections Ops

NYC and Chicago restaurant health inspections.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/dining-inspections-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `dining`, `restaurants`, `food-safety`, `inspections`, `nyc`, `chicago`, `open-data`, `research` |
| Related skills | [`food-facts-ops`](../../bundled/research/research-food-facts-ops.md), [`daily-chef`](../../bundled/productivity/productivity-daily-chef.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Dining Inspections Ops

Restaurant health-inspection lookup for New York City and Chicago through the
`dining-inspections` plugin (toolset `dining-inspections`, CLI `eva dining …`).
Sources are the public Socrata datasets from NYC DOHMH (`43nn-pn8j`) and the
Chicago Department of Public Health (`4ijn-s7e5`). No API key is needed.

## When to Use

- "What health grade does &lt;restaurant> have in NYC / Chicago?"
- "Look up inspection history / violations for this restaurant" when the user gives
  a name, address, CAMIS number or Chicago license number.
- "What places were inspected recently in Chicago / NYC?"
- Adding inspection context to a dining or trip-planning question, with the caveat
  that results are historical, not a live safety guarantee.

Not for: jurisdictions other than NYC and Chicago, menu/nutrition questions
(`food-facts-ops`, `daily-chef`), or legal/regulatory advice.

## Tools

| Tool | Arguments | Use |
|---|---|---|
| `dining_status` | `probe?: bool` | Sources, fields, verification notes, update lag and caveats. Local only unless `probe: true`, which fetches the latest row from each city and reports `{reachable, latest_inspection_date}`. |
| `dining_search` | `city: nyc\|chicago`, `query`, `limit?: 1-25` | Name or address substring search. Returns one latest-inspection summary per matching establishment (with `id`, name, address, date, grade/result, score, critical flag, violation count). |
| `dining_detail` | `city: nyc\|chicago`, `id`, `limit?: 1-20` | Recent inspections and normalized violations for one establishment. NYC `id` = CAMIS number; Chicago `id` = license number (digits only). |
| `dining_recent` | `city: nyc\|chicago`, `limit?: 1-25` | Latest inspection per establishment for a city. |

CLI equivalents (all accept `--json`):

```
eva dining status [--probe]
eva dining search <city> <query> [--limit N]
eva dining detail <city> <id> [--limit N]
eva dining recent <city> [--limit N]
```

## Procedure

1. **Find the establishment.** `dining_search(city="nyc", query="<name or street>")`.
   Use the returned `id` (NYC CAMIS, Chicago license) for detail. Search matches
   restaurant names, street names and `building street` (NYC) or `address` (Chicago),
   case-insensitively; `%`, `_` and `\` are rejected, apostrophes are handled.
2. **Read the history.** `dining_detail(city, id, limit=5)`. NYC violations are
   grouped into inspections with `code`, `description` and `critical` (from DOHMH
   `critical_flag`); Chicago violation text is parsed into numbered entries with
   `descriptions` and, where present in the text, `classification`
   (`priority` = critical, `priority_foundation`, `core`).
3. **Browse a city feed.** `dining_recent(city, limit=10)` returns deduped
   establishments, newest inspection first.
4. **Check freshness/reachability.** `dining_status(probe=true)` when the user
   needs to know whether the source is answering right now.

## Data Caveats

- **Historical snapshots, not a guarantee.** A result describes one visit; it is not
  a live food-safety rating. Never tell a user a restaurant is "safe" or "unsafe"
  from these rows alone.
- **Corrections and adjudication.** Violations, scores and grades can be corrected,
  re-inspected or contested later; rows are revised after initial publication.
  NYC `record_date` lags the inspection (observed: inspection 2026-12-30, record_date
  2027-01-01). Chicago rows appear after the visit (latest observed 2026-12-31 on
  2027-01-02), and both feeds can be a day or more behind real time.
- **NYC grade codes.** `A`/`B`/`C` are letter grades; `N` = Not Yet Graded,
  `Z` = Grade Pending, `P` = Grade Pending issued on re-opening after a closure;
  grade can be null. `score` is the DOHMH violation score as published. An
  inspection with no violations appears as a single row with no violation code.
- **Chicago results are not all outcomes.** `No Entry`, `Not Ready`, `Out of
  Business` and `Business Not Located` are administrative results, not food-safety
  findings. Chicago has no structured critical flag: `critical: true` means the
  violation text contains a `PRIORITY VIOLATION` marker; `priority_foundation` and
  `core` markers map to `critical: false`; unmarked older entries are `null`.
- **Missing data is null.** Grades, scores, coordinates and (rarely) Chicago
  licenses can be absent; the plugin returns null rather than guessing.
- **Fetch caps.** If the underlying fetch window is exhausted, rows on the oldest
  fetched date are marked `partial: true` (violation counts may be incomplete), and
  `truncated: true` / `matched` indicate more results may exist. Increase detail
  `limit` or narrow the search before drawing conclusions from counts.
- **Coverage.** Only `nyc` and `chicago`; other cities return an
  `invalid_arguments` ToolError.

## Verification (2027-01-02)

Verified live against both Socrata endpoints from this host:

- **NYC DOHMH Restaurant Inspection Results — `43nn-pn8j`**, base
  `https://data.cityofnewyork.us/resource/43nn-pn8j.json`: HTTP 200. Fields
  `camis, dba, boro, building, street, zipcode, cuisine_description,
  inspection_date, action, violation_code, violation_description, critical_flag,
  score, grade, grade_date, record_date, inspection_type` (plus lat/lon/location).
  Latest inspection observed 2026-12-30. Live-tested SoQL:
  `upper(dba) LIKE upper('%…%')`, `upper(building || ' ' || street) LIKE upper('%…%')`,
  doubled single quotes (`''`) for apostrophes, `$order=inspection_date DESC`,
  and `?camis=…` permalinks.
- **Chicago Food Inspections — `4ijn-s7e5`**, base
  `https://data.cityofchicago.org/resource/4ijn-s7e5.json`: HTTP 200. Fields
  `inspection_id, dba_name, aka_name, license_, facility_type, risk,
  inspection_date, inspection_type, results, violations, latitude, longitude,
  address, zip, city, state`. Latest inspection observed 2026-12-31. `license_` is
  numeric in Socrata (19 rows had a null license at probe time). Live-tested
  `upper(dba_name)/upper(aka_name)/upper(address)` OR-search and `?license_=…`
  permalinks.
- Dataset landing pages returned HTTP 200:
  `https://data.cityofnewyork.us/Health/DOHMH-New-York-City-Restaurant-Inspection-Results/43nn-pn8j`
  and `https://data.cityofchicago.org/Health-Human-Services/Food-Inspections/4ijn-s7e5`.

If results look stale or a call fails, run `dining_status(probe=true)` to see
whether the city endpoint is reachable and what latest inspection date it reports.

## Settings

- `timeout_seconds` (default 20, range 1-60) — per-request Socrata timeout;
  set with `eva config set --force plugins.entries.dining-inspections.settings.timeout_seconds 30`.

## Safety and Attribution

HTTPS only, fixed allowlisted hosts, redirects refused, 8 MB response cap, no API
key, no cache, files, telemetry or subprocesses. Cite the city source and dataset id
when presenting findings. Data are subject to NYC Open Data and City of Chicago Open
Data terms; this plugin is not endorsed by either city.
