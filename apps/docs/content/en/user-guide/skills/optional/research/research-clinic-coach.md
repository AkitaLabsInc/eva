---
title: "Clinic Coach — Prepare for a medical visit: history, questions, follow-up"
sidebar_label: "Clinic Coach"
description: "Prepare for a medical visit: history, questions, follow-up"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Clinic Coach

Prepare for a medical visit: history, questions, follow-up.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/clinic-coach` |
| Path | `optional-skills/research/clinic-coach` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Health`, `Medical`, `Preparation`, `Appointments`, `Wellness` |
| Related skills | [`vet-triage`](../../optional/research/research-vet-triage.md), [`fact-check`](../../bundled/research/research-fact-check.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Clinic Coach Skill

Help a patient walk into an appointment prepared: a clean symptom timeline, a complete
medication/allergy list prompt, the questions that matter, and a post-visit note structure —
so the clinician gets signal, not noise. It never diagnoses, never interprets results, and
any emergency or crisis sign routes to urgent care or crisis lines first, paperwork second.

## When to Use

- "Help me prepare for my doctor's appointment."
- Building a symptom timeline before a specialist visit.
- Post-visit: "what did they say / what do I do next?" — note-taking only.

## Prerequisites

- `write_file` for the prep sheet and post-visit note.
- `web_search` only for clinic logistics (hours, preparation instructions the clinic itself
  publishes) and crisis resources when relevant.

## How to Run

Timeline → meds/allergies → questions → visit → follow-up note. Facts are the patient's own
report; interpretation belongs to the clinician.

## Quick Reference

| Block | Content |
|---|---|
| Timeline | symptom, onset, progression, what makes it better/worse |
| Meds list | everything taken, dose, timing, as patient reports |
| Questions | 3–5 ranked, with the one must-ask starred |

## Procedure

1. **Safety screen first.** Chest pain, breathing trouble, suicidal thoughts, severe allergic
   reaction, stroke signs: stop prep, direct to emergency services/crisis lines appropriate to
   their country. Prep resumes only after that instruction is delivered.
2. **Symptom timeline.** What, when started, how it changed, triggers/relievers the patient
   has noticed, impact on sleep/work. Patient's words preserved; clinical terms are not
   foisted on them.
3. **Medication and allergy sweep.** Prescriptions, over-the-counter, supplements, recent
   antibiotics — with doses as the patient states. "None" is recorded as stated, with a gentle
   double-check prompt (inhalers and creams count).
4. **Question list.** Ranked: must-ask first (diagnosis? treatment options and trade-offs?
   tests and what they decide?), then logistics (follow-up timing, warning signs to return
   for). Five is plenty.
5. **Visit capture.** Post-visit note structure ready: what the clinician said, plan, meds
   changed, follow-up date, warning signs given. Patient fills it during/after; Eva does not
   paraphrase medical instructions into new advice.
6. **Logistics sheet.** Where, when, what to bring (referral, imaging, medication list),
   fasting/prep instructions only as the clinic publishes them, fetched and dated.

## Pitfalls

- No differential diagnosis, no "sounds like X", no reassurance medicine: describe, don't label.
- Lab results are quoted, never interpreted beyond what the report itself prints.
- Alternatives and supplements are listed neutrally for the clinician to judge; no endorsements.
- Privacy: the prep sheet stays with the patient; nothing is shared anywhere by this skill.

## Verification

- The prep sheet opens with the safety screen outcome, timeline is dated, meds list includes
  the prompt for OTC/inhalers/creams, and no diagnostic language appears.
