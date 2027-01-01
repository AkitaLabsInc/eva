# A2A (Agent-to-Agent)

[A2A](https://a2a-protocol.org) is the open Agent2Agent protocol (v1.0, stewarded by the Linux Foundation) for communication between independent AI agents. The Eva A2A plugin works in **both directions**: your agent can call other A2A agents as tools, and other agents can send tasks to your Eva over HTTP.

It interoperates with any A2A-compliant peer — another Eva, LangChain, CrewAI, Google ADK agents, or anything built on the official `a2a-sdk`.

## When to use A2A

- **Eva ↔ Eva across machines** — let your desktop agent hand tasks to an Eva on a server, or vice versa, each with its own memory, tools, and credentials.
- **Delegating to specialist agents** — a peer that advertises `web_search`/`research`/`coding` skills on its Agent Card can be discovered and called mid-conversation.
- **Swarm of Eva nodes** — link several Eva instances (tailnet, LAN, hosts) and let them act as one multi-node agent: membership probing, health-ranked dispatch and peer voting through the `swarm_*` tools.
- **Being a callable service** — expose your Eva so other frameworks' agents can send it tasks.

When you want multiple agents on the **same machine**, prefer [delegation](../features/delegation.md) (in-process subagents) or the [kanban board](../features/kanban.md) (durable multi-agent work queue) — A2A is for crossing process/machine/framework boundaries.

## Enable

```bash
eva gateway setup      # pick A2A
```

Or in `~/.eva/config.yaml`:

```yaml
gateway:
  platforms:
    a2a:
      enabled: true
      extra:
        port: 9900
```

The outbound client tools ship as the `a2a` toolset, **off by default** — enable it per platform:

```bash
eva tools enable a2a --platform cli        # CLI/TUI sessions
eva tools enable a2a --platform telegram   # or any messaging platform
eva tools enable a2a --platform a2a        # let inbound A2A tasks call peers (agent chaining)
```

The tools are available in every process type — CLI, TUI, gateway, and cron — without the inbound platform needing to be enabled.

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
| `swarm_dispatch(capability, message, mode?, quorum?, limit?)` | Capability-matched fan-out ranked online-first then by latency; `quorum` requires N successful replies |
| `swarm_vote(question, options, capability?, quorum?)` | Ask peers to pick one option and tally the vote (majority/plurality winner, ties reported) |
| `swarm_consensus(action, evidence?, capability?, quorum?)` | Ask peers to APPROVE/REJECT a proposed host action (any REJECT vetoes; no reply is never approval) |
| `swarm_plan(goal, tasks?, capability?, plan_id?, replace?)` | Validate a task DAG (ids, dependencies, cycles), store it in the swarm ledger and show which peers each capability reaches |
| `swarm_run(plan_id, retries?, force?)` | Execute or resume the plan in dependency waves with retries/failover; completed tasks are skipped on re-run |
| `swarm_board(plan_id?, task_id?, full?)` | Read the blackboard: saved plans, a plan's task statuses/results, or one task's full output |

Configure known peers in `config.yaml`:

```yaml
a2a_agents:
  researcher:
    url: "http://research-box.local:9900"
    auth: { type: bearer, token: "..." }
    timeout: 120
    capabilities: [web_search, research]
```

Then just ask: *"Ask the researcher agent to summarize today's arXiv postings."* Direct URLs work too — `a2a_call` accepts any A2A endpoint.

## Swarm: linking many Eva nodes

Configure several peers — other Eva instances on your tailnet, LAN or other hosts — and the `swarm_*` tools treat them as one multi-node agent:

- **Membership** — `swarm_discover` probes each peer's Agent Card and records liveness, latency, configured capabilities and advertised skills; `swarm_nodes` reads the cached table (~30 s). Online peers always outrank offline ones; among online peers a healthier node outranks a more loaded one (advertised health tier `ok` → `busy` → `degraded` → `critical`, and a peer advertising no health ranks as `ok`), then lower latency wins (name breaks ties). Health only changes the order, never the set: an overloaded peer is still tried when it is the only match.
- **Capability matching** — a peer matches a capability when it is listed in that peer's `capabilities` config **or** appears as a skill id, name or tag on its Agent Card, so a peer advertising the `research` toolset can be dispatched to without duplicating its config.
- **Health-aware dispatch** — `swarm_dispatch` uses the same `all` / `first` / `best` modes as `a2a_orchestrate` and adds `limit` (call only the best-ranked N peers) and `quorum` (require N successful replies; the reply states whether the quorum was reached). If every matched peer probes offline they are still attempted, so a transient probe failure cannot strand a configured swarm — except a peer whose card failed trust verification, which is never called and is reported by name.
- **Peer voting** — `swarm_vote` puts a question with a list of options to the matching peers, parses each reply, and reports the tally plus a majority/plurality winner — or the tie, or the quorum shortfall. Nothing is invented when the vote is inconclusive.
- **Body-consensus healing** — `swarm_consensus` asks capability-matched peers to `APPROVE` or `REJECT` a proposed host action (restart a service, reload a firewall or package change, reboot) with a one-line reason. Any `REJECT` vetoes; otherwise the action is `APPROVED` only when approvals reach `quorum` (default: strict majority of valid votes). Silence, an unrecognised reply or a failed peer never counts as approval, so a gate with no reachable peer fails closed. On EvaOS, call it before disruptive repairs when a swarm is configured.
- **Tailnet discovery** — `swarm_discover(tailnet=true)` asks `tailscale status --json` for online peers' MagicDNS names and probes them at `A2A_PORT` (or an explicit `port`) alongside configured peers; candidates are probed but never cached or written to config. A note says how many candidates were found — add the useful ones to `a2a_agents`.
- **Live health** — each Agent Card carries a `swarm` block of live body readings from `hermes_platform.host.vitals`: `health` tier (`ok`, `busy`, `degraded`, `critical`), `load_pct` (1-minute load as a percentage of CPU capacity), `mem_pct`, `uptime_s`, `temp_c` when a sensor reports one, `active_tasks` (inbound A2A tasks in flight) and `role` (`A2A_SWARM_ROLE`: `coordinator`, `worker` or `leaf`). Values are ints and short strings only (Agent Card signatures refuse floats) and include no hostname or path; `A2A_ADVERTISE_HEALTH=false` keeps the block off the public card. `swarm_nodes` shows each peer's health, capability matching accepts the role token (e.g. `capability="worker"`), and `swarm_health` shows this node's own readings and advertised block.
- **Node identity** — `swarm_identity` mints (on first use) a per-profile ES256 key at `a2a_swarm/identity.json` (mode `0600`) with node id `swarm-<sha256(public JWK)[:16]>`. When an identity exists, the A2A adapter signs its Agent Card: the card gains a `node` block (`id`, `alg`, public `jwk`) and JWS `signatures` over the JCS-canonical card (A2A v1.0 §8.4). `rotate: true` mints a new key; peers that pinned the old one must re-pin.
- **Pinned peers** — `swarm_trust(action="pin", url=...)` fetches a peer's Agent Card (URL or configured peer name), checks that the `node` block's id matches its key and that its signature verifies, then stores the public key in `a2a_swarm/trust.json`. From then on any card claiming that node id must carry a signature that verifies against the pinned key, or it is refused by `a2a_discover`, `a2a_call`, `a2a_orchestrate` and the `swarm_*` tools — the pin is a per-node trust anchor of its own (it holds with or without `A2A_TRUSTED_SIGNERS`). The pin also binds the URL it was fetched from: a card served at a pinned peer's URL must present that pinned node id, so dropping the `node` block does not evade the pin. Unpinned peers are unaffected; `unpin` removes the anchor, and re-pinning a URL replaces the old pin (after a key rotation).
- **Host facts** — each node's Agent Card carries a `host` block (OS and release, architecture, CPU model and count, RAM, GPU class, machine kind) from `hermes_platform`; `a2a_discover` and `swarm_nodes` show it, and capability matching accepts those tokens too (e.g. `capability="netbsd"` or `"x86_64"` reaches matching nodes). No hostname or username is included; `A2A_ADVERTISE_HOST=false` keeps the block off the public card.
- **Planning a DAG** — `swarm_plan` stores a task plan in the swarm ledger (`a2a_swarm/plans/<plan_id>.json` under Eva's home): each task names a capability and a message, may `depends_on` other tasks, and may set `mode` (`first` default, `all`, `best`) or `quorum`. It validates ids, dependencies and cycles, returns the topological order, and flags any capability no peer can currently reach (`NO PEER MATCHES`). The plan id is derived from the goal and tasks, so planning the same DAG twice returns the existing plan (pass `replace: true` to reset it). Omit `tasks` for a one-task plan on the goal.
- **Running and resuming** — `swarm_run` executes the plan in dependency waves: ready tasks are dispatched in parallel to their capability-matched peers (the same online-first, latency-ranked selection as `swarm_dispatch`) and results are written back to the ledger after every task. Reference another task's output in a message with `{{task_id}}`; dependency results not referenced that way are appended automatically. `retries` (default 2) re-attempts failed dispatches; in `all` mode the successful replies are combined, in `best` the longest success wins, and with `quorum` > 1 every match is queried and the task fails unless quorum is reached. Re-running `swarm_run` skips tasks already done (idempotent), retries failed tasks, marks dependents of a failure `blocked`, and keeps each task's A2A `context_id` stable (`swarm-<plan>-<task>`) so retries reopen the same conversation. `force: true` re-runs done tasks.
- **Reading the blackboard** — `swarm_board` lists saved plans, shows a plan's task statuses (peer, attempts, snippets), or returns one task's full output with `plan_id` + `task_id`; add `full: true` for every task's result. Plans survive restarts and context compaction.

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

The `a2a` command mirrors the swarm tools from a shell (it is named after the platform, which is how a deferred platform plugin's CLI resolves):

```bash
eva a2a status
eva a2a nodes
eva a2a discover --urls http://sim.invalid --timeout 3 --tailnet
eva a2a health
eva a2a identity
eva a2a identity --rotate
eva a2a trust
eva a2a trust pin http://other-host:9900
eva a2a trust unpin swarm-0123456789abcdef
eva a2a dispatch research "Summarize today's arXiv postings" --mode best --quorum 2
eva a2a vote "Deploy now?" --options deploy,wait --quorum 2
eva a2a consensus "restart npfd" --evidence "npfd not running" --quorum 2
eva a2a plan --goal "Today's brief" --tasks-file tasks.json
eva a2a run plan-... --retries 2
eva a2a board plan-... --full
```

`status` is the default with no subcommand, and a command exits non-zero when its tool returns an error.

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
| `A2A_TRUSTED_PEERS` | _(unset)_ | Allow-list of authenticated identities |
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
