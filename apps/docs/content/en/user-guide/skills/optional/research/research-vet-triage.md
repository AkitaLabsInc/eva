---
title: "Vet Triage — Describe pet symptoms clearly for the vet, safely"
sidebar_label: "Vet Triage"
description: "Describe pet symptoms clearly for the vet, safely"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Vet Triage

Describe pet symptoms clearly for the vet, safely.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/research/vet-triage` |
| Path | `optional-skills/research/vet-triage` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Pets`, `Veterinary`, `Health`, `Triage`, `Animals` |
| Related skills | [`clinic-coach`](../../optional/research/research-clinic-coach.md), [`agri-planner`](../../optional/research/research-agri-planner.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Vet Triage Skill

Help an owner describe what is wrong with their animal in terms a veterinarian can use fast:
onset, behaviour change, intake/output, vitals the owner can observe, exposures — organised
into a clean handover note, with red-flag urgency stated plainly. It never diagnoses, never
prescribes, and any emergency sign routes to a vet now, note second.

## When to Use

- "My dog/cat/horse is doing X — is it urgent / what do I tell the vet?"
- Preparing for a vet visit or telehealth consult.
- Farm follow-ups from `agri-planner` that need a vet's eyes.

## Prerequisites

- `write_file` for the triage note when the owner wants it saved/shared.
- `web_search` only for finding local emergency vet contacts/hours if asked — with sources.

## How to Run

Red flags first (yes/no), then the structured story. One page, owner-facts only, unknowns
named.

## Quick Reference

| Block | Content |
|---|---|
| Red flags | breathing trouble, collapse, bloat, seizures, uncontrolled bleeding → vet now |
| Story | onset, duration, behaviour, appetite, water, urination/defecation |
| Exposures | new foods, toxins, ticks, recent travel/contact animals |

## Procedure

1. **Red-flag screen, first.** Breathing difficulty, collapse/unresponsiveness, severe bloat,
   seizures, uncontrolled bleeding, suspected toxin ingestion, inability to urinate: any "yes"
   means the answer is "emergency vet now" with the note built around that instruction.
2. **Structured history.** Species/breed/age/weight as known; onset and progression; appetite,
   thirst, energy, gait, voice; vomiting/diarrhoea/urination changes with frequency and
   character (owner-observed only, no invented measurements).
3. **Observables.** Temperature only if the owner actually took it (method stated); gum colour,
   capillary refill only if they can describe it safely. Unknowns are written as unknown.
4. **Exposures and meds.** Everything new in food, environment, plants by the house, and every
   medicine/supplement given with dose and time as the owner reports — this block prevents
   the commonest history gaps.
5. **Questions for the vet.** Three to five owner questions (urgency, home care until seen,
   what to watch for) appended to the note.
6. **Handover note.** One page, readable aloud at reception: red-flag answer first, then
   history blocks in order. Photos of the animal/symptoms ride along when provided.

## Pitfalls

- No diagnosis, no differential rankings, no "probably just…" reassurance — ever.
- Human medicines are never suggested; doses of anything are the vet's call.
- Species matters: cat, dog, horse, bird and exotics red flags differ; ask when unstated.
- A calm note must never slow an emergency: red flags outrank completeness.

## Verification

- The note answers the red-flag screen explicitly, every fact is owner-reported or marked
  unknown, and no diagnosis or prescription appears.
