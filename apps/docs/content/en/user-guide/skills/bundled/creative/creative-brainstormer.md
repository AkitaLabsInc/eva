---
title: "Brainstormer — Generate and stress-test ideas without killing them early"
sidebar_label: "Brainstormer"
description: "Generate and stress-test ideas without killing them early"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Brainstormer

Generate and stress-test ideas without killing them early.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/creative/brainstormer` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Ideas`, `Brainstorming`, `Creativity`, `Strategy`, `Naming` |
| Related skills | [`calendarsmith`](../../optional/creative/creative-calendarsmith.md), [`video-forge`](../../optional/media/media-video-forge.md), [`founder-desk`](../../optional/productivity/productivity-founder-desk.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Brainstormer Skill

Run a real brainstorm: quantity first with judgement parked, then ruthless clustering, then a
stress-test pass on the survivors (pre-mortem, constraint check) — ending with three ranked
directions and the cheapest next experiment for the top one. It generates widely on purpose;
converging is a separate, labelled phase so the wild ideas survive long enough to be useful.

## When to Use

- "I need ideas for X" (products, names, content, solutions).
- Stuck-projects: when the obvious options are exhausted.
- Naming rounds, campaign angles, feature lists.

## Prerequisites

- `write_file` for the session sheet when quantity is large.
- The brief: goal, constraints that are real, audience. Missing constraints are asked once,
  then the session proceeds on stated assumptions.

## How to Run

Diverge (timed, uncensored) → cluster → score → stress-test top 3 → cheapest experiment. Two
phases, visibly separated; the facilitator never merges them silently.

## Quick Reference

| Phase | Rule |
|---|---|
| Diverge | 15+ ideas, no evaluation language |
| Cluster | by underlying bet, not by surface words |
| Stress | pre-mortem + cheapest test per survivor |

## Procedure

1. **Set the brief.** Goal in one sentence, hard constraints (budget/time/audience) separated
   from tastes. Assumptions written down where invented.
2. **Diverge, timed.** Generate 15+ raw ideas across deliberately different angles: inversion
   (do the opposite), constraint-removal, mashup, extreme user, smallest version. No "yes, but"
   yet — evaluation language is parked by the facilitator, kindly and firmly.
3. **Cluster by bet.** Group ideas that share the same underlying wager about the audience or
   mechanism. Surface-word clusters hide the real choices.
4. **Score the clusters, not the ideas.** Fit to goal, cost to test, ceiling if it works —
   three honest columns. Scores are conversation, not mathematics.
5. **Stress-test the top three.** Pre-mortem each ("it's six months later and this failed because
   …"), constraint audit, and the cheapest experiment that would kill or confirm it fastest.
6. **Deliver.** Ranked three directions with their kill-tests, plus the full raw list appended
   unedited. The user picks; the session does not crown a winner by vibe.

## Pitfalls

- Premature convergence is the default failure: the parked-judgement phase is the skill.
- Quantity quoted without clustering is a dump, not a brainstorm; clusters are the value.
- Wild ideas that violate hard constraints are parked with the constraint named, not mocked.
- One person's taste ranking presented as scores is dishonesty; label whose criteria.

## Verification

- Raw list ≥15 with no evaluative edits, clusters name their underlying bet, and each of the
  top three carries a pre-mortem and a priced next experiment.
