---
title: "Time Desk Ops — Convert times, look up zones and plan meeting overlaps"
sidebar_label: "Time Desk Ops"
description: "Convert times, look up zones and plan meeting overlaps"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Time Desk Ops

Convert times, look up zones and plan meeting overlaps.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/time-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `time`, `timezone`, `meeting`, `scheduling`, `calendar`, `travel` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md), [`meeting-action-items`](../../bundled/productivity/productivity-meeting-action-items.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Time Desk Ops

Timezone lookup, conversion and meeting-overlap planning through the `time-desk`
plugin (toolset `time-desk`): `time_status`, `time_lookup`, `time_now`,
`time_convert`, `time_overlap`. CLI:
`eva time status|lookup|now|convert|overlap`.

## When to Use

- Turning a city or place name into an IANA timezone before scheduling.
- Telling the user the current local time somewhere.
- Converting a meeting time between zones, including next/previous-day shifts.
- Finding common weekday 09:00–17:00 business-hour overlap for 2–6 zones.
- Planning travel calls, handoffs or reminders across regions.
- Not for authoritative legal, aviation or safety-critical timekeeping: zone
  boundaries and DST rules are only as current as the host's tzdata; verify
  against the official source when it matters.

## Quick Reference

| Need | Tool | Arguments |
|---|---|---|
| Sources/tzdb/limits/caveats | `time_status` | none (no network) |
| Place → timezone | `time_lookup` | `place` (≥2 chars), `limit` 1–10 (default 5) |
| Current local time | `time_now` | `zone` (IANA name) |
| Convert a datetime | `time_convert` | `when`, `from_zone`, `to_zone` or `to_zones` (≤8 total) |
| Common business hours | `time_overlap` | `zones` 2–6 IANA names, `date`? UTC `YYYY-MM-DD` |

`time_lookup` returns `{ok, provider, place, limit, count, results, source_url,
attribution, note}` with each result `{name, admin1, country, country_code,
lat, lon, timezone, population}`. It calls the keyless Open-Meteo Geocoding API
(location data based on GeoNames; free for non-commercial use). Two-character
names match exactly, 3+ characters by prefix; single-character and empty
searches return no results (the plugin rejects `<2` chars). Append
`, Country` or `, Region` to disambiguate.

`time_now` returns `{ok, zone, local_time, utc_time, utc_offset, offset_minutes,
abbreviation, date, weekday}` with ISO 8601 strings carrying explicit offsets.

`time_convert` returns `{ok, from: {zone, local_time, utc, utc_offset,
abbreviation, date, weekday, ambiguous}, to: [{zone, local_time, utc,
utc_offset, abbreviation, date, weekday, day_shift}], count, notes}`.

- Naive `when` (e.g. `2027-01-04T09:00`) is wall time in `from_zone`; `when`
  with `Z` or an explicit offset is an absolute instant and `from` normalizes it
  into `from_zone`.
- `day_shift` is target local date minus `from` local date in days (e.g. `+1`).
- Date-only `when` is rejected (`invalid_datetime`) because it is ambiguous.
- A naive time in a DST spring-forward gap returns a ToolError
  (`nonexistent_local_time`); an ambiguous fall-back time uses the earlier
  occurrence (fold=0), sets `from.ambiguous: true` and adds a note.

`time_overlap` intersects 09:00–17:00 local Mon–Fri windows for 2–6 zones within
a **UTC calendar date** (`date`, default today UTC; `date_basis` says so) and
returns `{ok, date, date_basis, date_defaulted, business_hours, zones: [{zone,
local_9_17, offset}], overlap_hours: [{start_utc, end_utc, duration_minutes,
local_times: {zone: "HH:MM"}}], none, note}`. `zones[].offset` is the zone's UTC
offset at 12:00 UTC on that date; `local_times` are local clocks at `start_utc`.
It handles half/quarter-hour offsets exactly and ignores holidays.

CLI:

```bash
eva time status [--json]
eva time lookup --place PLACE [--limit N] [--json]
eva time now --zone IANA_ZONE [--json]
eva time convert --when ISO --from IANA_ZONE --to ZONE[,ZONE...] [--json]
eva time overlap --zones ZONE[,ZONE...] [--date YYYY-MM-DD] [--json]
```

## Procedure

1. **Resolve places before converting.** For "3pm in Toronto to Berlin", call
   `time_lookup` for Berlin (and Toronto if starting from a place name) to get
   the IANA `timezone`; don't guess zone names like `Europe/Berlin` from memory
   when the tool can confirm them. If the user already gives an IANA zone, skip
   the lookup — `time_now`/`time_convert`/`time_overlap` are local and free.
2. **Convert with the wall-clock convention made explicit.** If the user gives a
   local meeting time ("9am Toronto"), pass it naive with `from_zone` and list
   every target in `to_zones`; read `day_shift` to catch next-day results
   (e.g. Toronto → Tokyo crosses into `+1`). If they give a UTC/offset time,
   pass it with `Z`/offset — it is treated as an absolute instant.
3. **Watch DST boundaries.** On a spring-forward gap the conversion returns
   `nonexistent_local_time`: tell the user that time does not exist locally and
   offer a valid time instead of silently shifting. On a fall-back ambiguity the
   tool picks the earlier occurrence and flags `ambiguous`; mention it when the
   meeting falls in that hour.
4. **Find meeting overlap for groups.** Pass 2–6 zones and the UTC date in
   question to `time_overlap`. Translate `overlap_hours` into each participant's
   local clock using `local_times`, and mention the local weekdays when a UTC
   date straddles date lines (the tool checks each zone's own Mon–Fri, which can
   include a previous/next local date). If `none: true`, propose alternative
   dates or a shorter window outside 9–5 rather than claiming a slot exists.
5. **State the date basis.** `time_overlap` evaluates one UTC calendar day;
   late-afternoon Americas / next-day Asia meetings can fall on the following
   UTC date. If the user asks for "Tuesday in Toronto", check which UTC date
   covers that local Tuesday before trusting the result.
6. **Handle errors honestly.** Invalid zones return `invalid_zone`; invalid
   dates `invalid_date`; invalid counts/places `invalid_place`/`invalid_limit`.
   Never invent offsets, zone names or DST behaviour — call `time_status` to
   confirm tzdb availability and use `time_lookup` to resolve a place.

## Caveats

- **Zones change.** Timezone boundaries, names and DST rules are political and
  can change at short notice (e.g. countries abolishing DST or redrawing
  boundaries). The plugin uses only the host IANA tz database via Python
  `zoneinfo`; it invents no rules. `time_status` reports tzdb version, zone
  count and availability. For historical dates or far-future planning, confirm
  the host tzdata is current; future changes cannot be known until published.
- **Geocoding is approximate.** `time_lookup` returns Open-Meteo/GeoNames
  candidates; a large country, state or even city can span multiple timezones,
  and the listed `timezone` is a representative point, not a boundary ruling.
  For border towns, remote regions or travel itineraries, verify locally.
- **Meeting overlap is a planning aid, not a calendar.** It checks 09:00–17:00
  local Mon–Fri only; it has no holiday, weekend-shift or lunch-break data, and
  `local_9_17` is fixed (no configurable hours). DST transition days are handled
  from tzdata but rare zones whose business window itself is skipped are omitted.
- **Open-Meteo usage terms.** The hosted geocoding API is keyless and free for
  non-commercial use; commercial use needs an Open-Meteo subscription key.
  Location data is based on GeoNames — keep attribution when publishing results.
- **No network for time math.** `time_now`, `time_convert` and `time_overlap`
  work offline from the host tz database; only `time_lookup` makes one HTTPS
  GET to `geocoding-api.open-meteo.com`.

## Verification

- `eva time status --json` → `ok: true`, geocoding endpoint, timezone backend
  `zoneinfo.ZoneInfo`, `available: true`, zone count, limits
  (`lookup_max_limit: 10`, `convert_max_zones: 8`, `overlap_min_zones: 2`,
  `overlap_max_zones: 6`), caveats naming tzdata, boundaries and holidays.
- `eva time lookup --place Toronto --json` → results with `country_code: "CA"`,
  `timezone: "America/Toronto"` (live 2027-01-02).
- `eva time now --zone America/Toronto --json` → offset `-05:00` (EST) in
  January, `-04:00` (EDT) in July; `weekday` in English.
- `eva time convert --when 2027-01-04T09:00 --from America/Toronto --to Europe/London,Asia/Tokyo --json`
  → London `14:00+00:00` (day_shift 0), Tokyo `23:00+09:00` (day_shift 0);
  `2027-01-04T23:30` → Tokyo `2027-01-05T13:30:00+09:00`, day_shift `+1`.
- `eva time overlap --zones America/Toronto,Europe/London --date 2027-01-04 --json`
  → `overlap_hours: [{start_utc: 2027-01-04T14:00:00+00:00, end_utc:
  2027-01-04T17:00:00+00:00, duration_minutes: 180, local_times: {Toronto
  09:00, London 14:00}}]`, `none: false`; `--date 2027-01-02` (Saturday) →
  `none: true`.
- Live endpoints/shape checked 2027-01-02: Open-Meteo geocoding
  `?name=Toronto&count=2&language=en&format=json` returned HTTP 200 with
  `results` rows carrying `latitude`, `longitude`, `country`, `country_code`,
  `admin1`, `timezone`, `population`; `name=T` and unknown names returned no
  `results` key; `count=0` returned HTTP 400 with
  `Parameter count must be between 1 and 100.`; `zoneinfo` resolved 598 zones
  on this host with `TZDATA_VERSION` present.
- Offline tests:

  ```bash
  cd /srv/eva-agent
  timeout 300 env UV_CACHE_DIR=/srv/eva-home/cache/uv uv run --no-project \
    --with pytest --with pydantic --python /usr/pkg/bin/python3.14 \
    python -m pytest /srv/eva-market/plugins/time-desk/tests -q
  ```
