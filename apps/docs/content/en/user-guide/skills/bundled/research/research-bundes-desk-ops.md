---
title: "Bundes Desk Ops — German holidays, Autobahn data and DWD warnings"
sidebar_label: "Bundes Desk Ops"
description: "German holidays, Autobahn data and DWD warnings"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Bundes Desk Ops

German holidays, Autobahn data and DWD warnings.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/bundes-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Germany`, `Holidays`, `Autobahn`, `DWD`, `Weather`, `Research` |
| Related skills | [`eu-macro-desk-ops`](../../bundled/research/research-eu-macro-desk-ops.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`maps`](../../bundled/productivity/productivity-maps.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Bundes Desk Ops

Pull German public data through the `bundes-desk` plugin: public holidays from
feiertage-api.de, live Autobahn roadworks/warnings/closures/webcams/charging from the
Autobahn App API, and current official DWD weather warnings (JSONP payload). Toolset
`bundes-desk`, CLI `eva bundes status|holidays|autobahn|warnings`. Everything is
keyless.

## When to Use

- "Which public holidays fall in Germany / Berlin / Bavaria in 2027? Is Frauentag a holiday in BE?"
- "What roadworks, closures, traffic warnings, webcams or EV chargers are reported on the A1 right now?"
- "Are there DWD weather warnings in North Rhine-Westphalia / Hesse / all of Germany?"
- "What are the winter/ice warnings today?" (DWD `GLÄTTE`, `STURM`, `BÖEN`, …)

Do not use for train/local transit disruptions, live speed cameras, or official
hazard warnings outside Germany's borders; non-verified sources are link-only.

## Tools

| Need | Tool | Notes |
|---|---|---|
| Source status / limits | `bundes_status` | No network; verified sources, formats, state codes, DWD level legend |
| Holidays | `bundes_holidays(year, state?)` | `year` 2020–2035; 2-letter state code optional; no state → nationwide (`NATIONAL`) only |
| Autobahn | `bundes_autobahn(road, service, limit?)` | `road` e.g. `A1`; `service`: roadworks (default), warnings, closures, webcams, charging; `limit` 1–25 |
| DWD warnings | `bundes_warnings(state?, limit?)` | 2-letter state code optional; `limit` 1–25; DWD state codes NS/NRW/SA mapped to NI/NW/ST in `state_code` |

CLI: `eva bundes status`; `eva bundes holidays <year> [--state CODE]`;
`eva bundes autobahn <road> [roadworks|warnings|closures|webcams|charging] [--limit N]`;
`eva bundes warnings [--state CODE] [--limit N]`. All support `--json`.

State codes: `BW` Baden-Württemberg, `BY` Bayern, `BE` Berlin, `BB` Brandenburg,
`HB` Bremen, `HH` Hamburg, `HE` Hessen, `MV` Mecklenburg-Vorpommern, `NI` Niedersachsen,
`NW` Nordrhein-Westfalen, `RP` Rheinland-Pfalz, `SL` Saarland, `SN` Sachsen,
`ST` Sachsen-Anhalt, `SH` Schleswig-Holstein, `TH` Thüringen.

## Endpoint Verification (2027-01-02)

- **feiertage-api.de — verified live, keyless JSON.**
  `GET https://feiertage-api.de/api/?jahr=2027&nur_land=BE` returned 10 Berlin holidays
  as `{name: {datum, hinweis}}`; `GET /api/?jahr=2027` returned all 16 state codes plus
  `NATIONAL`. An unknown `nur_land` (e.g. `XX`) returns JSON `null` with HTTP 200.
  Free community service derived from Wikipedia's German holiday table — not an official
  government API.
- **Autobahn App API — verified live, keyless JSON.**
  Base `https://verkehr.autobahn.de/o/autobahn`. `GET /` returns `{roads: ["A1", ...]}`.
  Live data endpoints verified: `/A1/services/roadworks` (181 items),
  `/A1/services/warning` (5), `/A1/services/closure` (14), `/A1/services/parking_lorry`,
  `/A1/services/electric_charging_station` (31). **Use singular `warning`/`closure`/
  `webcam`:** plural `/warnings`, `/closures`, `/webcams` returned empty stubs while the
  singular paths returned data. Unknown roads answer HTTP 200 with empty lists, so the
  plugin validates `road` against the live roads list.
  - Items carry `identifier`, `title`, `subtitle`, `description` (list), `coordinate
    {lat, long}`, `isBlocked` (string `"true"`/`"false"`), `future`, `display_type`;
    warnings add `startTimestamp`, `abnormalTrafficType`, `averageSpeed`,
    `delayTimeValue`, `source` (e.g. `inrix`); charging adds `startTimestamp` (date
    string). `endTimestamp` is not always present. Webcam lists were empty in probes;
    fields `imageurl`/`linkurl`/`operator` follow the bundesAPI OpenAPI model.
- **DWD WarnWetter — verified live, keyless, JSONP.** `GET https://www.dwd.de/DWD/warnungen/warnapp/json/warnings.json`
  returns `application/json` with body `warnWetter.loadWarnings({...});`. After stripping
  the wrapper the JSON has `time` (epoch ms), `warnings` (region id → list),
  `vorabInformation` (advance notices), `copyright: "Copyright Deutscher Wetterdienst"`.
  Warning fields: `state`, `stateShort`, `regionName`, `event`, `headline`,
  `description`, `instruction`, `level` (1–4), `type`, `start`/`end` (epoch ms),
  `altitudeStart`/`altitudeEnd`. DWD uses `NRW`, `NS`, `SA` for NW, NI, ST.

## Settings

- `timeout_seconds` — per-request timeout, 1–60 (default 20).

## Procedure

1. **Check the source list** if unsure: `bundes_status` (no network) shows verified
   endpoints, formats and the DWD level legend.
2. **Holidays**: call `bundes_holidays(year)` for nationwide holidays or
   `bundes_holidays(year, "BY")` for a state (includes nationwide + state-specific
   holidays; some carry a `note`, e.g. Mariä Himmelfahrt only in Catholic communities).
   State omitted → only `NATIONAL`; say "nationwide" rather than implying state coverage.
   Include `note` when present (it qualifies the holiday).
3. **Autobahn**: pass a road id (`A1`, `A3`, `A99`) and service. `warnings` is live
   traffic (queueing, delays; `delay_minutes`, `traffic_type`, `data_source`); `closures`
   is planned/current closures; `roadworks` is construction; `charging` lists EV charging
   sites (`start` is a date string); `webcams` links are third-party (`image_url`,
   `link_url`) and never fetched. Empty `items` with `total: 0` is a normal "nothing
   reported" answer, not an error. Report `total`/`truncated` when you show only the top
   `limit`.
4. **DWD warnings**: call `bundes_warnings()` or `bundes_warnings(state="NW")`. Sort is
   level descending, then start. State filters accept `NI`/`NW`/`ST` and map DWD's
   `NS`/`NRW`/`SA`; `warnings[].advance` marks `vorabInformation` (advance notice).
   Report `level` with DWD's wording (1 Wetterwarnung, 2 markante Wetterwarnung,
   3 Unwetterwarnung, 4 extremes Unwetter) and the region/event; times are UTC ISO-8601.
5. **Report** source, attribution, timestamp (`fetched_at`, `issued` for DWD) and caveats.
   Warnings are informational — point people to DWD/authorities for decisions.

## Licences and Attribution

- **Autobahn App API**: data from Autobahn GmbH des Bundes; cite "Autobahn GmbH des
  Bundes — Autobahn App API". Warning items may include third-party (INRIX) traffic data
  (`data_source: "inrix"`); keep that attribution when quoting.
- **DWD**: © Deutscher Wetterdienst; the payload carries `copyright`. DWD open data
  terms apply (check deutscherwetterdienst.de); cite "Deutscher Wetterdienst (DWD)".
- **feiertage-api.de**: free community service (also for commercial use per its site),
  derived from Wikipedia's German holiday table; not official. Cite
  "feiertage-api.de"; verify official state law for legal purposes (e.g. employment,
  school closures).
- Webcam images/links belong to their operators; return links only.

## Rate Limits and Caching

- All sources are keyless and responded quickly; still keep requests sequential and
  avoid repeating identical calls in one turn (reuse returned data).
- Autobahn payloads can be large (A1 roadworks ~300 KB); the plugin caps the body at
  4 MB and returns only `limit` items. Autobahn calls make a small extra `GET /` to
  validate the road id — normal.
- DWD `warnings.json` is ~280 KB at quiet times and grows in severe weather; body cap
  still applies. No persistent cache — `fetched_at`/`issued` tell you how fresh the data is.
- On HTTP 429/5xx report the upstream failure; don't loop retries.

## Verification

- Holiday answers state the year and scope (`national` vs state code/name); include
  `note` qualifiers and say the source is feiertage-api.de, not official law.
- Autobahn answers name the road, service, `total` and how many are shown; don't imply
  an empty list means the road is clear of all hazards (only that the API reports none).
- DWD answers include `level`, `event`, `region`, `state`, and `issued`; mention
  `advance: true` rows as advance notices. Never describe DWD warnings as a safety
  guarantee.
- State code mismatches: if a user says "NRW" or "Lower Saxony", pass `NW` / `NI` to the
  tools (DWD's own short codes are mapped internally).
