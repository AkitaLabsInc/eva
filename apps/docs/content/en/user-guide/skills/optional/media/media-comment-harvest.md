---
title: "Comment Harvest — Mine audience comments into topics and improvements"
sidebar_label: "Comment Harvest"
description: "Mine audience comments into topics and improvements"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Comment Harvest

Mine audience comments into topics and improvements.

## Skill metadata

| | |
|---|---|
| Source | Optional — install with `eva skills install official/media/comment-harvest` |
| Path | `optional-skills/media/comment-harvest` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `Comments`, `Audience`, `YouTube`, `Social`, `Feedback` |
| Related skills | [`youtube-content`](../../bundled/media/media-youtube-content.md), [`hook-labs`](../../optional/creative/creative-hook-labs.md), [`calendarsmith`](../../optional/creative/creative-calendarsmith.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Comment Harvest Skill

Read a video's or channel's comments and come back with what the audience is actually asking
for: clustered topics, the top questions with counts, corrections worth making, and the
sentiment arc — evidence for the next `video-forge` plan, not vibes. It summarises public
comments; it never replies, DMs or exposes commenters beyond first names already public.

## When to Use

- "What are people asking for in my comments?"
- Planning the next videos from audience signal.
- Monthly audience review for a channel.

## Prerequisites

- `browser_exec` or `web_extract` on the comments surface the user points to; `youtube-content`
  transcript for context on what the video claimed.
- `write_file` for the harvest report when it should persist.

## How to Run

Collect (bounded sample, stated) → cluster → count → report. Sample size and date range go in
the report header; an unbounded crawl is out of scope.

## Quick Reference

| Output block | Form |
|---|---|
| Top asks | topic + comment count + example quote |
| Corrections | claim vs comment evidence, flagged |
| Sentiment | one line per video/period, with the swing |

## Procedure

1. **Bound the harvest.** Named videos/channels and a date window; a stated cap (e.g. newest
   500 comments per video). Record the cap in the report.
2. **Collect and clean.** Fetch via `browser_exec`/`web_extract` as the surface allows; drop
   spam, bot text and pure emoji storms. Note the drop count — silence about filtering is how
   harvests lie.
3. **Cluster.** Group by topic in the audience's own words (their nouns, not the channel's).
   Merge near-duplicates; keep the clearest example quote per cluster, attributed by display
   name only as already public.
4. **Count honestly.** Each cluster carries its comment count and share of the sample. "Many
   people asked" becomes "23 of 480".
5. **Flag corrections.** Where comments contradict a claim made on camera, list claim, evidence
   and the suggested on-record correction. Facts get `fact-check` treatment when they matter.
6. **Close with topics.** Three-to-five next-video topics ranked by cluster size × channel fit,
   handed to `video-forge` as seeds.

## Pitfalls

- Loudest ≠ most representative: counts first, anecdotes second, always labelled.
- Never quote private messages or non-public comments; public thread text only.
- Manufactured engagement (bought comments, brigades) is flagged as suspect, not harvested
  as signal.
- Do not reply or moderate from the harvest; it is read-only intelligence.

## Verification

- Counts in the report sum to the stated (post-clean) sample, and every correction cites the
  on-camera claim it contradicts.
