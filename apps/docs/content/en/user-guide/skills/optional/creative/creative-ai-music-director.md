---
title: "Ai Music Director — Direct AI music generation with intent, then iterate"
sidebar_label: "Ai Music Director"
description: "Direct AI music generation with intent, then iterate"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Ai Music Director

Direct AI music generation with intent, then iterate.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/creative/ai-music-director` |
| Path | `optional-skills/creative/ai-music-director` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Music`, `AI`, `Generation`, `Production`, `Creative` |
| Related skills | [`songwriting-and-ai-music`](../../bundled/creative/creative-songwriting-and-ai-music.md), [`voice-clone-safe`](../../optional/creative/creative-voice-clone-safe.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# AI Music Director Skill

Direct an AI music generation tool the way a producer directs a session: a clear musical
brief first, structured prompts, then honest listening notes and targeted re-rolls — not
slot-machine prompting. Songwriting craft itself lives in `songwriting-and-ai-music`; this
skill is the directing layer around the generator, and it shows its work: brief, prompts,
takes, verdicts.

## When to Use

- "Make me a track that sounds like X for Y."
- Iterating on generated demos toward a keeper.
- Stem/arrangement direction for generated material.

## Prerequisites

- The user's chosen music-generation tool (their account, their prompts' home).
- `songwriting-and-ai-music` for structure/lyrics craft when vocals are involved.
- `voice-clone-safe` before any request that imitates a real singer's voice.

## How to Run

Brief → prompt stack → take log → directed re-rolls. Two listening passes minimum before
calling anything a keeper; "first generation is the one" is a known failure mode.

## Quick Reference

| Layer | Content |
|---|---|
| Brief | use, mood, reference traits (not artist names), tempo feel |
| Prompt | genre + instrumentation + energy arc + vocal character |
| Log | take #, prompt delta, verdict line |

## Procedure

1. **Write the brief.** Intended use (loop, scene, full song), mood in three adjectives,
   tempo feel, instrumentation must-haves and must-nots, vocal or instrumental. Reference by
   traits ("dry close-miked folk vocal") not artist names where the tool forbids or the
   request should not imitate.
2. **Build the prompt stack.** Style line first (genre/instrumentation/energy), then the
   section map if the tool supports it. One variable per re-roll from take two onward, so
   verdicts mean something.
3. **Generate a batch.** Small batch (3–5) per direction. Log every take with its exact
   prompt; unlogged generations cannot be reproduced or learned from.
4. **Listen with verdicts.** Per take: what worked (one line), what to fix (one line), keep /
   fix / kill. Judge against the brief, not against hope.
5. **Direct the fix.** Re-roll with the single-variable delta the verdict named. Two rounds
   without convergence means the brief is wrong, not the tool: rewrite the brief, restart.
6. **Deliver the keeper.** Audio file(s), final prompt, brief, and label honestly: AI-generated,
   tool used, date. Vocals imitating real people stay behind `voice-clone-safe` gates.

## Pitfalls

- Artist-name prompting to clone a living singer's voice is a refusal path, not a style tag.
- Endless re-rolls without a log is gambling: the take log is the improvement mechanism.
- Loudness and format for the destination (streaming, video bed) get checked before delivery.
- Commercial use rights belong to the tool's terms; state them, don't assume them.

## Verification

- The deliverable includes brief + final prompt + take log, and the keeper passes a fresh
  listen against every line of the brief.
