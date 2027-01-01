---
name: desk-reset
description: "Reset a messy workspace: surface, stacks and next session."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Workspace, Focus, Reset, Habits, Desk]
    category: productivity
    related_skills: [nightly-summarizer, voice-note, file-curator]
---

# Desk Reset Skill

The physical-world twin of `nightly-summarizer`: guide a five-minute end-of-session reset of
the user's actual desk — via camera when they share one, or as a spoken checklist pace when
they do not. The point is a clear surface and a laid-out start for tomorrow, achieved in small
named moves, not a lecture about tidiness.

## When to Use

- End of workday: "Reset my desk / help me close up."
- Start of day: "Set up my desk for today."
- Voice sessions where the user is at the desk and hands are free.

## Prerequisites

- `vision_analyze` when the user shares a desk photo; otherwise the spoken checklist path.
- `voice-note` for dictating anything found during the reset ("file this, task that…").

## How to Run

Look (or listen), name the three messes, clear them in the user's chosen order, then lay out
tomorrow's first tools. Five minutes, one surface, done beats perfect.

## Quick Reference

| Move | Done when |
|---|---|
| Clear | surface holds only today's kit |
| Stack | papers/documents in one ordered pile, noted |
| Park | loose items captured via `voice-note` |
| Set up | tomorrow's first tools visible and reachable |

## Procedure

1. **See the surface.** Photo → `vision_analyze` asking for the visible stacks and loose
   zones. No photo → ask "what's on the surface?" and take the spoken inventory.
2. **Name the messes.** At most three named piles ("inbox tray overflowing", "cable tangle
   left", "mugs ×3"). No judgement, just the map.
3. **Clear in order.** User picks the order (or takes the suggestion). Guide one pile at a
   time: file, bin, or park via `voice-note` dictation. Five minutes is the budget — a pile
   half-done beats a lecture finished.
4. **Set up tomorrow.** Notebook/tools for the first task laid out by the keyboard; tomorrow's
   first move (from `nightly-summarizer` or stated now) placed where hands land.
5. **Confirm with a photo if offered**, or a spoken line: "Surface clear, tomorrow's notebook
   out, two items parked as notes." Then stop — the reset is a ritual, not a project.

## Pitfalls

- Never mock the mess; the skill's tone is a calm colleague at the end of a long day.
- Anything valuable or fragile gets handled by the user's hands, guided verbally only.
- A shared-desk photo may show other people/screens: describe zones, never names or content.
- If the user is mid-workflow, say so and shrink the reset to the surface edge only.

## Verification

- The surface in the final photo (or user's report) holds only tomorrow's kit, parked items
  were filed, and the whole reset stayed inside the time budget.
