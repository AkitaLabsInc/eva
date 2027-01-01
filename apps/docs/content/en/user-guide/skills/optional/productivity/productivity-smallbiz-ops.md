---
title: "Smallbiz Ops — Run a small business week: cash, jobs, customers, stock"
sidebar_label: "Smallbiz Ops"
description: "Run a small business week: cash, jobs, customers, stock"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Smallbiz Ops

Run a small business week: cash, jobs, customers, stock.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/productivity/smallbiz-ops` |
| Path | `optional-skills/productivity/smallbiz-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Small Business`, `Operations`, `Cashflow`, `Customers`, `Stock` |
| Related skills | [`receipt-runner`](../../bundled/productivity/productivity-receipt-runner.md), [`founder-desk`](../../optional/productivity/productivity-founder-desk.md), [`file-curator`](../../bundled/productivity/productivity-file-curator.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Smallbiz Ops Skill

The weekly operating sheet for a shop, trade or studio: cash in/out from the records given,
jobs or orders pipeline, customer follow-ups owed, and stock that needs reordering — dated,
sourced, and actionable Monday morning. It keeps the owner's own books tidy; it is not an
accountant and gives no tax advice.

## When to Use

- "Monday ops sheet for the business."
- "What do I owe / who owes me / what's running low?"
- Weekly tidy of jobs and invoices.

## Prerequisites

- `read_file` / `write_file` for the ops ledger (receipts via `receipt-runner`).
- The owner's records as given (invoices, job list, stock counts) — never invented figures.

## How to Run

Cash dated → jobs pipeline → follow-ups owed → reorder list. One sheet, numbers traced.

## Quick Reference

| Block | Content |
|---|---|
| Cash | in, out, owed to us, owed by us — each dated |
| Jobs | active, waiting, done-unbilled |
| Follow-ups | customers owed a call/quote, with dates |
| Stock | low items with last count date |

## Procedure

1. **Cash picture, dated.** Money in and out since the last sheet from the ledger/receipt
   files; receivables (sent, unpaid, days outstanding) and payables named with due dates.
   Undated figures are flagged, not smoothed.
2. **Jobs pipeline.** Active jobs with stage and next step; waiting-on-customer items with the
   date they stalled; done-but-unbilled jobs first — unbilled work is invisible cash.
3. **Follow-ups owed.** Quotes sent without reply (days waiting), promised callbacks, warranty
   checks. Each with owner and date; stale first.
4. **Stock check.** Items below reorder point with last counted date. Counted beats estimated:
   an estimate is labelled estimate.
5. **Write the sheet.** One page: cash block, jobs, follow-ups, reorder list, and the two
   actions for today (billing first, usually). File dated; last sheet's actions marked done or
   carried.
6. **Month-end roll-up (on ask).** Totals from the ledger files: revenue-ish in, costs out,
   receivables aging. Accountant questions route to the accountant with this sheet attached.

## Pitfalls

- Tax treatment, payroll law and filing deadlines belong to professionals; the sheet records
  amounts and dates only.
- Unbilled work and uncounted stock are the two classic blind spots; name them every week.
- Customer details stay in the business file; nothing personal leaves it in a summary.
- Cash figures never get rounded into false precision: cents come from the ledger or not at all.

## Verification

- Cash blocks recompute from the ledger lines, every job has a stage and next step, and the
  reorder list carries count dates.
