---
title: "Simplify Code — Parallel 4-agent cleanup of recent code changes"
sidebar_label: "Simplify Code"
description: "Parallel 4-agent cleanup of recent code changes"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Simplify Code

Parallel 4-agent cleanup of recent code changes.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/software-development/simplify-code` |
| Version | `1.2.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `code-review`, `cleanup`, `refactor`, `delegation`, `subagent`, `parallel`, `simplify` |
| Related skills | [`requesting-code-review`](../../bundled/software-development/software-development-requesting-code-review.md), [`test-driven-development`](../../bundled/software-development/software-development-test-driven-development.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Simplify Code — Parallel Review & Cleanup

_Inspired by Claude Code /simplify (MIT); Eva edition supports FreeBSD, NetBSD and Adamantium-based hosts._

Use four perspectives on a selected change. Keep the behavior callers rely on and remove work that serves no purpose. A report-only request ends with findings.

## When to Use

Use for a requested cleanup of a diff, a commit or named files. Honor a requested focus of reuse, quality, efficiency or altitude. “Simplification” selects quality. Keep the review separate from unrelated implementation work.

## Prerequisites

Read the applicable project instructions and identify the test command. Use `terminal` to inspect the working tree and staged changes. Never reset someone else's work to get a clean comparison.

## How to Run

For staged changes, inspect `git diff --cached`. For the last commit, inspect `git show HEAD`. For the working tree, check the staged and unstaged diffs and list untracked files separately. Use `read_file` for surrounding code. Record the starting revision.

## Quick Reference

| Focus | Evidence worth collecting |
|---|---|
| Reuse | An existing helper with the same error behavior and input contract |
| Quality | A branch whose removal still passes a meaningful boundary test |
| Efficiency | Repeated I/O, queries or parsing on the measured path |
| Altitude | A fix at a caller that belongs in the shared owner of the behavior |

## Procedure

1. Pick an observable contract for the change. For a retry loop, capture which operation can repeat, what happens after success and how a final failure reaches the caller.
2. Trace a normal case and a failure case using `search_files` and `read_file`. Record the location, evidence, expected gain and risk for each proposed simplification.
3. Apply the requested perspectives locally. For an authorized parallel review, send independent read-only briefs with `delegate_task`. Give each reviewer the same revision and a different focus. Require file locations and an example. Leave edits to one owner.
4. Merge duplicate findings. A missing worker result is an incomplete review. Check its recorded work before reassigning the gap. For a report-only request, stop here.
5. Use `patch` for the smallest change that removes the cause. If two callers differ on handling an empty result, centralize the shared transformation and leave the policy in each caller.
6. Run the relevant tests after each independent change. For a performance claim, repeat the same workload and compare measurements. Drop a proposed abstraction if it requires more exceptions than the duplication it replaces.

## Pitfalls

- Compatibility wrappers, profile boundaries and isolation around dependencies can be deliberate. Check their history before removing them.
- Combining retries can repeat a real-world action. Preserve the point at which the result becomes durable.
- A smaller diff does not establish a faster implementation. Report what was measured.

## Verification

Read the final diff against the original scope, verify unrelated changes remain intact and rerun the affected suite. Return the changes, evidence, skipped suggestions and unresolved risks.

## Related

If your install has the `subagent-driven-development` skill (optional), it
covers the complementary case: parallel review *during* implementation, per
task. This skill is the standalone *after-the-fact* cleanup pass. Use
`requesting-code-review` for the pre-commit security/quality gate — that's
the bug hunt; this is the cleanup.
