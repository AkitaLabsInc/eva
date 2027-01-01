# memory-archive

A third memory tier for Eva: durable notes that live **outside** the prompt budget in a
local SQLite FTS5 database (`$HERMES_HOME/memories/archive.db`), recalled on demand.

- **Pinned tiers (unchanged):** `USER.md` (who the operator is) and `MEMORY.md` (durable
  facts) are injected into every request.
- **Archive (this plugin):** long-tail facts, decisions, references and lessons.
  `archive_write` saves a note (sha256 dedupe plus near-duplicate merge at token-set
  Jaccard ≥ 0.75); an optional `slot` key (e.g. `host.root_fs.journaled`) replaces that
  note in place instead of adding another copy. `archive_search` queries the FTS5 index with weighted BM25
  (title ×2.5, tags ×1.5) and a small usage/recency boost; `archive_get` expands one
  note by id. On every non-trivial turn `prefetch` puts the best 3 short cards
  (≤ 700 chars) into context and reports the recall count.
- **Skills / sessions (unchanged):** procedures stay in skills; episodes stay in
  `state.db` and are searched with `session_search`.

Everything is local — no network, no external service, no credentials.

## Activation

Bundled provider: select it in the profile and enable the package once.

```sh
eva config set memory.provider memory-archive
# restart the gateway (or use: eva host maintain --task gateway --apply --when-idle)
```

The provider is bundled, so no `plugins.enabled` entry is needed; `scripts/evaos_memory.sh`
on a fresh appliance selects it, installs these scripts and creates the weekly cron jobs.

Or interactively: `eva memory setup`. Selecting it starts a new memory tier alongside the
built-in store (the built-in store is always active). Confirm with `eva memory status`.

## Curator and eval

This directory also carries the two maintenance tools:

- `curator.py` — merges exact and near-duplicate notes (Jaccard ≥ 0.90), optimises the FTS
  index, reports promotion candidates for the pinned memory and writes
  `memories/archive-curator.md`. Never deletes unused knowledge.
- `eval.py` + `eval_set.json` — a fixed question set (22 positive questions + 2 controls)
  scored with the same query, ranking and top-3 prefetch budget the provider uses. Writes
  `memories/memory-eval.md` and one line per run in `memories/memory-eval-history.jsonl`.

For scheduled runs, copy both scripts (and the question set) into `$HERMES_HOME/scripts/`
and create no-agent cron jobs, as the appliance does:

```sh
eva cron create '30 5 * * 0' --name 'Archive memory curator' \
    --script archive_curator.py --no-agent --deliver local --timezone America/Toronto
eva cron create '45 5 * * 0' --name 'Memory recall eval' \
    --script memory_eval.py --no-agent --deliver local --timezone America/Toronto
```

Both scripts read `$HERMES_HOME` (default `~/.hermes`) and only open the archive database.
