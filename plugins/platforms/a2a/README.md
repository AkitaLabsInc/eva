# A2A — Agent-to-Agent protocol for Eva

Talk to other agents, and let other agents talk to you, over the open
[A2A protocol](https://a2a-protocol.org) **v1.0**. Works with any A2A-compliant
peer (another Eva, LangChain, CrewAI, Google ADK, OpenClaw, …). Stdlib only —
no `a2a-sdk` dependency.

## Enable

For outbound calls, add your peers under `a2a_agents` in the active profile’s
`config.yaml`. Set `RESEARCHER_TOKEN` in that profile’s private `.env` and
replace the example endpoint with the one your peer provides.

```yaml
a2a_agents:
  researcher:
    url: "https://research.example.org"
    auth: { type: bearer, token: "${RESEARCHER_TOKEN}" }
    timeout: 120
    capabilities: [web_search, research]
```

Check the peer from the shell with `eva a2a nodes`. To let the agent call
peers in CLI and TUI sessions, run `eva tools enable a2a --platform cli`
and start a new session. Outbound calls work without an inbound listener.

To accept incoming tasks, select A2A in the gateway setup wizard.

```bash
eva gateway setup
```

Alternatively, add the listener to `config.yaml` and start or restart the gateway.

```yaml
gateway:
  platforms:
    a2a:
      enabled: true
      extra:
        port: 9900
```

## Eva Swarm from the terminal

Akita Labs develops Eva Swarm under the direction of Shaun Ollivierre, CEO of Akita Labs Inc. The commands below expose the local health readings, peer choices and saved plans behind a distributed task.

```sh
eva a2a health     # Local readings and the health block advertised to peers
eva a2a status     # Peer availability and saved plans
eva a2a board      # Progress across plans
```

With the researcher configured, `eva a2a dispatch research "Find two recent robotics papers" --limit 1`
sends one request to the highest-ranked match. For a multi-step job, follow
the [two-agent briefing example](../../../apps/docs/content/en/user-guide/messaging/a2a.md#run-a-plan-from-the-terminal).
For independent checks, [compare replies and hand off one JSON field](../../../apps/docs/content/en/user-guide/messaging/a2a.md#check-a-result-before-sharing-it).
The [CLI reference](../../../apps/docs/content/en/reference/cli-commands.md#eva-a2a)
covers discovery, voting, identity, trust and plan commands.

## Outbound — call other agents

The agent gets sixteen tools — five direct A2A client tools and eleven swarm tools:

- `a2a_discover(url)` — what can this agent do?
- `a2a_call(agent, message, context_id?)` — send it a task, get the reply.
- `a2a_list()` — configured peers, saved conversations, metrics.
- `a2a_history(context_id)` — recall a saved A2A conversation.
- `a2a_orchestrate(capability, message, mode?)` — fan-out a task to every
  peer advertising a capability (`all` / `first` / `best`).
- `swarm_nodes()` — swarm membership: liveness, latency, health, capabilities,
  skills probed from Agent Cards (cached ~30s).
- `swarm_discover(urls?, timeout?, tailnet?, port?)` — refresh membership now
  (optional extra URLs, or online tailnet peers via `tailscale status`) and
  list advertised skills.
- `swarm_dispatch` ranks peers by availability, health and latency. Use
  `peers`, `requires` and `limit` to narrow the recipients, then preview with
  `dry_run`. Pick `all`, `first`, `best`, sequential `failover` or majority
  `agree`. Use `json_keys` to require fields in each answer.
- `swarm_vote(question, options, capability?, quorum?)` — ask peers to pick an
  option and tally the vote (majority/plurality, ties reported).
- `swarm_plan(goal, tasks?, capability?, plan_id?, replace?)` — validate a task
  DAG and store it in the swarm ledger (`a2a_swarm/plans/<plan_id>.json` under
  Eva's home); shows which peers each capability reaches.
- `swarm_run` runs ready tasks up to `parallel` at once. Pass a prerequisite’s
  result with `{{task_id}}` or one field with `{{task_id.key}}`. Use `until`
  to pause at a checkpoint or `rerun` to refresh a branch. Resuming skips
  completed tasks and unblocks dependents when a retry succeeds.
- `swarm_board` lists plans, shows progress or explains one task’s outcome,
  including selected peers and errors. `json: true` gives structured output.
- `swarm_consensus(action, evidence?, capability?, quorum?)` — ask peers to
  assess a host action. Any rejection vetoes the proposal. Silence never counts
  as approval. The command reports the decision without acting on it.
- `swarm_identity(rotate?)` — show (minting on first use) this node's ES256
  swarm identity (node id + public JWKS); the Agent Card is signed with it.
- `swarm_trust(action?, url?, node?)` — list, pin or unpin peer node
  identities; a pinned node's card must verify against its pinned key.
- `swarm_health()` — this node's live swarm health (health tier, load, memory,
  uptime, temperature, role) and the `swarm` block its Agent Card advertises.

Swarm tools treat the configured `a2a_agents` as one multi-node Eva: Agent Card
skills extend capability matching, offline peers are ranked last (and skipped
when an online match exists), and replies report whether a quorum was reached.
`swarm_plan` / `swarm_run` / `swarm_board` add durable multi-step orchestration
on top: plans survive restarts and context compaction.

EvaOS integration: Agent Cards carry a `host` block (OS, arch, CPU, RAM, GPU,
machine kind from `hermes_platform`) unless `A2A_ADVERTISE_HOST=false`, so
`swarm_nodes` shows peer hardware and capabilities like `netbsd` or `x86_64`
route by host. Node identity and trust: `swarm_identity` mints a per-profile
ES256 key (`a2a_swarm/identity.json`, mode 0600) and the adapter signs its
Agent Card (`node` block + JWS signatures); `swarm_trust` pins peer node ids in
`a2a_swarm/trust.json`, and a pinned node's card must verify against the pinned
key wherever a card is checked. `swarm_discover(tailnet=true)` adds online
tailnet peers (`tailscale status --json`) as probe candidates, never saved to
config. Live health: Agent Cards carry a `swarm` block of live readings from
`hermes_platform.host.vitals` (health tier `ok|busy|degraded|critical`,
`load_pct`, `mem_pct`, `uptime_s`, `temp_c`, `active_tasks`, `role` from
`A2A_SWARM_ROLE`) unless `A2A_ADVERTISE_HEALTH=false`; `swarm_nodes` shows it
and dispatch/vote/planning rank healthier peers first.

## Inbound — be callable

When the `a2a` platform is enabled, Eva serves a v1.0 Agent Card at
`http://<host>:<port>/.well-known/agent-card.json` (the legacy
`/.well-known/agent.json` path is also answered for pre-1.0 clients) and
accepts JSON-RPC
`message/send`, `message/stream` (SSE), `tasks/get|list|cancel|subscribe`,
and push notification configs (inline or via
`tasks/pushNotificationConfig/create`). Incoming tasks are injected into your
**live** agent session — the same agent that's talking to you, with full
memory — and the reply is returned over A2A. Completed tasks stay queryable
via `tasks/get`.

## Security

- **No token ⇒ localhost only.** The server binds `127.0.0.1` and refuses to
  widen unless you configure a token *and* set `A2A_HOST`.
  Without a token it also refuses browser-originated POSTs (`Origin`,
  cross-site `Sec-Fetch-Site`, a missing or non-JSON `Content-Type`).
- **No token ⇒ loopback `Host` only.** Every route refuses a `Host` that is
  not a loopback name (`localhost`, `127.x.x.x`, `[::1]`) or the
  `A2A_PUBLIC_URL` host, so a DNS-rebound page cannot reach it. Only set
  `A2A_PUBLIC_URL` to a name you control.
- **Per-peer tokens**: `A2A_PEER_TOKENS="alice:tok1,bob:tok2"` gives each
  remote agent its own credential; that authenticated name (never anything
  in the request body) drives rate limiting, trust, and audit, and owns its
  tasks and contexts: other peers cannot read, list, cancel, subscribe to or
  continue them. Shared-token and localhost callers share one pool.
  Conversations logged before this ownership existed, or while no named
  peers were configured, have no owner: once named tokens are configured,
  the first caller to send to one claims it, a shared-token caller included.
- Inbound text — including `/`-prefixed text — is run through
  prompt-injection filters and framed as untrusted peer input; remote peers
  cannot invoke operator slash commands, and `@` context references in their
  text stay literal (nothing from this host is attached for them).
- Outbound text is scrubbed of credential-shaped strings.
- **Peer Agent Card signatures** (A2A v1.0 §8.4). A peer's card — its endpoints
  and skills — is attacker-controlled until its signature is checked against a
  key you trust. Configure `A2A_TRUSTED_SIGNERS` (a JWKS) and a card whose
  signature does not verify against one of those keys is refused by
  `a2a_discover` / `a2a_call`, so a card forged under a legitimate `kid` can no
  longer steer a call. Inert until configured. An attacker who controls the
  card can instead drop its signature, so set `A2A_REQUIRE_CARD_SIGNATURE` to
  also reject unsigned or unfetchable peer cards. Pinning a node with
  `swarm_trust` adds a lasting anchor for that node id: its future cards must
  verify against the pinned key even when `A2A_TRUSTED_SIGNERS` is unset, and
  a card served at the pinned peer's URL must present that node identity.
- Push callbacks are SSRF-guarded and HMAC-SHA256 signed (`X-A2A-Signature`).
- The active Eva profile stores the audit log in `a2a_audit.jsonl`, conversations
  in `a2a_conversations/` and plans in `a2a_swarm/plans/`. Use `a2a_history`
  to recall conversations after compaction or a restart.

## Env vars

| Var | Default | Meaning |
|---|---|---|
| `A2A_PEER_TOKENS` | _(unset)_ | Per-peer credentials `name:token,…` (preferred). |
| `A2A_BEARER_TOKEN` | _(unset)_ | Shared token; identity falls back to caller IP. |
| `A2A_HOST` | `127.0.0.1` | Bind host. Only widens with a token set. |
| `A2A_PORT` | `9900` | Inbound port. |
| `A2A_AGENT_NAME` | hostname-derived | Name on the Agent Card. |
| `A2A_ADVERTISE_HOST` | `true` | Advertise machine facts (`host` block) on the Agent Card; `false` hides them. |
| `A2A_ADVERTISE_HEALTH` | `true` | Advertise live swarm health (`swarm` block) on the Agent Card; `false` hides it. |
| `A2A_SWARM_ROLE` | _(unset)_ | Swarm role (`coordinator`/`worker`/`leaf`), advertised and matched as a capability token. |
| `A2A_PUBLIC_URL` | _(unset)_ | Routable URL advertised on the card (reverse proxies). |
| `A2A_TRUSTED_PEERS` | _(unset)_ | Allow-list of authenticated identities. Required for a non-loopback bind (with a token set) unless `A2A_ALLOW_ALL_USERS=true`; otherwise dispatch is refused. |
| `A2A_ALLOW_ALL_USERS` | `false` | Allow any authed peer (dev only). |
| `A2A_RATE_LIMIT` | `60` | Requests/minute per identity. |
| `A2A_MAX_PINGPONG_TURNS` | `5` | Anti-loop turn cap per context (max 20). |
| `A2A_REPLY_TIMEOUT` | `300` | Seconds to wait for the agent's reply; the orphan sweep never fails a task before this window (floor 300s) or while a request still waits on it. |
| `A2A_TRUSTED_SIGNERS` | _(unset)_ | JWKS (inline JSON or a path) of public keys that may sign a peer's Agent Card. When set, a card whose signature does not verify against one of these keys is refused. |
| `A2A_REQUIRE_CARD_SIGNATURE` | `false` | Also refuse any peer card that is not signed by a trusted signer. |
| `A2A_PUSH_SECRET` | bearer token | HMAC secret for push signing. |
| `A2A_ADVERTISED_TOOLSETS` | all registered | Restrict skills on the Agent Card. |

See `DESIGN.md` for architecture and the requirement-tracing table.
