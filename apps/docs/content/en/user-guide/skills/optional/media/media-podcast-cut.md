---
title: "Podcast Cut — Turn a podcast episode into clips, chapters and show notes"
sidebar_label: "Podcast Cut"
description: "Turn a podcast episode into clips, chapters and show notes"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Podcast Cut

Turn a podcast episode into clips, chapters and show notes.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/media/podcast-cut` |
| Path | `optional-skills/media/podcast-cut` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Podcast`, `Audio`, `Transcription`, `Clips`, `Media` |
| Related skills | [`youtube-content`](../../bundled/media/media-youtube-content.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Podcast Cut Skill

Take one podcast episode (audio file or URL) and produce the publishable set: a timed
transcript, chapter markers, show notes, and two or three short clips worth sharing — each
clip with its in/out timestamps and a one-line why. Clips are suggested with exact ranges;
rendering them is a separate, confirmed step (see `ffmpeg` usage in the `ascii-video` skill's
tooling notes). It summarises what was said; it does not rewrite opinions.

## When to Use

- "Cut this episode / give me the chapters and highlights."
- "Find the quotable moments in this recording."
- Post-recording packaging for a show the user runs.

## Prerequisites

- `terminal` for the ffmpeg/ffprobe binaries when they exist; otherwise transcript-only mode.
- The voice pipeline's transcription path for audio the user provides (local file upload).
- `youtube-content` when the episode also lives on YouTube (transcript formats).

## How to Run

Transcribe (or fetch) → chapterise → pick moments → deliver the set. Every timestamp comes
from the transcript timing, never estimated from vibe.

## Quick Reference

| Output | Form |
|---|---|
| Transcript | speaker-labelled lines with timestamps |
| Chapters | topic shifts with `mm:ss` markers |
| Clips | 30–90 s ranges, standalone-understandable |

## Procedure

1. **Get the words with timings.** From a provided audio file, transcribe with timestamps.
   From a YouTube episode, use the `youtube-content` helper. State which path produced the
   timings; a transcript without timings cannot support clips.
2. **Chapterise.** Split at genuine topic shifts; title each chapter in plain words. Aim for a
   chapter every few minutes on a long episode, not one per question.
3. **Pick the moments.** Three clips maximum, chosen for: a complete thought, a surprising
   fact, or a clear explanation — each understandable cold, without the preceding hour. Give
   `in`/`out` timestamps and one line on why it works.
4. **Write show notes.** Episode summary (3–5 sentences), chapter list, and links actually
   mentioned in the audio. Nothing the guests did not say.
5. **Offer the render once.** "I can cut these ranges to files if you want." Rendering waits
   for a yes, and clip files land as separate outputs, never overwriting the source.

## Pitfalls

- Estimated timestamps are fabrication: no timing, no clip suggestion.
- Paraphrase summaries must stay faithful; quotes must match the transcript verbatim.
- Music, ads and intros are chapters too, but not clip candidates.
- Rights: packaging is for the user's own recordings or fair quotation; say so if unclear.

## Verification

- Chapter timestamps are ascending and inside the episode length; each clip range lies within
  one chapter and reads coherently on its own.
