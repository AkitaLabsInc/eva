---
title: "Weekly Review Planning — Weekly reset: commitments, stalled work, next-week plan"
sidebar_label: "Weekly Review Planning"
description: "Weekly reset: commitments, stalled work, next-week plan"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Weekly Review Planning

Weekly reset: commitments, stalled work, next-week plan.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/productivity/weekly-review-planning` |
| Version | `0.2.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Weekly-Review`, `Planning`, `Tasks`, `Calendar`, `Productivity` |
| Related skills | [`obsidian`](../../bundled/note-taking/note-taking-obsidian.md), [`email-inbox-triage`](../../bundled/email/email-email-inbox-triage.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Weekly Review and Planning

_Adapted from Ben Barclay (benbarclay) (MIT); Eva edition supports FreeBSD, NetBSD and Adamantium-based hosts._

Run a bounded weekly reset across the user's chosen systems. This is a concrete recurring task, not a generic productivity methodology — the `weekly-review` Automation Blueprint schedules it as a cron job.

## When to Use

- "Run my weekly review."
- "What did I commit to and what is slipping?"
- "Plan next week from my calendar, tasks, and notes."
- "Find stale projects and waiting items."
- A cron tick fires for a scheduled weekly review.

Don't use for: daily briefs or single-inbox triage (`email-inbox-triage`).

## Procedure

### 1. Reconstruct the week

Fix the start, end and time zone. List the calendar, inbox and task sources actually accessible. Inspect completed work as well as open work. If the user wants commitments from conversations, use `session_search` for the project or person and read the surrounding exchange. A suggestion from Eva needs user acceptance before it becomes a commitment.

### 2. Reconcile the evidence

Use the task ID as the primary key, then link matching thread and event IDs. A calendar invitation shows planned time. Look for a delivered artifact or explicit confirmation before recording completion. Keep delegated work under “waiting” with the responsible person, last contact and next check. Flag active projects with no next action. Call out inaccessible sources.

### 3. Build a feasible plan

Subtract fixed events, travel, focus blocks and an interruption allowance from available time. Fit the user's highest-priority outcomes first. For example, six free hours with two hours reserved leave four hours of planned work. If the next two tasks need three hours each, show the trade-off and what must move.

### 4. Apply only agreed changes

Present the proposed schedule and deferred items. Use the owning connector for approved changes. Read back the affected task and event IDs, including recurrence and time zone. Rerun the view after a partial failure and report which changes are still pending.

## Output Shape

1. Wins and completed commitments
2. Overdue or at risk
3. Waiting/follow-ups
4. Stalled or ambiguous projects
5. Next week's outcomes and calendar constraints
6. Proposed updates awaiting approval
7. Coverage gaps

## Pitfalls

- Planning from tasks without calendar capacity.
- Carrying every unfinished item forward as high priority.
- Marking projects active with no next action.
- Silently deleting or rescheduling personal commitments.
- Treating silence from others as completion.

## Verification

- [ ] Both the completed week and the planning horizon were covered, or gaps are stated.
- [ ] Every stalled/waiting flag traces to a specific record, event, or thread.
- [ ] No task, event, or note was mutated without approval; approved writes were read back.
- [ ] The plan names what was deferred, not just what was chosen.
