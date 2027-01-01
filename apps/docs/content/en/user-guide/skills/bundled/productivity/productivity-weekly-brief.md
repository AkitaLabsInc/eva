---
title: "Weekly Brief — Roll the week into one brief: done, slipped, next week"
sidebar_label: "Weekly Brief"
description: "Roll the week into one brief: done, slipped, next week"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Weekly Brief

Roll the week into one brief: done, slipped, next week.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/weekly-brief` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Weekly`, `Review`, `Planning`, `Brief` |
| Related skills | [`nightly-summarizer`](../../bundled/productivity/productivity-nightly-summarizer.md), [`morning-brief`](../../bundled/productivity/productivity-morning-brief.md), [`weekly-review-planning`](../../bundled/productivity/productivity-weekly-review-planning.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Weekly Brief Skill

The Sunday-evening counterpart to `morning-brief`: one page covering what the week actually
produced (from the nightly journal and real artefacts), what slipped and why, and a realistic
plan for next week built from the calendar and open loops. It reads the `nightly-summarizer`
entries rather than re-deriving the week from chat memory, and it proposes — commitments stay
the user's to make.

## When to Use

- "Give me the weekly wrap / brief."
- A scheduled Sunday tick.
- Monthly roll-up asks ("what did this month look like?") — same procedure, longer window.

## Prerequisites

- `read_file` for the nightly journal entries; `terminal` for `eva host` weekly samples when
  host state is on the agenda.
- `caldav_list_events` / `caldav_list_tasks` when the CalDAV plugin is enabled; otherwise
  state the gap.

## How to Run

Read the seven nightly entries, cross-check calendar/tasks for the week behind and ahead,
write the one-page brief, end with next week's three priorities as proposals.

## Quick Reference

| Block | Source |
|---|---|
| Produced | nightly "Done" blocks, deduped |
| Slipped | open loops carried ≥3 days |
| Host | week's alerts cleared/still open |
| Next week | calendar ahead + top open loops |

## Procedure

1. **Read the week.** Load the last seven nightly entries. If some are missing, the brief says
   which days are unevidenced rather than reconstructing them.
2. **Tally honestly.** Produced = items marked done with artefacts. Slipped = open loops that
   rolled three or more days, each with its stated blocker (or "no blocker recorded").
3. **Check the host line.** Week's body-journal alerts: cleared, still open, new. One line.
4. **Look ahead.** Next week's calendar (CalDAV) and the top open loops become candidate
   priorities. Capacity check: if the calendar already holds the week, proposals shrink to fit.
5. **Write the brief.** One page: Produced (bullets), Slipped (bullets with blockers), Host
   (one line), Next week (three proposed priorities, each a verb phrase). End with the single
   first move for Monday morning.
6. **File it.** Append to the journal under the week's Sunday date so next week's brief can
   read it.

## Pitfalls

- Reconstructed history is invented history: missing nights stay missing, labelled.
- Slipped items get their blocker quoted or marked unknown — no motivational filler.
- Do not re-plan the user's week as instructions; priorities are proposals until accepted.
- A monthly roll-up reads the weekly briefs, not ninety nightly entries at once.

## Verification

- Every "produced" item traces to a nightly entry; slipped items match the open-loop record;
  the brief fits one page and names its evidence gaps.
