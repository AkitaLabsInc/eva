---
title: "Nightly Summarizer — Roll the day into a dated journal entry and next moves"
sidebar_label: "Nightly Summarizer"
description: "Roll the day into a dated journal entry and next moves"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Nightly Summarizer

Roll the day into a dated journal entry and next moves.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/nightly-summarizer` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Journal`, `Daily`, `Summary`, `Planning`, `Reflection` |
| Related skills | [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md), [`obsidian`](../../bundled/note-taking/note-taking-obsidian.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Nightly Summarizer Skill

Close the day with a short journal entry: what got done, what is still open, and the first
three moves for tomorrow. It reads today's work from the sources Eva already touched —
session history, notes written, tasks completed, host journal — and writes one dated entry
for the vault or journal file. It summarises; it does not re-decide the user's priorities.

## When to Use

- A scheduled end-of-day tick.
- "Wrap up today / summarise my day."
- The night half of the `morning-brief` loop.

## Prerequisites

- `write_file` / `read_file` for the journal (vault path resolved as in `obsidian`, or the
  profile journal file).
- `terminal` for `eva host` journal tail and any session-log reads the profile keeps.

## How to Run

Collect today's artefacts, draft four short blocks, append the dated entry, then confirm with
the first move for tomorrow. Keep the whole entry under a screenful.

## Quick Reference

| Block | Content |
|---|---|
| Done | shipped/finished things, from real artefacts |
| Open loops | started but unfinished, with the blocker if stated |
| Noted | decisions and facts worth remembering |
| Tomorrow | three moves max, first one concrete |

## Procedure

1. **Collect.** Today's notes written (`write_file` artefacts), tasks completed, files changed
   in active repos, and the host journal's day entries. Use `search_files`/`read_file` on the
   journal and vault; do not rely on chat memory alone.
2. **Draft the four blocks.** Done = things with evidence (a file, a commit subject, a
   completed task). Open loops = anything started today without a completion marker, named
   with its last state. Noted = decisions made today in one line each.
3. **Pick tomorrow's three.** Prefer open loops that unblock others; the first move must be
   doable in one sitting and named as an action, not a topic ("send the invoice", not
   "billing").
4. **Write the entry.** Append under today's date in the journal file with the four blocks.
   Never rewrite yesterday's entry; corrections go in today's.
5. **Confirm briefly.** Spoken or written, one line: "Today's wrapped — tomorrow starts with
   &lt;first move>." The full entry lives in the journal, not repeated aloud.

## Pitfalls

- Do not invent completions: no artefact, no "done".
- Sensitive detail stays in the journal file; the spoken close-out carries only the headline.
- Three moves is a cap, not a target — a quiet day gets one honest move.
- If sources are unreachable, write what is evidenced and mark the gaps, rather than skipping
  the entry.

## Verification

- The dated entry exists with all four blocks, every "done" item traces to an artefact, and
  the first tomorrow-move is an actionable verb phrase.
