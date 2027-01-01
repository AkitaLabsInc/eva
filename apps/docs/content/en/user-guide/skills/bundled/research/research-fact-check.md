---
title: "Fact Check — Check a claim against sources and return a verdict"
sidebar_label: "Fact Check"
description: "Check a claim against sources and return a verdict"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Fact Check

Check a claim against sources and return a verdict.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/fact-check` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Verification`, `Claims`, `Sources`, `Research` |
| Related skills | [`grounded-citations`](../../bundled/research/research-grounded-citations.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Fact Check Skill

Take one claim — a sentence the user wants tested — and return a verdict with the receipts:
supported, contradicted, mixed, or unverifiable, each backed by fetched sources. It checks
the claim as written, all of it, and says plainly when the evidence cannot settle it. It does
not fact-check its own conversation unless asked.

## When to Use

- "Is it true that …?" / "Fact-check this paragraph."
- Before forwarding, publishing or acting on a surprising claim.
- Checking a vendor's or article's numbers before a purchase/decision.

## Prerequisites

- `web_search` / `web_extract` for sources; `deep-read` when a source needs a full read.
- `grounded-citations` for the evidence ledger and quote verification.

## How to Run

Restate the claim in testable pieces, fetch primary sources first, then reputable secondary,
then quote the deciding lines. Verdict per piece, then one overall line.

## Quick Reference

| Verdict | Means |
|---|---|
| Supported | primary evidence confirms it as written |
| Contradicted | primary evidence says otherwise |
| Mixed | true in part; the false part named |
| Unverifiable | no source can settle it today |

## Procedure

1. **Split the claim.** Break it into atomic, checkable pieces (numbers, dates, attributions).
   Vague adjectives ("huge", "soon") are flagged as untestable rather than graded.
2. **Fetch primary sources.** Official docs, filings, the paper itself, the vendor's own spec
   page — before any commentary about them. `web_extract` the deciding pages in full.
3. **Attach evidence.** Use the `grounded-citations` ledger: verbatim quotes (verified against
   the fetched text), numbered citations, `[unverified]` flags for anything from memory.
4. **Grade each piece.** Supported / contradicted / mixed / unverifiable, with the deciding
   quote or the explicit absence. Date-stamp the evidence: a true-in-2024 claim may be false
   now.
5. **Write the verdict.** Overall line first, then per-piece grades with one-line reasons and
   links. Keep it to what was asked; no bonus lectures.

## Pitfalls

- A single secondary summary is not confirmation; seek the primary source or downgrade.
- Absence of evidence is "unverifiable", not "false" — and vice versa.
- Numbers need units, dates and denominators: "up 40%" of what, since when?
- Do not launder the claim's framing into the verdict; grade the words as written.

## Verification

- Every grade cites a fetched source whose quote literally appears in the fetched text; the
  overall verdict follows mechanically from the piece grades.
