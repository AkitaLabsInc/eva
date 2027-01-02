---
title: "Swarm Ops — Use when running a multi-agent swarm or task graph"
sidebar_label: "Swarm Ops"
description: "Use when running a multi-agent swarm or task graph"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Swarm Ops

Use when running a multi-agent swarm or task graph.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/autonomous-ai-agents/swarm-ops` |
| Version | `1.1.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `swarm`, `agents`, `orchestration`, `task-graph` |
| Related skills | [`eva`](../../bundled/autonomous-ai-agents/autonomous-ai-agents-eva.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Swarm Ops

The `swarm` toolset (plugin `swarm-ops`, CLI `eva swarm`) runs a blueprint-driven task graph:
you are the **orchestrator** — you choose the blueprint, hand out task briefs to subagents (or
do the work yourself), collect submissions with evidence, apply acceptance checks, and report.
The board lives in local SQLite. A hosted model or a worker with network tools can send data outside this machine.

Tools: `swarm_blueprints`, `swarm_create`, `swarm_status`, `swarm_tasks`, `swarm_tick`,
`swarm_next`, `swarm_claim`, `swarm_submit`, `swarm_verify`, `swarm_note`, `swarm_notes`,
`swarm_report`, `swarm_dashboard`, `swarm_autopilot`, `swarm_factory`, `swarm_control`.

## When to Use

- A job splits into interdependent pieces of work that benefit from separate briefs,
  progress tracking, and clear acceptance checks (research, review, incident follow-up,
  content launch, recurring briefings).
- You want auditable hand-offs to subagents: who took what, until when, with what evidence.
- You need a durable progress record (Markdown report, HTML dashboard) that survives the
  session.

Do not use it for a single-step task, for casual chat, or when a plain todo list is enough.

## The loop, end to end

1. **Choose or scaffold a blueprint.** `swarm_blueprints` lists built-ins (`research-sprint`,
   `code-review`, `incident-response`, `market-briefing`, `content-launch`) and user ones from
   `<data_dir>/blueprints`. `swarm_blueprints blueprint=<id>` shows the tasks, deps and
   criteria. If nothing fits, `swarm_factory spec="<one line>"` writes a new blueprint YAML
   (roles planner/researcher/worker/verifier, 5-6 DAG tasks) and returns its id + preview.
2. **Create the swarm.** `swarm_create blueprint=<id> name="…" vars={…} overrides={budget:{…}}`.
   Fill every `{{var}}` the blueprint declares. Set `max_llm_calls` / `max_minutes` when the
   defaults (20 calls, no time limit) do not fit. Keep `draft=true` if a human has not
   approved starting.
3. **Tick.** `swarm_tick swarm_id=…` recycles expired leases, promotes tasks whose deps are
   done to `ready`, blocks dependents of failed/dead-lettered tasks, and (when a model
   answers and budget remains) stores a short triage per ready task. Tick after every
   submission and after any pause/resume.
4. **Get briefs.** `swarm_next swarm_id=… [role=…]` returns ready tasks in priority order.
   Each brief carries description, acceptance criteria, `dependency_results` (summaries,
   artifacts, evidence of completed deps), linked blackboard notes and the time budget.
   Read the brief before handing it on — it is the whole assignment.
5. **Claim, then work.**
   - `swarm_claim task_id=<id> agent=<name> lease_seconds=<n>` — pick a lease that covers the
     expected work (default 900 s; a long research task may need 1800-3600). Re-claim if a
     lease expired; `swarm_submit` after expiry refuses and sends the task back to `pending`.
   - **Doing it yourself:** follow the brief's description and acceptance criteria, collect
     evidence (citations, commands, facts) as you go.
   - **Delegating to a subagent:** hand it the brief verbatim — task id, description,
     acceptance criteria, dependency results, notes, and the agent name to submit under. Tell
     it it must return a summary, artifacts and at least as many evidence items as the criteria
     require. Do not paraphrase acceptance criteria.
6. **Submit with evidence.** `swarm_submit task_id=<id> agent=<name> summary="…"
   artifacts=[…] evidence=[…]`. Local file paths in `artifacts` are SHA-256 hashed (read-only,
   under Eva's read policy); other strings stay text. Run the acceptance criteria mentally
   first: `contains: <text>` must appear in the summary, evidence or text artifacts — write the
   summary so the phrase is actually there.
7. **Verify or accept the outcome.**
   - `pass` → task `done`, dependents unblocked (`unblocked` in the result).
   - `rework`/`fail` → `pending` while attempts remain (`previous_attempt` shows the failed
     checks on the next claim); after `max_attempts` → `dead_letter` with an `escalations`
     entry.
   - `swarm_verify task_id=<id> verdict=pass|rework|fail reason="…" reviewer="<name>"` is your
     explicit override: resolve a dead letter, reject a weak submission, or record a human
     decision. Always give a concrete reason — it goes on the decision log.
8. **Report.** `swarm_report swarm_id=…` gives a Markdown digest (progress table, completed,
   failed/dead, decisions, budget, risks, suggested next steps, journal integrity) — show it
   or its key points to the user. `swarm_dashboard swarm_id=…` writes a self-contained HTML
   page (inline SVG DAG) and returns its path. Repeat ticks until every task is `done`, then
   `swarm_control action=archive`.

CLI equivalents: `eva swarm blueprints | create | status | tasks | tick | next | claim |
submit | verify | note | notes | report | dashboard | autopilot | factory | pause | resume
| archive`, all with `--json`.

## Run a live review with two workers and a reviewer

Use an isolated profile with a working model. Install and enable `swarm-ops` from Eva Market if the user wants it installed. Start a fresh session and check both the swarm tools and `delegate_task`. A successful tick says that the board advanced. Only a completed child with an actual model response proves delegation.

1. Read `references/recall-audit.yaml` with `skill_view` and copy it with `write_file` to a fresh working path. It contains a fixed public example. To evaluate other measurements, update the inputs and acceptance criteria together.
2. Give `swarm_create` the absolute blueprint path. Save the returned swarm ID. Use `swarm_tick` and `swarm_next`. Expect the Atlas and Echo tasks together. Qualify every claim and submission as `<swarm_id>:<task_id>` so reruns with the same task names stay separate.
3. Claim each task under a distinct worker name. Pass both briefs in one `delegate_task(tasks=[...], background=false)` batch. Put each unabridged brief in its own `context`. In `goal`, request the product name, numerator, denominator and metric in plain text. Give workers the actual evidence and ask them to calculate the change. Keep this review read-only.
4. Match each result to its task index and child ID. Require completed status and a model response. Read the summary and check the meaning of each fraction. Submit with the child ID as evidence. Do not paste the requested phrases into the evidence just to pass the check.
5. Tick again. Release the reviewer only when both independent results are done. Pass the review brief with both dependency results to a third child. Check the four fractions and sample limitation before accepting its wording. In this example Atlas first-place hits rise from 10/28 to 17/28, a gain of seven. Echo ranks first on 27/28 and includes the target in 28/28 prefetches.
6. Inspect `swarm_report` for three completed tasks and no outstanding leases or dead letters. Record model calls separately. The plugin budget covers its own triage and judging. It does not cap delegated worker calls.

If a child stops mid-task, inspect its transcript, claim and artifacts before reassigning work. Keep accepted results. For incorrect arithmetic, request rework with the conflicting evidence. A keyword match can pass even when two values are reversed. Record any manual correction explicitly with the reviewer and reason.

## Acceptance criteria that work

Write criteria when creating or scaffolding a blueprint; keep them checkable.

- `contains: <text>` — the phrase must appear (case-insensitive) in summary, evidence or text
  artifacts. Pick words a good submission naturally contains (`contains: next steps`,
  `contains: rollback`), not trivia (`contains: the`).
- `requires-evidence` — at least one evidence item; add `min-evidence:N` when several
  independent sources are expected. Evidence items should name their source.
- Subjective lines (`tone is calm`, `no jargon`) are **advisory**: recorded and shown to the
  reviewer/model, never enforced deterministically. Do not rely on them to fail a submission.
- A review/decision task usually needs no criteria — leave `acceptance: []` and let
  `swarm_verify` carry the judgement.
- Never write criteria that contradict the description or each other.

## Budget and autopilot discipline

- `max_llm_calls` (default 20) is a **per-swarm** budget. Tick triage costs one call when ready
  tasks exist; an LLM-judged submission costs one. Deterministic checks, claims, submits,
  verify and reports are always free.
- When `budget.halted` is true (calls used up or `max_minutes` elapsed) the swarm is still
  fully usable: `llm.used` is false with `reason: budget_exhausted`. Finish deterministically
  or start a fresh swarm with a larger budget — do not keep ticking for the model.
- `max_minutes` is wall-clock from creation and paused time counts. Use it for time-boxed work.
- `swarm_autopilot action=enable minutes=N` registers one Eva cron job
  (`eva-swarm-ops-<swarm_id>`) that runs `eva swarm tick` and reports only exceptions; it
  never claims or submits. Default interval 15 minutes. `action=disable` removes it; archiving
  the swarm disables it too. `not_configured` means Eva's cron service is unavailable in this
  runtime — tick manually instead.
- Prefer a short lease plus re-claim over one huge lease; `swarm_tick` recycles expiry.

## When to pause

- `swarm_control action=pause` stops claims, submits and tick progress without losing state;
  `action=resume` re-promotes ready tasks. Pause when a human decision is needed, an external
  dependency is not ready, results look wrong, or work must not be handed out unattended.
- `action=archive` is final (read-only). Resume is refused on archived swarms — create a new
  swarm from the blueprint instead.
- If the swarm is stuck: `swarm_status` shows ready tasks, claimed leases (check
  `lease_expired`), blockers and escalations; `swarm_tick` clears expired leases; `swarm_verify`
  resolves dead letters.

## Blackboard conventions

- `swarm_note swarm_id=… text="…" [key=…] [tags=[…]] [task_id=…]` — one idea per note, written
  to stand alone. Notes are deduplicated per swarm by normalised text (repeating returns the
  same id with `duplicate: true`).
- `key` for stable labels (`decision:scope`, `finding:waste`, `constraint:budget`); `tags` for
  cross-cutting topics (`evidence`, `risk`); `task_id` or a tag equal to the task id attaches
  the note to that task's briefs.
- `swarm_notes swarm_id=… query="…" tags=[…] task_id=… key=…` — full-text (FTS5, LIKE
  fallback) ranked best first, with `mode` and `score`.
- Put decisions and their reasons on the blackboard as well as in summaries: summaries stay
  with their task, notes are searchable by everyone.
- To correct a note, add a new one and say what it supersedes; dedupe is not an edit.

## Anti-patterns

- **Submitting without claiming**, or submitting under a different agent name than the claim —
  refused (`invalid_state`). Claim with the exact name you will submit with.
- **Claiming a task whose deps are not done** (`waiting_on: …`) — run `swarm_tick` first.
- **Skipping `swarm_tick` after a submission** — dependents stay pending and leases are never
  recycled; tick before `swarm_next`.
- **Paraphrasing a brief for a subagent** — hand over the description, acceptance criteria
  and dependency results verbatim; paraphrasing drops `contains:` phrases and evidence counts.
- **Submitting a summary that omits the `contains:` phrase** — write the summary to satisfy the
  criteria you can see in the brief.
- **Treating `dead_letter` as retryable** — the task is terminal; resolve it with
  `swarm_verify` or start a new swarm.
- **Leaving a swarm paused or archived in your head only** — the state is in the database; use
  `swarm_control` and check `swarm_status`.
- **Icing a swarm with 20 LLM calls in a loop** — tick triage only helps when you act on the
  decisions it returns; batch work, then tick.
- **Using the same task id from two swarms without qualifying it** — pass `swarm_id:task_id`
  when `invalid_input` lists several swarms.
