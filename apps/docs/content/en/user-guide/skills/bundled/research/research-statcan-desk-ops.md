---
title: "Statcan Desk Ops — Statistics Canada WDS and Bank of Canada Valet data"
sidebar_label: "Statcan Desk Ops"
description: "Statistics Canada WDS and Bank of Canada Valet data"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Statcan Desk Ops

Statistics Canada WDS and Bank of Canada Valet data.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/statcan-desk-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Canada`, `Statistics`, `Macro`, `Research`, `StatCan`, `Bank of Canada` |
| Related skills | [`macro-calendar`](../../optional/research/research-macro-calendar.md), [`market-desk`](../../bundled/research/research-market-desk.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# StatCan Desk Ops

Pull Canadian statistics through the `statcan-desk` plugin: Statistics Canada cube
metadata and vector data through the Web Data Service (WDS), and Bank of Canada series
and observations through Valet. Toolset `statcan-desk`, CLI `eva statcan …`. No API key.

## When to Use

- "What is the latest CPI / unemployment / GDP reading from Statistics Canada?"
- "What does table 14-10-0287 cover and which vectors does it have?"
- "Get USD/CAD or the Bank of Canada policy rate for a date range."
- "Find the Bank of Canada Valet series id for X."
- Building a Canadian macro brief before a rate decision or release.

## Tools

| Need | Tool | Notes |
|---|---|---|
| Source status / probe | `statcan_status(probe?)` | No network by default; `probe: true` tests WDS and Valet |
| Table metadata | `statcan_cube(product_id)` | WDS `getCubeMetadata`; dimensions, footnotes, counts |
| Data points | `statcan_vectors(vector_ids, latest_n?)` | WDS `getDataFromVectorsAndLatestNPeriods`; up to 20 vectors |
| Valet observations | `boc_series(series, start?, end?, limit?)` | `FXUSDCAD` or comma-separated series; `limit` keeps the latest |
| Valet series search | `boc_lists(kind, query?, limit?)` | `series` or `groups`; filter by id/label/description |

CLI: `eva statcan status|cube|vectors|boc|boc-lists` (all `--json`; `boc` takes
`--start`, `--end`, `--limit`; `status` takes `--probe`).

## Endpoint Verification (2027-01-02)

- **Bank of Canada Valet — verified live.** `GET /valet/observations/{series}/json` and
  `/valet/lists/series/json` returned 200. The format is a **path segment**: use
  `/observations/FXUSDCAD/json`, never `/observations/FXUSDCAD.json`.
- **Statistics Canada WDS — documented, not live-verified from this host.** Paths and
  POST bodies match the official WDS User Guide; live requests returned HTTP 403
  "Security Check". `statcan_status(probe: true)` reports current reachability — run it
  before concluding a WDS table or vector does not exist when a 403/network error appears.

## Settings

- `timeout_seconds` — request timeout, default 20 (1–60).
- `default_latest_n` — periods per vector when `latest_n` is omitted, 1–25 (5).
- `default_boc_limit` — observations returned by `boc_series` when `limit` is omitted,
  1–500 (60).

## Procedure

1. **Status first on a new host or after errors**: `statcan_status(probe: true)` shows
   whether WDS is reachable from here (403 means blocked, not missing data).
2. **Find the table**: `statcan_cube(product_id)` for the table number without dashes
   (e.g. 14100287). Read `title_en`, `start_date`/`end_date`, `frequency`, `dimensions`
   and member names. Dimension member lists are capped at 40 names; `member_count` tells
   you the real total.
3. **Get the numbers**: `statcan_vectors(vector_ids, latest_n)` for up to 20 vector ids.
   Prefer `value_scaled` (applies `decimals` and `scalarFactorCode`) when quoting a
   figure; `value` is raw. Suppressed points (`..`, `x`, `F`, …) have no `value_scaled` —
   report them as suppressed, never as zero.
4. **Bank of Canada series**: use `boc_lists(query=...)` to find a series id, then
   `boc_series(series, start?, end?, limit?)`. Values are strings as published. Always
   pass `start`/`end` for long daily series; without dates the API returns full history
   (capped locally to the most recent `limit`).
5. **Report** with the table/product id or series id, the period (`date`/`refPer`), the
   value, the unit/frequency from metadata or `series`, and the source.

## Licences and Attribution

- Statistics Canada data is published under the Statistics Canada Open Licence; cite
  "Statistics Canada, table &#123;product_id&#125; (&#123;cansim_id&#125;)".
- Bank of Canada Valet data is subject to the Bank's terms — `terms_url` is returned with
  observations; cite "Bank of Canada, Valet series &#123;SERIES&#125;".
- Do not present either source as investment advice.

## Rate Limits and Caching

- WDS: about 50 requests/second server-wide and 25/second per IP; request small batches
  and do not loop over vectors one call at a time.
- Valet: `/lists/series/json` is several MB; call `boc_lists` with `query` and a small
  `limit`. Use `start`/`end` to keep observations small.
- Responses are live with no persistent cache; avoid repeating the same call in one turn.
- WDS may return HTTP 409 during the nightly update window (midnight–08:30 ET); retry
  later rather than treating it as missing data.

## Verification

- Every number is cited with its product/vector or Valet series id, period and unit.
- A 403 from WDS is described as a blocked request, not as "no such table".
- Scaled values come from `value_scaled`; raw `value` is never silently multiplied.
- The WDS/Valet distinction is kept clear (metadata from WDS, Valet series from BoC).
