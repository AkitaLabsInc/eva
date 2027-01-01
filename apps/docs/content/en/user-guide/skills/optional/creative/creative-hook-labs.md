---
title: "Hook Labs — Forge titles, hooks and openers that earn the click"
sidebar_label: "Hook Labs"
description: "Forge titles, hooks and openers that earn the click"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Hook Labs

Forge titles, hooks and openers that earn the click.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/creative/hook-labs` |
| Path | `optional-skills/creative/hook-labs` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Titles`, `Hooks`, `YouTube`, `Social`, `CTR` |
| Related skills | [`video-forge`](../../optional/media/media-video-forge.md), [`thumbnail-chef`](../../optional/media/media-thumbnail-chef.md), [`caption-studio`](../../optional/social-media/social-media-caption-studio.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Hook Labs Skill

Generate and score title + hook candidates for a video, post or episode: many variants, ranked
by concrete-noun-and-verb strength, curiosity gap and honesty to the content. The lab's rule
is earn-the-click, not bait-the-click: a hook the content cannot cash is rejected however
tempting.

## When to Use

- "Give me title/hook options for this video."
- Improving a weak opening line or a dead title.
- A/B variants for a launch.

## Prerequisites

- `write_file` for the scored shortlist when the user wants it saved.
- The actual content summary (from `video-forge`, `podcast-cut` or the user's brief).

## How to Run

Promise first, variants second, honesty veto last. Output: 8–12 candidates, top 3 scored,
one recommended pairing (title + hook + thumbnail concept line).

## Quick Reference

| Test | Pass looks like |
|---|---|
| Concrete | names a thing and a change |
| Curious | a gap the content genuinely fills |
| Honest | the content pays it off in the first third |

## Procedure

1. **Restate the promise.** One sentence from the content itself (never from the hoped-for
   audience reaction).
2. **Generate wide.** 8–12 title variants across shapes: outcome ("Build X in an evening"),
   curiosity ("The part of X nobody shows"), correction ("X is not broken; your Y is"),
   numbers only when real. Hooks: the same promise as a spoken ≤15-word opener.
3. **Score cold.** Rate each 1–5 on concrete / curious / honest. Any honesty score below 4 is
   vetoed regardless of total — clickbait that the video cannot cash burns trust.
4. **Pair the winner.** Recommend one title + hook + thumbnail concept line that triangulate
   the same promise ("wrong variable" style mismatch between title words and thumbnail image
   is a fail).
5. **Deliver the shortlist.** Table: candidate, scores, verdict. The full generated list stays
   available on request, not dumped by default.

## Pitfalls

- Superlatives ("ultimate", "insane") score zero on concrete; cut them mechanically.
- Numbers in titles must be true of the content (steps actually shown, minutes actually run).
- Three all-caps words is not emphasis, it is shouting; platform norms vary, taste does not.
- The hook is spoken in the first seconds — read candidates aloud; unsayable hooks fail.

## Verification

- The recommended trio shares one promise, every number in it checks against the content, and
  the top candidate survived the honesty veto.
