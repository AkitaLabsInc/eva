---
title: "Calendarsmith — Build a content calendar that survives real life"
sidebar_label: "Calendarsmith"
description: "Build a content calendar that survives real life"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Calendarsmith

Build a content calendar that survives real life.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/creative/calendarsmith` |
| Path | `optional-skills/creative/calendarsmith` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Content`, `Calendar`, `Planning`, `Social`, `Publishing` |
| Related skills | [`hook-labs`](../../optional/creative/creative-hook-labs.md), [`threadsmith`](../../optional/social-media/social-media-threadsmith.md), [`caption-studio`](../../optional/social-media/social-media-caption-studio.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Calendarsmith Skill

Forge a publishing calendar that fits the creator's actual week: pillars, cadence, batching
days, and buffer stock, written as a dated plan the user can follow without daily decisions.
It plans the rhythm and the hooks; drafts themselves belong to `hook-labs`, `threadsmith`
and `caption-studio`.

## When to Use

- "Build me a content calendar."
- "I post sporadically — fix my rhythm."
- Planning a launch month across platforms.

## Prerequisites

- `write_file` for the calendar document.
- The creator's real constraints: hours per week, platforms, existing series. Ask for what is
  missing once, then plan.

## How to Run

Pillars → cadence → batching → buffer. The calendar is a table of dated slots with pillar,
format and hook status — never a vague "post more".

## Quick Reference

| Element | Rule |
|---|---|
| Pillars | 3–5 topics the channel is *for* |
| Cadence | only what the worst week survives |
| Buffer | 3 finished pieces always in reserve |

## Procedure

1. **Name the pillars.** Three to five themes every piece serves. Anything outside is parked
   in a "one-offs" list, not squeezed into the calendar.
2. **Set the honest cadence.** From the creator's real available hours: posts/week per
   platform, each slot with a format (video, thread, short, photo). A cadence the current
   week already breaks gets cut before it is written.
3. **Batch the making.** Group production: one recording block feeds several slots; writing
   days separate from filming days. The calendar shows batch days, not just publish days.
4. **Build the buffer.** First week is buffer-building: bank three finished pieces before the
   public cadence starts. The calendar marks which slot each buffer piece fills.
5. **Write it dated.** Four-week rolling window: date, platform, pillar, format, hook status
   (idea / drafted / filmed / ready), and the batch day that produces it.
6. **Review rhythm.** Weekly: shipped vs planned, buffer count, one friction line ("filming
   ran long"). The calendar absorbs the friction by shrinking cadence, never by guilt.

## Pitfalls

- A calendar requiring daily heroics will be abandoned by week two; plan for the tired week.
- Hook status is honesty infrastructure: "ready" means the file exists, not the intention.
- Platform rules differ: a thread is not a caption is not a short. Format per slot, always.
- Leave one wildcard slot per fortnight for reacting to real events; a full calendar cannot
  respond to anything.

## Verification

- Every slot in the window has pillar, format and a producing batch day; buffer count is ≥3
  for each platform in active use.
