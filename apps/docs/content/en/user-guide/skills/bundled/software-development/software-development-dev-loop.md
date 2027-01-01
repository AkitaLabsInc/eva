---
title: "Dev Loop — Watch a repo and report its test results per commit"
sidebar_label: "Dev Loop"
description: "Watch a repo and report its test results per commit"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Dev Loop

Watch a repo and report its test results per commit.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/software-development/dev-loop` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Development`, `Testing`, `CI`, `Git`, `FreeBSD`, `Jail` |
| Related skills | [`jailed-build`](../../bundled/devops/devops-jailed-build.md), [`systematic-debugging`](../../bundled/software-development/software-development-systematic-debugging.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Dev Loop Skill

Watch a repository, and whenever HEAD moves, run its test command and report the result in
plain English: what changed, whether the tests passed, and the first real failure if not. On
FreeBSD the tests run in a throwaway jail (see `jailed-build`); elsewhere they run directly.
It reports facts from that run — it does not fix code, commit, or push.

## When to Use

- "Keep an eye on this repo and tell me when tests break."
- After asking for a change, to confirm the suite still passes.
- A scheduled tick asks for the dev-loop check.

## Prerequisites

- `terminal` for git commands (`git -C <repo> log`, `git -C <repo> status`).
- On FreeBSD: the `jailbox` plugin and a ready template (see `jailed-build`). Without it, run
  the test command directly and say so.
- A known test command for the repo (from its README, Makefile, or `pyproject.toml`); ask once
  if unknown, then remember it in the state file.

## How to Run

One pass per tick: read HEAD, compare with the last reported commit, run tests only if HEAD
moved, write the state file, then report (or stay silent when nothing changed and the last run
was green).

## Quick Reference

| State | Report |
|---|---|
| HEAD unchanged, last run green | one quiet line (or nothing on a schedule) |
| HEAD moved, tests pass | short summary + new commit subject |
| HEAD moved, tests fail | first failing test, its output, and the diff summary |
| Test command unknown | ask once, store the answer, then run |

## Procedure

1. **Read the repo.** `git -C <repo> log -1 --oneline` and `git -C <repo> status --short`. A
   dirty tree is reported, not stashed or committed.
2. **Compare.** Load the state file (per-repo JSON under the profile home). If HEAD equals the
   stored commit and the last result was green, there is nothing new: say so briefly (or stay
   silent on a schedule) and stop.
3. **Summarise the change.** `git -C <repo> log <last>..HEAD --oneline` and
   `git -C <repo> diff --stat <last>..HEAD` — filenames and counts, not full diffs.
4. **Run the tests.** On FreeBSD, mount the repo read-only into a jailbox sandbox
   (`jailbox_run` with `mounts: ["<repo>:ro"]`, network off unless the suite needs it) and run
   the recorded test command there. Elsewhere run it directly with `terminal`. Always set a
   timeout and record elapsed seconds.
5. **Report.** Pass: subjects of the new commits, files changed, test count and time. Fail: the
   first failing test name, its output tail, and the most likely file from the diff. One
   message, plain English, no stack-trace dumps unless asked.
6. **Record.** Write HEAD, result, timestamp and elapsed seconds to the state file before
   reporting, so a crash mid-report cannot double-report the same commit.

## Pitfalls

- Never run tests on the host when the jail path failed — report the jail problem instead.
- A dirty working tree means the test result may not reflect HEAD; say "uncommitted changes
  present" and treat the result as provisional.
- Do not retry a failing suite silently hoping for green; flaky evidence is a finding.
- Keep the repo path and test command in the state file, never hard-coded in prose.

## Verification

- The state file's commit equals current HEAD after a run, and its result matches the report.
- A re-run with no new commits produces no test execution and no duplicate report.
