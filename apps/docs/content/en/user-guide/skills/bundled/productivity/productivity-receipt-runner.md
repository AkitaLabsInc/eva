---
title: "Receipt Runner — Extract, file and total household receipts by month"
sidebar_label: "Receipt Runner"
description: "Extract, file and total household receipts by month"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Receipt Runner

Extract, file and total household receipts by month.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/receipt-runner` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Receipts`, `Expenses`, `Household`, `Finance`, `Filing` |
| Related skills | [`pdf`](../../bundled/productivity/productivity-pdf.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Receipt Runner Skill

Take receipts as they arrive — a photo, a PDF, or a forwarded email — pull out the merchant,
date and total, file each one under its month, and keep a running household spend total. It
files and sums; it does not give financial advice, connect bank accounts, or judge purchases.

## When to Use

- "File this receipt." (photo, PDF, or forwarded message attached)
- "What have we spent this month / on groceries this year?"
- A monthly tidy-up of the receipts folder.

## Prerequisites

- `vision_analyze` for photographed receipts; `read_file` for PDFs and text receipts.
- `write_file` / `search_files` for the receipts folder (a `receipts/<YYYY-MM>/` tree under the
  profile home or vault, resolved once and reused).
- `terminal` only for resolving the folder path when it is not yet configured.

## How to Run

Extract, confirm, file, append the ledger line. If a field is unreadable, ask once for that
field — never guess a total.

## Quick Reference

| Field | Source |
|---|---|
| merchant, date, total | receipt text/image (vision or file read) |
| tax / tip split | only when printed; otherwise "not shown" |
| month bucket | receipt date, not the filing date |

## Procedure

1. **Read the receipt.** Photo → `vision_analyze` with a question naming the fields to extract
   (merchant, date, total, tax). PDF/text → `read_file`. Keep the original file untouched.
2. **Confirm the total.** If the total is smudged, cropped or ambiguous between subtotal and
   total, ask the user for the one number — a wrong ledger is worse than a question.
3. **File it.** Copy/attach the original into `receipts/<YYYY-MM>/` with a sortable name
   (`<date>-<merchant>-<total>`). Write a sidecar note (or ledger row) with merchant, date,
   total, tax if printed, and the source filename.
4. **Update the ledger.** Append one line to the month ledger and update the running totals
   (month and year-to-date). Currency comes from the receipt; never convert silently.
5. **Report.** One line: "Filed: merchant, $total, &lt;date> — &lt;Month> total now $X." On ask,
   summarise by month or year from the ledger files, not from memory.

## Pitfalls

- The receipt date rules the bucket, even when filed late.
- Two currencies in one household: keep totals per currency, never summed together.
- Refunds and voids are negative lines with the word "refund" in the merchant field — never
  silently netted or deleted.
- Card numbers, account digits and other sensitive print on a receipt never enter the ledger
  or the report.

## Verification

- The filed copy and ledger row exist, the totals re-sum from the ledger files, and the
  monthly total quoted matches a fresh sum of that month's lines.
