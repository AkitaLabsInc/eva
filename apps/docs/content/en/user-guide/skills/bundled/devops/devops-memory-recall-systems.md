---
title: "Memory Recall Systems — Use when tuning recall"
sidebar_label: "Memory Recall Systems"
description: "Use when tuning recall"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Memory Recall Systems

Use when tuning recall. Eval first, fuse with evidence.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/memory-recall-systems` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `memory`, `recall`, `search`, `ranking`, `evaluation`, `graph` |
| Related skills | [`eva`](../../bundled/autonomous-ai-agents/autonomous-ai-agents-eva.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Memory Recall Systems

Build or tune a recall system (archive search, prefetch, graph-over-files) as a measurement
problem first and a ranking problem second. The reference implementation is the Memory Atlas
plugin over Eva Echo; the rules below are what its eval harness taught, each tied to the
failure it prevents.

## When to Use

- Building or extending a memory/recall layer: archive search, prefetch injection, graph-over-files.
- Tuning ranking when results "feel wrong" but hit@1/hit@3 numbers are unknown or regressing.
- Adding a recall channel (vectors, graph walk, entities) and deciding if it earns its weight.
- Wiring a second recall system into an existing prefetch path without regressing it.

## Always-on rules

1. **Eval before tuning.** Freeze a question set (&#123;q, expect_title, category&#125; positives plus
   control questions that must return nothing) and score hit@1, hit@3 (the prefetch budget),
   MRR and latency per query. Compare systems (old vs new, fused vs single-channel ablation)
   on the same set; never tune weights on vibes. See `references/eval-harness.md`.
2. **Inspect raw channel ranks for a failing query before changing weights.** A fusion miss
   is usually one channel returning noise, not the combiner being wrong in general. Print
   each channel's top-5 for the exact query and find where the expected item sits.
3. **Weight the strongest channel; equal-weight RRF dilutes dominant hits.** When bm25 has a
   clear winner (score gap >4x), equal-weight reciprocal-rank fusion lets multi-channel
   mediocrity outrank it. Weight FTS highest (e.g. 3.0 vs 0.3-0.8 for the rest) and re-measure.
4. **Fold chunk scores into parents by max only.** Summing every matching chunk's score
   inflates files with many chunks over the one note that actually answers. Parent gets
   `own_score + 0.45 * best_chunk_score`, never the sum.
5. **Strip interrogatives from FTS terms and weight titles.** "How much RAM..." must not
   search for "how/much"; title-weighted bm25 (e.g. `bm25(fts, 10.0, 1.0)`) wins when the
   expected answer is a titled note. Add a title-token-overlap boost at the end if titles
   carry the intent.
6. **FTS5 external-content tables do not sync themselves.** Either add
   insert/update/delete triggers on the content table or run the FTS `rebuild` command
   after bulk writes — otherwise the keyword channel silently returns zero hits while
   looking healthy.
7. **Commit precache writes.** A cache insert inside a transaction that never commits is
   rolled back on close; the cache looks built in-process and is empty next launch.
   Commit after precache, after vector builds, and after search-result caching. Invalidate
   all caches whenever the graph changes (ingest, purge, merge, layout).
8. **Ingest incrementally and tombstone deletions.** Skip unchanged files by
   (mtime, size, sha256 of bytes); purge nodes/edges/aliases/vectors for files that
   vanished. Re-extracting the whole library every run does not scale past hobby size.
9. **Store provenance spans.** Chunks carry (start, end) character offsets into their source;
   PDFs carry `--- page N ---` markers so chunk page ranges are derivable. Results should
   cite source + span, not just a title.
10. **Entity hygiene is part of recall quality.** Strip sentence-initial articles and
    stopword-only entities at extraction; prune zero-edge entities; merge case/punctuation/
    plural variants into the most-connected, capitalisation-preferred spelling. Junk
    entities pollute the entity channel and inflate cluster counts.
11. **Label the vector channel honestly.** A local hashed TF-IDF embedding is lexical, not
    semantic — corpus IDF weighting beats raw hash counts, but do not call it embeddings.
    A real model is a separate, explicit decision (model file, RAM, privacy).
12. **Versioned facts need conflict edges, not just supersession.** Consecutive slot versions
    whose content differs materially (token Jaccard &lt; 0.6) get a `conflict` edge beside
    `supersedes`; store `valid_from`/`valid_to` as structured columns, not only in body text.

## Procedure

1. Build the eval set and harness; record the baseline (existing system) numbers.
2. Add channels one at a time (FTS -> entity -> graph-walk -> vector -> recency), ablating
   each against the fused score. Keep a channel only if hit@3/MRR improves without hurting
   hit@1.
3. Tune fusion with the failing-query inspection loop (rule 2) — change one weight at a
   time and re-run the eval.
4. Wire the winner into the live prefetch/recall path behind an existence guard (feature
   present -> enhanced block; absent -> byte-identical old behaviour), with tests for both.
5. Schedule the maintenance jobs (nightly incremental ingest, curator, eval) as scripts that
   fail loudly; log one summary line per run.
6. Re-run eval + full plugin tests after every ranking change; report numbers, not adjectives.

## Testing on this host

Host test venvs can be mid-rebuild; run plugin tests in a self-contained uv env instead:

```bash
HERMES_HOME=/srv/eva-home/cache/scratch/skillcheck/home PYTHONPATH=/srv/eva-agent \
  uv run --no-project --with pytest --with pydantic --python /usr/pkg/bin/python3.14 pytest -q tests
```

In `TestHost` tests, pass CLI positional arguments as a dict
(`run_command("atlas search", {"query": "..."})`), never as a suffix of the command string —
the harness raises `KeyError: Unknown command` otherwise.

## Pitfalls

- **A perfect baseline is a ceiling, not a failure.** If the incumbent scores 28/28 hit@1, the
  new system's job is to not regress the union and to win on the queries the incumbent misses
  (files, neighbours, paths) — measure those separately instead of chasing one number.
- **Graph-walk and recency channels mostly add noise at small corpus sizes.** Keep their
  weights low (&lt;=0.5 / &lt;=0.3) until the eval proves otherwise at your corpus scale.
- **Entity extraction from capitalised phrases over-generates.** Without the stopword/head
  filters, most "entities" are sentence-start artefacts; check entity-to-node ratio early.
