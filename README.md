<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center">
  <strong>A self-hosted agent for Linux, FreeBSD and NetBSD</strong>
</p>

<p align="center">
  <a href="apps/docs/content/en/getting-started/installation.md">Installation</a> ·
  <a href="#migrate-from-hermes-to-eva">Migrate from Hermes</a> ·
  <a href="#dedicated-host-setup">Dedicated host setup</a> ·
  <a href="LICENSE">MIT</a>
</p>

<p align="center" dir="ltr"><strong>English</strong> · <a href="README.es.md">Español</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ur-pk.md">اردو</a></p>

Eva runs commands, manages files and schedules jobs on the host. Choose OpenRouter for hosted inference or Ollama for a model running on this machine.

Use the same profile in the terminal, dashboard, Desktop and messaging gateway.
Eva can search previous sessions, turn a workflow into a reusable skill and deliver
scheduled reports to a chat. [Explore the documentation](apps/docs/content/en/index.mdx).

## Eva updates and support

Eva is maintained by [Akita Labs Inc.](https://www.akitalabs.ca) at 4551 Zimmerman Ave.,
Niagara Falls, Ontario L2E 3M5. Eva checks for application updates only in
[sh4un-dot-com/hermes-agent](https://github.com/sh4un-dot-com/hermes-agent).
Use `eva update --check` to check your installation. The default source channel is
`main`. Eva Market ships with the checkout. Installing a community plugin still
downloads its pinned code from the plugin author's repository.

The optional graphical sandbox uses a local image. Build it from this checkout
before choosing the desktop sandbox:

```sh
docker build -f docker/sandbox-desktop.Dockerfile -t localhost/eva-sandbox:desktop .
```

## What's new in Eva

Eva can keep a voice conversation going while you watch a remote screen or move a backup. Update both ends to use the new transfer and audio formats. Older clients and gateways can still use the existing formats.

| When you… | What Eva does |
| --- | --- |
| [Talk over a slow connection](apps/docs/content/en/user-guide/features/voice-mode.md#desktop-voice-on-a-slow-connection) | Captures 20 ms microphone frames where supported and adjusts playback when packets arrive late. Compatible remote gateways can use Opus for dictation and streamed speech. |
| [Watch a Bot Screen](apps/docs/content/en/user-guide/desktop.md#bot-screen-on-a-slow-connection) | Lowers the requested picture quality during voice traffic or on a constrained link. The viewer can use H.264 when both ends support it. |
| [Download a large file](apps/docs/content/en/user-guide/desktop.md#downloading-large-files-and-backups) | Native Desktop can fetch two ranges at once and retry an interrupted range. If the source changes mid-download, Eva stops before replacing your file. |
| Copy a backup between gateways | Compatible peers verify each chunk with SHA-256. Native Desktop uses Zstandard when it saves space and backs off on bulk transfers during voice activity in the same window. |
| [Run Eva at boot on BSD](apps/docs/content/en/getting-started/installation.md#start-the-gateway-at-boot) | Each profile gets its own `rc.d` service. The profile owner can check its status while an administrator manages startup and shutdown. |

### More reliable daily work

- **Check usage in the TUI.** [`/usage`](apps/docs/content/en/reference/slash-commands.md#checking-usage-in-the-tui) shows session totals even when the provider can't report its limits. Eva no longer checks an unrelated billing account.
- **Pasted text stays intact.** Unicode line breaks in pasted messages and skill edits survive TUI delivery, session replay and skill history cleanup.
- **Voice files stay separate.** Microphone recordings follow the active profile. Overlapping recordings and spoken replies get distinct filenames.
- **Git follows the working directory.** Commands in Eva's local terminal use the repository you opened, even if the process that started Eva had another Git worktree selected. Explicit Git overrides still work.
- **Scheduled reports keep useful context.** A [chained job](apps/docs/content/en/user-guide/features/cron.md#chaining-jobs-with-context_from) skips an empty reply and looks for an earlier answer.
- **A stalled installer can recover.** If a pinned `uv` download stalls, the shell installer retries the original download once or uses a configured mirror. It checks the same SHA-256 digest either way.

## Migrate from Hermes to Eva

**On the same machine, keep your existing data directory.** Fresh installs use
`~/.eva` on Linux, FreeBSD, NetBSD, and macOS or `%LOCALAPPDATA%\eva` on Windows. Eva keeps using
your existing `~/.hermes` or `%LOCALAPPDATA%\hermes` directory when the new one
is absent. If both exist, set `HERMES_HOME` to choose the directory that holds
your profiles, sessions, memories, skills, `SOUL.md` and scheduled jobs.

1. Under the account that runs Hermes, record `hermes -p default config path` and
   `hermes profile list`. Close the clients and stop the default gateway with
   `hermes -p default gateway stop` if it is running. Stop any other gateways
   through their service manager.
2. Make a full backup with `hermes -p default backup -o "$HOME/before-eva.zip"`.
   Use a fresh filename outside the data directory. Verify the backup succeeded
   and keep the ZIP private because it can contain API keys and logins.
3. Clone Eva into a separate directory and follow [Quick Install](#quick-install)
   under the same account. Skip first-time setup.

   ```sh
   git clone --branch main https://github.com/sh4un-dot-com/hermes-agent.git "$HOME/eva-agent"
   cd "$HOME/eva-agent"
   ```

4. Run `eva --version`, `eva -p default config path` and `eva profile list`.
   The configuration path and profile names should match your earlier results.
   Use `eva model` to switch to OpenRouter or local Ollama if needed. Check that
   the gateway service launches Eva before starting it.

To automate the backup, checkout swap, installation and service restart with
rollback on failure, preview then run
`python3 scripts/replace-hermes-with-eva.py --old-install <old> --hermes-home <home> --source "$PWD" --dry-run`.
The script preserves user state, writes a private backup archive and service
snapshots, and restarts only services that were active.

The [migration guide](apps/docs/content/en/getting-started/migrate-from-hermes.md) covers automated replacement flags, named profiles, service changes on Linux and BSD, verification and rollback.

### Moving an existing host

On a new machine or VM, install Eva and securely copy the ZIP to the destination
account. Run `eva -p default import "$HOME/before-eva.zip"` there. **Import
overwrites matching files.** Check the target before confirming and keep the old
gateway stopped to avoid duplicate jobs and bot replies. [Review the transfer steps](apps/docs/content/en/getting-started/migrate-from-hermes.md#move-to-a-new-machine-or-vm)
before importing over an existing setup.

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

For a new profile, run `eva setup` for guided configuration or use [dedicated host setup](#dedicated-host-setup).
On Windows, run `.\scripts\install.ps1` in PowerShell from this checkout.

The installer also tries to install WireGuard and Tailscale tooling
(`eva vpn install --from-installer`) as a best-effort final step. Set
`vpn.install_on_setup: false` in `config.yaml` before installing to opt out, or
run `eva vpn status` and `eva vpn install` later. See the [VPN guide](apps/docs/content/en/guides/vpn.md).

#### FreeBSD and NetBSD

Start with the [native BSD installation guide](apps/docs/content/en/getting-started/installation.md#freebsd-and-netbsd).
It covers Python 3.14, uv, packages, `rc.d` registration and portable UI builds for both systems.
On BSD, `eva desktop` opens the browser workspace. Native Electron features such as parallel file downloads require the native app on a supported client. You can connect that client to a BSD gateway.

On the NetBSD appliance, `eva host --json` shows Pulse rates, NPF counters, busy
processes and Eva’s service workers. The optional [body monitor](apps/docs/content/en/guides/netbsd-body.md)
records boot evidence, package changes and alerts every two minutes, including
when chat is closed. Use `eva host history` to catch up and `eva host autopsy`
to review saved crash evidence.

On a dedicated appliance, `security.root_access_acknowledged` records that root
access is intentional. The [NetBSD guide](apps/docs/content/en/guides/netbsd-body.md)
covers the weekly feedback review, browser setup, local speech and repairing a
stale dependency snapshot.

On the configured workstation, [`eva-netbsd sync`](apps/docs/content/en/guides/netbsd-body.md#sync-the-workstation-github-and-netbsd)
publishes commits from both checkouts to GitHub and verifies that all three copies of `main` agree.
Use `eva-netbsd sync --preview` to review pending work first.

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

### Existing scripts and web access

The `hermes` and `hermes-acp` commands remain available to existing scripts.
Keep the existing service names and use `eva debug share --local` to inspect a report locally.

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
| [Quickstart](apps/docs/content/en/getting-started/quickstart.mdx) | Install, configure a provider and start a conversation |
| [Desktop](apps/docs/content/en/user-guide/desktop.md) | Remote machines, file downloads, backups and Bot Screen |
| [Voice mode](apps/docs/content/en/user-guide/features/voice-mode.md) | Microphone setup, Opus, live calls and troubleshooting |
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
- **Skills** — user-created skills go to `skills/openclaw-imports/` in the active Eva home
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
