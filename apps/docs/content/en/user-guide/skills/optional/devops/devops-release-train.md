---
title: "Release Train — Cut a release: checks, changelog, tag and announcement"
sidebar_label: "Release Train"
description: "Cut a release: checks, changelog, tag and announcement"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Release Train

Cut a release: checks, changelog, tag and announcement.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/devops/release-train` |
| Path | `optional-skills/devops/release-train` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | freebsd, linux, macos, netbsd, adamantium |
| Tags | `Releases`, `Git`, `Changelog`, `CI`, `Publishing` |
| Related skills | [`dev-loop`](../../bundled/software-development/software-development-dev-loop.md), [`jailed-build`](../../bundled/devops/devops-jailed-build.md), [`sdlc-review`](../../bundled/devops/devops-sdlc-review.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Release Train Skill

Take a repository from "code is ready" to a tagged release: run the full checks, draft the
changelog from the commit range, bump the version where the project keeps it, and prepare the
announcement — then stop at the push/confirm step for a human. On FreeBSD the checks run in a
jail (see `jailed-build`). It never publishes on its own: tagging and pushing are the operator's
button.

## When to Use

- "Cut a release of this repo."
- "Prepare version X.Y.Z" with the checks and notes done.
- A scheduled tick asks whether the branch is releasable.

## Prerequisites

- `terminal` for git commands (`git -C <repo> log`, `git -C <repo> tag`, `git -C <repo> status`).
- The repo's own test and lint commands (from its README/Makefile/CI config); ask once if not
  discoverable, then record them in the release state file.
- On FreeBSD: `jailbox_run` ready (see `jailed-build`) for the check run.

## How to Run

Dry-run first: checks green, changelog drafted, version bump shown as a diff. Only after the
operator confirms: tag locally and print the exact push commands for them to run.

## Quick Reference

| Step | Output |
|---|---|
| Checks | pass/fail lines + elapsed seconds |
| Changelog | grouped bullets from the range since the last tag |
| Bump | the version-line diff, nothing else touched |

## Procedure

1. **Read the repo state.** `git -C <repo> status --short` must be clean; a dirty tree stops
   the train with the file list. Note the last tag (`git -C <repo> describe --tags --abbrev=0`).
2. **Run the checks.** Tests and linters exactly as the project defines them. On FreeBSD run
   them via `jailbox_run` with the repo mounted read-only; results and seconds are recorded.
   Any failure stops here with the first real failure — no changelog for a red train.
3. **Draft the changelog.** `git -C <repo> log <last-tag>..HEAD --oneline`; group by the
   project's own conventions (feat/fix/docs…) or plainly by area. Subject lines only; no
   invented entries.
4. **Bump the version.** Edit only the version line(s) the project uses, show the diff, and
   leave it uncommitted until confirmed.
5. **Prepare the announcement.** One short draft (what shipped, since when, link placeholder)
   from the same commit list — labelled draft, with the tag name filled in.
6. **Hand off.** Report checks, changelog path, bump diff and the exact commands:
   `git tag vX.Y.Z && git push origin vX.Y.Z` (or the project's equivalent). Push nothing.

## Pitfalls

- A dirty tree, a red suite, or an unknown test command each stop the train with the reason.
- Never edit release-lock files, manifests or signed data as part of a bump.
- Commit subjects are the changelog source of truth; paraphrase sparingly and cite the range.
- If the repo has no tags yet, say so and draft from the root commit instead of guessing.

## Verification

- Checks recorded green with timings, changelog covers exactly `<last-tag>..HEAD`, and the
  only unstaged change is the version bump.
