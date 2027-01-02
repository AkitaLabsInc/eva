---
title: "Volcano Watch Ops — Check USGS volcano alert levels and notices"
sidebar_label: "Volcano Watch Ops"
description: "Check USGS volcano alert levels and notices"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Volcano Watch Ops

Check USGS volcano alert levels and notices.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/volcano-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `volcano`, `usgs`, `hans`, `eruption`, `alert`, `research` |
| Related skills | [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`fire-watch-ops`](../../bundled/research/research-fire-watch-ops.md), [`air-watch-ops`](../../bundled/research/research-air-watch-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Volcano Watch Ops

USGS Volcano Hazards Program alert status through the `volcano-watch` plugin:
elevated volcanoes, the US volcano list with current status, and one volcano's
detail plus newest HANS notice. Keyless public HANS API; USGS-monitored US
volcanoes and US territories only. Informational only.

**Official observatory warnings prevail.** Alert levels and aviation color codes
are official USGS values, but HANS interim updates may lag observatory activity.
For eruptions and life-safety decisions follow the official observatory (AVO,
HVO, CVO, CalVO, YVO, NMI) and the USGS Volcano Hazards Program. **Do not use
this plugin for aviation decisions** — pilots and dispatchers must use official
NOTAMs, SIGMETs, volcanic ash advisories and observatory advisories.

## When to Use

- "Which US volcanoes are currently at ADVISORY/WATCH/WARNING or
  YELLOW/ORANGE/RED?" → `volcano_elevated`.
- "What is Kilauea / Great Sitkin / Mount St. Helens's current alert level?" →
  `volcano_list --query Kilauea` then `volcano_detail`.
- "List monitored Alaska / Hawaii / California volcanoes" → `volcano_list`
  with `region`.
- Look up a Smithsonian vnum's coordinates, observatory, status and latest
  notice → `volcano_detail`.
- A morning brief or hazard check wants a quick US volcano status snapshot.

`volcano-watch` neither geocodes nor maps; resolve places with `maps` first if
needed. For global (non-USGS) volcanoes, Smithsonian GVP
(&lt;https://volcano.si.edu/>) is link-only in this plugin — do not present GVP
information as if the plugin fetched it. For earthquakes, wildfires, severe
weather or general hazards use `hazard-watch-ops`, `fire-watch-ops`,
`weather-alerts` or `air-watch-ops` as appropriate.

## Tools (`eva volcano …`)

- `volcano_status` — offline metadata (no network): verified HANS endpoints
  and docs URL, coverage, alert level / color code vocabularies, limits
  (`volcano_list` limit ≤ 100, default 50; timeout), Smithsonian GVP link-only
  context, and safety caveats.
- `volcano_elevated` — `getElevatedVolcanoes` (YELLOW/ORANGE/RED and/or
  ADVISORY/WATCH/WARNING). Returns `{ok, fetched_at, source, count, volcanoes,
  source_url, attribution, caveats, note}`. Each volcano: `{vnum, name,
  observatory, observatory_abbr, alert_level, color_code, updated,
  notice_type, notice_id, notice_url, notice_data_url, url, hans_url}`.
  An empty list is valid ("none currently elevated").
- `volcano_list` — `getUSVolcanoes` joined by `vnum` with
  `getMonitoredVolcanoes` status. Optional `query` (case-insensitive volcano
  name substring), optional `region` (case-insensitive USGS region substring,
  e.g. `Alaska`, `Alaska - Aleutians`, `Hawaii`, `Washington`, `Oregon`,
  `California`, `Northern Mariana Islands`, `American Samoa`), `limit` 1–100
  (default 50). Returns `{ok, fetched_at, source, count, total, limit,
  truncated, filters, volcanoes, errors, source_urls, attribution, caveats,
  note}`. Each volcano: `{vnum, name, observatory, observatory_abbr,
  volcano_cd, region, lat, lon, elevation_m, nvews_threat, icao_coordinates,
  alert_level, color_code, updated, url, volcano_url, hans_url}`. The API has
  **no state field** — filter with `region`, not `state`. If the monitored
  status join fails the list still returns with the failure in `errors`.
- `volcano_detail` — requires `vnum` (1–6 digits; normally six, e.g. `311120`
  for Great Sitkin; find it with `volcano_list`). Returns `{ok, fetched_at,
  source, volcano, warnings, source_urls, attribution, caveats, note}`. The
  `volcano` record has `{vnum, name, observatory, observatory_abbr, volcano_cd,
  region, lat, lon, elevation_m, nvews_threat, icao_coordinates, alert_level,
  color_code, updated, status_available, status_source, status_notice_url,
  description (HTML stripped, capped 1200 chars), description_truncated, url,
  volcano_url, hans_url, hans_data_url, volcano_image_url, newest_notice_url,
  latest_notice}`. `latest_notice` (`{notice_id, title, type, type_code,
  sent_utc, url, highest_alert_level, highest_color_code, highest_note,
  volcano_codes, summary, summary_truncated}`) is `null` when HANS returns no
  notice. Status and notice lookups are supplementary: failures are listed in
  `warnings` and detail still returns. Unknown vnum → `ToolError`
  (`reason: not_found`); malformed vnum → `invalid_arguments`.
- **CLI:** `eva volcano status|elevated|list|detail` (all support `--json`;
  `list` takes `--query`, `--region`, `--limit`; `detail` takes positional
  `VNUM`). Errors print `✗ …` and exit 1.

Every tool returns a `hermes_sdk.ToolError` (never raises) with
`details.reason` on failure (`invalid_arguments`, `not_found`, `network`,
`http`, `too_large`, `bad_upstream_response`, `error`). Quote `fetched_at`,
`updated` and the official source when reporting.

## Normalization and missing data

- `alert_level` is uppercased: `NORMAL`, `ADVISORY`, `WATCH`, `WARNING`
  (USGS also publishes `UNASSIGNED` during monitoring outages; preserved).
- `color_code` is uppercased: `GREEN`, `YELLOW`, `ORANGE`, `RED`
  (`UNASSIGNED` preserved).
- **Null is not NORMAL.** In `volcano_list`, `alert_level`/`color_code` are
  `null` when no current `getMonitoredVolcanoes` row exists for that vnum — do
  not tell the user the volcano is normal/green. `volcano_detail` exposes
  `status_available: false` for the same case.
- `updated` is ISO 8601 UTC from USGS `sent_unixtime` (falling back to the
  published timestamp string).
- `latest_notice.highest_alert_level` / `highest_color_code` are notice-wide
  maxima and may belong to another volcano in a multi-volcano notice; use the
  per-volcano `alert_level`/`color_code` for current status.
- `region` is the USGS region string; there is no `state` field.

## Source URLs (verified live 2027-01-02)

Base `https://volcanoes.usgs.gov/hans-public/api/volcano`, docs
&lt;https://volcanoes.usgs.gov/hans-public/api/volcano/>:

- `getUSVolcanoes` → 170 entries (including 19 Northern Mariana Islands,
  3 American Samoa; one unnumbered entry with `vnum` `0`).
- `getMonitoredVolcanoes` → 69 status rows: 67 with `vnum` plus 2
  observatory-wide rows with null `vnum` (`Alaskan Volcanoes`, `Cascade
  Range`); filtered out of joins.
- `getElevatedVolcanoes` → 3 rows: Great Sitkin `311120` WATCH/ORANGE,
  Kilauea `332010` ADVISORY/YELLOW, Ahyi Seamount `284141` ADVISORY/YELLOW.
- `getVolcano/{vnumOrVolcanoCd}` → detail (accepts vnum or USGS code like
  `ak277`; unknown returns HTTP 200 **empty body** → `not_found`).
- `newestForVolcano/{vnumOrVolcanoCd}` → newest notice (camelCase fields:
  `noticeHtml`, `noticeTitle`, `noticeType`, `sentUtc`, `sent_unixtime`,
  `noticeId`, `noticeUrl`, `noticeHighestAlertLevel`,
  `noticeHighestColorCode`, `noticeSections`, `volcanoCdsCsv`; unknown or
  notice-less returns HTTP 200 empty body → `latest_notice: null`).
- **Not HANS routes:** `getVolcanoes` and `getVolcanoAlertLevel/{vnum}` return
  HTTP 200 JSON `{"error": "Did not find volcano/..."}`. Do not code or promise
  those endpoints; status comes from the monitored/elevated lists.
- Smithsonian GVP: &lt;https://volcano.si.edu/> — link-only, not integrated.

## Practices

- **Confirm the source and timestamp.** State the observatory and `updated`
  time; HANS lists can lag interim observatory updates.
- **Never upgrade or invent status.** Do not infer `NORMAL`/`GREEN` from a
  missing row, and do not infer an alert level from a notice's title.
- **Aviation is out of scope.** Refer aviation users to official NOTAMs,
  SIGMETs, VAAs and observatory advisories.
- **US coverage only.** Say so when asked about a volcano outside USGS HANS
  coverage and link Smithsonian GVP rather than guessing status.
- **No polling loops.** Each call is live and un-cached; keep frequency modest
  and respect USGS infrastructure. No files or personal data are stored.

## Verify

- `eva volcano status --json` — offline endpoints, coverage, limits, caveats.
- `eva volcano elevated --json` — current elevated volcanoes with normalized
  `alert_level`/`color_code` and `updated`.
- `eva volcano list --region Hawaii --json` — Hawaii volcanoes with joined
  status; check `errors` is empty and `alert_level` nulls are honest.
- `eva volcano detail 311120 --json` — Great Sitkin detail, coordinates,
  observatory, status join and `latest_notice`.
- `eva volcano detail 000000 --json` — expect exit 1 with `✗ … not found`.
- Offline tests:
  `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/volcano-watch/tests -q`
