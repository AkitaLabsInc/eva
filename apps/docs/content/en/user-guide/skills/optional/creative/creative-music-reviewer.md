---
title: "Music Reviewer — Review songs and albums like a critic, with receipts"
sidebar_label: "Music Reviewer"
description: "Review songs and albums like a critic, with receipts"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Music Reviewer

Review songs and albums like a critic, with receipts.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/creative/music-reviewer` |
| Path | `optional-skills/creative/music-reviewer` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Music`, `Reviews`, `Criticism`, `Albums`, `Songs` |
| Related skills | [`lyric-workshop`](../../optional/creative/creative-lyric-workshop.md), [`ai-music-director`](../../optional/creative/creative-ai-music-director.md), [`deep-read`](../../bundled/research/research-deep-read.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Music Reviewer Skill

Review a song, EP or album the way a good critic does: close listening first (or the lyrics /
structure when audio is not available, stated honestly), then judgement anchored in specific
moments — arrangement, vocal, writing, production — with comparisons earned rather than named-
dropped. Verdicts with reasons, scores only when the outlet's scale is agreed in advance.

## When to Use

- "Review this track/album/demo."
- Comparing two releases or two mixes of the same song.
- Release-day notes for the creator's own work (honest friend mode).

## Prerequisites

- The audio itself when available; otherwise lyrics/structure sheets, *declared* as the basis.
- `deep-read` for liner-note-level research when the review needs context.

## How to Run

Listen/read whole → note moments with timestamps → write verdict per dimension → overall.
No review from the first chorus alone.

## Quick Reference

| Dimension | Judge by |
|---|---|
| Writing | lyric craft, hook, structure choices |
| Performance | vocal/instrumental execution vs intention |
| Production | mix arrangement serving the song (or fighting it) |
| Whole | does it cohere as the record it claims to be |

## Procedure

1. **Take it whole.** Full listen (or full read) before writing a word. Note timestamps for
   moments that will carry the review — specifics are the currency.
2. **Separate intention from execution.** What is the record trying to be (genre signals,
   credits, artist statements when fetched)? Grade execution against *that*, then add whether
   the intention was worth having.
3. **Dimension verdicts.** Writing, performance, production, coherence: one short paragraph
   each, every claim tied to a timestamped moment or quoted line. "Great chorus" without the
   moment is cut.
4. **Comparisons sparingly.** Reference records only where a trait genuinely matches or
   instructively differs ("the dry vocal recalls X's Y, minus the swing") — never name-drops
   as decoration.
5. **Verdict.** Two-to-four-sentence overall judgement, highlights and the one flaw that most
   limits it. Score only on an agreed scale; a number without a scale is noise.
6. **For creators' own work:** end with the single highest-leverage fix and the one thing to
   protect at all costs in the next mix/rewrite.

## Pitfalls

- If audio was not actually heard, the review says so in its first lines — lyrics-only
  judgements are labelled.
- Taste is disclosed, not disguised as measurement: "for fans of…" beats false objectivity.
- Genre competence matters: judge a drill beat by drill standards, a ballad by ballad ones;
  state the frame.
- Copyright: short quoted lines for criticism only; no lyric-sheet dumping.

## Verification

- Every dimension claim cites a moment (timestamp or line), the verdict follows from them,
  and the basis (audio heard vs text read) is declared.
