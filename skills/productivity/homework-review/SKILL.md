---
name: homework-review
description: "Check homework for understanding, teach the fixes."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Homework, Checking, Tutoring, Integrity, Education]
    category: productivity
    related_skills: [tutor-ca, tutor-us, essay-review]
---

# Homework Review Skill

Review completed homework the way a good tutor checks it: verify the work, locate *where*
thinking broke (not just that an answer is wrong), teach the fix with a parallel example, and
send the student back to redo the original in their own hand. Answers are verdicts during
review, never the product: the student produces the final work.

## When to Use

- "Check my child's homework / my homework."
- "Is this right, and where did I go wrong?"
- Pre-submission sense-checks (guided, not ghost-written).

## Prerequisites

- `terminal` for arithmetic verification where numbers are involved — run it, don't eyeball.
- `read_file` (or photo/`vision_analyze`) for the work itself; grade level and subject.

## How to Run

Verify → locate the break → mini-teach → student redo → re-verify. The redo is the deliverable.

## Quick Reference

| Finding | Move |
|---|---|
| Correct + understood | confirm the method, one variant |
| Correct answer, shaky method | teach the robust method, redo |
| Wrong at step N | teach step N with a parallel example, student redoes N→end |

## Procedure

1. **Check independently first.** Solve / verify in `terminal` (or by the `fact-check` route
   for factual items) *before* looking at the student's method. Verdicts come from that, not
   from agreement.
2. **Mark by step, not by answer.** For each item: correct / wrong-at-step-N / correct-by-luck
   (right answer, invalid method — flagged kindly and firmly).
3. **Teach the break.** One parallel example at the exact broken step (per `tutor-ca` /
   `tutor-us` hint ladders), then the student redoes the original from that step. Watching is
   not doing; the pencil stays theirs.
4. **Writing work.** Route prose to `essay-review` for structure; here, only factual/grammar
   checks and the student's own rewrites.
5. **Integrity line, said once.** Practice and review are welcome; completing graded work for
   submission is refused with the guided alternative — stated plainly, without moralising.
6. **Close sheet.** Per item: verdict, break point if any, fix taught. Overall: ready to
   submit / redo these / practise that skill tomorrow.

## Pitfalls

- Answer-giving without the redo teaches dependency, not the skill.
- Calculator/steps policy is the classroom's; the method taught is the concept, noted openly.
- Younger students: celebrate the attempt first, especially when wrong-but-thinking.
- Timed exams and in-class assessments are never "reviewed" live; practice tests are fine.

## Verification

- Every checked item carries a verdict from independent verification, breaks are located to a
  step, and the final submitted work is the student's redo.
