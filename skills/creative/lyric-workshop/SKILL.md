---
name: lyric-workshop
description: "Workshop song lyrics: drafts, surgery and singability."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Lyrics, Songwriting, Music, Workshop]
    category: creative
    related_skills: [songwriting-and-ai-music, ai-music-director]
---

# Lyric Workshop Skill

Treat lyrics as a working draft on the bench: generate sections, then do surgery — stress,
rhyme density, image freshness, singability — with the writer's intent stated first so edits
serve the song, not the editor's taste. Craft structures live in
`songwriting-and-ai-music`; this skill is the iterative workshop around a specific song.

## When to Use

- "Help me write/fix these lyrics."
- A specific section (chorus, bridge) will not land.
- Preparing lyrics for `ai-music-director` or a human singer.

## Prerequisites

- `write_file` for drafts (one file per song; versions in the file, not scattered).
- The song's intent: story, narrator, one-line theme. Ask once if missing.

## How to Run

Intent → draft → sing-test → surgery → version bump. The workshop keeps every version; the
writer chooses, the workshop explains trade-offs.

## Quick Reference

| Test | Method |
|---|---|
| Singability | read aloud at tempo; tongue-twisters flagged |
| Stress | stressed syllables land on beats once metre is set |
| Image | concrete nouns beat abstractions 9 times in 10 |

## Procedure

1. **State intent.** One line theme, narrator's stance, and the emotion the chorus must land.
   Edits are judged against these three lines, nothing else.
2. **Draft wide.** Full skeleton (verse/chorus/bridge) in pencil-quality lines. Quantity first;
   polish is surgery's job.
3. **Sing-test.** Read (or dictate) at intended tempo. Flag: breathless lines, consonant pile-
   ups on downbeats, stress inversions. Mark them inline rather than rewriting silently.
4. **Surgery rounds.** One concern per round: (a) chorus promise rewritten three ways, pick by
   sing-test; (b) rhyme tightening where the draft rhymes by accident or not at all where it
   promises to; (c) image swap — replace one abstract noun per verse with the concrete thing
   it stands for.
5. **Version and compare.** Save as a new version block in the song file with a one-line change
   note. The writer hears/reads versions back-to-back and chooses; both survive until told.
6. **Hand off.** Final lyric sheet with section markers, stress-neutral plain text (no chord
   clutter unless asked), ready for `songwriting-and-ai-music` structures or a generator.

## Pitfalls

- Rewriting someone else's voice into yours is vandalism: propose, explain, let them choose.
- Rhyme at all costs produces greeting-card songs; near-rhyme and internal rhythm are tools.
- Theme statements repeated verbatim are slogans; choruses earn repetition by changing context.
- If the writer's real problem is the melody's range, say so — lyrics cannot fix unsingable notes.

## Verification

- Final sheet sing-tests clean at tempo, the chorus passes the intent line, and the version
  history shows which round fixed what.
