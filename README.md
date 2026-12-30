<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center">
  <strong>A self-hosted AI agent for Linux, FreeBSD and NetBSD</strong>
</p>

<p align="center">
  <a href="https://akitalabsinc.github.io/eva/">Meet Eva</a> ·
  <a href="#quick-install">Setup</a> ·
  <a href="#eva-market">Eva Market</a> ·
  <a href="#moving-an-existing-host">Migration</a> ·
  <a href="#dedicated-host-setup">Dedicated host setup</a> ·
  <a href="LICENSE">MIT</a>
</p>

<p align="center" dir="ltr"><strong>English</strong> · <a href="README.es.md">Español</a> · <a href="README.zh-CN.md">简体中文</a> · <a href="README.ur-pk.md">اردو</a></p>

Eva works on a machine you control. Ask her to summarize a project, schedule a weekly report or tell you what happened on your NetBSD host overnight. The terminal, browser workspace, Desktop and messaging gateway can all use the same profile.

| Try asking Eva | How it works |
| --- | --- |
| “Where did we leave this project?” | Search earlier sessions and recall saved preferences. |
| “Send me the changes every Friday.” | [Schedule a job](apps/docs/content/en/user-guide/features/cron.md) and deliver its result to a chat. |
| “Did the dashboard recover?” | On NetBSD, inspect the [host journal](apps/docs/content/en/guides/netbsd-body.md), service status and recent alerts. |

Use **Ollama** with a local model for on-device inference or **OpenRouter** for hosted models. External tools and plugins can contact their own services. Choose `eva model` to review your provider.

## Eva Market

In the web workspace or Desktop, open **Eva Market → Plugins**. Search by title or by the original package key. Check the publisher, source, requested access and version before installing. For example, you can inspect two entries from the terminal without installing anything.

```sh
eva plugins search obsidian
eva plugins info git-review
```

The catalog ships with Eva. A community plugin installs from the author's repository at a specific commit. Existing packages keep their original IDs, manifest fields and version checks. Compatibility depends on each plugin's operating system, tools and service requirements. Read the [Eva Market guide](apps/docs/content/en/user-guide/features/plugin-catalog.md) for installation, updates and how to adapt a plugin.

## Eva updates and support

[Akita Labs Inc.](https://www.akitalabs.ca/) maintains Eva in Niagara Falls, Ontario, Canada. Our office is at 4551 Zimmerman Ave., Niagara Falls, Ontario L2E 3M5.

Eva checks for application updates only in [the Eva repository](https://github.com/AkitaLabsInc/eva). Run `eva update --check` to check your installation. The default source channel is `main`.

The optional graphical sandbox uses a local image. Build it from this checkout
before choosing the desktop sandbox.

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

## Moving an existing host

### Migrate from Hermes to Eva

For a Hermes Git installation, run the [migration script](scripts/migrate-from-hermes.sh)
as the account that runs Hermes. It downloads Eva from Akita Labs, shows the
checkout, data directory and services it found, and asks before making changes.
Use a maintenance window. Close chat clients and let active jobs finish first.

```sh
curl -fsSLo migrate-from-hermes.sh https://raw.githubusercontent.com/AkitaLabsInc/eva/main/scripts/migrate-from-hermes.sh
sh migrate-from-hermes.sh --dry-run
sh migrate-from-hermes.sh
```

Eva keeps the original checkout and makes a private data backup. Profiles,
credentials, memories and conversations stay in their existing directory.
There is no importer plugin to install. See the [migration guide](apps/docs/content/en/getting-started/migrate-from-hermes.md)
for prerequisites, custom paths, verification, moving to a new VM and rollback.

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

Existing command aliases and service names remain available for older scripts.
Use `eva debug share --local` to inspect a report locally.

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

The [import guide](apps/docs/content/en/user-guide/import-from-other-agents.md) covers supported formats and what an import can change. The importer is a separate extension. Check whether it is available in your installation before using those commands. Back up the target profile and preview any import first.

---

## Contributing

We welcome contributions! See the [Contributing Guide](apps/docs/content/en/developer-guide/contributing.md) for development setup, code style, and PR process.

Start with the [PM developer workflow](apps/docs/content/en/reference/package-management.md#developer-workflow)
for activation, daily use, dependency changes, and leaving the environment.
[Development Setup](CONTRIBUTING.md#development-setup) covers the separate test environment and verification commands.

---

## License and credits

Eva is distributed under the [MIT license](LICENSE). The license file preserves the original copyright and redistribution notices.
Eva builds on Hermes Agent by Nous Research. The Market preserves third-party
author and license credits. The Holographic plugin builds on the original
handoff from Nous Research, Neuron Steer implements its Contrastive Neuron
Attribution research (arXiv 2605.12290), and the unofficial Orbit theme
includes its logo artwork. Those contributions do not imply endorsement.

Use your own OAuth client credentials when distributing a build.
