---
title: "Travel Safe Ops — UK FCDO government travel advice: country index, advice and warnings"
sidebar_label: "Travel Safe Ops"
description: "UK FCDO government travel advice: country index, advice and warnings"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Travel Safe Ops

UK FCDO government travel advice: country index, advice and warnings.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/travel-safe-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `travel`, `safety`, `advice`, `warnings`, `fcdo`, `govuk`, `countries`, `research` |
| Related skills | [`trip-planner`](../../bundled/productivity/productivity-trip-planner.md), [`weather-alerts`](../../bundled/research/research-weather-alerts.md), [`maps`](../../bundled/productivity/productivity-maps.md), [`flight-desk-ops`](../../bundled/productivity/productivity-flight-desk-ops.md), [`news-radar`](../../bundled/research/research-news-radar.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Travel Safe Ops

UK Foreign, Commonwealth & Development Office (FCDO) travel advice through the
`travel-safe` plugin (toolset `travel-safe`: `travel_status`, `travel_countries`,
`travel_advice`, `travel_warnings`; CLI `eva travel status|countries|advice|warnings`).
Data comes from the keyless, public, read-only **GOV.UK Content API** — no API key,
no account, no invented risk scores.

## When to Use

- "What is the UK travel advice for France / Russia / Nigeria?" → `travel_advice`.
- "Are there any travel warnings or advisories for &lt;country>?" →
  `travel_warnings` (quoted wording + official `alert_status`).
- "Which countries does the FCDO have advice for?" / "Find the slug for the
  United States / UAE / Côte d'Ivoire" → `travel_countries`.
- "What does the FCDO say about entry requirements, health, safety and security
  in &lt;country>?" → `travel_advice` sections (plain text, 2000 chars each).
- "Where does Travel Safe get its data, how many countries, what are the
  caveats?" → `travel_status` (no network).

This plugin is **UK FCDO advice only**, written for UK nationals (British
citizens). If the user is a US, Canadian or other citizen, say so and point them
to their own government's advice: `travel_status` lists the US State Department
advisories page/RSS and Global Affairs Canada page. Do not use for legal or
medical advice, visa applications, live security incidents or news
(`news-radar` / `event-impact`), weather warnings (`weather-alerts`) or booking
(`trip-planner`).

## Tools (`eva travel …`)

- `travel_status` — no network. Returns `{ok, plugin, version, toolset, tools,
  verified_on, timeout_seconds, settings, endpoints, sources, limits, docs_url,
  caveats, notes}`. `sources.uk_fcdo` documents the GOV.UK Content API
  (coverage: 226 country pages when verified 2027-01-02, keyless, HTTPS,
  fields, rate-limit notes, live verification).
  `sources.other_governments` gives the US State Department (link + verified RSS
  feed) and Global Affairs Canada (link-only; connection timed out from this
  host on 2027-01-02).
- `travel_countries` — optional `query` (≤80 chars; matched locally against
  name, slug, title and FCDO synonyms, case/accent-insensitive: `america` →
  USA, `dubai` → united-arab-emirates, `côte` → cote-d-ivoire) and `limit`
  (1–200, default 50). Fetches the index
  `GET https://www.gov.uk/api/content/foreign-travel-advice` and reads
  `links.children`. Returns `{ok, source, query, limit, count, matched, total,
  truncated, results, fetched_at, source_url, note, notes}`; each result is
  exactly `{slug, name, url}` (alphabetical by name; `url` is the official
  GOV.UK page).
- `travel_advice` — required `country` (slug or name/synonym, ≤80 chars).
  Slug-like input (e.g. `france`, `usa`, `South Korea` → `south-korea`,
  `Côte d'Ivoire` → `cote-d-ivoire`) is fetched directly with one request;
  otherwise names/synonyms are resolved via the index. Returns `{ok, source,
  country, country_slug, title, updated, reviewed_at, change_description,
  alert_status, warnings_hint, summary_short, section_count, sections,
  source_url, api_url, fetched_at, note, notes}`.
  Each section is `{title, slug, text_short, text_length, text_truncated, url}`
  — every `details.parts` entry, HTML converted to plain text, `text_short`
  capped at 2000 chars. `summary_short` is the first 500 chars of the
  `summary` or `warnings-and-insurance` part. `alert_status` is FCDO's official
  structured flag list (may be `[]`). `warnings_hint` is a quoted
  `advise against` excerpt from the summary part only, or null.
- `travel_warnings` — required `country`. Scans the `Summary` /
  `Warnings and insurance` and `Safety and security` sections and returns exact
  quoted excerpts: `kind: "advisory"` for `advise against`/`advises against`/
  `advised against`/`advising against`, `kind: "warning"` for any `warning`
  mention in a paragraph without advisory wording. Returns `{ok, source,
  country, country_slug, updated, source_url, alert_status, official_alert,
  count, advisory_count, warning_count, excerpts_truncated, excerpts,
  fetched_at, note, notes}`. Each excerpt: `{section, section_slug, url, kind,
  matched_terms, text}` (paragraph ≤600 chars, or a windowed exact excerpt with
  `…` around the match). Up to 12 excerpts, advisories first. `ToolError`
  reason `no_warnings` when no official flag and no matching wording exist.

CLI (all support `--json`; errors exit 1 with `✗ …`):

```bash
eva travel status --json
eva travel countries --query korea --limit 10 --json
eva travel advice france --json
eva travel advice "United States"
eva travel warnings russia --json
eva travel warnings quietland
```

## Workflow

1. Resolve the country with `travel_countries` if unsure of the slug/synonym.
2. Call `travel_advice` for the structured page: `updated`, `reviewed_at`,
   `alert_status`, summary and sections. Quote sparingly — each section is long;
   summarise and point to `section.url`.
3. Call `travel_warnings` when the user asks about warnings/advisories. Report
   `alert_status` as the **official FCDO flag** (e.g.
   `avoid_all_travel_to_whole_country`) and the quoted excerpts as quoted text.
4. Always cite `source_url`, `updated` and say the advice is **for UK
   nationals** and the **official GOV.UK page prevails**.

## Sources and Live Verification (2027-01-02)

- **Index:** `GET https://www.gov.uk/api/content/foreign-travel-advice` → HTTP
  200 JSON (~302 KB); `links.children` had **226** country pages, each with
  `base_path` `/foreign-travel-advice/<slug>`, `title` `"<Country> travel
  advice"`, `web_url`, `public_updated_at`, `details.country {name, slug,
  synonyms}`.
- **Country:** `GET https://www.gov.uk/api/content/foreign-travel-advice/<slug>`
  → HTTP 200 JSON. France returned `details.parts` =
  `warnings-and-insurance` ("Warnings and insurance"), `entry-requirements`,
  `safety-and-security`, `health`, `getting-help` (some countries add
  `regional-risks`); `details.alert_status = []`;
  `details.updated_at = 2026-12-18T16:35:32Z`. Russia returned
  `alert_status = ["avoid_all_travel_to_whole_country"]`; Ukraine returned
  `["avoid_all_travel_to_parts", "avoid_all_but_essential_travel_to_parts"]`.
  **The live first part is "Warnings and insurance", not the older "Summary"
  slug**; both are handled by `summary_short`, `warnings_hint` and
  `travel_warnings`.
- **Errors:** an unknown slug returned HTTP 404. Responses carried
  `cache-control: max-age=10, public` and no RateLimit headers; the Content API
  is public/read-only and needs no API key. No published numeric rate limit was
  found; the plugin makes 1–3 requests per call with no cache.
- **US State Department (link-only):**
  `https://travel.state.gov/_res/rss/TAsTWs.xml` returned HTTP 200 `text/xml`
  (~561 KB, 218 items, newest `pubDate` 2027-01-01); the advisories HTML page
  returned HTTP 403 to a non-browser client. US-specific; not integrated.
- **Canada (link-only):** `https://travel.gc.ca/travelling/advisories` resolved
  DNS but the HTTPS connection timed out from this host on 2027-01-02; no
  keyless JSON/RSS API verified.

## Caveats and Reporting

- **For UK nationals.** FCDO advice is written for British citizens travelling
  from the UK. Other nationalities should check their own government's advice;
  never present FCDO flags as another country's official warning.
- **Advice changes frequently.** Always report `updated` (and `reviewed_at` when
  present) and `source_url`. If the user needs to rely on it, tell them to check
  the official page — it prevails over this plugin's snapshot.
- **No invented classification.** `alert_status` is FCDO's own structured
  metadata; an empty list means no flag was set, not "safe". `warnings_hint` and
  `travel_warnings` are quoted wording. `kind: "warning"` includes generic uses
  such as "without warning" or "warning signs" — do not present those as
  advisories. There is no risk score or level in this plugin.
- **Generic warning mentions mean `travel_warnings` often returns something.**
  France has no `alert_status` and no advisory wording, but its safety section
  mentions "warning" twice, so `travel_warnings` returns two `warning`-kind
  excerpts (advisory_count 0). Present them as context only. A `no_warnings`
  ToolError means neither official flags nor any matching wording were found —
  still check the official page before saying "no warnings".
- **Section text is abridged.** HTML is converted to plain text with
  `html.parser` (entities decoded; scripts/styles dropped; links, formatting
  and attached documents omitted). Each section is capped at 2000 chars —
  check `text_truncated` / `text_length` and open `section.url` for full text.
- **Lookup behaviour.** Slug-like inputs are tried directly first; a 404 falls
  through to the index. `korea` is ambiguous (North Korea / South Korea) and
  returns reason `ambiguous` with candidates; `United States`, `UAE`, `Dubai`,
  `America` resolve via FCDO synonyms to `usa` / `united-arab-emirates`.
  Unknown names return `not_found` with a hint to use `travel_countries`.
- **Limits.** `limit` 1–200 (default 50); `query`/`country` ≤80 chars;
  timeout setting `request_timeout_seconds` (1–60, default 15); no API key, no
  cache, no telemetry, no subprocesses; stdlib `urllib` + `html.parser` only.
- **ToolError reasons.** `invalid_arguments`, `not_found`, `ambiguous`,
  `no_warnings`, `network`, `http` (with `status`), `rate_limited` (HTTP 429),
  `bad_upstream_response`, `too_large`, `error`.

## Verification

- `eva travel status --json` (or `travel_status`) is the source of truth for
  coverage, endpoints, other-government links, limits and caveats.
- Live checks that matter: the index `links.children` shape, `details.parts`
  slugs (warnings-and-insurance vs summary), `details.alert_status`, and
  `updated_at`. Re-probe before changing parsing.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/travel-safe/tests -q`
  (fake fetcher for store tests, monkeypatched `urlopen` for end-to-end/CLI).
