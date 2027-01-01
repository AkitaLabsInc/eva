---
title: "Caption Studio — Write platform-fit captions from the content itself"
sidebar_label: "Caption Studio"
description: "Write platform-fit captions from the content itself"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Caption Studio

Write platform-fit captions from the content itself.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/social-media/caption-studio` |
| Path | `optional-skills/social-media/caption-studio` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Captions`, `Social`, `Writing`, `Instagram`, `TikTok` |
| Related skills | [`threadsmith`](../../optional/social-media/social-media-threadsmith.md), [`hook-labs`](../../optional/creative/creative-hook-labs.md), [`shorts-factory`](../../optional/media/media-shorts-factory.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Caption Studio Skill

Write the caption from the content, not from a template: hook line, the two or three beats
that matter, hashtags that are searchable rather than decorative, and a real first comment
prompt where the platform rewards one. One caption set per piece, tailored per platform —
the same text pasted five ways is a red flag, not efficiency.

## When to Use

- "Write the caption for this post/short/photo."
- One piece leaving for several platforms with different norms.
- Fixing captions that read like press releases.

## Prerequisites

- The piece itself or its summary/transcript (`podcast-cut`, `youtube-content`, `video-forge`).
- Knowledge of the account's voice from recent posts; generic voice is a finding, not a style.

## How to Run

Hook → beats → tags → prompt. Draft per platform in one file, labelled, ready to paste.

## Quick Reference

| Element | Rule |
|---|---|
| First line | hook, visible before the fold |
| Hashtags | 3–8, all searchable phrases |
| Prompt | one genuine question or invite, not "link in bio" |

## Procedure

1. **Lead with the payoff.** First line is the piece's best concrete claim or moment — the
   part shown before the "more" fold does the work.
2. **Two or three beats.** What happens/why it matters, in the creator's voice. Facts from the
   content only; links named, never invented.
3. **Tag with intent.** Hashtag phrases people actually search (topic + format + place where
   true). Niche-accurate beats generic; thirteen tags is a confession.
4. **End with one prompt.** A real question tied to the content ("which mistake have you made?")
   or a clear next step (full episode link). Not both, not a beg.
5. **Localise per platform.** Length, link behaviour, emoji density and tag norms differ:
   TikTok-short, Instagram-rich, X-terse (often via `threadsmith` instead), LinkedIn-formal.
   Same facts, different clothes, each labelled in the file.
6. **Deliver paste-ready.** One labelled block per platform, characters counted where a limit
   exists. Posting stays the user's step (`xurl` only on confirmation).

## Pitfalls

- Template captions ("Check out my latest…") bury the hook; the fold line is the product.
- Hashtag stuffing and tag-begging ("like and follow") are engagement debt, not growth.
- Claims inside captions get the `fact-check` standard when they carry numbers or dates.
- Accessibility: alt-text description for images is part of the caption job when asked.

## Verification

- First lines differ per platform and each works standalone; every hashtag is a real searchable
  phrase; links named exist in the content.
