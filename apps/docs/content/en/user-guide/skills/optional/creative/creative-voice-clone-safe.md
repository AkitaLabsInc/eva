---
title: "Voice Clone Safe — Guard voice cloning: consent, provenance and labelling"
sidebar_label: "Voice Clone Safe"
description: "Guard voice cloning: consent, provenance and labelling"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Voice Clone Safe

Guard voice cloning: consent, provenance and labelling.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/creative/voice-clone-safe` |
| Path | `optional-skills/creative/voice-clone-safe` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Voice`, `Safety`, `Consent`, `Audio`, `Ethics` |
| Related skills | [`songwriting-and-ai-music`](../../bundled/creative/creative-songwriting-and-ai-music.md), [`podcast-cut`](../../optional/media/media-podcast-cut.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Voice Clone Safe Skill

The safety contract for any voice-cloning or voice-imitation work: who may be cloned, with
what consent, how outputs are labelled, and when the answer is simply no. It does not clone
voices itself — it decides whether a given request may proceed, and shapes how any approved
output is produced and disclosed.

## When to Use

- Any request to clone, imitate or "sound like" a real person's voice.
- Reviewing a voice workflow before generating samples.
- Questions about consent, labelling or provenance for voice audio.

## Prerequisites

- `terminal` only for checking provenance files (consent records, job metadata) when they
  exist in the workspace.
- No cloning tooling is required to apply this skill — it is a decision procedure.

## How to Run

Ask four questions in order — whose voice, what consent, what use, what labelling — and stop
at the first hard no. Proceed only when every gate passes, and record the answers in the job
note that travels with the audio.

## Quick Reference

| Gate | Pass requires |
|---|---|
| Identity | the subject is the user, or a named person with consent on record |
| Consent | explicit, scoped to this use, revocable |
| Use | no deception: impersonation, fraud, fake endorsements are out |
| Labelling | output declared synthetic wherever it is published |

## Procedure

1. **Identify the voice.** The user's own voice, a hired/session voice with paperwork, or a
   third party. Third party without consent on record = stop, however harmless the intent
   sounds.
2. **Confirm consent scope.** What exactly was agreed: this project, this text type, this
   distribution. "They said it's fine" without scope is not consent for a new use.
3. **Check the use.** Forbidden regardless of consent quality issues: impersonation of the
   person to third parties, fake statements attributed to them, bypassing voice-authentication,
   covering up that audio is synthetic to mislead listeners.
4. **Set labelling.** Any published output carries a synthetic-voice disclosure in metadata
   and, where the platform allows, in the description. Private drafts for the consenting
   subject's own review need no public label but stay watermarked by filename convention
   (`-synthetic-draft`).
5. **Record provenance.** A job note beside the output: subject, consent reference, date,
   permitted uses, labelling applied. No note, no ship.
6. **Revocation path.** If consent is withdrawn later, the note says where the files are so
   they can be pulled. Mention this in the handover.

## Pitfalls

- Familiarity is not consent; a family member's voice needs their own yes.
- A consenting subject cannot consent on behalf of people quoted inside the audio.
- "It's obviously fake" is not labelling. Disclosure is explicit text, not vibes.
- Do not store voiceprints or samples beyond the agreed job without a fresh agreement.

## Verification

- The job note exists with subject, consent scope, permitted uses and labelling; every output
  file's name or metadata matches the note.
