---
title: "Shorts Factory — Cut vertical shorts from long-form video or audio"
sidebar_label: "Shorts Factory"
description: "Cut vertical shorts from long-form video or audio"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Shorts Factory

Cut vertical shorts from long-form video or audio.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/media/shorts-factory` |
| Path | `optional-skills/media/shorts-factory` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Shorts`, `YouTube`, `Vertical`, `Clips`, `Social` |
| Related skills | [`video-forge`](../../optional/media/media-video-forge.md), [`podcast-cut`](../../optional/media/media-podcast-cut.md), [`hook-labs`](../../optional/creative/creative-hook-labs.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Shorts Factory Skill

Mine long-form video or podcast audio for vertical short candidates, cut them to standalone
30–60 second pieces with burned-in captions, and package each with a title and a hook line.
It suggests and (on confirmation) renders; it never auto-posts to any platform.

## When to Use

- "Turn this episode/video into shorts."
- "Find the best 45 seconds in this recording."
- Repurposing a back catalogue into daily short content.

## Prerequisites

- Timed transcript first (see `podcast-cut` for audio, `youtube-content` for YouTube) —
  no timings, no cuts.
- `terminal` with ffmpeg for the render step, confirmed with the user before running.

## How to Run

Transcript → candidate moments → hook-first cuts → caption + title pack. Three to five
candidates per source is the useful number; twenty is a dump.

## Quick Reference

| Rule | Value |
|---|---|
| Length | 30–60 s, one complete thought |
| Start | hook in the first 1.5 s, mid-sentence starts allowed only if self-evident |
| Caption | large, bottom-safe, word-timed |

## Procedure

1. **Get timed words.** Transcript with timestamps from `podcast-cut` or `youtube-content`.
   State the path used; estimated timings are not cut points.
2. **Mine moments.** Scan for: a surprising claim, a crisp explanation, a laugh, a before/after.
   Each candidate must make sense cold — no "as I said earlier" openings.
3. **Trim to the thought.** Set in/out at sentence boundaries. Cut the throat-clearing; keep
   the breath before the payoff. Total 30–60 s; longer becomes two candidates or none.
4. **Hook-title each.** Title ≤ 8 words naming the payoff ("Why compost smells like ammonia"),
   plus the spoken hook rewritten as the first caption line.
5. **Render on confirmation.** ffmpeg: crop/scale to 9:16, burn timed captions from the
   transcript segment, loudness-normalise to platform norms. Output files named
   `<date>-<slug>-short.mp4`; the source is never overwritten.
6. **Hand over the pack.** Per short: title, hook line, source timestamp, file path, and the
   one-sentence reason it can stand alone.

## Pitfalls

- A clip needing the previous five minutes is a chapter, not a short — send it to chapters.
- Captions burned over faces/UI fail the vertical test; reposition or re-crop, never shrink text.
- Music beds and ads inside the range kill monetisation safety; note them as blockers.
- Posting is the user's button: deliver files and titles, not uploads.

## Verification

- Each rendered file is 9:16, 30–60 s, captions legible at phone size, and the first 1.5 s
  contains the hook.
