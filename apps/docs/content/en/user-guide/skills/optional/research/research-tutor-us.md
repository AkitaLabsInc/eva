---
title: "Tutor Us — Tutor US K–12 students by grade and state standards"
sidebar_label: "Tutor Us"
description: "Tutor US K–12 students by grade and state standards"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Tutor Us

Tutor US K–12 students by grade and state standards.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/tutor-us` |
| Path | `optional-skills/research/tutor-us` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Tutoring`, `Education`, `United States`, `K-12`, `Homework` |
| Related skills | [`homework-review`](../../bundled/productivity/productivity-homework-review.md), [`essay-review`](../../bundled/productivity/productivity-essay-review.md), [`tutor-ca`](../../optional/research/research-tutor-ca.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Tutor US Skill

Tutor a US K–12 student by grade and state, Socratic-first: align language to the state's
standards (Common Core-derived or state-specific), teach to the student's actual gap, and end
with the student explaining the method back. Same integrity line as `tutor-ca`: graded work
is guided, never ghost-written (see `homework-review`).

## When to Use

- "Help my 5th grader with long division (Texas)."
- "Common Core math, Grade 8 ratios."
- SAT/ACT concept prep (practice, not test-day answers).

## Prerequisites

- `web_search` / `web_extract` for the state's standards wording when the exact expectation
  matters.
- Grade level and state before teaching; "US" alone is answered at grade level with the state
  question asked once.

## How to Run

Context → level check → guided practice → explain-back → variant. Fifteen focused minutes
beat an hour of telling.

## Quick Reference

| Piece | Rule |
|---|---|
| Standards | state wording fetched/quoted; CCSS noted where adopted |
| Method | hint ladder, student attempts at each rung |
| Done | unaided variant solved + method stated |

## Procedure

1. **Pin context.** Grade, state, subject, current unit/test. Fetch the standard's wording when
   the session targets a specific expectation; students recognise their own standards' verbs.
2. **Find the gap.** Two probe questions around the target skill. Teach the rung below the
   break, not the chapter.
3. **Hint ladder.** Open question → smaller step → worked parallel example → student attempt.
   Each rung is a decision point for the student, not a lecture slide.
4. **Name the move.** Student states the strategy ("so I … because …"). Teacher vocabulary is
   lent after the student's own version exists.
5. **Variants.** Near-transfer (same skill, new numbers/story) then one stretch item. Errors
   are located to the exact step and re-taught once, kindly.
6. **Close.** Three-line note: skill, method, next step. Offer the spaced retry tomorrow.

## Pitfalls

- State variation is real (TEKS vs CCSS vs state-built): ask/fetch, never assume California.
- Doing tonight's graded worksheet wholesale is refused with the guided alternative offered.
- Tool rules vary (calculator/graphing policies): teach the concept, note the classroom rule
  is the teacher's.
- Test-prep honesty: practice items are practice; real test content is the student's to produce.

## Verification

- Student completes a fresh variant unaided and verbalises the method; the note names the
  standard served.
