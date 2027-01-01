---
title: "Voice Note — Dictate a thought and have it filed with a read-back"
sidebar_label: "Voice Note"
description: "Dictate a thought and have it filed with a read-back"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Voice Note

Dictate a thought and have it filed with a read-back.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/voice-note` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Voice`, `Dictation`, `Notes`, `Tasks`, `Capture` |
| Related skills | [`obsidian`](../../bundled/note-taking/note-taking-obsidian.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Voice Note Skill

Turn a dictated thought into a filed artefact: a note, a task, or a calendar entry — chosen
from what the sentence actually asks for — and read back exactly where it went so the user
knows the capture worked. It exists for hands-free moments: driving, cooking, walking. It
never files silently and never guesses a destination it cannot defend.

## When to Use

- Voice chat: "Note that…", "Remind me to…", "Put on my calendar…".
- "File this thought…" after a dictated sentence.
- Any hands-free capture where the user cannot review a screen.

## Prerequisites

- The voice pipeline (STT/TTS) for dictate-and-read-back in voice chat; in text chat the same
  procedure applies to a pasted transcript.
- `caldav_add_task` / `caldav_add_event` when the CalDAV plugin is enabled; `write_file` for
  notes (Obsidian vault via the `obsidian` skill when configured).
- `terminal` only for resolving the vault path when it is not already known.

## How to Run

Classify, file, read back. One sentence in, one confirmation out: what was filed, where, and
the key words Eva heard. If classification is genuinely ambiguous, ask one short question
instead of guessing.

## Quick Reference

| Heard shape | Filed as |
|---|---|
| "remind me to …", "add a task …" | CalDAV task |
| "on &lt;day> at &lt;time> …" | CalDAV event |
| everything else | note in the vault / notes file |

## Procedure

1. **Transcribe.** Use the provided transcript (voice pipeline) as-is. The user's name is
   spelled as they spell it, whatever the transcriber produced.
2. **Classify.** Task if it names something to do; event if it names a when; note otherwise.
   A sentence can be both ("remind me Friday to call the dentist") — file the task, and mention
   Friday in the read-back rather than inventing a calendar invite.
3. **File it.** Task → `caldav_add_task` with only the words heard (no invented due dates).
   Event → `caldav_add_event` only when day and time are both present; otherwise file a task.
   Note → `write_file` into the resolved vault or notes location, dated, with the transcript
   verbatim. No plugin? File a note and say the calendar plugin is off.
4. **Read back.** One short spoken line: "Filed as a task: call the dentist. It'll be in
   tomorrow's brief." Name the destination type and the gist — never account details.
5. **On failure, keep the words.** If filing fails, repeat the captured text in the reply so
   nothing is lost, and say the failure plainly.

## Pitfalls

- Never invent dates, times, people or places the dictation did not contain.
- Do not create a calendar event from a vague "soon" or "later".
- Hands-free means no confirmation dialogs mid-capture; classify conservatively instead.
- Private content stays in the filing system; the spoken read-back carries only the gist.

## Verification

- The filed artefact exists (task/event/note id or path) and its text matches what was
  dictated, and the read-back named the right destination type.
