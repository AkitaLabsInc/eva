---
title: "Filings Watch Ops — Use when checking SEC filings and company facts"
sidebar_label: "Filings Watch Ops"
description: "Use when checking SEC filings and company facts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Filings Watch Ops

Use when checking SEC filings and company facts.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/filings-watch-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `filings`, `sec`, `edgar`, `xbrl`, `company-facts`, `research` |
| Related skills | [`market-desk`](../../bundled/research/research-market-desk.md), [`earnings-radar`](../../optional/research/research-earnings-radar.md), [`deep-read`](../../bundled/research/research-deep-read.md), [`position-diary`](../../optional/research/research-position-diary.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Filings Watch Ops

Look up SEC EDGAR filings and XBRL company facts for US-listed companies by ticker.
Plugin `filings-watch`, tools in the `filings` toolset, CLI `eva filings …`. No API key;
SEC requires a descriptive User-Agent (setting `sec_user_agent`).

## When to Use

- "What has this company filed recently?" / "Show me their latest 10-K and 8-Ks" →
  `filings_recent`
- "What was revenue / net income last year?" → `filings_facts` with a concept like
  `Revenues` or `NetIncomeLoss`
- "Which XBRL concepts does this filer report?" → `filings_facts` without `concept`
- Pre-earnings or research checks, cross-checking a claim against a filing.

## Tools

| Tool | Arguments | Notes |
|---|---|---|
| `filings_status` | — | Source URLs, ticker cache state, whether `sec_user_agent` is the default. No network. |
| `filings_recent` | `ticker` (required), `forms` (CSV, e.g. `10-K,10-Q,8-K`), `limit` (1–100, default 10) | Resolves ticker → CIK (ticker map cached), reads `data.sec.gov/submissions/CIK##########.json`, filters `filings.recent` by form; token `10-K` also matches `10-K/A`. |
| `filings_facts` | `ticker` (required), `concept` (optional), `limit` (1–100, default 12) | Reads `data.sec.gov/api/xbrl/companyfacts/CIK##########.json`. Concept match is case-insensitive exact, `us-gaap` → `ifrs-full` → `dei` → others; facts sorted newest `end` first. |

CLI: `eva filings status`, `eva filings recent TICKER [--forms 10-K,8-K] [--limit N]`,
`eva filings facts TICKER [--concept Revenues] [--limit N]`. Add `--json` for the raw object.

## Settings

- `sec_user_agent` (default `Eva Research contact@example.invalid`) — sent as the
  User-Agent to www.sec.gov and data.sec.gov. SEC requires a real contact; the default is a
  placeholder. Replace it before heavy use. Never echo the value in answers.
- `request_timeout_seconds` (default 20, 1–120) — companyfacts JSON can be several MB.
- `ticker_cache_ttl_hours` (default 168, 0–8760; 0 disables cache reads) — ticker map cache
  in the plugin data directory (`company_tickers.json`).

## Practices

1. **Resolve tickers, don't guess CIKs.** `filings_recent`/`filings_facts` resolve the
   ticker through SEC's `company_tickers.json` (cached; `ticker_cache: hit|fetched`).
   Share-class dots/dashes are tried (`BRK.B` ↔ `BRK-B`). Unknown tickers return
   `ticker_not_found` — don't invent a CIK; ask the user to confirm the symbol.
2. **`filings_recent` covers only the recent block.** It reads `filings.recent` (about the
   latest 1000 filings); older filings in `filings.files` are not fetched. Say "recent
   filings" rather than "all filings". `total_recent`, `matched`, `count`, `truncated`
   describe what was scanned and returned.
3. **Form filters include amendments.** `10-K` matches `10-K` and `10-K/A`; `8-K` matches
   `8-K` and `8-K/A`. `items` (e.g. `2.02`) is present for 8-Ks when filed.
4. **Facts are as filed, not adjusted.** `filings_facts` returns values with `unit`,
   `start`/`end`, `form`, `filed`, `accn`, `fy`, `fp`. Different forms (10-Q vs 10-K,
   original vs amendment) can report the same period — read `form`, `filed`, `accn` before
   comparing, and never mix `unit` values (e.g. `USD` vs `shares`). `limit` slices the
   newest facts; `total` is all facts for the concept.
5. **Concept naming.** Use the XBRL name (`Revenues`, `NetIncomeLoss`,
   `EntityCommonStockSharesOutstanding`), not a human phrase. If not found, the tool returns
   `found: false` with suggestions — pick a suggested concept or list concepts with no
   `concept` argument (first 200 names, us-gaap first).
6. **User-Agent and rate limits.** SEC requires a descriptive User-Agent; 401/403 often
   means the agent string was refused — suggest setting `sec_user_agent`. On 429 back off;
   don't poll in tight loops. The ticker map is cached to avoid re-downloading ~700 KB.
7. **Not investment advice.** Report figures with their period and form; suggest reading
   the filing itself for context (follow `url` / `accn`).

## Verify

- `eva filings status` — shows ticker cache state and whether the User-Agent is default.
- `eva filings recent AAPL --limit 1` — `form`, `filing_date`, `accession_number`,
  `url` present; `ticker_cache` is `fetched` first time and `hit` after.
- `eva filings facts AAPL --concept Revenues --limit 1` — `found: true`, one fact with
  `unit`, `end`, `val`, `form`, `filed`.
- Unknown ticker → `ToolError` with `reason=ticker_not_found`.
- Other error reasons: `invalid_arguments`, `not_found`, `auth`, `rate_limited`, `http`,
  `network`, `parse`.
