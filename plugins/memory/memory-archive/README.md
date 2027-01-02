# Eva Echo

**“What launch date had we agreed on by March 3?”** Eva Echo can look up the plan in effect that day, show the current one and tell you when it changed. It keeps saved decisions and long-term notes in a local SQLite archive, separate from the pinned `USER.md` and `MEMORY.md` files.

**Project direction** · Shaun Ollivierre, CEO of Akita Labs Inc. The design goal for Echo is to make a past decision easy to check while keeping today’s answer current.

## Turn it on

Echo ships with Eva under the provider name `memory-archive`.

```sh
eva config set memory.provider memory-archive
```

Start a new session or restart the gateway when idle. Run `eva memory status` to confirm that `memory-archive` is active. Each profile keeps its own `memories/archive.db`. Selecting Echo leaves other providers’ data in place.

**Upgrading an archive** keeps the existing provider name, file and tools. On first open, Eva separates older slots that shared a note and restores missing current text where an active snapshot survived. It cannot reconstruct facts that were never recorded. On EvaOS, [refresh the scheduled scripts](../../../apps/docs/content/en/guides/evaos.md#set-up-or-refresh-echo) as well.

## Follow a decision through time

Tell Eva to save the Atlas launch date under `atlas.launch` and to use that same key for changes. A key like this is called a **slot**. Other projects can use the same date and change independently. Slot keys allow 1–120 ASCII letters, digits, periods, colons, dashes or underscores. Echo normalises case and rejects overlong keys to keep distinct slots separate.

Here are the corresponding tool calls.

```text
archive_write(slot="atlas.launch", title="Atlas launch date", text="Atlas launches May 20.", valid_from="2026-03-02", keywords=["rollout"], origin="said")
archive_write(slot="atlas.launch", title="Atlas launch date", text="Atlas launches June 4.", valid_from="2026-03-10", origin="confirmed")
```

| Ask Eva | Tool call | Result |
| --- | --- | --- |
| When is the rollout? | `archive_search(query="rollout")` | June 4 |
| Which date was in the plan on March 3? | `archive_get(slot="atlas.launch", as_of="2026-03-03")` | May 20 |
| What changed? | `archive_get(slot="atlas.launch", history=true)` | Both versions, newest first, with their dates and origins |

- `archive_write` updates a slot immediately. `valid_from` records when the fact took effect and defaults to the write time. Each version keeps its creation time, effective interval, trust (0 to 1) and origin (`said`, `confirmed`, `inferred` or `unknown`). Trust and origin carry forward unless supplied.
- `as_of` reads the version in effect at the end of the specified UTC day. A change takes effect on that date. A gap or a day before the first known version returns an error. A past lookup describes what was in effect, even if it was recorded later.
- `archive_write(slot="atlas.launch", text="closed", end=true)` removes the fact from ordinary recall. Use the slot key to read its history after closure. `archive_get` returns up to 4,000 characters per version and marks truncated text.
- Omit `slot` to write a standalone note. Echo merges exact duplicates and similar notes with token-set Jaccard similarity of at least 0.75. It checks for changed numbers, common English negations and uppercase codes of two to five letters, such as UK and US, first. Use separate slots whenever two similar facts need independent histories.

## Browse saved memories

With Echo selected, open **Memory** in the sidebar of the Webapp or Desktop. Search current notes and facts in the 3D map or the keyboard-accessible Timeline. Choose a day under **Echo history** to see which version of a fact was in effect at the end of that UTC day. **Latest** returns to the current archive. The browser reads excerpts without updating recall counts or calling any model.

Enabled Memory Atlas indexes add file excerpts, links and backlinks to the current view. Echo also recognises exact Atlas 0.2 note aliases during recall. Setting `atlas_recall: false` hides that layer and stops automatic file recall. See [the browser guide](../../../apps/docs/content/en/user-guide/features/memory-providers.md#browse-memory-in-the-webapp).

## Save a Library brief

Open **Library → Map**, select a chat or file and add up to eight sources. Choose **Review brief**, write what matters, and check the title, paths and chat references before selecting **Save to memory**. Only the reviewed title and text go into Echo. A later conversation can recall the note without opening the original files. **Copy brief** also works when Echo is off.

Echo keeps these notes separate during automatic merging. Repeating the same title and text is safe. An edited brief becomes its own record. See the [Library guide](../../../apps/docs/content/en/user-guide/features/memory-providers.md#build-a-brief-in-library) for privacy and retrieval details.

## What reaches the model

`archive_search` uses SQLite FTS5 with weighted BM25, recent use, keywords and trust. It searches current entries. Add up to 12 keywords of up to 40 characters each to match alternative wording. Omit `keywords` on an update to keep existing terms, or pass `[]` to clear them.

Automatic recall includes up to **three excerpts within 900 characters** per turn. The full database stays on disk. The selected chat model receives the excerpts. Use `archive_get` by id or slot for details and `session_search` for the original conversation.

## Connect the files behind a decision

[Memory Atlas](https://github.com/AkitaLabsInc/eva-market/blob/main/plugins/memory-atlas/README.md) is an optional Eva Market plugin. With both enabled, ask “Which meeting changed the launch date?” Echo can supply the current decision while Atlas finds the minutes in your indexed library.

```sh
eva plugins install memory-atlas --enable
eva atlas ingest --root "$HOME/Project Notes"
eva atlas search "launch" --limit 3
eva atlas conflicts
```

Run `eva atlas ingest` again with your usual roots after changing files or saved facts. Atlas reads the archive as a snapshot. Its search shows current facts as of that scan. The graph and exported notes can include older versions. Use `archive_get` for the latest history.

During automatic recall, Echo checks its live archive first. Only library files from the same profile can fill the remaining space, with one excerpt per file. Both sources **share** the three-excerpt, 900-character limit. Echo reads Atlas locally without running an ingest or caching the question in Atlas. Explicit `archive_search` still searches Echo alone.

To leave Atlas available for explicit searches only, merge the following into `config.yaml` and start a new session.

```yaml
plugins:
  entries:
    memory-archive:
      settings:
        atlas_recall: false
```

This controls automatic excerpts. To skip importing Echo into Atlas on a scan, use `eva atlas ingest --no-archive`. Existing imports remain in the index.

## Optional search services

Both features are off by default. Configure them under `plugins.entries.memory-archive.settings` in the profile’s `config.yaml`.

| Key | Default | Effect |
| --- | --- | --- |
| `embeddings` | `off` | Send note and query text to an OpenAI-compatible embeddings service. Store vectors in the archive. |
| `embedding_url`, `embedding_model`, `embedding_key_env` | empty, `text-embedding-3-small`, `OPENAI_API_KEY` | Base URL, model and name of the environment variable holding the key. |
| `embedding_min_score`, `embedding_timeout` | `0.75`, `5.0` | Minimum cosine similarity and request timeout in seconds. |
| `rerank` | `off` | Send the query and top excerpts to a Cohere-compatible reranking endpoint. |
| `rerank_url`, `rerank_model`, `rerank_timeout` | `http://127.0.0.1:8080/v1/rerank`, `rerank`, `3.0` | Endpoint, model and timeout in seconds. |

Use HTTPS or a loopback address. If a service is unavailable, Eva falls back to local search. Changing the embedding model excludes vectors from the previous model. Writing a note with embeddings enabled computes its vector.

## Review and measure recall

EvaOS installs three no-agent jobs. The copied jobs recognise `EVA_HOME` and the compatible `HERMES_HOME`. If both are set, `HERMES_HOME` takes precedence. The distillation script also accepts `--eva-home` or `--hermes-home`.

- `distill.py` reads recent session messages and new host journal lines daily. It screens for likely secrets and duplicates, then queues up to five suggestions in `memories/archive-inbox.jsonl`. Review them before saving with `archive_write`. Remaining candidates carry over to the next run. If Eva’s session reader is unavailable, the job can still review the journal and sets `sessions_deferred` in its JSON report. The next successful run retries the missed window.
- `curator.py` runs weekly. It merges duplicate standalone notes (near-duplicate threshold 0.90), optimises the search index and writes `memories/archive-curator.md` with pending suggestions and frequently used notes to consider pinning.
- `eval.py` runs weekly. It shares the local ranker and excerpt budget with the provider. It opens the archive read-only and skips optional network services. It reports first- and top-five matches, visible top-three matches, mean reciprocal rank (misses score zero), control questions and latency. See `memories/memory-eval.md` and `memories/memory-eval-history.jsonl`.

The supplied `eval_set.json` contains 28 questions and two controls for a particular host. Adapt the questions and expected titles to your own archive before interpreting the scores. For example, the launch example above supports this question set.

```json
{"questions": [
  {"q": "When is the rollout?", "expect_title": "Atlas launch date"},
  {"q": "penguin habitat", "control": true}
]}
```

For manual scheduling, copy `archive_recall.py` alongside the scripts in `$HERMES_HOME/scripts/`. Name the other files `archive_curator.py`, `memory_eval.py`, `memory_eval_set.json` and `memory_distill.py` to match the appliance.

```sh
eva cron create '30 5 * * 0' --name 'Archive memory curator' \
    --script archive_curator.py --no-agent --deliver local
eva cron create '45 5 * * 0' --name 'Memory recall eval' \
    --script memory_eval.py --no-agent --deliver local
eva cron create '15 4 * * *' --name 'Memory distill' \
    --script memory_distill.py --no-agent --deliver local
```
