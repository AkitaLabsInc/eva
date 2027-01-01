---
title: "File Curator — Tidy a downloads or documents folder safely, by proposal"
sidebar_label: "File Curator"
description: "Tidy a downloads or documents folder safely, by proposal"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# File Curator

Tidy a downloads or documents folder safely, by proposal.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/file-curator` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Files`, `Organisation`, `Cleanup`, `Documents` |
| Related skills | [`self-care`](../../bundled/devops/devops-self-care.md), [`receipt-runner`](../../bundled/productivity/productivity-receipt-runner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# File Curator Skill

Survey a messy folder (Downloads, a Documents tree, a pile of screenshots) and produce a
tidy-up *proposal*: what groups exist, what duplicates and junk can go, and a rename/move plan
the user approves before anything moves. Deletion only ever happens on explicit, itemised
approval; the curator's default is propose-and-wait.

## When to Use

- "Clean up my Downloads folder."
- "Find duplicates / what's eating this disk?"
- A scheduled monthly sweep of a declared folder (proposals only).

## Prerequisites

- `terminal` for listing, sizing, hashing and (only after approval) moving files.
- `write_file` for the proposal document the user reviews.

## How to Run

Inventory → group → propose → (on approval) execute exactly the approved list → verify counts.
Nothing moves on the first pass.

## Quick Reference

| Finding | Proposal |
|---|---|
| exact duplicates (same hash) | keep newest path, delete rest (on approval) |
| installers/DMGs/archives extracted already | delete candidates, listed with sizes |
| misnamed scans/photos | rename to `<date>-<kind>-<topic>` |

## Procedure

1. **Inventory.** List the folder recursively with sizes and dates (`terminal`). Count files
   and total size; note the oddballs (hidden files, symlinks) without touching them.
2. **Group.** By type and purpose: documents, images, installers, archives, receipts,
   unknowns. Unknowns stay unknown — they are listed, not guessed.
3. **Find duplicates.** Hash identical-sized candidates; report true duplicates with the
   wasted megabytes. Same name ≠ same file; only hashes decide.
4. **Write the proposal.** A short document: current state (counts, sizes), proposed moves
   and renames as an explicit list, proposed deletions as a separate explicit list with
   sizes, and "will not touch" items. Ask for approval of the lists as given.
5. **Execute on approval.** Move/rename exactly what was approved; delete only the approved
   deletion list. Record every action in the proposal file as done.
6. **Verify.** Re-inventory: counts and sizes match the proposal's predicted result, and no
   file outside the lists changed.

## Pitfalls

- No approval, no moves. "Clean it up" in casual speech still means show me the plan first.
--symlinks, junctions and anything pointing outside the folder are never followed or deleted.
- Large media and project folders get proposed, never auto-sorted by content guessing.
- Deleting the user's only copy of anything is the failure mode — duplicates keep one verified
  copy, always.

## Verification

- Post-run inventory matches the proposal arithmetic (files, bytes), and the done-list in the
  proposal equals what actually happened.
