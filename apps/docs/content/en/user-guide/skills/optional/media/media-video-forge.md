---
title: "Video Forge — Turn a rough idea into a shootable video plan"
sidebar_label: "Video Forge"
description: "Turn a rough idea into a shootable video plan"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Video Forge

Turn a rough idea into a shootable video plan.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/media/video-forge` |
| Path | `optional-skills/media/video-forge` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Video`, `YouTube`, `Planning`, `Scripting`, `Production` |
| Related skills | [`podcast-cut`](../../optional/media/media-podcast-cut.md), [`thumbnail-chef`](../../optional/media/media-thumbnail-chef.md), [`shorts-factory`](../../optional/media/media-shorts-factory.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Video Forge Skill

Take a rough video idea and forge it into a shootable plan: the promise in one sentence, a
beat-by-beat outline with runtimes, the shots/B-roll list, and the thumbnail concept — before
anyone presses record. It plans and scripts; rendering/editing is a later, confirmed step
(see `ascii-video` for stylistic renders and `podcast-cut` for audio packaging).

## When to Use

- "I want to make a video about X — help me plan it."
- Turning a podcast segment or article into a video.
- "Give me a shot list / outline for this idea."

## Prerequisites

- `deep-read` when shaping an idea from a source article/paper.
- `terminal` only for checking available tooling (ffmpeg) when a render is later requested.

## How to Run

Promise → beats → shots → thumbnail. Keep the plan to one page; a plan that needs a binder
will never be shot.

## Quick Reference

| Piece | Form |
|---|---|
| Promise | one sentence a stranger would click |
| Beats | 5–9 beats, each ≤ ⅙ of runtime |
| Shot list | one line per gettable shot |

## Procedure

1. **State the promise.** One sentence: who learns/gets what, by the end. If two promises
   compete, pick one and park the other as a "part two" note.
2. **Beat the outline.** Hook (first 20 s), setup, 3–5 body beats, payoff, close. Each beat
   gets a runtime budget and the single thing the viewer should feel/know when it ends.
3. **List the shots.** For every beat: the talking-head line, the demo/B-roll shot, and the
   on-screen text (if any). Only list shots the creator can actually get today.
4. **Draft the hook lines.** Three opening-line variants ≤ 15 words each — the best promise
   said out loud. Mark the recommended one and why (concrete noun + verb beats adjectives).
5. **Concept the thumbnail.** The promise as an image: one subject, ≤ 4 words of text, faces
   big if faces appear. Hand the concept to `thumbnail-chef` for variants.
6. **Write the plan.** One page: promise, beat table with runtimes, shot list, hook variants,
   thumbnail concept, and the explicit non-goals ("not a gear review").

## Pitfalls

- Two promises in one video = no promise. The parking lot keeps the second idea alive.
- Beat budgets that sum past the target runtime are fiction; total them before presenting.
- Do not plan shots requiring gear, locations or people not confirmed available.
- Script the hook and the close verbatim; leave the middle as beats, not a teleprompter dump.

## Verification

- Runtimes sum to the target, every beat has a gettable shot, and the thumbnail concept matches
  the one-sentence promise.
