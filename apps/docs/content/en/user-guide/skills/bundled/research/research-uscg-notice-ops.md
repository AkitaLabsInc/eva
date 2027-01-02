---
title: "Uscg Notice Ops — Check USCG marine notices, recalls and NWS marine alerts"
sidebar_label: "Uscg Notice Ops"
description: "Check USCG marine notices, recalls and NWS marine alerts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Uscg Notice Ops

Check USCG marine notices, recalls and NWS marine alerts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/uscg-notice-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `marine`, `uscg`, `nws`, `boating`, `safety`, `recalls`, `alerts`, `notices`, `research` |
| Related skills | [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`hazard-watch-ops`](../../bundled/research/research-hazard-watch-ops.md), [`tide-watch-ops`](../../bundled/research/research-tide-watch-ops.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# USCG Notice Ops

U.S. marine safety information through the `uscg-notice` plugin: active
NOAA/NWS marine alerts, U.S. Coast Guard Boating Safety recalls, and USCG
NAVCEN daily Local Notice to Mariners (LNM) open discrepancies and temporary
changes — all from verified keyless public sources.

## When to Use

- The user asks about active marine warnings for U.S. waters ("any Small Craft
  Advisory or Gale Warning on Lake Michigan / the Atlantic / Florida?").
- A boating, fishing, ferry or coastal trip check needs current NWS marine
  alerts by marine area code or zone (`uscg_alerts`).
- The user asks whether a boat, engine or equipment model has a USCG safety
  recall (`uscg_recalls`, e.g. by company, model, MIC or recall number).
- You need open aid-to-navigation discrepancies or temporary changes for a
  USCG district or waterway (`uscg_notices`, e.g. missing/damaged buoys,
  lights off station, discontinued aids).
- A pre-departure or trip-planning workflow needs authoritative links to
  weekly LNMs, Broadcast Notices to Mariners, MSIBs or USCG news.

Not for: live distress, navigation decisions, search-and-rescue, VHF/NAVTEX
replacement, or non-U.S. waters (NWS marine alerts cover U.S. marine zones; for
Canada see ECCC/hazard-watch, for other countries use their hydrographic or
weather authority). The LNM XML is **not** the complete weekly LNM, and the
recalls page is only the latest 25 rows.

## Tools (`eva uscg …`)

All four tools live on the `uscg-notice` toolset. Stdlib `urllib` only; HTTPS,
per-request timeout, descriptive browser-compatible User-Agent, response caps
(8 MiB JSON, 12 MiB XML, 2 MiB HTML). Handlers return `ToolError` (never
raise); CLI failures exit `1` with `✗ …`.

### `uscg_status`

No arguments, **no network**. Returns `{ok, plugin, version, keyless,
coverage, sources, link_only, unavailable, timeout_seconds, limits,
attribution, safety, disclaimers, caveats, notes}`. Lists the four verified
sources (NWS alerts, NWS marine zones reference, USCG recalls, NAVCEN LNM
XML), link-only resources, blocked URLs, limits and caveats.

### `uscg_alerts`

Arguments: `area` (NWS marine area code), `zone` (NWS marine zone id),
`event` (local case-insensitive event-name substring, e.g. `"gale"`,
`"Small Craft Advisory"`), `limit` (1–25, default 10).

- Reads `https://api.weather.gov/alerts/active` with
  `status=actual&message_type=alert`, plus exactly one of `area=<code>`,
  `zone=<id>` or `region_type=marine` (default when neither `area` nor `zone`
  is given).
- `area` accepts only the NWS marine area enumeration: `AM, AN, GM, LC, LE,
  LH, LM, LO, LS, PH, PK, PM, PS, PZ, SL` (e.g. `LM` Lake Michigan, `PZ`
  Pacific, `AN` Atlantic North). It is **not** a state code. `zone` is
  `[A-Z]{3}[0-9]{3}` (e.g. `ANZ335`, `LMZ740`, `PZZ135`). `area` + `zone` is
  rejected locally with `invalid_request` (NWS also rejects this combination
  with HTTP 400).
- Returns `{ok, filters: {area, zone, event}, limit, count, matched, alerts,
  updated, source: "NOAA/NWS", url, attribution, note, safety}`.
- Each alert: `{id, event, event_codes, headline, severity, urgency,
  certainty, areas, area_desc, onset, effective, expires, ends, sent,
  description_short, instruction_short, sender, url, source: "NWS marine"}`.
  `areas` splits `areaDesc` on `;`; `event_codes` prefers the NWS codes (SCY,
  GLW, SRW, BWY, UPW, MWS, …); `description_short`/`instruction_short` are
  HTML-stripped and capped at 400/300 chars.
- `event` is filtered locally after fetching the full active set; the API has
  no server-side `limit`. `matched` is post-filter total, `count` is returned
  rows.
- No matches returns `{ok: true, count: 0, alerts: [], note: "No active NWS
  marine alerts matched at fetch time…"}` — **not** a safety guarantee.
- Errors: `invalid_area`, `invalid_zone`, `invalid_request`, `invalid_query`,
  `invalid_limit`, `bad_upstream_response`, `network`, `http`, `rate_limited`.

### `uscg_recalls`

Arguments: `query` (optional local filter), `limit` (1–25, default 10).

- Reads `https://uscgboating.org/content/recalls.php` (keyless HTML table; no
  JSON/RSS feed was found) and parses the header row `Number, MIC, Company
  Name, Model Name, Problem 1, Opened On`.
- **Only the first page is read — the 25 most recent recalls.** `query` is a
  case-insensitive substring filter over recall number, MIC, company, model,
  problem and opened date **on that page only**. No match is not proof that an
  older recall does not exist; point the user to `https://uscgboating.org/`.
- Returns `{ok, query, limit, count, matched, page_size, total_records,
  recalls, source: "USCG Boating Safety", url, site, attribution, note,
  safety}`. `page_size` = rows on the fetched page (25 live); `total_records`
  = site's full count (1,706 live) or null.
- Each recall: `{id, title, company, mic, model, date, summary, url, source:
  "USCG Boating Safety"}`. `title` is `"{number}: {company} — {model}"`;
  `date` is the opened date (`YYYY-MM-DD`); `summary` is the `Problem 1` cell
  (often blank → null); `url` opens the `recalls-details.php?id=...` page with
  disposition, units and campaign dates.
- Errors: `invalid_query`, `invalid_limit`, `bad_upstream_response`,
  `network`, `http`, `rate_limited`.

### `uscg_notices`

Arguments: `kind` (`all`, `discrepancy` or `temporary`; `temporary_change`
also accepted), `district` (USCG district number 1–20), `query` (local
case-insensitive substring), `limit` (1–20, default 10).

- Reads `https://navcen.uscg.gov/sites/default/files/xml/lnms/LNM.xml`
  (~2.7 MB, declared WINDOWS-1252, keyless) — the **Daily LNM Open
  Discrepancies and Temporary Changes** file. It lists only **open**
  discrepancies (e.g. `MISSING/TRUB`, `STRUCT DEST`, `LT EXT`, `OFF STATION`)
  and temporary changes (e.g. `DISCONTINUED FOR DREDGING`).
- Returns `{ok, kind, district, query, limit, count, matched, totals:
  {discrepancies, temporary_changes, all}, lnm_week, notices, source: "USCG
  NAVCEN", url, page, attribution, note, safety}`. `lnm_week` is the published
  week designation (e.g. `"11/25"`); totals are full-file counts after
  normalization.
- Each notice: `{id, kind, aid_name, aid_type, district, light_list_number,
  waterway, latitude, longitude, status, chart: {number, name} | null,
  bnm_reference, lnm_start, cross_reference, url, source: "USCG NAVCEN"}`.
  `kind` is `discrepancy` or `temporary_change`; `latitude`/`longitude` are
  signed decimal degrees converted from `DD-MM-SS.sssN/W` (null if unusable);
  `lnm_start` is the published `MM/YY` string; `cross_reference` comes from
  the aid block when present.
- `query` matches id, aid name/type, waterway, status, light-list number,
  chart number/name, BNM reference, LNM start and cross-reference.
- Errors: `invalid_kind`, `invalid_district`, `invalid_query`,
  `invalid_limit`, `bad_upstream_response`, `network`, `http`, `rate_limited`.

**This is not the weekly LNM.** For complete notices (PDFs by district) and
Broadcast Notices to Mariners use the links in `uscg_status` /
`eva uscg status`.

## CLI

```text
eva uscg status [--json]
eva uscg alerts [--area XX] [--zone ZONE] [--event TEXT] [--limit N] [--json]
eva uscg recalls [--query TEXT] [--limit N] [--json]
eva uscg notices [--kind all|discrepancy|temporary] [--district N] [--query TEXT] [--limit N] [--json]
```

CLI failures exit `1` with `✗ …`.

## Source and Licence Notes (verified live 2027-01-02)

- **NOAA/NWS alerts API**: `GET https://api.weather.gov/alerts/active?status=actual&message_type=alert&region_type=marine`
  → HTTP 200, 259 active marine alerts at ~17:22 UTC (Small Craft Advisory
  169, Gale Warning 55, Brisk Wind Advisory 24, Heavy Freezing Spray Warning
  7, Storm Warning 3, Marine Weather Statement 1). `area=LM` → 2 SCY;
  `zone=ANZ335` → 1 SCY. `GET https://api.weather.gov/zones/marine` → 699
  zones (130 offshore, 569 coastal, ids `[A-Z]{3}[0-9]{3}`). Keyless;
  descriptive User-Agent required. Docs:
  `https://www.weather.gov/documentation/services-web-api`.
- **USCG Boating Safety recalls**: `GET https://uscgboating.org/content/recalls.php`
  → HTTP 200, 30,571 bytes, "Records Found: 01706", 25 rows on page 1 (newest
  `26MF0631`, IKON BOATS LLC, opened 2026-12-11); detail page
  `recalls-details.php?id=26MF0339` → 200. Keyless HTML; page params
  `pageNum_allRecalls`/`totalRows_allRecalls` exist but the site's `company=`
  search returned the unfiltered list on probe, so filtering is done locally.
- **USCG NAVCEN LNM XML**: `GET https://navcen.uscg.gov/sites/default/files/xml/lnms/LNM.xml`
  → HTTP 200, `application/xml`, 2,675,383 bytes, `<WEEK>11/25</WEEK>`,
  4,123 `DISCREPANCY` and 147 `TEMPORARY_CHANGE` records. Keyless but
  **WAF-sensitive**: a plain descriptive UA received HTTP 403, while
  `Mozilla/5.0 (compatible; Eva-USCG-Notice/0.1; contact@example.invalid)`
  received HTTP 200. `www.navcen.uscg.gov` paths were 403/404 and old `/lnm`
  paths are gone; use the bare host and current Drupal paths
  (`/local-notices-to-mariners-by-cg-district`,
  `/broadcast-notice-to-mariners`, `/subscribe-email-rss-feeds`).
- **Link-only:** weekly LNM PDFs
  (`https://navcen.uscg.gov/local-notices-to-mariners-by-cg-district`), BNM
  (`https://navcen.uscg.gov/broadcast-notice-to-mariners`; VHF Ch 16/22 plus
  district/sector GovDelivery RSS from
  `https://navcen.uscg.gov/subscribe-email-rss-feeds`), MSIBs
  (`https://uscg.mil/Homeport/Marine-Safety-Information-Bulletins`), USCG news
  (`https://news.uscg.mil/`).
- **Not viable on 2027-01-02:** `news.uscg.mil` and
  `https://www.uscg.mil/Resources/Boating-Safety/` returned HTTP 403 from the
  Eva host; the `uscg.mil` ArticleCS RSS endpoint returned an empty body, an
  empty channel, or an unrelated Navy channel. **No USCG news RSS is used.**
- Plugin code is MIT; U.S. Government works are generally public domain, but
  credit the U.S. Coast Guard and NOAA/NWS and do not imply endorsement.

## Safety Caveats

**Not a live distress or navigation service.** Every response carries this
`safety` line; repeat the substance whenever the user is making a decision:

- For emergencies, call **VHF Channel 16 (Mayday)**, 911, or the nearest Coast
  Guard unit. Do not attempt to coordinate rescue through this plugin.
- **Official USCG Broadcast Notices to Mariners (VHF Ch 16/22, NAVTEX),
  Local Notices to Mariners, and NWS marine warnings/forecasts prevail** over
  anything returned here. Point the user to the link-only official pages when
  conditions matter.
- NWS marine alerts are automatic feeds and can lag, be updated/cancelled, or
  omit local hazards. Quote the `updated` timestamp and the alert's `expires`,
  `onset`, `severity` and `headline`; do not add your own severity ratings.
- The NAVCEN XML lists only **open discrepancies and temporary changes**; a
  closed or permanent change, bridge closure, and many short-term hazards
  appear only in weekly LNMs, BNMs or MSGs.
- `recalls.php` shows only the **latest 25 recalls** (1,706 total at
  verification). Absence from the first page is not proof of no recall.
- An empty result means "no matching entries in the queried feed at fetch
  time" — **never** "safe" or "no hazards". State exactly what was queried.
- U.S. coverage only for `uscg_alerts` (NWS marine zones). LNM notices cover
  U.S. waters; recalls are USCG Boating Safety (U.S.).

## Practices

- Name the source and timestamp: `updated` for NWS alerts, `total_records` /
  `page_size` for recalls, `lnm_week` for LNM XML. Distinguish the snapshot
  from "now".
- Report the event name verbatim (`Small Craft Advisory`, `Gale Warning`,
  `Storm Warning`, …); `severity` is NWS's own (`Minor`, `Moderate`, …), not
  yours. Don't upgrade "Small Craft Advisory" to "storm".
- `uscg_alerts(area=...)` needs a **marine area code**, not a state; resolving
  "Lake Michigan" → `LM`, "Pacific" → `PZ` is fine, but if unsure omit `area`
  and filter with `event`, or use `zone` when the user knows it. Never invent a
  zone id.
- For recalls, quote the recall number, company, model and date, and link the
  detail `url`. If the user needs the defect/disposition, tell them to open
  the detail link (the plugin does not fetch it).
- For LNM notices, report the aid name, district, status and waterway; the
  XML's `status` strings are abbreviations (`MISSING/TRUB`, `STRUCT DEST`,
  `LT EXT`) — explain them only cautiously and quote them as published.
- Call out link-only authoritative sources rather than implying the plugin
  covers weekly LNMs, BNMs or MSIBs.
- No caching or background polling; every call hits the live services. The
  LNM XML is ~2.7 MB and NWS marine alerts ~1 MB — call only when needed and
  keep limits modest.

## Verify

```bash
eva uscg status --json
eva uscg alerts --json                          # region_type=marine
eva uscg alerts --area LM --limit 5 --json      # Lake Michigan marine area
eva uscg alerts --zone ANZ335 --json
eva uscg alerts --event "Small Craft" --json
eva uscg recalls --limit 5 --json
eva uscg recalls --query "sea doo" --json
eva uscg notices --kind temporary --district 7 --limit 5 --json
# offline tests (no network):
cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/uscg-notice/tests -q
```

Live probe (2027-01-02): NWS region_type=marine → 200 (~259 alerts),
`area=LM` → 2, `zone=ANZ335` → 1; recalls.php → 200 (1,706 total, 25 on first
page); NAVCEN LNM.xml → 200 (2.67 MB, 4,123 discrepancies + 147 temporary
changes, week `11/25`); news.uscg.mil → 403 (no USCG news RSS used).
