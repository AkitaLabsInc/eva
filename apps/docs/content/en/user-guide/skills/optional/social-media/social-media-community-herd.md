---
title: "Community Herd — Tend a community: welcome, steer, and close loops"
sidebar_label: "Community Herd"
description: "Tend a community: welcome, steer, and close loops"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Community Herd

Tend a community: welcome, steer, and close loops.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/social-media/community-herd` |
| Path | `optional-skills/social-media/community-herd` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Community`, `Social`, `Moderation`, `Discord`, `Forum` |
| Related skills | [`comment-harvest`](../../optional/media/media-comment-harvest.md), [`xurl`](../../bundled/social-media/social-media-xurl.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Community Herd Skill

Keep a creator's community healthy without the creator living in it: surface the posts that
need a human, draft replies in the house voice, track open loops (unanswered questions,
promised follow-ups), and summarise the herd's mood weekly. It drafts and routes; sending,
moderating and banning are human decisions executed in the open.

## When to Use

- "Check the community/Discord/forum and tell me what needs me."
- Weekly community digest for a creator.
- Drafting replies at scale without losing the personal touch.

## Prerequisites

- `browser_exec` or the platform's CLI (`xurl` for X) to read the surfaces the user owns.
- The house rules and voice notes the user provides; absent rules are requested, not invented.

## How to Run

Sweep → triage into three piles (needs you / draftable / FYI) → draft replies → loop ledger.
Nothing sends without approval unless a standing rule the user set says otherwise.

## Quick Reference

| Pile | Handling |
|---|---|
| Needs you | flagged questions, conflicts, praise worth a personal reply |
| Draftable | routine answers, drafts in house voice for approval |
| FYI | mood notes for the weekly digest |

## Procedure

1. **Sweep the surfaces.** Read the named community spaces since the last sweep. Note the
   window and volume; a sweep that silently sampled is a false calm.
2. **Log the loops.** Unanswered questions, promised follow-ups, moderation-worthy items —
   into a dated ledger file with links. Loops older than the house threshold get flagged.
3. **Draft the routine.** Replies to FAQ-class items drafted in house voice, each citing the
   specific post it answers. Generic copy-paste is rejected on sight.
4. **Escalate the human items.** Conflicts, sensitive disclosures, opportunities, and standout
   praise go to the "needs you" pile with a one-line reason each.
5. **Digest weekly.** Mood in one line with evidence (volume shift, top topic), loops closed
   vs open, and the single community topic most worth a piece of content — feed to
   `comment-harvest`/`video-forge`.
6. **Send only on approval.** Approved drafts go out via the platform tooling (`xurl` etc.);
   moderation actions (hide, mute, ban) are never taken from this skill.

## Pitfalls

- Astroturfing and sockpuppetry are hard refusals, however "community growth" it is framed.
- Private messages are never harvested, quoted or summarised beyond the owner's own inbox
  triage with consent.
- House voice means the creator's voice: drafts that sound like a brand account get rewritten
  or flagged, not sent quietly.
- Sycophancy toward big accounts and coldness to new members both corrupt the herd; note it.

## Verification

- Every swept thread is in exactly one pile, the loop ledger matches reality, and no message
  was sent or moderated without an approval record.
