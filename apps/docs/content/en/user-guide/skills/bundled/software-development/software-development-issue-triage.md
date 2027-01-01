---
title: "Issue Triage — Triage a GitHub issue queue into a ranked work list"
sidebar_label: "Issue Triage"
description: "Triage a GitHub issue queue into a ranked work list"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Issue Triage

Triage a GitHub issue queue into a ranked work list.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/software-development/issue-triage` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `GitHub`, `Issues`, `Triage`, `Prioritisation` |
| Related skills | [`github`](../../bundled/software-development/software-development-github.md), [`dev-loop`](../../bundled/software-development/software-development-dev-loop.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Issue Triage Skill

Turn an untriaged GitHub issue pile into a ranked, actionable list: duplicates merged,
missing-info items flagged with exactly what is needed, and the rest ordered by severity and
age with a one-line rationale each. It proposes labels and comments as drafts; applying them
is the maintainer's call. It never closes, assigns or comments without confirmation.

## When to Use

- "Triage the open issues on this repo."
- "What's actually worth working on first?"
- A weekly tick asks for the queue state.

## Prerequisites

- `terminal` for `gh issue list` / `gh issue view` in the repo (or the `github` skill's
  tooling).
- The repo's own severity/label conventions, read from existing issues; state them before
  ranking.

## How to Run

List, cluster, rank, draft. Output is a table the maintainer can act on in one pass, plus
ready-to-paste comment drafts for the needs-info items.

## Quick Reference

| Bucket | Moves |
|---|---|
| Do first | confirmed bug/behaviour, severity stated |
| Needs info | draft comment naming the missing pieces |
| Duplicate | link to the canonical issue |
| Stale | aged, no signal — maintainer decides |

## Procedure

1. **List the queue.** `gh issue list --state open --limit 100` with labels and ages. Note the
   total honestly; if it exceeds the limit, say so and triage the oldest first.
2. **Cluster duplicates.** Same symptom, same root cause = one canonical issue; the rest get
   "duplicate of #N" drafts.
3. **Check reproducibility info.** For each candidate: versions, steps, expected vs actual,
   platform. Missing pieces go into a needs-info draft — specific, not "please provide more
   info".
4. **Rank the actionable.** Severity (data loss / crash / wrong result / cosmetic), then age,
   then impact signal (comments, reactions, linked PRs). One line of rationale per issue.
5. **Present the table.** Columns: issue, title, bucket, severity, next action, draft comment
   where applicable. End with counts per bucket.
6. **Apply only on confirmation.** Labels, comments and closures happen after the maintainer
   approves the table, item by item or all at once in their words.

## Pitfalls

- No evidence, no severity inflation: anunreproduced report ranks below a confirmed bug
  however loudly it is titled.
- Reporter-identifying details stay in the repo; nothing personal goes into the summary copy
  destined anywhere else.
- A closed-as-fixed issue that is still open (linked PR merged) is a finding, not a duplicate.
- Do not promise timelines in draft comments.

## Verification

- Every open issue in the list appears exactly once in the table; duplicates point at a real
  canonical issue; counts per bucket sum to the listed total.
