<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center">
  <strong>A self-hosted agent for Linux, FreeBSD and NetBSD</strong>
</p>

<p align="center">
  <a href="apps/docs/content/en/getting-started/installation.md">Installation</a> ·
  <a href="#dedicated-host-setup">Dedicated host setup</a> ·
  <a href="LICENSE">MIT</a>
</p>

<p align="center" dir="ltr"><strong>English</strong> · <a href="README.es.md">Español</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ur-pk.md">اردو</a></p>

Eva runs commands, manages files and schedules jobs on the host. Choose OpenRouter for hosted inference or Ollama for a model running on this machine.

Use the same profile in the terminal, dashboard, Desktop and messaging gateway.
Eva can search previous sessions, turn a workflow into a reusable skill and deliver
scheduled reports to a chat. [Explore the documentation](apps/docs/content/en/index.mdx).

## Quick Install

### Eva CLI

On Linux, macOS or WSL2, install Git, Bash and curl. Run these commands from
the root of your Eva checkout. They install the current branch in place.

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
export PATH="$HOME/.local/bin:$PATH"
```

Run `eva setup` for guided configuration or use [dedicated host setup](#dedicated-host-setup).
On Windows, run `.\scripts\install.ps1` in PowerShell from this checkout.

#### FreeBSD and NetBSD

Start with the [native BSD installation guide](apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd).
It covers Python 3.14, uv, packages, `rc.d` registration and portable UI builds for both systems.

## Getting Started

| Command | What it opens |
| --- | --- |
| `eva` | Interactive chat |
| `eva --tui` | Terminal UI with history, multiline editing and streaming output |
| `eva dashboard` | Local dashboard |
| `eva desktop` | Desktop workspace |
| `eva model` | Provider and model selection |
| `eva tools` | Tool configuration |
| `eva gateway setup` | Messaging connections |
| `eva doctor` | Installation and configuration checks |

## Dedicated host setup

Use a private profile on a machine you administer. Run **one** of these commands under the account that will operate Eva.

```sh
eva setup --standalone                  # OpenRouter, requires OPENROUTER_API_KEY for chat
eva setup --standalone ollama           # Selects the only model installed locally
eva setup --standalone ollama --model mymodel:7b  # Use your installed tag
```

This configures local execution and automatic command approval for local single queries and scheduled jobs. Commands inherit the service account's operating system permissions. A root-owned service can change the entire machine. Read the [host administration guide](apps/docs/content/en/getting-started/installation.md#administer-a-linux-freebsd-or-netbsd-host) before enabling boot startup.

The CLI, TUI, dashboard and Desktop use **Platinum** by default. It pairs a black background and silver borders with platinum text and baby-blue controls. Use Appearance to switch themes. Saved Plasma Red selections fall back to Platinum.

### Moving an existing host

Existing installations keep their profiles, credentials, conversations and scheduled
jobs. The `hermes` and `hermes-acp` commands remain available to existing scripts.
Keep `~/.hermes`, `HERMES_HOME` and existing service names as they are.
Use `eva model` to change providers or `eva debug share --local` to inspect a report locally.

Use `eva webapp password` before enabling Web Access, then restart the gateway. The host stores the password hash locally. Anyone who signs in can use the gateway's operating system privileges. Use the local listener or a trusted network with HTTPS.

---

## CLI vs Messaging Quick Reference

Type `eva` to chat in the terminal. The gateway connects the same profile to messaging platforms.

| Action                         | CLI                                           | Messaging platforms                                                              |
| ------------------------------ | --------------------------------------------- | -------------------------------------------------------------------------------- |
| Start chatting                 | `eva`                                         | Run `eva gateway setup` + `eva gateway start`, then send the bot a message |
| Start fresh conversation       | `/new` or `/reset`                            | `/new` or `/reset`                                                               |
| Change model                   | `/model [provider:model]`                     | `/model [provider:model]`                                                        |
| Set a personality              | `/personality [name]`                         | `/personality [name]`                                                            |
| Retry or undo the last turn    | `/retry`, `/undo`                             | `/retry`, `/undo`                                                                |
| Compress context / check usage | `/compress`, `/usage`, `/insights [--days N]` | `/compress`, `/usage`, `/insights [days]`                                        |
| Browse skills                  | `/skills` or `/<skill-name>`                  | `/<skill-name>`                                                                  |
| Interrupt current work         | `Ctrl+C` or send a new message                | `/stop` or send a new message                                                    |
| Platform-specific status       | `/platforms`                                  | `/status`, `/sethome`                                                            |

## Documentation

Browse the [Eva guides](apps/docs/content/en/index.mdx) or jump to a topic below.

| Section | What's Covered |
| --- | --- |
| [Quickstart](apps/docs/content/en/getting-started/quickstart.mdx) | Install → setup → first conversation in 2 minutes |
| [CLI Usage](apps/docs/content/en/user-guide/cli.mdx) | Commands, keybindings, personalities, sessions |
| [Configuration](apps/docs/content/en/user-guide/configuration.mdx) | Config file, providers, models, all options |
| [Messaging Gateway](apps/docs/content/en/user-guide/messaging/index.md) | Telegram, Discord, Slack, WhatsApp, Signal, Home Assistant |
| [Security](apps/docs/content/en/user-guide/security.md) | Command approval, DM pairing, container isolation |
| [Tools & Toolsets](apps/docs/content/en/user-guide/features/tools.md) | 40+ tools, toolset system, terminal backends |
| [Skills System](apps/docs/content/en/user-guide/features/skills.md) | Procedural memory, Skills Hub, creating skills |
| [Memory](apps/docs/content/en/user-guide/features/memory.md) | Persistent memory, user profiles, best practices |
| [MCP Integration](apps/docs/content/en/user-guide/features/mcp.md) | Connect any MCP server for extended capabilities |
| [Cron Scheduling](apps/docs/content/en/user-guide/features/cron.md) | Scheduled tasks with platform delivery |
| [Context Files](apps/docs/content/en/user-guide/features/context-files.md) | Project context that shapes every conversation |
| [Architecture](apps/docs/content/en/developer-guide/architecture.md) | Project structure, agent loop, key classes |
| [Contributing](apps/docs/content/en/developer-guide/contributing.md) | Development setup, PR process, code style |
| [CLI Reference](apps/docs/content/en/reference/cli-commands.md) | All commands and flags |
| [Environment Variables](apps/docs/content/en/reference/environment-variables.md) | Complete env var reference |

---

## Migrating from OpenClaw or another agent

If you're coming from OpenClaw, Claude Code, Codex CLI or Cursor, Eva can import your settings, memories and skills (and, for OpenClaw, API keys when you ask for them).

During setup, `eva setup` asks whether to import from another agent, pre-selects the ones it finds (`~/.openclaw`, `~/.claude`, `~/.codex`, `~/.cursor`), installs the official `agent-importers` plugin and runs the import with a preview first.

You can also run the import later.

```bash
eva plugins install agent-importers          # once per profile
eva import-agent openclaw                    # interactive migration (full preset)
eva import-agent openclaw --dry-run          # preview what would be migrated
eva import-agent openclaw --migrate-secrets  # also bring allowlisted API keys
eva import-agent claude-code                 # or codex / cursor
```

The OpenClaw import supports the following data.

- **SOUL.md** — persona file
- **Memories** — MEMORY.md and USER.md entries
- **Skills** — user-created skills → `~/.hermes/skills/openclaw-imports/`
- **Command allowlist** — approval patterns
- **Messaging settings** — platform configs, allowed users, working directory
- **API keys** — allowlisted secrets (Telegram, OpenRouter, OpenAI, Anthropic, ElevenLabs), only with `--migrate-secrets`
- **TTS assets** — workspace audio files
- **Workspace instructions** — AGENTS.md (with `--workspace-target`)

`eva claw migrate` still works as the older spelling. See the [OpenClaw migration guide](apps/docs/content/en/guides/migrate-from-openclaw.md) and [Import from Other Agents](apps/docs/content/en/user-guide/import-from-other-agents.md).

---

## Contributing

We welcome contributions! See the [Contributing Guide](apps/docs/content/en/developer-guide/contributing.md) for development setup, code style, and PR process.

Start with the [PM developer workflow](apps/docs/content/en/reference/package-management.md#developer-workflow)
for activation, daily use, dependency changes, and leaving the environment.
[Development Setup](CONTRIBUTING.md#development-setup) covers the separate test environment and verification commands.

---

## License

Eva is a fork of [Hermes Agent](https://github.com/NousResearch/hermes-agent) by Nous Research.
See the [MIT license](LICENSE) for copyright and redistribution terms.
Use your own OAuth client credentials when distributing a build.
