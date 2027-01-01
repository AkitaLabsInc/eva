---
name: thumbnail-chef
description: "Design thumbnail concepts that read at postage size."
version: 1.0.0
author: Akita Labs + Eva
license: MIT
platforms: [linux, macos, windows, freebsd, netbsd, adamantium]
metadata:
  hermes:
    tags: [Thumbnail, YouTube, Design, CTR, Video]
    category: media
    related_skills: [hook-labs, video-forge]
---

# Thumbnail Chef Skill

Cook thumbnail concepts that survive being 120 pixels wide in a feed: one subject, ≤4 words,
the promise from `hook-labs` made visible. It produces concepts and (on confirmation) renders
simple typographic variants with the available image tooling; it does not do photo shoots or
claim CTR outcomes it cannot measure.

## When to Use

- "Design the thumbnail concept for this video."
- Reworking a packaged video whose thumbnail underperforms.
- Variants for a title/thumbnail A/B test.

## Prerequisites

- The one-sentence promise and winning hook from `hook-labs` (or `video-forge`).
- `write_file`/`vision_analyze` for checking rendered variants at small size.

## How to Run

Promise → subject → text → render variants → squint test. Five variants is plenty; the sixth
is usually decoration.

## Quick Reference

| Rule | Test |
|---|---|
| One subject | named noun, fills ≥⅓ of frame |
| ≤4 words | readable squinted at 10% size |
| Same promise | title, thumb and hook triangulate |

## Procedure

1. **Anchor on the promise.** Restate it in one sentence. The thumbnail illustrates exactly
   that, nothing else — a second joke or a second subject is clutter tax.
2. **Pick the subject.** The concrete noun from the promise (the tool, the cake, the face).
   Faces: one, large, expressing the emotion the promise implies. No face? The object carries
   it.
3. **Write the text.** ≤4 words, high contrast, one font weight. Words complete the title's
   thought rather than repeating it ("3 mistakes" title + "you're making" thumb).
4. **Render variants.** On confirmation, produce up to five variants (subject swaps, crop
   variants, text variants) with the image tooling at hand. Keep sources and outputs separate.
5. **Squint test.** Downscale each to feed size and `vision_analyze` the result: subject
   identifiable? words legible? promise readable in one glance? Failures are cut, not tweaked
   forever.
6. **Deliver ranked.** Variants ordered with a one-line reason each, and the recommended
   pairing with the `hook-labs` title.

## Pitfalls

- Red arrow + shocked face is not a concept; it is a confession of no concept.
- Text over the busy part of the image always loses; move the subject or the text, not the
  viewer's squint budget.
- Thumbnail text repeating the title verbatim wastes the second surface.
- Clickbait imagery the content cannot cash fails the honesty veto from `hook-labs`.

## Verification

- At feed size, a stranger can name the subject and read the words; the top variant matches
  the title's promise.
