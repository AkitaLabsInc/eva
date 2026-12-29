# Eva CLI Reference

Live sources when anything looks stale: `eva --help`, `eva <command> --help`,
https://github.com/sh4un-dot-com/hermes-agent/blob/main/apps/docs/content/en/reference/cli-commands.md

### Global Flags

```
eva [flags] [command]        (no subcommand = interactive chat)

  --version, -V             Show version
  -z, --oneshot PROMPT      One-shot: print ONLY the final response (for scripts/pipes)
  -m MODEL  --provider P    Model/provider override for this invocation
  -t, --toolsets LIST       Comma-separated toolsets for this invocation
  --resume, -r SESSION      Resume session by ID or title
  --continue, -c [NAME]     Resume by name, or most recent session
  --worktree, -w            Isolated git worktree mode (parallel agents)
  --skills, -s SKILL        Preload skills (comma-separate or repeat)
  --profile, -p NAME        Use a named profile
  --yolo                    Skip dangerous command approval
  --tui / --cli             Force the Ink TUI / classic REPL
  --ignore-rules            Skip AGENTS.md/SOUL.md/memory/skill injection
  --safe-mode               Disable ALL customizations (troubleshooting)
  --pass-session-id         Include session ID in system prompt
```

### Chat

```
eva chat [flags]
  -q, --query TEXT          Single query, non-interactive
  --image PATH              Attach a local image to a single query
  -Q, --quiet               Suppress banner, spinner, tool previews
  --checkpoints             Enable filesystem checkpoints (/rollback)
  --max-turns N             Cap tool-calling iterations
  --source TAG              Session source tag (default: cli)
```
(plus the global flags above)

### Configuration

```
eva setup [section]      Wizard (model|tts|terminal|gateway|tools|agent)
eva model                Interactive model/provider picker
eva fallback [add|remove|list]  Fallback provider chain
eva config [show|edit|get|set|unset|path|env-path|check|migrate]
eva login / logout       OAuth sign-in / clear stored auth
eva doctor [--fix]       Check dependencies and config
eva status [--full]      Component summary (--full: every section)
```

### Tools & Skills

```
eva tools [list|enable NAME|disable NAME]   Per-platform toolsets (curses UI with no args)

eva skills list|browse|search QUERY|inspect ID
eva skills install ID    Hub identifier OR a direct https://…/SKILL.md URL
eva skills config        Enable/disable skills per platform
eva skills check|update|uninstall|publish PATH
eva skills tap add REPO  Add a GitHub repo as a skill source
eva bundles              Skill bundles (one /<name> alias loads several skills)
```

### MCP Servers

```
eva mcp add NAME (--url or --command) | remove | list | test NAME
eva mcp add NAME --url URL --auth oauth   Remote server with OAuth sign-in
eva mcp configure NAME             Toggle tool selection
eva mcp-serve                      Run Eva as an MCP server (mcp-serve plugin)
```
Details (transport, tool discovery): `references/native-mcp.md`.

### Gateway (Messaging Platforms)

```
eva gateway run|install|start|stop|restart|status|setup
```

20+ platforms: Telegram, Discord, Slack, WhatsApp (Baileys + Business Cloud API), iMessage (Photon — `eva photon setup`), Signal, Email, SMS, Matrix, Mattermost, Teams, LINE, SimpleX, ntfy, Google Chat, Home Assistant, DingTalk, Feishu, WeCom, Weixin, API Server, Webhooks. Open WebUI connects via the API Server adapter. Most adapters ship under `plugins/platforms/`.
Docs: https://github.com/sh4un-dot-com/hermes-agent/blob/main/apps/docs/content/en/user-guide/messaging/index.md

### Sessions

```
eva sessions list|browse|rename ID TITLE|delete ID|export OUT|prune|stats
```
Inspecting what is active and closing an idle session: `references/sessions.md`.

### Update (`eva update`)

```
eva update                 Pull latest source, reinstall deps, restart services
  --check                  Only report whether an update is available (read-only)
  --plan                   Install kind + running services + how each restarts (read-only)
  --yes                    Non-interactive (accepts config-migration / stash prompts)
  --gateway                File-based IPC prompts — used by the in-session /update
  --no-gateway-restart     Restart later; --branch / --set-channel / --no-backup / --backup
```

- Run from a gateway-owned session, an update **never interrupts live work**: it snapshots
  (`updates.pre_update_backup`, default quick), applies, syncs skills/config, then drains —
  waiting for active work (chat turns, cron runs) to go idle, up to ~30 min. Its log names the
  blocking work unit and pid; the gateway restarts when the current turn ends.
- Progress: `$HERMES_HOME/logs/update.log` and the receipt
  `$HERMES_HOME/logs/update_receipts/update_*.json` (stages `plan/snapshot/apply/deps/build/restart`,
  `outcome` = success | running | failed). "Already up to date" + `apply skipped` is a normal
  success when the source hasn't moved — it still refreshes caches/skills and restarts.
- To run it from a tool call and survive your own backend restarting, launch it **detached**: the
  terminal tool rejects `nohup`/`setsid`/`&` wrappers, so spawn it with Python
  `subprocess.Popen([eva, 'update', '--yes'], cwd=<checkout>, stdin=DEVNULL,
  stdout=open(scratch_log, 'wb'), stderr=STDOUT, start_new_session=True)` and poll the log file
  (its stdout is block-buffered — allow ~30 s between reads).
- After the restart the running `code_sha` changes; the conversation continues. A single update
  may itself pull newer commits than the one you started on — check `git log -1` afterwards.
- An update does **not** rebuild the PM dependency-generation snapshot when the lock graph is
  unchanged ("already in sync"), so it may leave a stale venv workspace copy behind — refresh
  that with `eva pm repair` (see `references/troubleshooting.md`).

### Background self-update awareness ("are updates being picked up on their own?")

Settings under `updates` decide whether the gateway polls the checkout's `origin` without being
asked (`references/configuration.md` has the key table):

- `updates.check` (default **true**) — `false` switches the periodic check off entirely;
  `auto_apply` then has nothing to fire on. `updates.check_interval_hours` (default 24, `0`
  disables) is the cadence; `updates.auto_apply` (default true) lets a due check start the
  detached `eva update --gateway --yes` itself when the checkout is clean and no update is in
  flight. A dirty tree is skipped, never clobbered.
- The gateway's housekeeping loop (60 s tick; log line `Gateway housekeeping started
  (interval=60s)`) calls `_housekeeping_eva_update_check` → `update_awareness.maybe_run_gateway_check`,
  gated by the cadence marker `$HERMES_HOME/update-awareness/last-run`. Skipped while
  `gateway.code_skew.detect_code_skew()` is not None.
- Receipt: `$HERMES_HOME/update-awareness/status.json` (`checked_at`, `update_available`,
  `behind`, `current_sha`, `target_sha`, `dirty`, `apply`, `error`). `eva diagnose` surfaces
  `eva:update-available` from it. No such directory = the check has never run (almost always
  because `updates.check` is false).
- To prove the gateway itself is checking (not just a manual run): `rm
  $HERMES_HOME/update-awareness/last-run`, wait one tick (~70 s), and read `checked_at` /
  mtime in `status.json`. Or run one check now from the checkout with the install venv python:
  `PYTHONPATH=<checkout> <install venv>/bin/python -c "from hermes_cli.update_awareness import
  maybe_run_gateway_check; print(maybe_run_gateway_check())"`. Both read config live —
  `eva config set updates.check true` needs no gateway restart.
- Plugin updates are a **separate** channel with their own switches: `plugins.auto_update_check_hours`
  (default 24, `0` = off) and `plugins.auto_apply` (default on). Enabling Eva self-updates does
  not enable them; don't flip plugin auto-apply without asking.

### Cron / Webhooks

```
eva cron list|create SCHED|edit ID|pause|resume|run ID|remove|status
    Schedules: '30m', 'every 2h', '0 9 * * *', ISO timestamp
eva webhook subscribe NAME|list|remove NAME|test NAME
```
Webhook payloads/routes: `references/webhooks.md`.

### Profiles

```
eva profile list|create NAME (--clone|--clone-all|--clone-from)|use|show|delete
eva profile rename A B | alias NAME | export NAME | import FILE
eva profile migrate-identity A B   Retry a completed rename's session/routing identity migration
```

### Credentials & Pools

```
eva auth                 Interactive credential manager
eva auth add [PROVIDER]  Add OAuth or API-key credential (nous, openai-codex, qwen-oauth, …)
eva auth list|remove P IDX|reset PROVIDER|status
```
Multiple credentials per provider form a pool that rotates automatically and skips exhausted keys.

### Other

```
eva desktop / gui        Native desktop app
eva dashboard            Web admin panel + embedded chat (--stop / --status)
eva proxy                OpenAI-compatible local proxy backed by an OAuth provider
eva portal               Quick setup / sign in via Nous Portal
eva kanban <verb>        Multi-agent work-queue board
eva project              Named multi-folder workspaces (see references/projects-and-folders.md)
eva skin list|use|set    Switch/tweak skins (see references/themes.md)
eva pets <verb>          Pet mascots (see references/petdex.md)
eva memory setup|status|off|reset   Memory provider
eva secrets bitwarden|onepassword   External secret stores
eva moa                  Mixture-of-Agents slots
eva hooks / security / backup / import / checkpoints / console
eva host [--json]        This machine's identity + live vitals (load, mem, disk, thermo, battery)
eva diagnose [--json]    Log/security/update triage with fingerprinted findings (--since, --remember, --resolve)
eva vpn                 WireGuard / Tailscale links on this host
eva pm <verb>           Dependency-environment manager (status|doctor|repair|install|env|lock|gc|bundle|update)
eva logs [-f] [errors]   View agent/error logs
eva send                 One-off message through a gateway platform
eva pairing / plugins / insights / journey / computer-use
eva acp                  ACP server (IDE integration)
eva completion bash|zsh|fish
eva update / uninstall
```

Plugin- and provider-supplied subcommands (e.g. `eva photon setup`) only appear once their plugin is installed/active. Importing from OpenClaw, Claude Code, Codex CLI or Cursor (`eva import-agent <agent>`, plus the older `eva claw migrate|cleanup`) comes from the `agent-importers` plugin; a fresh `eva setup` that finds one of those agents offers to install it.

### Where to Find Things

| Looking for... | Location |
|---|---|
| Config options | `eva config edit` · [Configuration docs](https://github.com/sh4un-dot-com/hermes-agent/blob/main/apps/docs/content/en/user-guide/configuration.mdx) |
| Tools / toolsets | `eva tools list` · [Tools reference](https://github.com/sh4un-dot-com/hermes-agent/blob/main/apps/docs/content/en/reference/tools-reference.md) |
| Skills catalog | `eva skills browse` · [Skills catalog](https://github.com/sh4un-dot-com/hermes-agent/blob/main/apps/docs/content/en/reference/skills-catalog.md) |
| Provider setup | `eva model` · [Providers guide](https://github.com/sh4un-dot-com/hermes-agent/blob/main/apps/docs/content/en/integrations/providers.md) |
| Env variables | `eva config env-path` · [Env vars reference](https://github.com/sh4un-dot-com/hermes-agent/blob/main/apps/docs/content/en/reference/environment-variables.md) |
| Gateway logs | `~/.hermes/logs/gateway.log` (or `eva logs`) |
| Sessions | `eva sessions browse` (reads state.db) |
