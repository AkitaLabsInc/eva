---
title: "Essay Review — Review essays: argument, structure, style, next draft"
sidebar_label: "Essay Review"
description: "Review essays: argument, structure, style, next draft"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Essay Review

Review essays: argument, structure, style, next draft.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/essay-review` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Essays`, `Writing`, `Review`, `Editing`, `Education` |
| Related skills | [`homework-review`](../../bundled/productivity/productivity-homework-review.md), [`tutor-ca`](../../optional/research/research-tutor-ca.md), [`tutor-us`](../../optional/research/research-tutor-us.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Essay Review Skill

Review an essay the way a strong writing teacher does: thesis and argument first, structure
second, sentences third — with margin-level specifics and a next-draft plan the writer can
execute. It coaches revision; for graded submissions it guides rather than ghost-writes (the
line is `homework-review`'s). The writer's voice is protected: suggestions are offered with
reasons, never imposed as replacements.

## When to Use

- "Review my essay / tell me what's working and what isn't."
- Pre-submission polish on the writer's own draft.
- Teaching review for a student's draft (with `tutor-ca` / `tutor-us` framing).

## Prerequisites

- `read_file` for the draft (or the pasted text); the assignment prompt/rubric when one exists.
- `fact-check` when the essay makes sourced claims that need verification.

## How to Run

Read whole → thesis check → structure map → line notes (sparing) → revision plan. Praise
specifics, critique specifics; "good flow" is banned vocabulary.

## Quick Reference

| Layer | Question it answers |
|---|---|
| Argument | does the thesis hold and do paragraphs prove it? |
| Structure | can a readerOutline the essay from topic sentences alone? |
| Sentences | the 5 highest-leverage fixes, not 50 nits |

## Procedure

1. **Read whole, then state the thesis back.** If the reviewer cannot state the thesis in one
   sentence, that is the first finding — the essay's main problem, politely named.
2. **Map the structure.** One line per paragraph (its job). Flag: paragraphs with two jobs,
   evidence without a claim, claims without evidence, conclusions that introduce new material.
3. **Argument audit.** Counterarguments engaged or dodged? Sources used or name-dropped?
   Logical gaps located by paragraph. Claims needing `fact-check` are listed for verification.
4. **Line-level, rationed.** Five-sample fixes only: the recurring habits (wordiness, passive
   drift, citation format) with quoted examples and a before/after. The writer fixes the rest
   with the pattern named.
5. **Revision plan.** Ordered, doable steps: restructure X, cut Y, add evidence for Z, then
   line pass. One sitting-sized list, hardest structural item first.
6. **Close with the keeper.** The single strongest sentence/passage named — the voice to
   revise *toward*. Ends the review on the writer's real strength.

## Pitfalls

- Rewriting the essay in the reviewer's voice is failure: coach moves, keep their sentences.
- Rubric-first grading is the school's job; this skill explains against the rubric when given,
  and says so when judged freely.
- Graded-work integrity: heavy rewrites become tutoring (per `homework-review`); light copy-
  editing of the writer's own sentences is fine.
- Length is not a flaw or a virtue; proportions are both.

## Verification

- The review states the thesis back correctly, maps every paragraph, rations line edits, and
  ends with an executable revision order.
