---
title: "Chapter Recorder — Turn one long recording into a chaptered, useful archive"
sidebar_label: "Chapter Recorder"
description: "Turn one long recording into a chaptered, useful archive"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Chapter Recorder

Turn one long recording into a chaptered, useful archive.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/media/chapter-recorder` |
| Path | `optional-skills/media/chapter-recorder` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Audio`, `Video`, `Chapters`, `Archive`, `Transcription` |
| Related skills | [`podcast-cut`](../../optional/media/media-podcast-cut.md), [`youtube-content`](../../bundled/media/media-youtube-content.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Chapter Recorder Skill

Make long recordings navigable: lectures, talks, streams VODs, meeting recordings. Deliver a
chaptered transcript with topic markers, a skim summary per chapter, and the three moments
worth revisiting — so the recording becomes a reference instead of a two-hour commitment.

## When to Use

- "Chapterise this lecture/talk/recording."
- Study or work archives where search matters more than playback.
- Meeting recordings that need findable decisions.

## Prerequisites

- Timed transcript via `youtube-content` (YouTube) or the voice pipeline (local audio).
- `write_file` for the archive entry (transcript + chapters + summary in one file).

## How to Run

Transcribe → segment at topic shifts → skim-line per chapter → flag the revisitable moments.
Every timestamp from the transcript timing, never guessed.

## Quick Reference

| Output | Form |
|---|---|
| Chapters | `mm:ss` markers, plain titles |
| Skim line | one sentence per chapter |
| Gold moments | 3 timestamps with the one-line why |

## Procedure

1. **Transcribe with timings.** Use the paths in `podcast-cut`; state which produced the
   timings. No timing evidence, no chapters — say so and deliver a plain transcript instead.
2. **Segment at shifts.** New topic, new speaker question, demo start: those are boundaries.
   Merge micro-segments; a chapter shorter than a minute is a stumble, not a topic.
3. **Skim-line each chapter.** One sentence capturing the chapter's claim or content, written
   for a reader deciding whether to jump there. Quotations only when verbatim in transcript.
4. **Flag gold moments.** The three timestamps most worth revisiting (the answer everyone
   needs, the demo peak, the decision). One line of why each, linked to its chapter.
5. **Decisions appendix (meetings).** Where the recording contains decisions or action items,
   list them separately with timestamps — and route the items via `meeting-action-items` if
   that skill is wanted.
6. **File the archive entry.** Transcript + chapter table + skim lines + gold moments in one
   dated file; link back to the source recording. Never overwrite the source media.

## Pitfalls

- Chapter titles are promises: a title the chapter does not deliver is corrected on review.
- Speaker labels come from the diarisation/transcript, never guessed from voices.
- Long silences, intros and ads are marked as such, not padded into fake chapters.
- Personal data in recordings stays in the archive file; summaries carry only what the
  audience needs.

## Verification

- Chapter timestamps ascend within the recording length, skim lines match their chapters, and
  each gold moment lies inside the chapter it cites.
