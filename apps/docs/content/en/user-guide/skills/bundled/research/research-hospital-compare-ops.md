---
title: "Hospital Compare Ops — Compare US hospital quality and NHS waits"
sidebar_label: "Hospital Compare Ops"
description: "Compare US hospital quality and NHS waits"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Hospital Compare Ops

Compare US hospital quality and NHS waits.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/hospital-compare-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `health`, `hospitals`, `compare`, `cms`, `nhs`, `wait-times`, `research` |
| Related skills | [`maps`](../../bundled/productivity/productivity-maps.md), [`clinic-coach`](../../optional/research/research-clinic-coach.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Hospital Compare Ops

Hospital quality and waiting-time comparisons through the `hospital-compare`
plugin (toolset `hospital-compare`). US data comes from the keyless CMS Provider
Data API (`Hospital General Information`, dataset `xubh-q36u`); UK waits come
from the third-party, keyless HospitalWaits Public API (NHS England RTT monthly
statistics). Ontario Health and CMS price transparency are link-only notes.

## When to Use

- "Compare hospitals in Vermont / near Berlin, VT" or "what is Mayo Clinic
  Hospital's Medicare rating?" — `hospital_search` then `hospital_detail`.
- Look up a CMS hospital by its 6-digit `provider_id` (for example from a
  previous result or a CMS link) — `hospital_detail`.
- "How long is the NHS wait for trauma & orthopaedics at Hillingdon?" or
  "which trusts have the shortest/longest RTT median wait for gynaecology?" —
  `hospital_waits`.
- "What do the data sources cover and how old is the data?" — `hospital_status`.

**Emergencies:** this is historic comparison data, never a live ER tool. In an
emergency call **911** (US) or **999** (UK); for urgent NHS advice call **111**.
For live Canadian ER waits use the `er-wait` skill/plugin.

Not for: live emergency wait times, appointment booking, price quotes,
individual clinical advice, or treatment recommendations.

## Prerequisites

- `hospital-compare` plugin installed and enabled; tools: `hospital_status`,
  `hospital_search`, `hospital_detail`, `hospital_waits`. CLI:
  `eva hospital status|search|detail|waits`.
- No API keys for either source. `nhs_enabled` (default true) can turn off all
  HospitalWaits calls.

## Quick Reference

| Need | Tool | Notes |
|---|---|---|
| Sources, vintages, disclaimers | `hospital_status` | No network |
| Search US hospitals | `hospital_search(query?, state?, limit?)` | At least one of `query`/`state`; `limit` 1–25 default 10; `state` is 2 letters |
| One US hospital | `hospital_detail(provider_id)` | 6-digit CMS `facility_id`; keep leading zeros |
| NHS RTT waits | `hospital_waits(trust?, query?, specialty?, limit?)` | Modes below; `limit` 1–25 default 25 |

`hospital_waits` modes:

- `specialty` alone → national ranking by median wait for that specialty.
- `trust` + `specialty` → one trust's RTT wait (trust can be slug, name, ODS
  code, postcode, or a distinctive token such as `hillingdon`).
- `query` + `specialty` → waits for matching trusts (per-trust `no_data` shows
  up in `errors` with `partial: true`).
- `trust` or `query` with **no** `specialty` → trust-directory match only;
  wait fields are `null` and a `note` says so. Use this to find the right slug,
  not to answer a wait question.

Common specialty slugs (names/codes are resolved via `/specialties`):
`trauma-orthopaedics`, `general-surgery`, `gynaecology`, `ent`, `cardiology`,
`ophthalmology`, etc. Prefer slugs when known.

## Procedure

1. **Safety check.** If the user describes an emergency, advise 911/999/111
   first. Do not offer hospital ratings as an emergency answer.
2. **US search.**
   - By place: `hospital_search(state="VT")`, optionally with `query="Berlin"`.
   - By name: `hospital_search(query="Mayo", state="AZ")`.
   - Confirm `partial`/`errors`; zero results is a normal empty result.
3. **US detail.** Take `provider_id` exactly as returned (leading zeros matter)
   and call `hospital_detail`. Quote `rating`, `type`, `ownership`,
   `emergency_services`, and the group counts. Explain that `mortality`,
   `safety` and `readmission` values are **counts of CMS measures**
   (`better` / `no_different` / `worse`), not rates or outcomes. State the
   dataset vintage from `dataset.modified` (currently 2026-10-26) and the
   Care Compare link.
4. **UK waits.** Resolve the query:
   - Specialty only: `hospital_waits(specialty="trauma-orthopaedics", limit=10)`.
   - Known trust: `hospital_waits(trust="hillingdon", specialty="trauma-orthopaedics")`.
   - Several trusts: `hospital_waits(query="foundation", specialty="gynaecology")`.
   If the trust name is ambiguous the tool returns `ambiguous_trust` with
   candidates; retry with the slug. Unknown names return `not_found` or
   `invalid_specialty`.
5. **Report.**
   - US: name, city/state, rating (or "not rated"), measure-group counts,
     `dataset.modified`, and the Care Compare URL. Avoid ranking hospitals by
     rating alone.
   - UK: trust, specialty, `wait_weeks` (median), `patients_waiting`, `period`
     (e.g. `RTT-October-2026`, or the `lastUpdated` date in national ranking
     mode), and `last_updated`. Include the attribution: "Source: NHS England
     RTT (Open Government Licence v3.0), compiled by HospitalWaits
     (https://hospitalwaits.co.uk)." Say it is a monthly RTT median, not a
     personal wait or a live queue.
   - Always mention `partial: true` and the relevant `errors` when present.

## Data Caveats

- **CMS (`xubh-q36u`):** historic, self-reported quality data. Verified live
  2027-01-02: 5,435 hospitals; metadata modified 2026-10-26, issued 2025-01-08.
  Overall rating is 1–5 or absent (`null`). Better/no-different/worse are
  counts of measures, not rates; patient-experience and timely/effective-care
  groups publish only measure counts in this dataset. Not every hospital has a
  rating or every measure.
- **HospitalWaits / NHS:** **third-party** free API by Doctor Data Ltd, not
  affiliated with the NHS. Built on monthly NHS England RTT statistics through
  October 2026 (`lastUpdated` 2026-10-31 when verified 2027-01-02). `wait_weeks`
  is the median incomplete-pathway wait; `patients_waiting` is the total waiting
  list. It is **not** a live queue time and individual waits vary. National
  rankings exclude trusts with median 0 or list size &lt;10 (see
  `methodology_note`) and include independent providers; treat rankings as
  Doctor Data Ltd's compilation. Underlying data is OGL v3.0; compilation,
  rankings and derived figures are © Doctor Data Ltd and are not OGL — attribute
  and do not bulk-reuse without arrangement.
- **Source health:** every HospitalWaits response must carry its documented
  envelope (`source`, `publisher`, …). If the response is unavailable or
  doesn't match, `hospital_waits` returns `ToolError` `source_unavailable`
  rather than guessing. `no_data` / unknown names return `not_found`;
  `nhs_enabled=false` returns `nhs_disabled`.
- **Not covered:** CMS price-transparency files (huge, per-hospital, no clean
  API; link only in `hospital_status`), Ontario Health time-spent data (link
  only, not scraped), NHS A&E/DM01 statistics (monthly, not live waits).

## Pitfalls

- Do not include leading zeros lost from `provider_id`; a short id returns
  `invalid_provider_id`. Never invent a provider id.
- `hospital_waits` with no `specialty` returns directory rows with
  `wait_weeks: null` — do not present those as "no wait".
- `period` in national ranking mode is the source `lastUpdated` date, not an
  RTT period label (ranking rows omit it); trust mode returns the RTT label.
- Don't call CMS ratings a ranking or compare them across years without
  checking the dataset vintage.
- `state` must be exactly two letters (`Vermont` returns `invalid_state`).
- The plugin caches responses in-process (`cache_ttl_seconds`, default 300;
  NHS directories at least 1h). Say when data was retrieved if freshness
  matters.

## Verify

- `eva hospital status --json` — sources, dataset vintages, limits,
  disclaimers.
- `eva hospital search --state VT --json` — Vermont hospitals.
- `eva hospital detail 010001 --json` — one CMS record with group counts and
  dataset vintage.
- `eva hospital waits --specialty trauma-orthopaedics --limit 5 --json` —
  national RTT ranking via HospitalWaits.
- `eva hospital waits --trust hillingdon --specialty trauma-orthopaedics --json`
  — single trust RTT wait.
- Offline tests:
  `cd /srv/eva-agent && uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/hospital-compare/tests -q`
