# Eval harness recipe

## Question set format

```json
{
  "version": 1,
  "questions": [
    {"category": "host", "q": "How much RAM does this VM have?", "expect_title": "Host layout"},
    {"category": "control", "q": "What is the phone number of X?", "control": true}
  ]
}
```

- Positives: natural questions whose answer is one titled note/file. Match by title substring
  (case-insensitive), the same way the answer selection works.
- Controls: plausible-looking questions with no answer; any hit is a false positive.
- 20-30 questions is enough to separate fusion variants; more categories beat more questions
  per category.

## Scores

- `hit@1`, `hit@3` (prefetch budget), `hit@5`; MRR = mean of 1/rank (0 if missed).
- Per-query latency (ms); a fused system that is 100x slower needs its own justification.
- Report systems side by side: incumbent, new-alone, union (incumbent top-k then new top-k).
  The union row is what production prefetch actually injects.

## Ablation procedure

1. Print each channel's ranked top-5 for every missed query (raw ranks, kinds, titles).
2. Identify the dominant failure class: FTS winner buried (fusion weights) vs. parent/child
   duplication (chunk folding) vs. noise channel (graph/recency/vector crowding) vs. missing
   signal (no channel ranks it — new feature needed, not tuning).
3. Change exactly one thing, re-run eval, keep only improvements in hit@3/MRR that do not
   cost hit@1.
4. Record the numbers in the eval output file and the commit message; regressions get reverted,
   not explained away.

## Reference commands (Memory Atlas on this host)

```bash
eva atlas ingest                                  # incremental sweep + layout + vectors
/usr/pkg/bin/python3.14 /srv/eva-home/scripts/atlas_eval.py   # writes memories/atlas-eval.md
eva atlas search "<query>"                        # channels labelled per hit
```
