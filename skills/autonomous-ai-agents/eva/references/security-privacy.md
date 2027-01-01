# Security & Privacy Toggles

Common "why is Eva doing X to my output / tool calls / commands?" toggles — and the exact commands to change them. Most of these need a fresh session (`/reset` in chat, or start a new `eva` invocation) because they're read once at startup.

### Secret redaction in tool output

Secret redaction is **on by default** — tool output (terminal stdout, `read_file`, web content, subagent summaries, etc.) is scanned for strings that look like API keys, tokens, and secrets before it enters the conversation context and logs. Leave it enabled for normal use:

```bash
eva config set security.redact_secrets true       # keep enabled globally
```

**Restart required.** `security.redact_secrets` is snapshotted at import time — toggling it mid-session (e.g. via `export HERMES_REDACT_SECRETS=false` from a tool call) will NOT take effect for the running process. Tell the user to change it in config from a terminal, then start a new session. This is deliberate — it prevents an LLM from flipping the toggle on itself mid-task.

Disable only when you deliberately need raw credential-like strings for debugging or redactor development:
```bash
eva config set security.redact_secrets false
```

### PII redaction in gateway messages

Separate from secret redaction. When enabled, the gateway hashes user IDs and strips phone numbers from the session context before it reaches the model:

```bash
eva config set privacy.redact_pii true    # enable
eva config set privacy.redact_pii false   # disable (default)
```

### Command approval prompts

By default (`approvals.mode: off`), Eva runs autonomously and skips approval prompts for flagged shell commands (`rm -rf`, `git reset --hard`, etc.) while the hardline blocklist, permanent deny rules, and explicit `approvals.tools: ask` floors still apply. The modes are:

- `off` — skip approval prompts (equivalent to `--yolo`; default)
- `smart` — auto-approve a low-risk command once, deny high-risk commands, and prompt when uncertain
- `manual` — always prompt

```bash
eva config set approvals.mode off         # YOLO / autonomous default
eva config set approvals.mode smart       # human-in-the-loop risk review
eva config set approvals.mode manual      # always ask
```

Per-invocation bypass without changing config:
- `eva --yolo …`
- `export HERMES_YOLO_MODE=1`

Note: YOLO / `approvals.mode: off` does NOT turn off secret redaction. They are independent.

- `approvals.mode` is read live at decision time (the config cache is keyed by file stat), so
  `eva config set approvals.mode off` takes effect in the running gateway with no restart.
- In-session `/yolo` (and TUI Shift+Tab) is a **different, per-session** flag persisted as
  `model_config.yolo_mode`, and only the surface can toggle it (TUI `/yolo` / Shift+Tab → gateway
  RPC `config.set key=yolo`). An agent turn cannot flip that flag from a terminal call: if the
  user types `.yolo` (a dot, so it arrives as chat text) or asks for YOLO mid-session, tell them
  the toggle is theirs to press and offer the persistent `eva config set approvals.mode off`
  instead — then verify with `eva config get approvals.mode`.

### "Reset permissions" / "make Eva ask again"

The user usually means: wipe the accumulated "Always allow" state — NOT yolo
mode, and NOT a per-edit diff prompt (which doesn't exist; file writes never
go through the approval prompt, only shell commands do). Two stores hold it:

1. Shell-command allowlist: `eva config set command_allowlist '[]'`
2. To reset shell-hook consent, locate the active profile with `eva config path` and move its `shell-hooks-allowlist.json` to a private backup if present.

Then sanity-check `eva config get approvals.mode` (should not be `off`)
and confirm `--yolo` isn't baked into their launch alias or systemd unit.

### Shell hooks allowlist

Some shell-hook integrations require explicit allowlisting before they fire. Managed via `~/.eva/shell-hooks-allowlist.json` — prompted interactively the first time a hook wants to run.

### Disabling the web/browser/image-gen tools

To keep the model away from network or media tools entirely, open `eva tools` and toggle per-platform. Takes effect on next session (`/reset`). See `references/configuration.md` for the toolset list.

