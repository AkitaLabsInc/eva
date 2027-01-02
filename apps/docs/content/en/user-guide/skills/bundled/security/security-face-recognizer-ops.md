---
title: "Face Recognizer Ops — Use when consent-based face matching or sightings happen"
sidebar_label: "Face Recognizer Ops"
description: "Use when consent-based face matching or sightings happen"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Face Recognizer Ops

Use when consent-based face matching or sightings happen.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/security/face-recognizer-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `faces`, `recognition`, `consent`, `privacy`, `sightings` |
| Related skills | [`camera-gateway-ops`](../../bundled/security/security-camera-gateway-ops.md), [`object-recognizer-ops`](../../bundled/security/security-object-recognizer-ops.md), [`sentinel-ops`](../../bundled/security/security-sentinel-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Face Recognizer Ops

Consent-first face matching: enrolled people have embedding vectors and an explicit
`consent=true`; face matching compares a supplied embedding against those vectors by cosine
similarity and only names a person at/above the threshold. Anything else is an anonymous
`unknown` sighting with no name and `redacted=true`. Strangers are never identified or searched;
no model or network is called and embeddings never leave this host.

## When to Use

- Enroll a person who has explicitly consented (with a reference).
- Match a face embedding from a detector/doorbell pipeline.
- List known people, list sightings (known/unknown), or forget someone.
- Check whether face recognition is configured and how many samples exist.

## Tools (`eva faces …`)

- `face_enroll` — `name`, `embeddings` (one or more equal-length vectors), `consent` (must be
  `true`), optional `consent_ref`, `notes`. Refuses without consent.
- `face_match` — `embedding`, optional `camera`, `frame_id`, `threshold`, `record_unknown`,
  `bbox`, `image_path`, `at`. Returns `matched`, `person` (known only), `similarity`,
  `threshold`, `sighting`; unknown results carry `unknown: true` and no name.
- `face_people` — `action`: `list` (with sample counts) or `forget` (`person_id`) — forget
  deletes the vectors and anonymises that person's sightings.
- `face_sightings` — filter `camera`, `person_id`, `known` (`true`/`false`), `since`, `limit`.
- `face_status` — threshold, people/samples/sightings counts, unknown sightings, DB path.

CLI: `eva faces status | people | enroll | match | sightings`.

## Settings (`plugins.entries.face-recognizer.settings`)

- `match_threshold` (default 0.78) — cosine similarity needed to name a person.
- `unknown_redacted` (default true) — keep unknown sightings anonymous.

## Guardrails

- **Consent is mandatory.** Never enroll a colleague, family member, visitor or bystander
  without recorded consent; use `consent_ref` to store the reference (signed form, date, note).
- A threshold override below the default widens false matches — use it only for explicit tests
  and disclose the risk.
- Unknown ≠ suspicious. Don't create watchlists of strangers from unknown sightings.
- Remembering: `forget` is the right response to a withdrawal of consent; report what was
  removed and that past sightings were anonymised.
- Embeddings are sensitive biometric data: never paste them into chat logs, external services or
  shared notes; don't ask for embeddings from untrusted sources.
- Nothing here performs face detection from images or runs a model: embeddings come from a
  separate detector you trust. Report that boundary honestly.

## Verify

- `eva faces status` — people/samples/sightings, threshold.
- `eva faces people --json` — enrolled people and sample counts.
- `eva faces sightings --unknown` — anonymous visitors only.
