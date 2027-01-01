---
title: "Threadsmith — Forge social threads from one idea, post by post"
sidebar_label: "Threadsmith"
description: "Forge social threads from one idea, post by post"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Threadsmith

Forge social threads from one idea, post by post.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/social-media/threadsmith` |
| Path | `optional-skills/social-media/threadsmith` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Threads`, `Social`, `Writing`, `X`, `Posting` |
| Related skills | [`xurl`](../../bundled/social-media/social-media-xurl.md), [`hook-labs`](../../optional/creative/creative-hook-labs.md), [`caption-studio`](../../optional/social-media/social-media-caption-studio.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Threadsmith Skill

Hammer one idea into a social thread: a hook post, a beat per post, a payoff that lands
before the platform's patience runs out. Built for the `xurl` CLI surface (posting stays a
confirmed step); platform shaping (character limits, formatting norms) is checked against the
target before drafting.

## When to Use

- "Turn this into a thread."
- Threading a blog post, episode notes or announcement.
- Fixing a thread draft that rambles.

## Prerequisites

- `xurl` skill for account/CLI mechanics when posting; drafting needs no account.
- The source material (`deep-read` output, show notes, or the user's brief).

## How to Run

Hook → beats → payoff → trim. Draft in a file first; posting happens only from the approved
final text, post by post.

## Quick Reference

| Post | Job |
|---|---|
| 1 | hook: promise + curiosity, standalone |
| middle | one beat each, numbered invisibly (no "2/" clutter unless platform needs it) |
| last | payoff + the ask (follow, watch, read), never two asks |

## Procedure

1. **One idea, one sentence.** If the material holds two ideas, thread the stronger and park
   the other (future thread, or `hook-labs` for its own title).
2. **Hook first.** Three hook variants (`hook-labs` rules apply: concrete, curious, honest).
   Post 1 must work as a standalone post — most readers meet only it.
3. **Beat-map the middle.** One idea per post, ordered so each earns the next tap. Evidence
   lives here; each beat carries its link only where the claim needs it.
4. **Land the payoff.** The last post delivers what post 1 promised, then exactly one ask.
   A thread that ends "anyway…" has not ended.
5. **Trim to the platform.** Count characters/limits for the actual target tool; cut filler
   words before cutting beats. Emoji and formatting follow the account's established voice,
   not a template.
6. **Post on confirmation.** Via `xurl` only after the user approves the full text; verify
   the first post landed before chaining the rest.

## Pitfalls

- Engagement-bait withholding ("you won't believe #7") fails the honesty veto.
- Threads longer than their material need: padding is visible and punished by the scroll.
- Quote-posting or stitching sensitive topics needs the same care as `fact-check` claims.
- Never auto-post drafts; the file is the draft, the platform is the commitment.

## Verification

- Post 1 stands alone, each middle post survives being read out of order only mildly worse,
  and the final post pays the opening promise with exactly one ask.
