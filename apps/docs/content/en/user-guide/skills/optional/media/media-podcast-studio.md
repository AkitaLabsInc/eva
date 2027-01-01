---
title: "Podcast Studio — Plan, record-check and package a podcast episode"
sidebar_label: "Podcast Studio"
description: "Plan, record-check and package a podcast episode"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Podcast Studio

Plan, record-check and package a podcast episode.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/media/podcast-studio` |
| Path | `optional-skills/media/podcast-studio` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Podcast`, `Audio`, `Recording`, `Production`, `Show Notes` |
| Related skills | [`podcast-cut`](../../optional/media/media-podcast-cut.md), [`voice-clone-safe`](../../optional/creative/creative-voice-clone-safe.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Podcast Studio Skill

Run the whole episode lifecycle in one place: pre-show brief (segments, questions, timing),
a live-level checklist for the recording, then the post-show package (transcript, chapters,
show notes, clips) via `podcast-cut`. It prepares and packages; voice cloning or imitation of
guests goes through `voice-clone-safe`, never improvisation.

## When to Use

- "Prep my next episode / run my podcast workflow."
- Recording-day checklist and question sheets.
- Post-show packaging after an episode drops.

## Prerequisites

- `deep-read` for guest/research briefs; `podcast-cut` for the post-show package.
- `write_file` for the episode sheet (one dated file per episode).

## How to Run

Brief → record → package. The episode sheet is the single artefact: questions before, levels
and notes during, package links after.

## Quick Reference

| Phase | Artefact |
|---|---|
| Before | segment list + questions + guest brief |
| During | level check, backup recording, timestamp notes |
| After | transcript, chapters, show notes, clips |

## Procedure

1. **Open the episode sheet.** Dated file with: working title, guest (if any), three segment
   goals, and the runtime target. One episode, one sheet.
2. **Brief the material.** For each segment: the question set (open first, specific later),
   the one fact that must be verified beforehand, and the callback to an earlier episode if
   any. Facts come from `deep-read`, cited in the sheet.
3. **Levels checklist.** Before record: input levels peaking in the healthy zone without
   clipping, headphones on, backup recorder running, notifications silenced. Tick them in the
   sheet; a skipped tick is said out loud, not smoothed over.
4. **During.** Note timestamps for standout moments and any retake boundaries. Do not edit
   mid-flow; flag, continue.
5. **Package.** Hand to `podcast-cut`: timed transcript, chapters, show notes, clip ranges.
   Link the outputs back into the sheet; the sheet is the index of the episode.
6. **Close the loop.** One line in the sheet: what worked, what to change next episode. Future
   briefs read it.

## Pitfalls

- Guest claims are guests' claims: show notes attribute, never endorse as fact without a check.
- A second pair of eyes on levels beats clever processing: clipped audio cannot be un-clipped.
- Consent to record and publish is confirmed before the package step, recorded in the sheet.
- Keep the sheet free of private contact details; guest emails live in the address book, not
  the notes.

## Verification

- The sheet lists questions asked vs planned divergences, and every package artefact is linked
  from it; the backup recording exists.
