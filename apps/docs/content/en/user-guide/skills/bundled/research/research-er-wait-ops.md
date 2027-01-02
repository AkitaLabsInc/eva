---
title: "Er Wait Ops — Check Canadian ER wait times and closures"
sidebar_label: "Er Wait Ops"
description: "Check Canadian ER wait times and closures"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Er Wait Ops

Check Canadian ER wait times and closures.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/er-wait-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `health`, `emergency`, `canada`, `wait-times`, `erstat`, `alberta`, `research` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# ER Wait Ops

Canadian emergency-room wait times and closures through the `er-wait` plugin
(toolset `er-wait`): official Alberta Health Services (AHS) data, plus ERstat
(third-party) closures/waits when an ERstat API key is configured. Ontario
Health is a link-only note in `er_status`.

## When to Use

- "What is the ER wait near me / in Calgary / in Alberta right now?"
- "Which ERs are closest and how long is the wait?" — geocode the place first
  with the `maps` skill, then call `er_now` with latitude/longitude.
- "Are any ERs closed or on service disruption?" — `er_closures` (needs an
  ERstat key; free key covers closures).
- Listing facilities in a province with optional distance sorting, or checking
  whether the plugin has an ERstat key configured (`er_status`).

**Emergencies come first.** If the user may be having an emergency, tell them to
call **911** (or go to the nearest emergency department) immediately — do not
delay for a tool call. For non-urgent health advice in Canada, **811**. This
plugin is informational, never medical advice.

Not for: booking, triage advice, diagnosing symptoms, or provinces/regions not
covered by the configured sources.

## Prerequisites

- `er-wait` plugin installed and enabled; tools: `er_status`, `er_hospitals`,
  `er_now`, `er_closures`. CLI: `eva er status|hospitals|now|closures`.
- **AHS is keyless** and covers Alberta only (7 city zones; `Emergency` and
  `Urgent` categories).
- **ERstat needs a key**: free key at https://erstat.ca/account for
  `/closures` and `/coverage`; a research key (free on request) or commercial
  key for `/waits`. Configure `erstat_api_key` or export `ERSTAT_API_KEY`.
  Never invent a key; if `er_status` shows `key_configured: false`, say what is
  missing.
- No geocoding inside the plugin: resolve an address/city to decimal `lat`/`lon`
  with `maps` first.

## Quick Reference

| Need | Tool | Notes |
|---|---|---|
| Source/key/coverage status | `er_status` | No network; shows key state, limits, disclaimers |
| ERs near a point | `er_now(lat, lon, radius_km?, province?, limit?)` | `radius_km` 1–100 default 50; open ERs sorted by distance then wait; `closures` separate |
| Facilities in a province | `er_hospitals(province?, lat?, lon?, radius_km?, limit?)` | `limit` 1–25 default 25; AHS includes `Urgent` urgent-care centres labelled `category: "Urgent"` |
| Closures / disruptions | `er_closures(province?, limit?)` | ERstat key required; `limit` 1–50 default 50 |

## Procedure

1. **Safety first.** If symptoms sound urgent, stop and advise 911. Do not make
   the user wait for a lookup.
2. **Check the source** (`er_status`) when unsure whether ERstat is configured
   or whether the requested province is covered. Remember: without an ERstat
   key, only Alberta (AHS) data is available.
3. **Resolve location.** Use `maps` to geocode the user's address/city to
   `lat`/`lon`; never guess coordinates. For a province-wide list, call
   `er_hospitals(province="AB")`.
4. **Fetch the smallest useful call.**
   - Nearby: `er_now(lat, lon, radius_km=...)`. It returns `results` (open /
     non-closure ERs, nearest first; AHS `Urgent` rows are excluded from
     `results` and noted) and `closures` (closed/disruption rows with
     `distance_km`). `status: "unknown"` rows are included in `results` with
     `wait_minutes: null` — say the wait is unavailable rather than implying a
     short wait.
   - List: `er_hospitals` (with `lat`/`lon` for nearest sorting, optional
     `radius_km`).
   - Closures only: `er_closures`.
5. **Read `partial` and `errors`.** If `partial: true`, name what failed
   (for example ERstat waits need a research key, or AHS was unreachable).
   Never hide a partial result.
6. **Report.** For each ER: facility name, city, `wait_minutes` (or "wait
   unavailable"), `status`, `distance_km` when present, `category` if `Urgent`,
   `basis` for ERstat rows (`live`/`predicted`/`typical`), and `source` +
   `retrieved_at`. Surface the `attribution` (ERstat's free tier requires a
   visible link to https://erstat.ca). Include the caveat that times are
   estimates and can change quickly.

## Data Caveats

- **AHS (official, Alberta):** `WaitTime` is `"X hr Y min"` or `"Wait times
  unavailable"` → `wait_minutes: null` with a note. `status` becomes `open` when
  a wait parses, otherwise `unknown` (the feed's `SiteOpen` flag was false for
  every row when verified and is ignored). No per-row timestamp (`updated:
  null`). `basis: "published"`. AHS estimates run from triage assessment to
  being seen by a physician — not total ED time — and do not apply to
  critically ill or injured patients.
- **AHS urgent-care rows** (`Category: "Urgent Care"`, under the feed's
  top-level `Urgent` key) are urgent-care centres, not full emergency
  departments. `er_hospitals` returns them with `category: "Urgent Care"`;
  `er_now` excludes them from `results` and notes how many were skipped.
- **ERstat (third-party):** keyless probes on 2027-01-02 returned HTTP 401 for
  `/closures` and `/coverage`, HTTP 403 for `/waits`. Wait rows carry `basis`:
  `live` is a published reading; `predicted` and `typical` are **modelled**
  numbers (do not call them live); `closed` / `none` usually have
  `wait_minutes: null`. `attribution` must be shown; free tier is
  non-commercial with a visible link to erstat.ca.
- **Coverage:** AHS = Alberta only. ERstat = Canada-wide per its `/coverage`
  endpoint, but access depends on key tier (closures/coverage with free key,
  waits with research/commercial). Ontario Health's time-spent page is linked
  in status only and is not scraped.
- **Ontario fallback (learned 2027-01-02, Niagara):** when ERstat is
  unconfigured, several Ontario health systems publish live ER waits on their
  own pages — Niagara Health via its Oculys widget
  (`nhs-predict.oculys.com`), mirrored per-site by ontariowaits.ca (hospital's
  own estimate-from-triage figure, rounded up to the half hour, typically
  "updated N min ago") and erwaittimes.ca. Procedure: fetch the hospital's
  page or a mirror, report facility, city/address, live wait, `status`,
  source and retrieved_at, attribute both the hospital and the mirror, and
  never present mirror figures as plugin-sourced or official-API data. Both
  Niagara Falls and Welland EDs are 24h; Niagara Health Urgent Care Centres
  (Fort Erie, Port Colborne, 10 a.m.–8 p.m.) are the minor-issue alternative.
  Worked example 2027-01-02 ~10:45 EST: Welland ~6 h vs Greater Niagara
  (Niagara Falls) ~3½ h — with a ~32 min vs ~10 min drive from Dain City,
  Niagara Falls was the better total-time choice despite distance.
- **Merging:** with an ERstat key, rows are de-duplicated by province +
  normalized name; AHS stays authoritative for Alberta waits and ERstat fills
  closures, coordinates and non-Alberta rows. Closure-only ERstat rows may have
  `lat: null` and are excluded from `er_now` distance ranking.

## Pitfalls

- **Never invent a wait time.** Missing → `null`; say "wait time unavailable".
- Do not treat `status: "unknown"` as open-and-fast.
- Do not promise non-Alberta coverage when ERstat isn't configured; the call
  raises `ToolError` `erstat_key_missing`.
- `er_now` requires `lat` and `lon`; missing/invalid coordinates return
  `invalid_location`. `radius_km` is clamped to 1–100 (default 50).
- Missing ERstat waits with a free key can still yield closure-only rows
  (`partial: true`); with no rows at all the call returns `erstat_key_insufficient`.
- Cache is in-process (`cache_ttl_seconds`, default 60); a value can be up to a
  minute old, and source feeds themselves lag.

## Verify

- `eva er status --json` — sources, key state, coverage, limits, disclaimers.
- `eva er hospitals --province AB --json` — AHS Alberta rows (7 zones; works
  without a key, `partial: true` because ERstat closures are unavailable).
- `eva er now --lat 51.05 --lon -114.10 --radius 20 --json` — Calgary example;
  requires `lat`/`lon`.
- `eva er closures --province NS --json` — needs `erstat_api_key` or
  `ERSTAT_API_KEY`.
- Offline tests:
  `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/er-wait/tests -q`
