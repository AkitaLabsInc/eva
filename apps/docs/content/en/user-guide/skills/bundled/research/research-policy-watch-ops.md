---
title: "Policy Watch Ops — Use when tracking US and UK policy or bills"
sidebar_label: "Policy Watch Ops"
description: "Use when tracking US and UK policy or bills"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Policy Watch Ops

Use when tracking US and UK policy or bills.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/policy-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `policy`, `regulation`, `federal-register`, `congress`, `govuk`, `legislation` |
| Related skills | [`news-radar`](../../bundled/research/research-news-radar.md), [`fact-check`](../../bundled/research/research-fact-check.md), [`legal-brief`](../../optional/research/research-legal-brief.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Policy Watch Ops

Search US federal documents (Federal Register), US bills (Congress.gov) and UK content
(GOV.UK) together. Plugin `policy-watch`, tools in the `policy` toolset, CLI
`eva policy …`. Federal Register and GOV.UK are keyless; Congress.gov requires a free API key.

## When to Use

- "What's the latest federal rule/notice about X?" → `policy_search` with
  `sources="federal_register"` (or default)
- "Any bills on X in Congress?" → `policy_search` with `sources="congress"` — read the
  coverage note first (see below)
- "What does the UK government say about X?" → `sources="govuk"` or `uk`
- Cross-country policy scans, tracking a topic over time, briefing prep.

## Tools

| Tool | Arguments | Notes |
|---|---|---|
| `policy_status` | — | Sources, limits, whether the Congress.gov key is set. No network. |
| `policy_search` | `query` (required), `sources` (CSV; aliases `fr`, `uk`, `all`; empty = all three), `limit` (1–100 **per source**, default 10) | Returns `{query, sources_requested, sources_ok, limit_per_source, count, results, totals, errors, partial, notes}`. Results: `{source, id, title, date, type, url, summary, meta}`. |

CLI: `eva policy status`, `eva policy search QUERY --sources federal_register,congress,govuk
--limit 10`. Add `--json` for the raw object.

## Settings

- `congress_api_key` — **required for the congress source only**; free key from
  api.congress.gov. Sent as `X-Api-Key`, never in URLs/errors. Federal Register and GOV.UK
  work without it.
- `request_timeout_seconds` (default 15, 1–120) — per-request timeout.

## Practices

1. **Congress.gov is a recent-title filter, not full-text search.** The v3 `/bill`
   endpoint has no keyword search. `policy-watch` fetches the latest page of bills (max
   250) and keeps those whose title contains every query word. Use short, specific queries
   (`"water"`, `"data privacy"`) and never present the result as "all bills on X" — say
   "recent bills whose title matches". Check `notes.congress` for how many bills were
   scanned and matched.
2. **Missing Congress key is graceful.** With the default all-source search, `congress` is
   skipped and reported in `errors` (`reason: missing_api_key`, `partial: true`) while
   Federal Register and GOV.UK still return results. If the user explicitly asks only for
   Congress and no key is set, the tool returns a `ToolError` — tell them a free key from
   api.congress.gov goes in `congress_api_key`.
3. **Read `partial` and `errors`.** A failing source never hides the others; when
   reporting, mention which sources answered and which failed. `totals` are per-source
   reported totals (or null); `count` is what was returned.
4. **`limit` is per source.** An all-source search can return up to 3×limit rows. Federal
   Register items are newest first (`order=newest`); GOV.UK is relevance-ranked; Congress
   is the API's default order.
5. **Check `type` and `source`.** Federal Register `type` distinguishes Rule / Proposed
   Rule / Notice; GOV.UK mixes guidance, news, consultations, publications; Congress `url`
   points to congress.gov and `meta.latest_action` gives status.
6. **Be accurate about dates.** `date` is publication date (FR), public timestamp date
   (GOV.UK), or latest action/introduced/update date (Congress). Don't imply a proposed
   rule is final or a bill is law.
7. **Not legal advice.** Summarise and quote sources; suggest a lawyer or official source
   for decisions. On `rate_limited` back off; on `invalid_arguments` check query length
   (max 200) and source names.

## Verify

- `eva policy status` — shows which sources are ready and whether the Congress key is set.
- `eva policy search "water" --limit 1 --sources federal_register,govuk` — returns up to 2
  results, `partial: false`, `errors: {}`.
- `eva policy search "water" --sources congress` — with a key: `notes.congress` present;
  without: `ToolError` with `reason=missing_api_key`.
- Tool errors arrive as `ToolError` with `reason` (`invalid_arguments`, `missing_api_key`,
  `auth`, `invalid_query`, `rate_limited`, `http`, `network`, `parse`).
