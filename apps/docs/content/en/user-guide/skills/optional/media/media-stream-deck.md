---
title: "Stream Deck — Plan and run a stream: segments, overlays, recovery"
sidebar_label: "Stream Deck"
description: "Plan and run a stream: segments, overlays, recovery"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Stream Deck

Plan and run a stream: segments, overlays, recovery.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/media/stream-deck` |
| Path | `optional-skills/media/stream-deck` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Streaming`, `Twitch`, `YouTube Live`, `Broadcast`, `Production` |
| Related skills | [`video-forge`](../../optional/media/media-video-forge.md), [`podcast-studio`](../../optional/media/media-podcast-studio.md), [`community-herd`](../../optional/social-media/social-media-community-herd.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Stream Deck Skill

Deal the hand before going live: segment plan with timings, overlay/scene checklist, chat
engagement beats, and a recovery card for the failures that actually happen (audio dropout,
scene freeze, raid of trolls). It prepares the stream; the streamer performs.

## When to Use

- "Plan tonight's stream."
- Pre-flight checklist before going live.
- Post-stream review: what segments held, what sagged.

## Prerequisites

- `write_file` for the stream sheet (dated, per stream).
- The platform's own dashboard facts (title format, category, tags) from the user or a prior
  stream sheet.

## How to Run

Plan → pre-flight → run log → review. The sheet travels from planning into the post-stream
notes, so the next stream starts smarter.

## Quick Reference

| Card | Content |
|---|---|
| Segments | time-boxed blocks with a chat beat in each |
| Pre-flight | audio levels, scenes, alerts, backup plan |
| Recovery | 3 named failures with the named fix |

## Procedure

1. **Deal the segments.** Blocks with start cues and time-boxes (gameplay, Q&A, community
   segment), each carrying one chat-engagement beat (poll, question prompt, shout-out).
   Total time budgeted honestly, including the wind-down.
2. **Write the card.** Title (honest promise, `hook-labs` rules), category/tags, starting
   scene, and the planned first-five-minutes script: greeting, what today is, where the chat
   will matter.
3. **Pre-flight.** Audio in/out levels tested and peaked healthy, all scenes switching
   cleanly, alerts firing, backup recording running, notifications silenced. Tick each on the
   sheet — silent ticks are failures.
4. **Recovery card.** Three entries written before going live: audio dropout (fallback device
   path), scene/encoder freeze (restart order), chat flood (slow-mode/role response per house
   rules). Each fix named as steps, not hopes.
5. **Log during.** Segment start times, standout moments, incidents with timestamps. Two
   lines per segment is enough; the sheet is a log, not a diary.
6. **Review after.** Segments held vs sagged (evidence: chat activity remembered, log times),
   incidents and fixes worked, one change for next stream. Feed clip candidates to
   `shorts-factory`.

## Pitfalls

- A title promising content the stream will not reach is clickbait with a live audience.
- Untested alerts and overlays fail live at their loudest moment; pre-flight exists for this.
- Chat moderation follows the channel's own rules; this skill drafts the card, humans enforce.
- Viewer counts mentioned in review stay the streamer's own numbers, never scraped third-party
  analytics presented as fact.

## Verification

- The sheet shows every pre-flight tick completed, segment times sum to the planned runtime,
  and the recovery card's fixes were actually rehearsed or at least path-checked.
