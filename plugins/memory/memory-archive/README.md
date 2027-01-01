# memory-archive

A third memory tier for Eva: durable notes and slot-backed facts that live **outside** the
prompt budget in a local SQLite FTS5 database (`$HERMES_HOME/memories/archive.db`), recalled
on demand.

- **Pinned tiers (unchanged):** `USER.md` (who the operator is) and `MEMORY.md` (durable
  facts) are injected into every request.
- **Archive (this plugin):** long-tail facts, decisions, references and lessons.
  `archive_write` saves a note (sha256 dedupe plus near-duplicate merge at token-set
  Jaccard ≥ 0.75). An optional `slot` key (e.g. `host.root_fs.journaled`) turns the note
  into a **versioned fact**: writing the slot again closes the old version and writes a new
  one with `valid_from` / `valid_to`, `trust` (0..1) and `origin` (`said`, `confirmed`,
  `inferred`, `unknown`); `archive_write(end=true)` closes the slot without a new version.
  `archive_get(history=true)` returns every version.
- **Keywords / synonyms:** `archive_write` accepts up to 12 `keywords` (≤ 40 chars each)
  stored beside the note and used as an extra recall signal — a question using a keyword
  (e.g. "liveness") finds a note whose text says "sampled" without embeddings.
- **Retrieval:** `archive_search` queries FTS5 with weighted BM25 (title ×2.5, tags ×1.5)
  plus usage/recency, keyword and trust boosts; `archive_get` expands one note by id or slot.
  On every non-trivial turn `prefetch` puts the best 3 short cards into context — the whole
  recall block stays within **900 characters**.
- **Distillation:** `distill.py` (daily, no-agent) reads the day's session messages and new
  host-journal lines, extracts preference/decision sentences and notable host events, and
  queues candidates in `memories/archive-inbox.jsonl` (secret-screened, de-duplicated against
  the archive and inbox). Nothing enters the archive until reviewed and stored with
  `archive_write`; the weekly curator lists pending inbox items.
- **Optional semantics, off by default:** `embeddings` and `rerank` can be enabled under
  `plugins.entries.memory-archive.settings` in the profile `config.yaml` with an
  OpenAI-compatible embeddings endpoint and/or a Cohere-shaped rerank endpoint. Both are
  marked on only when the eval history shows synonym misses; no numpy is needed (pure
  standard library), and with them off there is no network access at all.
- **Skills / sessions (unchanged):** procedures stay in skills; episodes stay in
  `state.db` and are searched with `session_search`.

Everything is local — no network, no external service, no credentials unless the optional
online features are switched on.

## Activation

Bundled provider: select it in the profile once.

```sh
eva config set memory.provider memory-archive
# restart the gateway (or use: eva host maintain --task gateway --apply --when-idle)
```

The provider is bundled, so no `plugins.enabled` entry is needed; `scripts/evaos_memory.sh`
on a fresh appliance selects it, installs these scripts and creates the weekly cron jobs.
`eva memory status` confirms the active provider.

## Optional settings

Under `plugins.entries.memory-archive.settings`:

| key | default | meaning |
| --- | --- | --- |
| `embeddings` | `off` | `on` sends note/query text to the configured OpenAI-compatible `/embeddings` endpoint and stores vectors in the same SQLite file |
| `embedding_url`, `embedding_model`, `embedding_key_env` | empty / empty / `OPENAI_API_KEY` | endpoint, model and the *name* of the env var (or profile `.env` entry) holding its key |
| `embedding_min_score`, `embedding_timeout` | `0.75`, `5.0` | cosine floor and request timeout |
| `rerank` | `off` | `on` rescoring of top hits through a Cohere-shaped `/v1/rerank` endpoint (default local `http://127.0.0.1:8080/v1/rerank`) |
| `rerank_url`, `rerank_model`, `rerank_timeout` | local default, empty, `3.0` | rerank endpoint, model and timeout |

URLs must be HTTPS or localhost/127.0.0.1; failures fall back to keyword ranking silently.

## Curator, eval and distill

This directory also carries the three maintenance tools:

- `curator.py` — merges exact and near-duplicate notes (Jaccard ≥ 0.90), optimises the FTS
  index, reports promotion candidates for the pinned memory and lists inbox proposals;
  writes `memories/archive-curator.md`. Never deletes unused knowledge.
- `eval.py` + `eval_set.json` — a fixed question set (28 positive questions across facts,
  keywords, host, incident, runbook, evaos, tooling, constraint, convention, memory + 2
  controls) scored with the same query, ranking and top-3 prefetch budget the provider uses.
  Baseline: 28/28 search@1, 28/28 prefetch@3, MRR 1.0, controls 2/2, ~0.4 ms. Writes
  `memories/memory-eval.md` and one line per run in `memories/memory-eval-history.jsonl`.
- `distill.py` — the daily self-learning loop described above; writes only the inbox.

For scheduled runs, copy the scripts (and question set) into `$HERMES_HOME/scripts/` and
create no-agent cron jobs, as the appliance does:

```sh
eva cron create '30 5 * * 0' --name 'Archive memory curator' \
    --script archive_curator.py --no-agent --deliver local
eva cron create '45 5 * * 0' --name 'Memory recall eval' \
    --script memory_eval.py --no-agent --deliver local
eva cron create '15 4 * * *' --name 'Memory distill' \
    --script memory_distill.py --no-agent --deliver local
```

All four scripts read `$HERMES_HOME` (default `~/.hermes`).
