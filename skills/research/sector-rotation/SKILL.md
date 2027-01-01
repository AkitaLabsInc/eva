---
name: sector-rotation
description: "Read sector leadership, rotation and breadth shifts."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Sectors, Rotation, Equities, Breadth, Research]
    category: research
    related_skills: [market-desk, macro-calendar, fx-correlations]
---

# Sector Rotation Skill

Read the tape by sector: who's leading, who's lagging, whether money is rotating or just
chasing breadth, and what macro regime the pattern rhyme with — each claim tied to fetched
sector performance over a stated window. It describes positioning flows; it never recommends
sector bets.

## When to Use

- "Where's the leadership today / this month?"
- "Is this a rotation or just a bounce?"
- Context for `market-desk` tape reads.

## Prerequisites

- `web_extract` for sector performance pages (one consistent source per run).
- `macro-calendar` for the regime backdrop (yields trend from `bond-watch`).

## How to Run

Relative performance table over a stated window → leaders/laggards with the driver where
cited → rotation verdict graded (rotation / broadening / narrowing / noise) → what would
change the read.

## Quick Reference

| Read | Evidence look |
|---|---|
| Rotation | yesterday's leaders lag, laggards lead, yields/FX agree |
| Broadening | most sectors green together, laggards joining |
| Noise | one-day spikes on thin breadth |

## Procedure

1. **Fix the window.** Today, week, or month — stated. Sector tables from a single fetched
   source, all sectors, sorted by relative performance (vs the benchmark the source prints).
2. **Leaders and laggards with reasons.** Top and bottom three: the cited driver where coverage
   exists (earnings chain, rates sensitivity, commodity input). Driver-less extremes are
   labelled as such.
3. **Breadth check.** How many sectors are up on the window; are laggards closing the gap or
   falling away? Breadth is read from the fetched advancers counts when printed, otherwise
   from the table's own sign distribution — stated either way.
4. **Regime cross-check.** Yields trend (`bond-watch`), dollar direction (`fx-correlations`),
   and the macro prints in the window (`macro-calendar`): does the sector pattern rhyme with
   them? Agreement and contradiction both get written.
5. **Grade the read.** Rotation / broadening / narrowing / noise, with the two strongest
   evidence lines. Single-day wonders default to noise until a second window confirms.
6. **Invalidators.** One line: what prints or reversals next week would flip the grade. Filed
   so next week's read compares deliberately.

## Pitfalls

- Sector indices redefine constituents; a "rotation" can be an index artefact — source's
  methodology noted when it prints one.
- Rate-sensitive sectors (utilities, REITs) moving with yields is transmission, not discovery;
  say so.
- Earnings season makes sector tables an earnings calendar in disguise; check `earnings-radar`
  overlaps before calling rotation.
- Past-window leadership predicts next window poorly; the skill describes, never extrapolates
  as advice.

## Verification

- The table, window and source are stated, the grade cites its two evidence lines, and the
  invalidator is recorded.
