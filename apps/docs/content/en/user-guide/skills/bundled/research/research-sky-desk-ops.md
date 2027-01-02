---
title: "Sky Desk Ops — Sunrise/sunset, moon phase and current ISS position via keyless sky APIs"
sidebar_label: "Sky Desk Ops"
description: "Sunrise/sunset, moon phase and current ISS position via keyless sky APIs"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Sky Desk Ops

Sunrise/sunset, moon phase and current ISS position via keyless sky APIs.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/sky-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `sky`, `sun`, `sunrise`, `sunset`, `twilight`, `moon`, `moon-phase`, `iss`, `astronomy`, `photography`, `travel`, `research` |
| Related skills | [`nasa-sky-ops`](../../bundled/research/research-nasa-sky-ops.md), [`space-weather-ops`](../../bundled/research/research-space-weather-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`launch-desk-ops`](../../bundled/research/research-launch-desk-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Sky Desk Ops

Sun, Moon and ISS sky data through the `sky-desk` plugin (toolset `sky-desk`:
`sky_status`, `sky_sun`, `sky_moon`, `sky_iss`; CLI `eva sky status|sun|moon|iss`).
All sources are keyless: USNO Astronomical Applications API (primary sun and moon
phases), sunrise-sunset.org (sun fallback), Open Notify iss-now over an explicit
keyless HTTP allowlist (primary ISS) and wheretheiss.at over HTTPS (ISS fallback).

## When to Use

- "What time is sunrise/sunset in Lisbon on 3 March?" or "How much daylight will
  we have?" → `sky_sun`.
- Golden-hour / blue-hour / twilight planning for photography or a hike: use
  `civil_twilight_begin`/`civil_twilight_end` plus sunrise/sunset.
- "Is it polar day or polar night in Tromsø / Svalbard?" → `sky_sun` reports
  `polar_day` / `polar_night` with null rise/set and 1440 / 0 day length.
- "What's the moon phase tonight?" / "When is the next full moon / new moon?" →
  `sky_moon` (phase name, illumination, age, next new/full).
- "Where is the ISS right now?" → `sky_iss` (current sub-satellite lat/lon and
  timestamp).
- "Which source does Sky Desk use, is it keyless, what are the limits?" →
  `sky_status` (no network).

This plugin does **not** geocode: resolve a city/address to latitude/longitude
with the `maps` skill first. It does **not** forecast clouds, weather or aurora
(`weather-alerts`, `space-weather-ops`), predict visible ISS passes, or fetch
APOD/NASA imagery (`nasa-sky-ops`). For precise legal sunrise/sunset use USNO's
own data and legal guidance; these times are planning aids.

## Tools (`eva sky …`)

- `sky_status` — no network. Returns `{ok, plugin, version, toolset, tools,
  verified_on, timeout_seconds, settings, endpoints, sources, limits, caveats,
  notes}`. `sources` lists primary/fallback for sun, moon and ISS with protocol,
  keyless/verified flags and live verification text; `caveats` covers
  upper-limb/refraction, polar day/night, fixed-offset time zones, moon
  approximations, ISS staleness and the HTTP allowlist.
- `sky_sun` — required `lat` (−90..90), `lon` (−180..180, east-positive);
  optional `date` (`YYYY-MM-DD`, 1700-01-01..2100-12-31, default today UTC) and
  `timezone` (fixed UTC offset hours, −12..14, default 0, no DST).
  Calls USNO `GET https://aa.usno.navy.mil/api/rstt/oneday?date=…&coords=lat,lon&tz=0`;
  on any USNO failure falls back to sunrise-sunset.org
  `GET https://api.sunrise-sunset.org/json?lat=…&lng=…&date=…&formatted=0`.
  Returns `{ok, source ('usno' | 'sunrise-sunset.org'), fallback_from, date, lat,
  lon, timezone_offset_hours, sunrise_utc, sunset_utc, solar_noon_utc,
  sunrise_local, sunset_local, solar_noon_local, day_length_minutes,
  civil_twilight_begin, civil_twilight_end, civil_twilight_begin_utc,
  civil_twilight_end_utc, civil_twilight_begin_local, civil_twilight_end_local,
  polar_day, polar_night, precision ('minute' | 'second'), fetched_at, note,
  notes}`. On polar day/night sunrise/sunset are null and day_length_minutes is
  1440 or 0.
- `sky_moon` — optional `date` (`YYYY-MM-DD`, default today UTC). Fetches USNO
  primary phases `GET https://aa.usno.navy.mil/api/moon/phases/date?date=<date−40d>&nump=12`
  (times in Universal Time, minute precision). `phase_name`, `age_days` and
  `illumination_percent` are computed locally for **12:00 UTC** on the date from
  the bracketing USNO phases; `next_full`/`next_new` are USNO times. Falls back
  to a mean synodic month if USNO fails. Returns `{ok, source ('usno+local' |
  'local_approximation'), fallback_from, date, phase_name, illumination_percent,
  age_days, next_full, next_new, previous_new, calculated_for, fetched_at, note,
  notes}`.
- `sky_iss` — no args. Primary: Open Notify
  `http://api.open-notify.org/iss-now.json` (explicit HTTP allowlist; Open
  Notify HTTPS was unreachable when verified 2027-01-02). Fallback:
  wheretheiss.at `https://api.wheretheiss.at/v1/satellites/25544` over HTTPS.
  Returns `{ok, source ('open-notify-http' | 'wheretheiss.at'), lat, lon,
  timestamp, timestamp_unix, altitude_km, velocity_kmh, visibility, fetched_at,
  endpoint, note, notes}`. `altitude_km`, `velocity_kmh` and `visibility`
  (sunlit `daylight`/`eclipsed`) are only present from wheretheiss.at; they are
  null from Open Notify. No people-in-space data is exposed.

CLI (all support `--json`; errors exit 1 with `✗ …`):

```bash
eva sky status --json
eva sky sun 40.7128 -74.006 --date 2027-01-02 --timezone -5 --json
eva sky sun 78.2232 15.6267 --date 2027-06-21
eva sky moon --date 2027-01-02 --json
eva sky iss --json
```

## Reading the Results

- **Time zones.** `*_utc` fields are UTC ISO-8601; `*_local` fields use the
  fixed `timezone` offset (east-positive hours, no DST rules). The date is the
  UTC calendar date of the computation, so local times can land on the previous
  or next calendar day. If the user asks for local time in a DST zone, pass the
  offset in force on that date or present UTC and let them convert.
- **Day length.** `day_length_minutes` is computed from sunrise/sunset. USNO
  times are minute precision (e.g. 560.0 for New York on 2027-01-02); the
  sunrise-sunset.org fallback is second precision (560.0 from 12:20:01–21:40:03).
- **Polar day/night.** `polar_day: true` means the Sun stays above the horizon
  (day length 1440); `polar_night: true` means it stays below (0). Both
  `sunrise_utc`/`sunset_utc` are null. The fallback infers the state from an
  approximate solar declination when it sees placeholder timestamps.
- **Moon.** `phase_name` follows USNO `curphase`-style thresholds: New Moon at
  ~0% illuminated, Full Moon at ~100%, First/Last Quarter at ~50%, otherwise
  waxing/waning crescent or gibbous. Verified 2027-01-02 for 2027-01-02:
  Waning Crescent, 24.8% (USNO `fracillum` 24%), age 24.5 days, next new
  2027-01-07T20:24:00Z, next full 2027-01-22T12:17:00Z. `age_days` is elapsed
  time since the previous new moon; `illumination_percent` uses
  `(1 − cos(angle)) / 2` with the angle interpolated between bracketing USNO
  primary phases. Expect a few percentage points' difference from USNO's own
  `fracillum`.
- **ISS.** `lat`/`lon` are the sub-satellite point at the source `timestamp`.
  The station moves ~7.7 km/s, so treat the position as a snapshot, not a
  prediction; it is not a visible-pass calculation. `visibility` from
  wheretheiss.at is whether the satellite is sunlit, not whether it is visible
  from the ground.

## Sources and Fallbacks (verified live 2027-01-02)

| Need | Primary | Fallback | Notes |
| --- | --- | --- | --- |
| Sun rise/set, transit, civil twilight | USNO `https://aa.usno.navy.mil/api/rstt/oneday` (HTTPS) | sunrise-sunset.org `https://api.sunrise-sunset.org/json` (HTTPS) | USNO returns GeoJSON; `properties.data` is an **object** with `sundata: [{phen, time}]` (not the old text table). Minute precision. |
| Moon phases | USNO `https://aa.usno.navy.mil/api/moon/phases/date` (HTTPS, `nump` 1–99) | Local mean synodic month (29.530588853 d from 2000-01-06 18:14 UTC) | Phase times in UT, minute precision. Phase name/age/illumination computed locally. |
| ISS position | Open Notify `http://api.open-notify.org/iss-now.json` (HTTP, explicit allowlist) | wheretheiss.at `https://api.wheretheiss.at/v1/satellites/25544` (HTTPS) | Open Notify HTTPS was connection-refused on 2027-01-02; only that one HTTP URL is allowed. wheretheiss.at is slower (a few seconds; keep to ~1 req/s). |

- USNO `rstt/oneday` returns HTTP 400 with `{"error": "…"}` for out-of-range
  latitude/date or a year outside 1700–2100. Polar entries are
  `"Object continuously above/below the Horizon"` with `time: null`; there is
  no Rise/Set then.
- sunrise-sunset.org returns `status: "OK"` even at polar day/night, with
  `1970-01-01T00:00:00/01+00:00` placeholder timestamps and `day_length: 0`;
  Sky Desk normalises these to null and sets `polar_day`/`polar_night`.
- Open Notify `astros.json` returned HTTP 200 but its crew list was stale
  (still listing 2024 crews) on 2027-01-02; Sky Desk deliberately does not
  expose people-in-space data. Do not fetch astros.json separately for "who is
  in space" from this plugin's result.

## Caveats and Reporting

- **Rise/set are approximate.** USNO defines sunrise/sunset as the upper edge of
  the Sun's disk on the horizon with average atmospheric refraction, observer at
  sea level on level terrain. Elevation, terrain, buildings, weather and unusual
  refraction can shift times by minutes. Never present them as exact or for
  legal/safety-critical use.
- **Always say which source and precision.** Include `source` (and
  `fallback_from` when set), `fetched_at`, `timezone_offset_hours` and whether
  times are UTC (`*_utc`) or fixed-offset local (`*_local`). If
  `source` is `sunrise-sunset.org` or `local_approximation`, tell the user the
  primary source was unavailable.
- **Moon approximation.** Phase name/illumination/age are local calculations
  for 12:00 UTC; the fallback mean-lunation model can be off by roughly half a
  day to a day. Check `example` behaviour against USNO: on 2027-01-08 USNO
  itself labels the day New Moon at 0% and 2027-01-09 Waxing Crescent at 2%.
- **ISS HTTP exception.** Only `http://api.open-notify.org/iss-now.json` is
  allowlisted over plain HTTP, because its HTTPS endpoint was unreachable. Set
  `allow_http_iss: false` to require HTTPS (wheretheiss.at only). Do not claim
  the position has altitude/velocity/visibility when `source` is
  `open-notify-http` — those fields are null.
- **Limits and date range.** Dates 1700-01-01..2100-12-31; `timezone` −12..14;
  timeout setting `request_timeout_seconds` (1–60, default 15); no API keys, no
  cache, no telemetry. No published hard rate limits were found for these public
  endpoints — call per question, don't poll `sky_iss` in a loop.
- **ToolError reasons.** `invalid_arguments` (bad lat/lon/date/timezone/query
  shape), `network`, `http` (with `status`), `rate_limited` (HTTP 429),
  `not_found`, `bad_upstream_response`, `too_large`, `error` (unexpected).
  A sun lookup only fails after both USNO and sunrise-sunset.org fail; the
  message includes both failures.

## Verification

- `eva sky status --json` (or `sky_status`) is the source of truth for endpoints,
  fallbacks, verified date, limits and caveats; re-check it when a source
  behaves unexpectedly.
- Re-verify live behaviour before changing endpoints: the USNO oneday shape
  already differs from older documentation (`properties.data` object vs string).
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/sky-desk/tests -q`
  (fake fetcher for store tests, monkeypatched `urlopen` for end-to-end/CLI).
