# Troubleshooting

### Voice not working
1. Check `stt.enabled: true` in config.yaml
2. Verify provider: `python -c "import pm; pm.sync_venv(['stt-whisper'], explicit=True)"` or set API key
3. In gateway: `/restart`. In CLI: exit and relaunch.

### Tool not available
1. `eva tools` — check if toolset is enabled for your platform
2. Some tools need env vars (check `.env`)
3. `/reset` after enabling tools

### A documented command reports "not an eva command"

`which eva` decides what you get. Inside Eva's terminal the runtime PATH puts the install venv's
`bin` first — its console script is an editable install pointing at the PM generation snapshot
(`$HERMES_HOME/installs/<id>/environments/<gen>/workspace`), which can lag the git checkout. A
login shell resolves `~/.local/bin/eva` → the checkout's launcher (`<checkout>/.hermes/bin/hermes`),
which runs the checkout itself. The gateway also runs the checkout (`argv` is
`<checkout>/hermes_cli/main.py`).

1. Run `~/.local/bin/eva <cmd>` (the checkout launcher) before concluding the feature is absent;
   its `eva --version` prints the checkout as the install directory and its `eva doctor` is the
   truthful one.
2. Diff `<gen>/workspace/hermes_cli/` against `<checkout>/hermes_cli/` (and count differing files)
   to size the lag — commands like `host`, `diagnose`, `vpn` exist in the checkout first.
3. `eva update` will NOT repair this when the source is already current: the dependency sync
   stamps on the lock graph, not on source files, so it reports "already in sync" and leaves the
   snapshot. Force a rebuild with `eva pm repair`, or reinstall; never hand-patch the snapshot.
4. Report the gap and use the checkout launcher meanwhile.

### Auto-updates never fire on their own

The gateway's update awareness is gated twice: `updates.check` (default true — an
explicit `false` in config means the gateway never checks) and the cadence
`updates.check_interval_hours` (default 24, tracked by the `last-run` marker under
`$HERMES_HOME/update-awareness/`). `updates.auto_apply` (default true) only matters
once a check has run: it spawns the detached `eva update --gateway --yes` when the
checkout is behind its own `origin`, the tree is clean and no update is in flight.
Checks ride the gateway's 60 s housekeeping tick (`Eva self-update check`).

1. `eva config get updates` — if `check: false`, nothing is ever checked. `eva config
   set updates.check true` flips it without a restart (the config is read live each tick).
2. Prove the loop: `$HERMES_HOME/update-awareness/status.json` holds `checked_at`,
   `update_available`, `behind`, `current_sha`/`target_sha`, `apply`. To force a check
   now, delete `$HERMES_HOME/update-awareness/last-run` and wait one tick (≤ 60 s) —
   the gateway rewrites `status.json` with a fresh `checked_at`. (Calling
   `hermes_cli.update_awareness.maybe_run_gateway_check()` in a scratch python proves
   the check logic, not the gateway loop.)
3. Plugin updates are a separate and separately-gated channel: `plugins.auto_update_check_hours`
   (0 disables; default 24) and `plugins.auto_apply`.

### What is actually active, and closing idle chat sessions

- Active work is per turn: `$HERMES_HOME/gateway.sock`, one JSON line in, one out —
  `{"protocol":1,"verb":"active-work","id":1}` lists running chat turns with pid/model/tool;
  `status` and `identify` answer the same way. `runtime/active_sessions.json` holds the
  routing leases.
- Open chat sessions are the `state.db` `sessions` rows with `ended_at IS NULL` (also shown
  by `eva sessions list`). A row that has no viewer and no active turn can be closed by
  ending it with a non-empty reason through the store API, never raw SQL:
  `hermes_state.SessionDB().end_session(session_id, 'tui_close')` (`tui_close` is the
  TUI's own close stamp; history stays resumable). Run that script with the checkout first
  on `sys.path` (`PYTHONPATH=<checkout> <venv>/bin/python script.py`) — the installed
  venv's editable snapshot can lag and import the wrong `hermes_state`.
- Never end a session that has a viewer or a live turn; the gateway reaps viewer-less
  local sessions itself after its idle TTL.

### Model/provider issues
1. `eva doctor` — check config and dependencies
2. `eva auth` — re-authenticate OAuth providers (or `eva auth add <provider>`)
3. Check `.env` has the right API key
4. **GitHub Copilot** (`copilot` / `copilot-acp`) lives in the `github-copilot` labs plugin (`eva plugins install github-copilot`); sign in with `eva auth add copilot` — `gh` CLI logins are not read.

### Changes not taking effect
- **Tools/skills:** `/reset` starts a new session with updated toolset
- **Config changes:** In gateway: `/restart`. In CLI: exit and relaunch.
- **Code changes:** Restart the CLI or gateway process

### web_extract shows a stale page (result caching)
`web_search`/`web_extract` cache results for 20 minutes (PR #94618) — a
repeat fetch of the same URL within the TTL is served from cache, which
can look like "my website changes aren't showing up."

Automatic carveouts (always fetched live, never cached):
- localhost / 127.0.0.1 / `*.local` / `*.localhost` / single-label LAN
  hostnames / private + link-local IP ranges (dev servers, hot-reload
  builds, chat-GUI artifact previews)
- URLs matched by `security.website_blocklist`
- failed responses and keyless-rescue-served responses

Developing a site tested over the PUBLIC internet (Vercel/Netlify
preview, ngrok/cloudflared tunnel, staging domain)? Public DNS isn't
auto-carved-out — list the host in config.yaml:

```yaml
web:
  cache_exempt_hosts:      # always fetched live; effective immediately
    - mysite.vercel.app
    - "*.ngrok-free.app"
    - mysite.dev           # suffix match: also covers preview.mysite.dev
```

Blunt instruments: `web.cache_ttl_minutes: 1` (min) or
`web.cache_enabled: false` disables both caches entirely.

### Skills not showing
1. `eva skills list` — verify installed
2. `eva skills config` — check platform enablement
3. Load explicitly: `eva -s name` (or the skill's own `/<name>` slash command)

### Gateway issues
Check logs first: `read_file` the last page of `~/.eva/logs/gateway.log` (offset from `total_lines`), or `search_files` it for `[Ff]ailed to send|[Ee]rror` (matches come back oldest first, 50 at a time: for the newest, repeat with `offset` 50, 100, … until a call returns fewer than 50).

Common gateway problems:
- **Gateway dies on SSH logout**: Enable linger: `sudo loginctl enable-linger $USER`
- **Gateway dies on WSL2 close**: WSL2 requires `systemd=true` in `/etc/wsl.conf` for systemd services to work. Without it, gateway falls back to `nohup` (dies when session closes).
- **Gateway crash loop**: Reset the failed state: `systemctl --user reset-failed hermes-gateway`

### Platform-specific issues
- **Discord bot silent**: Must enable **Message Content Intent** in Bot → Privileged Gateway Intents.
- **Slack bot only works in DMs**: Must subscribe to `message.channels` event. Without it, the bot ignores public channels.
- **Windows-specific issues** (`Alt+Enter` newline, WinError 10106, UTF-8 BOM config, line endings): see `references/windows-quirks.md`.

### Auxiliary models not working
If `auxiliary` tasks (vision, compression, session_search) fail silently, the `auto` provider can't find a backend. Either set `OPENROUTER_API_KEY` or `GOOGLE_API_KEY`, or explicitly configure each auxiliary task's provider:
```bash
eva config set auxiliary.vision.provider <your_provider>
eva config set auxiliary.vision.model <model_name>
```

### "Reset permissions" / auto-approving everything
See `references/security-privacy.md` — wipe the "Always allow" stores, don't touch yolo mode.

### "session storage was busy" / `session_persistence_failed:locked` (kills subagent turns)

Symptom: a turn ends with `reason=session_persistence_failed` and "⚠️ No reply: session storage was busy";
`$HERMES_HOME/logs/agent.log*` shows `state.db: in-process writer mutex unavailable within write patience …`
and `Session DB append_message failed: database is locked (in-process state.db writer mutex exceeded write
patience)`. That is in-process lock *contention*, not corruption and not another Eva process.

Cause: with the compile-time default `synchronous=FULL` (SQLite 2) every commit fsyncs; on a VM with slow
fsync a commit costs ~90 ms at p95 (max >1 s; measured 2027-01: p95 92 ms FULL vs 0.26 ms NORMAL) and the
one writer mutex queue passes the 20 s write patience under several concurrent sessions.

Check: `grep -c "writer mutex unavailable" $HERMES_HOME/logs/agent.log*`; `PRAGMA synchronous` on a plain
connection shows 2. Fix: `eva config set database.synchronous NORMAL` (WAL + NORMAL is SQLite's recommended
pairing: corruption-safe, only the last committed transactions can be lost on an OS crash/power loss).
The CLI prints "not a recognized config key" but `sqlite_support.apply_database_pragmas` reads
`database.synchronous` on every new connection. Restart the gateway when idle
(`scripts/restart_gateway_when_idle.py`) so the live process opens its next connection with NORMAL; revert
with `eva config set database.synchronous FULL`.

