# Eva self-audit — reporting on her own setup

Load when the operator asks Eva to "report on yourself", "what's missing / what limits you / what would make you better", or to list code and config changes that would improve her. The deliverable is a ranked gap list grounded in real readings, not a feature tour.

## Where the signals live (cheapest first)

| Source | What it tells you |
| --- | --- |
| `eva status` (and `--full`) | One-screen summary: model, provider, gateway state, platforms, job count |
| `eva config` | Redacted view: which API keys are set vs not set, the `model` block (default, provider, base_url, context_length), display/personality, compression, timezone |
| `eva fallback list` | `No fallback providers configured.` = single point of failure |
| `eva cron list` | `No scheduled jobs in profile '<name>'.` = zero autonomy |
| `$HERMES_HOME/memories/` | Empty dir = the memory tool exists but nothing is remembered yet |
| `$HERMES_HOME/sessions/` | Count of transcripts feeding `session_search` |
| `$HERMES_HOME/skills/`, `plugins/` | What is already installed before proposing additions |
| `ps -ax -o pid,comm` + `vmstat`/`top` | Local inference server if the default model is `llamacpp`/`ollama`: RSS vs total RAM, thread/context flags in the process args |

## Pitfalls

- The session's live model can differ from `config.yaml`'s default (default = local llamacpp model; session = cloud model via OpenRouter). Check both before quoting which brain runs by default; `eva config` shows the default.
- The running CLI resolves `hermes_cli` from the venv snapshot under `$HERMES_HOME/installs/<id>/environments/<id>/workspace`, not from a git checkout such as `/srv/eva-agent`. `eva --version` prints the Install directory and Install method (can read `unknown`, and version `vunknown`). Diff the two trees before concluding a command is missing: a module can exist at HEAD in the checkout while the installed build lacks it (`eva --help` is authoritative for the running build).
- A memory tool is not a memory: an empty `memories/` directory means every session starts fresh. Seed it with the few durable facts already stated in the conversation rather than just noting the gap.
- Never present proposed changes as done. The operator decides and may hand infra work off elsewhere — deliver the list and hold; verify later rather than re-applying.

## Report shape the operator wants

- Lead with the diagnosis, grouped by leverage in this order: **continuity** (memory, session history), **reach** (messaging platform, STT/TTS keys), **autonomy** (cron jobs), **resilience** (fallback chain, local-model context/RAM, routing by task), **feedback** (nothing records whether answers were right), **hygiene** (missing tools, firewall, API keys).
- Rank in a table: change | effort (`minutes` vs `real work`) | why it matters. Say plainly which items are config-sized and which are PR-sized code changes.
- Close with what was actually done in this turn (e.g. memory entries written) versus what is only proposed.
- Be candid about limits and name the one thing you would not do without the operator (firewall, install updates touching the running build).
