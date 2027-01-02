---
title: "Tender Watch Ops — Use when searching EU tenders and US contract awards"
sidebar_label: "Tender Watch Ops"
description: "Use when searching EU tenders and US contract awards"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Tender Watch Ops

Use when searching EU tenders and US contract awards.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/tender-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `tenders`, `procurement`, `ted`, `usaspending`, `contracts`, `eu` |
| Related skills | [`competitor-news-monitor`](../../bundled/research/research-competitor-news-monitor.md), [`news-radar`](../../bundled/research/research-news-radar.md), [`market-desk`](../../bundled/research/research-market-desk.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Tender Watch Ops

Search EU public procurement notices (TED) and awarded US federal contract spending
(USAspending). Plugin `tender-watch`, tools in the `tender` toolset, CLI `eva tender …`.
Both sources are public and keyless.

## When to Use

- "What EU tenders are out for water treatment / IT services / construction?" → `tender_eu`
- Narrow EU tenders by buyer country (`FRA`, `DEU`, `POL`) or CPV code/prefix (`45` for
  construction, `72` for IT) → `tender_eu`
- "Who is winning federal contracts for X?" → `tender_us` (awarded contracts, not open
  solicitations)
- Supplier/competitor research, market sizing from award amounts, monitoring a sector.

## Tools

| Tool | Arguments | Notes |
|---|---|---|
| `tender_status` | — | Sources, limits, whether an optional TED key is set. No network. |
| `tender_eu` | `query` (required), `country` (3-letter ISO alpha-3), `cpv` (2–8 digit prefix/code), `limit` (1–100, default 10) | Builds a TED expert query `FT ~ "..." [AND buyer-country = XXX] [AND classification-cpv = ...] SORT BY publication-number DESC`. POST-only endpoint. |
| `tender_us` | `keyword` (required), `limit` (1–100, default 10) | USAspending `spending_by_award` for awarded contracts (types A–D), sorted by award amount descending. |

CLI: `eva tender status`, `eva tender eu QUERY --country FRA --cpv 45 --limit 10`,
`eva tender us KEYWORD --limit 10`. Add `--json` for the raw object.

## Settings

- `request_timeout_seconds` (default 20, 1–120) — per-request timeout.
- `ted_api_key` (default empty) — **optional**; sent as `X-API-Key` to TED. The TED v3
  Search API is public and keyless (verified 2027-01-02), so no key is required. Never echo
  or log it.

## Practices

1. **TED queries are full text first.** The tool wraps your words in `FT ~ "..."` — pass
   natural search terms, not raw expert syntax (quotes and backslashes are escaped for
   you). Use `country` for a 3-letter ISO alpha-3 code (`FRA`, `DEU`, `POL`), not an EU
   member-state name.
2. **CPV prefixes.** Pass `45` or `45000000`; shorter prefixes get `*` (prefix match).
   Use CPV families for sector scans, exact 8-digit codes for narrow lookups.
3. **Read `timed_out`.** If true, TED's search timed out and the page may be partial —
   say so or narrow the query/country/CPV.
4. **Deadlines and values.** `deadline_date` is the tender deadline date;
   `deadline_timestamp` is the raw deadline-receipt-request timestamp (with timezone).
   `estimated_value` is the first estimated-value-lot number without a currency field —
   don't invent a currency.
5. **USAspending is awarded spending, not open tenders.** Say "awarded contracts" — never
   present `tender_us` results as solicitations, forecasts, or upcoming opportunities.
   Amounts are sorted descending; `has_more` means there are further pages upstream.
6. **Results are as published.** TED notices include modifications (`can-modif`) and
   corrections; check `notice_type` before treating a notice as new. USAspending amounts
   and descriptions can be long and may be revised.
7. **Limits.** `limit` is clamped to 1–100; only page 1 is fetched. On `rate_limited`
   (429) back off. Invalid country/CPV returns `invalid_arguments`; a malformed upstream
   TED query returns `invalid_query` with the upstream message.

## Verify

- `eva tender status` — shows both sources ready without network calls.
- `eva tender eu "water" --limit 1` — `count` ≤ 1, `query.expert_query` wraps your term in
  `FT ~ "..."`, `url` points at `ted.europa.eu`.
- `eva tender us "water" --limit 1` — award amounts present, sorted descending.
- Tool errors arrive as `ToolError` with `reason` (`invalid_arguments`, `invalid_query`,
  `auth`, `rate_limited`, `http`, `network`, `parse`).
