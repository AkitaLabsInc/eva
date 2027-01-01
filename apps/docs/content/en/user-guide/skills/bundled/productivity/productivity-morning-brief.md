---
title: "Morning Brief — Assemble the day's brief: calendar, inbox, host and watches"
sidebar_label: "Morning Brief"
description: "Assemble the day's brief: calendar, inbox, host and watches"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Morning Brief

Assemble the day's brief: calendar, inbox, host and watches.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/morning-brief` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Daily`, `Brief`, `Calendar`, `Inbox`, `Productivity`, `Morning` |
| Related skills | [`email-inbox-triage`](../../bundled/email/email-email-inbox-triage.md), [`self-healing`](../../bundled/devops/devops-self-healing.md), [`nightly-summarizer`](../../bundled/productivity/productivity-nightly-summarizer.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Morning Brief Skill

Compose one short brief that starts the day: today's calendar, the inbox items that need a
decision, host alerts from overnight, and any price or feed watch that fired. It is read-only
organisation, not a new data source — it never sends mail, creates events or changes the host.
Deliver it in the chat the user is reading, and spoken when voice is active.

## When to Use

- "What's my morning brief?" / "Brief me for today."
- A scheduled morning tick (cron) asks for the brief.
- After a night away, to catch up in one pass before work starts.

## Prerequisites

- `terminal` for `eva host` (host vitals) and any installed calendar/mail tools.
- `caldav_status` / `caldav_list_events` when the CalDAV plugin is enabled; otherwise note
  that calendar is unavailable and continue with the rest.
- `himalaya` (or the email gateway) for inbox triage when configured — see
  `email-inbox-triage`. Absent mail is a stated gap, not a silent pass.

## How to Run

Gather first, then write. Keep the brief under a minute to read aloud: six sections max,
one line each, most important first. Speak numbers once, in one unit system. Never read out
credentials, addresses or long identifiers.

## Quick Reference

| Section | Source | Budget |
|---|---|---|
| Today | CalDAV events today | 3 lines max |
| Needs a decision | Inbox triage top items | 3 lines max |
| Host overnight | `eva host`, body journal alerts | 1 line, exceptions only |
| Watches | `price-watch`, feed monitors | lines only when fired |
| Tomorrow | first event / top task | 1 line |
| Gap note | anything unavailable | 1 line |

## Procedure

1. **Calendar.** With `caldav_status` reachable, list today's events with
   `caldav_list_events`. Name start times and titles; skip all-day blocks unless they carry a
   task. If the plugin is off or unreachable, write one line: "Calendar unavailable right now."
2. **Inbox.** Run the inbox triage steps from `email-inbox-triage`: urgent threads, unanswered
   asks, and anything with a deadline today. List at most three, each with the single decision
   it needs. Never claim "inbox clear" without having listed the mailbox.
3. **Host.** Run `eva host` and read the last entries of the body journal. Report only things
   that changed overnight or need attention (failed service, disk trend, new alert). A quiet
   night is one line: "Host quiet overnight."
4. **Watches.** Check the `price-watch` state files and any feed monitors. Report only items
   whose condition fired since the last brief; a watch that did not fire is silence, not a
   line.
5. **Tomorrow.** One line: the first thing tomorrow that needs preparation, or the top open
   task from CalDAV.
6. **Deliver.** Written brief first (short), then the spoken version when voice is on. End
   with the single most useful next action, not a question.

## Pitfalls

- Do not invent calendar, mail or host facts — an unchecked source is a gap line, not a guess.
- Do not re-send the same watch alert every morning; compare against the last brief's state.
- Keep private details out of the spoken version (addresses, full email bodies, account names).
- If a source is slow, drop it and say so; the brief must still arrive.

## Verification

- Every line traces to something actually read this run (a tool result, a log line, a state
  file). No line repeats yesterday's brief unless the underlying fact is still true today.
- The user can act on the brief without asking a follow-up question.
