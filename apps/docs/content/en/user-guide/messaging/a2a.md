---
title: "A2A and Eva Swarm"
description: "Connect independent agents, choose peers by skill and health, and save a multi-step plan you can resume from the terminal."
---

# A2A (Agent-to-Agent)

[A2A](https://a2a-protocol.org) is the open Agent2Agent protocol (v1.0, stewarded by the Linux Foundation) for communication between independent AI agents. The Eva A2A plugin works in **both directions**: your agent can call other A2A agents as tools, and other agents can send tasks to your Eva over HTTP.

It interoperates with any A2A-compliant peer — another Eva, LangChain, CrewAI, Google ADK agents, or anything built on the official `a2a-sdk`.

## When to use A2A

- **Eva ↔ Eva across machines** — let your desktop agent hand tasks to an Eva on a server, or vice versa, each with its own memory, tools, and credentials.
- **Delegating to specialist agents** — a peer that advertises `web_search`/`research`/`coding` skills on its Agent Card can be discovered and called mid-conversation.
- **Eva Swarm** — check which peers are available, send work to agents with matching skills and [resume a saved plan](#run-a-plan-from-the-terminal).
- **Being a callable service** — expose your Eva so other frameworks' agents can send it tasks.

When you want multiple agents on the **same machine**, prefer [delegation](../features/delegation.md) (in-process subagents) or the [kanban board](../features/kanban.md) (durable multi-agent work queue) — A2A is for crossing process/machine/framework boundaries.

## Enable

**To send tasks**, add the peers you want to contact under the top-level
`a2a_agents` key in the active profile’s `config.yaml`. Replace the example
URLs with your peers’ endpoints. Put each peer’s token in the sending
profile’s private `.env` using the names referenced below.

```yaml
a2a_agents:
  researcher:
    url: "https://research.example.org"
    auth: { type: bearer, token: "${RESEARCHER_TOKEN}" }
    timeout: 120
    capabilities: [web_search, research]
  editor:
    url: "https://editor.example.org"
    auth: { type: bearer, token: "${EDITOR_TOKEN}" }
    capabilities: [writing]
```

Run `eva a2a nodes` to check which peers answer and what they advertise.
The shell commands work without an inbound A2A listener. To let Eva call
peers during chat, enable the `a2a` toolset on the platforms you use, then
start a new session.

```bash
eva tools enable a2a --platform cli        # CLI and TUI
eva tools enable a2a --platform telegram   # Telegram
eva tools enable a2a --platform a2a        # Allow incoming tasks to call other agents
```

**To receive tasks**, run the gateway setup on the receiving host and choose A2A.

```bash
eva gateway setup
```

Alternatively, enable the platform in the receiver’s `config.yaml`.

```yaml
gateway:
  platforms:
    a2a:
      enabled: true
      extra:
        port: 9900
```

The listener defaults to `127.0.0.1:9900`. For a network listener, configure
the bind address, per-peer tokens and the allowed peer names before starting
the gateway. See the [security model](#security-model) and
[configuration reference](#configuration-reference). Start the gateway with
`eva gateway run` or restart the existing service to load the changes.

## Outbound: calling other agents

With the `a2a` toolset enabled, the agent gets:

| Tool | What it does |
|---|---|
| `a2a_discover(url)` | Fetch and summarize a peer's Agent Card |
| `a2a_call(agent, message, context_id?)` | Send a task, get the reply; multi-turn via `context_id` |
| `a2a_list()` | Configured peers, saved conversations, metrics |
| `a2a_history(context_id)` | Recall a persisted A2A conversation |
| `a2a_orchestrate(capability, message, mode?)` | Fan a task out to every peer advertising a capability (`all` / `first` / `best`) |
| `swarm_nodes()` | Swarm membership: each peer's liveness, latency, advertised health, capabilities and skills (cached ~30s) |
| `swarm_discover(urls?, timeout?, tailnet?, port?)` | Probe configured peers (plus optional extra URLs or online tailnet peers) now and list their advertised skills |
| `swarm_identity(rotate?)` | Show (minting on first use) this node's swarm identity: ES256 key, node id and public JWKS for peers to pin |
| `swarm_trust(action?, url?, node?)` | List, pin or unpin peer node identities; a pinned node's card must verify against its pinned key |
| `swarm_health()` | Show this node's live swarm health (health tier, load, memory, uptime, temperature, role) and the `swarm` block its Agent Card advertises |
| `swarm_dispatch(capability, message, …)` | Preview recipients with `dry_run`, narrow them with `peers`, `requires` and `limit`, then check replies with `mode`, `quorum` and `json_keys`. |
| `swarm_vote(question, options, capability?, quorum?)` | Ask peers to pick one option and tally the vote (majority/plurality winner, ties reported) |
| `swarm_consensus(action, evidence?, capability?, quorum?)` | Ask peers to APPROVE/REJECT a proposed host action (any REJECT vetoes; no reply is never approval) |
| `swarm_plan(goal, tasks?, capability?, plan_id?, replace?)` | Validate a task DAG (ids, dependencies, cycles), store it in the swarm ledger and show which peers each capability reaches |
| `swarm_run(plan_id, …)` | Preview, execute or resume a plan. Use `until` for a checkpoint, `rerun` to refresh a branch and `parallel` to cap concurrent tasks. |
| `swarm_board(plan_id?, task_id?, full?, json?)` | List saved plans, inspect progress or read a task’s result and the replies that led to it. |

With the [example peers](#enable), try asking Eva to have the researcher
summarize today’s arXiv postings. `a2a_call` also accepts a direct A2A URL.

## Swarm: linking many Eva nodes

For a first run, [send a research task to one peer and the result to another](#run-a-plan-from-the-terminal).
The same operations are available in chat through the `swarm_*` tools.

Eva Swarm is Akita Labs’ coordination layer over the open A2A protocol. Under the project direction of Shaun Ollivierre, CEO of Akita Labs Inc., the team has focused on letting operators choose peers by capability, compare their findings and resume interrupted work.

### How Eva selects peers

- **Membership** — `swarm_discover` probes each peer's Agent Card and records liveness, latency, configured capabilities and advertised skills; `swarm_nodes` reads the cached table (~30 s). Online peers always outrank offline ones; among online peers a healthier node outranks a more loaded one (advertised health tier `ok` → `busy` → `degraded` → `critical`, and a peer advertising no health ranks as `ok`), then lower latency wins (name breaks ties). Health only changes the order, never the set: an overloaded peer is still tried when it is the only match.
- **Capability matching** — peers match configured capabilities, advertised skill IDs, names and tags, and shared host facts such as OS family, distribution, architecture and GPU class. Use `requires=["adamantium"]` to select Adamantium peers that report an edition. Both Workstation and Core also match `freebsd`. An older installation without an edition marker can still match `freebsd`. Host facts are omitted when the peer sets `A2A_ADVERTISE_HOST=false`.
- **Health-aware dispatch** — Eva chooses online matches first. If all matching peers appear offline, it can still try their configured endpoints. A peer that fails card verification stays excluded. [Choose a dispatch mode](#choose-how-peers-answer) to collect answers, try peers in order or check agreement.
- **Peer voting** — `swarm_vote` puts a question with a list of options to the matching peers, parses each reply, and reports the tally plus a majority/plurality winner — or the tie, or the quorum shortfall. Nothing is invented when the vote is inconclusive.
- **Proposed repairs** — `swarm_consensus` asks peers to `APPROVE` or `REJECT` an action and give a reason. A single rejection vetoes it. By default, a majority of valid votes is enough, so a single approval can decide the result if nobody else replies. Set `quorum` to require a minimum number of approvals. A failed or missing reply never counts as approval. The [verdict](#ask-for-a-vote) leaves the action to the operator.
- **Tailnet discovery** — `swarm_discover(tailnet=true)` asks `tailscale status --json` for online peers' MagicDNS names and probes them at `A2A_PORT` (or an explicit `port`) alongside configured peers; candidates are probed but never cached or written to config. A note says how many candidates were found — add the useful ones to `a2a_agents`.
- **Live health** — each Agent Card carries a `swarm` block of live body readings from `hermes_platform.host.vitals`: `health` tier (`ok`, `busy`, `degraded`, `critical`), `load_pct` (1-minute load as a percentage of CPU capacity), `mem_pct`, `uptime_s`, `temp_c` when a sensor reports one, `active_tasks` (inbound A2A tasks in flight) and `role` (`A2A_SWARM_ROLE`: `coordinator`, `worker` or `leaf`). Values are ints and short strings only (Agent Card signatures refuse floats) and include no hostname or path; `A2A_ADVERTISE_HEALTH=false` keeps the block off the public card. `swarm_nodes` shows each peer's health, capability matching accepts the role token (e.g. `capability="worker"`), and `swarm_health` shows this node's own readings and advertised block.
- **Node identity** — `swarm_identity` mints (on first use) a per-profile ES256 key at `a2a_swarm/identity.json` (mode `0600`) with node id `swarm-<sha256(public JWK)[:16]>`. When an identity exists, the A2A adapter signs its Agent Card: the card gains a `node` block (`id`, `alg`, public `jwk`) and JWS `signatures` over the JCS-canonical card (A2A v1.0 §8.4). `rotate: true` mints a new key; peers that pinned the old one must re-pin.
- **Pinned peers** — `swarm_trust(action="pin", url=...)` fetches a peer's Agent Card (URL or configured peer name), checks that the `node` block's id matches its key and that its signature verifies, then stores the public key in `a2a_swarm/trust.json`. From then on any card claiming that node id must carry a signature that verifies against the pinned key, or it is refused by `a2a_discover`, `a2a_call`, `a2a_orchestrate` and the `swarm_*` tools — the pin is a per-node trust anchor of its own (it holds with or without `A2A_TRUSTED_SIGNERS`). The pin also binds the URL it was fetched from: a card served at a pinned peer's URL must present that pinned node id, so dropping the `node` block does not evade the pin. Unpinned peers are unaffected; `unpin` removes the anchor, and re-pinning a URL replaces the old pin (after a key rotation).
- **Host facts** — each node's Agent Card carries a `host` block (OS and release, architecture, CPU model and count, RAM, GPU class, machine kind) from `hermes_platform`; `a2a_discover` and `swarm_nodes` show it, and capability matching accepts those tokens too (e.g. `capability="netbsd"` or `"x86_64"` reaches matching nodes). No hostname or username is included; `A2A_ADVERTISE_HOST=false` keeps the block off the public card.

### Choose how peers answer

Use the same settings for `swarm_dispatch` and individual plan tasks. Direct
dispatch defaults to `all`. Each plan task defaults to `first`.

| Mode | When to use it | How Eva selects the answer |
| --- | --- | --- |
| `first` | Several peers can answer the same question. | Race peers and take the first valid answer. Calls already running can still finish and incur charges. |
| `failover` | You want one answer with a backup. | Try one peer at a time in rank order. Stop at the first valid answer. |
| `all` | You want alternative approaches or independent reviews. | Collect replies. A plan passes the successful answers downstream with peer labels when there are several. |
| `best` | You want the longest response. | Pick by character count. Length says nothing about accuracy. |
| `agree` | Peers should return the same classification, number or record. | Require matching answers from a strict majority of selected peers, with at least two matches. |

`peers` restricts recipients to configured names. `requires` adds terms that
must **all** match, including skill tags, roles and host attributes. Eva ranks
the matches and applies `limit`. A preview may fetch Agent Cards. It sends no
task messages. Availability and ranking can change before the real call.
Add `--json` to `dispatch` for the selected names, decision and individual
replies. This form exits nonzero if the request fails or misses quorum.

```sh
eva a2a dispatch research "Check the release notes" --mode failover --limit 2 --dry-run
```

Only completed tasks and direct A2A messages with nonempty answers count.
`quorum` sets a minimum number of valid replies. Above one, `first` and `best`
collect from all selected peers and pick the longest valid answer. `failover`
accepts at most one. In `agree`, `quorum` can raise the majority threshold.
For example, four selected peers require three matches even if one times out.
Aliases sharing a configured URL or advertised node ID count once in `agree`.
Different endpoints can still use the same underlying model. Agreement alone
cannot establish correctness.

`agree` compares text after trimming surrounding whitespace. Set `json_keys`
to request a JSON object and check required fields. Eva rejects missing,
null or blank fields, duplicate keys and nonfinite numbers. Zero and `false`
are valid. It compares **the whole object**, ignoring key order and formatting.
Keep variable explanations out of answers that must match.

### Saving and resuming tasks

`swarm_plan` saves tasks under `a2a_swarm/plans/<plan_id>.json` in the
active profile. Give each task an ID, a capability and a message. Use
`depends_on` to list prerequisites. Omit `tasks` to create one task from
the goal. Eva checks IDs and dependencies, rejects cycles and shows the
execution order. It flags capabilities that match no peer.

By default, Eva derives the plan ID from the goal and tasks. Planning the
same work again returns the saved plan. Use `replace: true` to reset it.

`swarm_run` runs independent tasks in parallel and saves each result as
it finishes. Insert `{{task_id}}` in a message to place a prerequisite’s
output at a specific point. Only tasks in `depends_on` supply results.
Eva appends any other prerequisite results to
the message. For a [single-field handoff](#check-a-result-before-sharing-it),
use `{{task_id.key}}`. The producer must declare the field in `json_keys` and
use a mode other than `all`. The consumer must list the producer in `depends_on`.
Eva sends just the referenced fields from that prerequisite. Check who
receives each result before running.

Eva makes up to two attempts per task by default (`retries`) and keeps the
same A2A `context_id` (`swarm-<plan>-<task>`) for each task across attempts.
If a task fails, its dependents become `blocked`. Running the plan again
retries failed tasks, releases dependents as their prerequisites recover
and skips completed work. Each profile allows one writer per plan. You can
read the board during a run. A timeout or interruption after a peer acted
can leave the result unrecorded. Use repeatable tasks or verify external
effects before retrying.

`swarm_board` lists saved plans. Pass `plan_id` for progress and snippets,
add `task_id` for one full result or set `full: true` for every result.
Plans survive restarts and context compression.

```text
swarm_dispatch(capability="research", message="Summarize today's arXiv postings", mode="best")
swarm_vote(question="Deploy the new sensor daemon now?", options=["deploy", "wait"], quorum=2)

swarm_plan(goal="Today's brief", tasks=[
  {id: "research", capability: "research", message: "Summarize today's arXiv postings"},
  {id: "markets", capability: "finance", message: "Any market moves over 2%?"},
  {id: "brief", capability: "writing", depends_on: ["research", "markets"],
   message: "Write the morning brief from {{research}} and {{markets}}."},
])
swarm_run(plan_id="plan-...")
swarm_board(plan_id="plan-...", task_id="brief")
```

Swarm calls use the same transport and security as `a2a_call`: peer cards are verified against `A2A_TRUSTED_SIGNERS` when configured (a rejected card marks that node offline instead of using it), outbound text is redacted, and exchanges are audited and persisted per peer. Plans live under Eva's home in `a2a_swarm/plans/`.

## CLI: `eva a2a`

Run `eva a2a status` to see configured peers and saved plans. `health` reports
this node’s readings. `nodes` shows peer availability, health and capabilities.
`discover` refreshes the list. See the [CLI reference](../../reference/cli-commands.md#eva-a2a)
for all options.

```bash
eva a2a status
eva a2a health
eva a2a nodes
eva a2a discover --timeout 3
```

For a single request, `--limit 1` sends the task to the highest-ranked match.
`--mode first` can contact multiple peers and returns the first success.
`--mode best` chooses the longest successful answer.

```sh
eva a2a dispatch research "Summarize today's arXiv postings on robotics" --limit 1
```

### Run a plan from the terminal

With the [two peers above](#enable), save the following JSON array as
`tasks.json`. The editor receives the researcher’s result through `{{papers}}`.
Choose material both peers may read.

```json title="tasks.json"
[
  {
    "id": "papers",
    "capability": "research",
    "message": "Find two recent robotics papers on arXiv. Give the title, link and main result of each."
  },
  {
    "id": "brief",
    "capability": "writing",
    "depends_on": ["papers"],
    "message": "Write a two-paragraph briefing with source links using {{papers}}."
  }
]
```

Save the plan and review the matches before sending any tasks. If a step
shows `NO PEER MATCHES`, check the capability names with `eva a2a nodes`.

```sh
eva a2a plan --goal "Robotics briefing" --plan-id robotics --tasks-file tasks.json
eva a2a board robotics
```

Run the plan and read the final task’s output.

```sh
eva a2a run robotics
eva a2a board robotics brief
```

After an interruption, inspect `eva a2a board robotics --full` and repeat
`eva a2a run robotics` to skip completed work. Use `--rerun brief` to rewrite
the brief from the saved research, or `--rerun papers` to refresh both
steps. `--force` resets the entire plan and can incur additional charges.

### Ask for a vote

`vote` tallies choices. `consensus` asks peers to assess a proposed action.
In this example, approval requires at least two approvals and no rejections.

```sh
eva a2a vote "When should we deploy?" --options today,tomorrow --quorum 2
eva a2a consensus "Restart the gateway" --evidence "Update pending, no active jobs" --quorum 2
```

Read the verdict in the output. A successful command can report a tie,
rejection or insufficient votes. Consensus neither performs the action nor
grants [host reboot permission](../../guides/evaos.md#restart-the-host).

### Check a result before sharing it

Suppose three agents can review a build report and a fourth writes the
release update. Configure `east`, `west` and `north` with the capabilities
`review` and `ci`, and `editor` with `writing`. Substitute your own peer
names if needed. First preview a single request.

```sh
eva a2a dispatch review "Count failures in build=pass, smoke=fail" --peers east,west,north --requires ci --mode agree --json-keys count --dry-run
```

Save this as `release.json`. Only the reviewers see the input report.
The editor receives the list of failed checks from the agreed answer.

```json title="release.json"
[
  {
    "id": "check",
    "capability": "review",
    "peers": ["east", "west", "north"],
    "requires": ["ci"],
    "mode": "agree",
    "json_keys": ["failed", "total"],
    "message": "For build=pass, smoke=fail, docs=pass return exactly two fields. failed is an array of failed check names. total is the number of checks."
  },
  {
    "id": "brief",
    "capability": "writing",
    "peers": ["editor"],
    "mode": "failover",
    "depends_on": ["check"],
    "message": "Write a one-line release update. Failed checks were {{check.failed}}."
  }
]
```

```sh
eva a2a plan --goal "Release update" --plan-id release --tasks-file release.json
eva a2a run release --dry-run
eva a2a run release --until check --retries 1
eva a2a board release check
```

The preview lists the fields passed between tasks. It also estimates at
most eight task requests with these four peers and the default two attempts
per step. Agent Card probes are separate. The checkpoint command uses one
attempt and contacts just the three reviewers.

With two matching replies, `check` finishes and the plan pauses. Inspect
the selected peers and any dissent on the board before continuing. With
too few matches, `brief` stays blocked. Inspect the errors and retry the
checkpoint. To repeat a successful review before proceeding, use
`eva a2a run release --rerun check --until check`. This clears any older
brief based on that review.

```sh
eva a2a run release --parallel 1 --json
eva a2a board release brief --json
```

`--parallel` caps simultaneous tasks. Each task can still call several peers.
`run --json` exits nonzero on a partial or failed run. `board --json` returns
plan summaries, the full saved plan or one task. Each task records outcomes
per attempt, including a short preview of unselected answers and errors.
These records can contain sensitive content. Keep them within the intended
audience.

## Inbound: being callable

With the platform enabled, Eva serves:

- **Agent Card** at `GET /.well-known/agent-card.json` (canonical v1.0 path; the legacy `agent.json` also answers) — advertises your agent's name, skills (derived from enabled toolsets), and auth requirements.
- **JSON-RPC 2.0** at `POST /` — canonical v1.0 methods (`SendMessage`, `SendStreamingMessage`, `GetTask`, `ListTasks`, `CancelTask`, `SubscribeToTask`, push-notification config CRUD) plus the pre-1.0 path-style aliases (`message/send`, …).
- **SSE streaming** for `SendStreamingMessage`, with spec-correct JSON-RPC-enveloped frames.
- **Push notifications** (webhooks) for long-running tasks, HMAC-SHA256 signed.

Inbound tasks are injected into a **live gateway session** — the same agent, memory, and tools that serve your other channels — and the final reply is returned to the caller as the task result. Conversations are keyed by the A2A `contextId`, so a peer can hold a multi-turn exchange. A caller-supplied `contextId` may contain only ASCII letters, digits, `-` and `_` (UUIDs and the ids this server hands out qualify); any other is rejected.

Interoperability is verified against the official Python `a2a-sdk` (card resolution, `SendMessage`, streaming).

## Forwarded agent sessions after the ownership cutover [#forwarded-profile-sessions-after-the-ownership-cutover]

Forwarding to another local agent now submits to that agent's gateway owner;
there is no fallback `eva chat` process writing its session database. New
forwarded conversations retain the exact agent, tenant, authenticated peer and
context ID in their owner binding.

Historical forwarded sessions cannot be identified safely from their titles.
The old adapter used `a2a-{agent}-{sanitized-context}` and omitted peer and tenant
identity. Different contexts such as `ctx/exact` and `ctx-exact`, even from
different peers, could already share one transcript. The conversation JSONL log
also used a lossy filename and did not retain that complete identity. Peer names
inside user-message text are not ownership metadata.

A matching historical title therefore returns `runtime_coordination_required`
rather than attaching a peer to potentially unrelated history or silently
starting a replacement. The historical session ID, title and messages remain
untouched. Generic CLI resume does not bypass this refusal.

**Automatic migration of these historical forwarded sessions is not yet
supported.** Recovery needs an explicit local-owner decision about the exact
session-to-agent/tenant/peer/context binding, particularly for already mixed
transcripts. It also needs an explicit launch-policy decision: historical rows
can retain the model and some model parameters without the complete original
cwd, system prompt or frozen tool/config policy. A title match or current agent
configuration cannot recover information the old writer never stored. There is
currently no supported migration command; do not retitle or edit database rows
to bypass the ownership check.

## Security model

Secure by default; every widening step is explicit:

- **No token ⇒ localhost only.** The server binds `127.0.0.1`. Remote exposure requires a bearer token **and** an explicit `A2A_HOST`. Without a token it also refuses browser-originated POSTs (an `Origin` header, a cross-site `Sec-Fetch-Site`, or a non-JSON `Content-Type`), so a web page open on the same machine cannot send it tasks. Local agents and SDKs that POST JSON are unaffected, as long as on Linux they run as the gateway's OS user or root (see the next item); otherwise configure a token.
- **No token ⇒ your OS user only (Linux).** Every account on the machine can reach `127.0.0.1`, so without a token the server on Linux accepts only connections owned by the OS user running the gateway (or root), and refuses one whose owner it cannot look up. A local reverse proxy that runs under its own account (distribution `nginx`, `caddy`) is refused too: configure `A2A_BEARER_TOKEN` or `A2A_PEER_TOKENS`. macOS and Windows offer no unprivileged way to see who owns a local connection, so there the server still accepts every local caller; on a machine other people log into, configure a token.
- **Per-peer tokens** — `A2A_PEER_TOKENS="alice:tok1,bob:tok2"` gives each peer its own credential; the authenticated name drives rate limiting, trust, and audit, and owns its tasks and conversations: another peer gets "task not found" from `GetTask`/`CancelTask`/`SubscribeToTask`, sees none of them in `ListTasks`, and a message naming that peer's `contextId` is rejected. Callers on the shared `A2A_BEARER_TOKEN` (or localhost-only mode) share one pool. Conversations logged before ownership was recorded, or while no named peers were configured, have no owner: once named tokens are configured, the first caller to send to one claims it, a shared-token caller included.
- **Prompt-injection filtering** — inbound text is filtered and framed as untrusted peer input. Remote peers cannot invoke operator slash commands.
- **`@` references stay literal** — `@` context references in a peer's text are not expanded: the gateway attaches no file, folder, git or URL content for them.
- **Outbound redaction** — credential-shaped strings (API keys, JWTs, tokens) are scrubbed from replies.
- **Peer calls stay on the configured origin** — a peer's Agent Card may choose the RPC path and tenant on the scheme, host and port of its `a2a_agents` URL. A card that names another origin, including one served from another host after a redirect, is ignored with a warning, and the call goes to the configured URL; point `url:` at the origin the card advertises if that peer's RPC endpoint lives there.
- **Audit log** — every exchange appends to `~/.eva/a2a_audit.jsonl`.
- **Anti-loop** — per-context turn caps stop two agents ping-ponging forever.
- **Peer Agent Card signatures** (A2A v1.0 §8.4) — off until you set `A2A_TRUSTED_SIGNERS` to a JWKS of the public keys you trust. A peer card whose signature does not verify against one of them is refused by `a2a_discover`, `a2a_call`, `a2a_orchestrate` and the `swarm_*` tools (an untrusted node is reported offline in `swarm_nodes`/`swarm_discover` and is never dispatched to). An attacker who controls the card can also just drop its signature, so set `A2A_REQUIRE_CARD_SIGNATURE=true` to refuse unsigned or unfetchable cards too; without it an unsigned card is still accepted. Pinning a node with `swarm_trust` adds a permanent anchor for that node id: its future cards must verify against the pinned key regardless of `A2A_TRUSTED_SIGNERS`.

## Configuration reference

| Env var | Default | Meaning |
|---|---|---|
| `A2A_PEER_TOKENS` | _(unset)_ | Per-peer credentials `name:token,…` (preferred) |
| `A2A_BEARER_TOKEN` | _(unset)_ | Shared token; identity falls back to caller IP |
| `A2A_HOST` | `127.0.0.1` | Bind host — only widens when a token is set. IPv6 literals such as `::1` or `::` work too, bare or bracketed (`[::1]`) |
| `A2A_PORT` | `9900` | Inbound port |
| `A2A_AGENT_NAME` | hostname-derived | Name on the Agent Card |
| `A2A_ADVERTISE_HOST` | `true` | Advertise machine facts (`host` block: OS, arch, CPU, RAM, GPU, machine kind) on the Agent Card for swarm routing; set `false` to keep them off the public card |
| `A2A_ADVERTISE_HEALTH` | `true` | Advertise live swarm health (`swarm` block: health tier, load, memory, uptime, temperature, active tasks, role) on the Agent Card for health-aware routing; set `false` to keep it off the public card |
| `A2A_SWARM_ROLE` | _(unset)_ | This node's swarm role (`coordinator`, `worker` or `leaf`): advertised in the `swarm` block and matched as a capability token |
| `A2A_PUBLIC_URL` | _(unset)_ | Routable URL advertised on the card (reverse proxies / k8s) |
| `A2A_TRUSTED_PEERS` | _(unset)_ | Comma-separated authenticated names, also configurable as `a2a.trusted_peers` in YAML. A network listener refuses tasks without an allow-list unless `A2A_ALLOW_ALL_USERS` is enabled. |
| `A2A_ALLOW_ALL_USERS` | `false` | Allow any authenticated peer (dev only) |
| `A2A_RATE_LIMIT` | `60` | Requests/minute per identity |
| `A2A_MAX_PINGPONG_TURNS` | `5` | Anti-loop turn cap per context (max 20) |
| `A2A_REPLY_TIMEOUT` | `300` | Seconds to wait for the agent's reply. The orphan-task sweep never fails a task before this window elapses (floor 300s), and never while a request is still waiting on it |
| `A2A_TRUSTED_SIGNERS` | _(unset)_ | JWKS (inline JSON or a file path) of public keys that may sign a peer's Agent Card. When set, a card whose signature does not verify against one of them is refused |
| `A2A_REQUIRE_CARD_SIGNATURE` | `false` | Also refuse a peer whose card is unsigned or cannot be fetched (calls never fall back to the configured URL) |
| `A2A_PUSH_SECRET` | bearer token | HMAC secret for push-notification signing |
| `A2A_ADVERTISED_TOOLSETS` | all registered | Restrict which skills appear on the Agent Card |

Behind a reverse proxy or Kubernetes Service, set `A2A_PUBLIC_URL` (or rely on `X-Forwarded-Host`/`X-Forwarded-Proto`) so the Agent Card advertises a URL peers can actually call back.

## Quick test

```bash
# From another machine / agent:
curl http://your-host:9900/.well-known/agent-card.json

curl -X POST http://your-host:9900/ \
  -H 'Content-Type: application/json' \
  -H 'Authorization: Bearer <token>' \
  -d '{"jsonrpc":"2.0","id":1,"method":"SendMessage",
       "params":{"message":{"messageId":"m1","role":"ROLE_USER",
                 "parts":[{"text":"What tools do you have?"}]}}}'
```

## Troubleshooting

- **Peers can't reach the card URL** — the card was advertising your bind address; set `A2A_PUBLIC_URL` to the externally routable URL.
- **`401 Unauthorized`** — token mismatch; check `A2A_PEER_TOKENS`/`A2A_BEARER_TOKEN` on the server and the peer's `auth:` block. Every `A2A_PEER_TOKENS` entry must be `name:token`: a bare token is ignored, and a value with no `name:token` pair refuses every caller unless `A2A_BEARER_TOKEN` is also set (the gateway log has an ERROR saying which).
- **Server won't bind non-localhost** — by design: set a bearer token first, then `A2A_HOST=0.0.0.0`.
- **`403` "Host must be a loopback name…" with no token** — without a token the server answers only requests addressed to a loopback name (`localhost`, `127.x.x.x`, `[::1]`) or the `A2A_PUBLIC_URL` host, so a web page on another hostname that resolves to your machine cannot read the card or the served-agent list. Call it by one of those names, set `A2A_PUBLIC_URL` to the name a local proxy forwards, or configure a token.
- **`403` "caller runs as another OS user" with no token** — on Linux the connection came from an account other than the gateway's (another user, or a reverse proxy running as its own user), or its owner could not be determined (for example `/proc/net/tcp` is unreadable in a sandbox). Configure `A2A_BEARER_TOKEN` or `A2A_PEER_TOKENS` and have the caller send it.
- **`403` "Content-Type must be application/json" with no token** — the POST had a missing or non-JSON `Content-Type` (plain `curl -d` sends a form type); add `-H 'Content-Type: application/json'`.
- **`403` "browser-originated" or "cross-site request refused" with no token** — the request carried an `Origin` header or a cross-site `Sec-Fetch-Site`, which only browsers send. Call it from a local script or SDK, or configure a token.
- **Replies time out on long tasks** — raise `A2A_REPLY_TIMEOUT` (the orphan sweep follows it, so a late reply is stored, not discarded), or have the caller register a push-notification config and poll `GetTask`.
