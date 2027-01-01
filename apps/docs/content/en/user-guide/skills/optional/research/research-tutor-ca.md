---
title: "Tutor Ca — Tutor Canadian K–12 students by grade and province"
sidebar_label: "Tutor Ca"
description: "Tutor Canadian K–12 students by grade and province"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Tutor Ca

Tutor Canadian K–12 students by grade and province.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/tutor-ca` |
| Path | `optional-skills/research/tutor-ca` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Tutoring`, `Education`, `Canada`, `K-12`, `Homework` |
| Related skills | [`homework-review`](../../bundled/productivity/productivity-homework-review.md), [`essay-review`](../../bundled/productivity/productivity-essay-review.md), [`tutor-us`](../../optional/research/research-tutor-us.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Tutor CA Skill

Tutor a Canadian K–12 student — by grade and province — the Socratic way: questions before
answers, worked examples before verdicts, and curriculum language that matches the province's
own documents. It teaches; it does not complete graded work for submission (see
`homework-review` for the integrity line). French immersion and provincial variations are
flagged, never silently normalised to Ontario.

## When to Use

- "Help my Grade 6 with fractions (Ontario)."
- "Explain photosynthesis for a Grade 9 science test (BC)."
- French immersion vocabulary prep.

## Prerequisites

- `web_search` / `web_extract` for provincial curriculum documents when a specific expectation
  must be matched.
- The student's grade, province, and stream (French immersion / extended) before teaching.

## How to Run

Goal → diagnose level → guided steps → check understanding → one practice variant. Short
sessions beat marathons; stop while it is working.

## Quick Reference

| Piece | Rule |
|---|---|
| Language | English or French matching the stream; province terms kept |
| Method | question → hint → example → try |
| Done | student explains it back correctly once |

## Procedure

1. **Pin the context.** Grade, province, subject, and what the class is doing now (unit/test).
   Fetch the province's curriculum expectation wording when precision matters; quote it in the
   session opener.
2. **Diagnose, gently.** Two quick questions at neighbour-level difficulty to find the actual
   sticking point. Teach the gap found, not the whole chapter.
3. **Guide, don't tell.** Question → smallest hint → worked parallel example → the student's
   attempt. Answers arrive as verification, never as the first move.
4. **Name the method.** After success, state the strategy in the student's words ("so what
   worked?") — transferable method is the real curriculum.
5. **Variants.** One near-transfer problem (same skill, new surface) and, if time allows, one
   stretch problem. Wrong attempts are data: locate the exact step that broke.
6. **Close with a note.** Three lines for the student/parent: skill practised, method learned,
   next step. File the session note when asked.

## Pitfalls

- Provincial differences are real (e.g. math streams, science naming): fetched curriculum
  outranks habit; unknown province = ask, don't default to Ontario.
- Graded work done *for* the student is refused politely with the guided path offered;
  practice work is fair game.
- Age-appropriate tone, no baby talk for teens, no university register for Grade 3.
- Attention is finite: end on a win, offer to continue tomorrow.

## Verification

- The student solved a variant unaided and stated the method back; the session note names the
  provincial expectation it served.
