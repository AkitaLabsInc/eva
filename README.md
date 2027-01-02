<p align="center">
  <a href="assets/eva-logo.png"><img src="apps/desktop/public/eva.png" alt="Eva" width="160" height="160"></a>
</p>

<h1 align="center">Eva</h1>

<p align="center">
  <strong>A self-hosted AI agent that remembers your work and looks after the machine she runs on</strong>
</p>

<p align="center">
  <a href="https://akitalabsinc.github.io/eva/">Meet Eva</a> ·
  <a href="#quick-install">Setup</a> ·
  <a href="#evaos-on-netbsd">EvaOS</a> ·
  <a href="#eva-swarm">Eva Swarm</a> ·
  <a href="#hardware-from-akita-labs">Hardware</a> ·
  <a href="#eva-market">Eva Market</a> ·
  <a href="#moving-an-existing-host">Migration</a> ·
  <a href="#dedicated-host-setup">Dedicated host setup</a> ·
  <a href="LICENSE">MIT</a>
</p>

**Eva is Akita Labs’ independent fork of Hermes Agent.** Run her on Linux, FreeBSD, NetBSD or [Akita Labs Adamantium](https://github.com/AkitaLabsInc/Adamantium). Start a project in the terminal, review the changes in the browser and ask for a progress report from your phone. Your conversations, skills and scheduled work follow the same profile.

<p align="center">
  <img src="apps/docs/public/img/webapp/workspace-dark.png" alt="Eva workspace in the redesigned Webapp — navigation rail, agent card, chat and composer" width="920">
</p>

**Shaun Ollivierre, CEO of Akita Labs Inc., leads Eva’s product direction.** His priorities include keeping long-term memory on your own machine, coordinating work across hosts with [Eva Swarm](#eva-swarm) and giving [EvaOS](#evaos-on-netbsd) the ability to verify its own recovery.

## Why choose Eva?

If you already use Hermes, you can bring your history with you. Eva adds a workspace for managing your own hosts and a NetBSD edition that keeps watch between conversations.

| What matters to you | What Eva offers |
| --- | --- |
| Keep years of work | [Preview the migration](#migrate-from-hermes-to-eva) from a Hermes Git install. Eva backs up your data, keeps the old checkout and reuses your profiles, credentials and memories. |
| Run your own infrastructure | [EvaOS](#evaos-on-netbsd) records boots, tracks service workers and checks whether a recovery actually held. The journal stays on your machine. |
| Work across machines | Use the [web workspace or Desktop](apps/docs/content/en/user-guide/desktop.md) to talk to a remote gateway, inspect files and manage backups. |
| Track changing decisions | [Eva Echo](plugins/memory/memory-archive/README.md) keeps a local history of saved facts. Ask which launch date you agreed on last week, what replaced it and when. |
| Browse saved memories | Open [Memory](apps/docs/content/en/user-guide/features/memory-providers.md#browse-memory-in-the-webapp) in the Webapp or Desktop. Search Echo’s timeline, revisit a decision by date and follow Atlas backlinks on a 3D map. |

| Turn a chat into a reusable brief | Open the [Library map](apps/docs/content/en/user-guide/features/memory-providers.md#build-a-brief-in-library). Follow a file back to the chats that used it, collect sources and save your decision to Eva Echo. |
| Check your connections | In the redesigned Connections directory, filter by **Ready**, **Needs attention** or **Paused**. Search across an app’s name, description and server name, then open it to review its tools. |
| Trace a decision to its source | [Memory Atlas](apps/docs/content/en/user-guide/features/memory-providers.md#memory-atlas) connects project files with Eva Echo. Find the meeting notes behind a changed deadline and open the links in a local 3D map. |
| Share a task across hosts | [Eva Swarm](#eva-swarm) finds agents with the right skills, checks their health and saves progress so you can resume a plan. |
| Keep useful extensions | [Eva Market](#eva-market) recognises original plugin identifiers. Inspect a community plugin’s author, source and pinned revision before installing it. |
| Choose where requests go | Use **Ollama** for local inference or **OpenRouter** for hosted models. Eva checks for application updates only at [AkitaLabsInc/eva](https://github.com/AkitaLabsInc/eva). |

Use `eva model` to review the active provider. External tools, plugins and messaging services can contact their own services even with a local model.

## EvaOS on NetBSD

> **“Did anything break overnight, and how do we know it’s working again?”**

On Linux, FreeBSD, NetBSD and Adamantium, [`eva host`](apps/docs/content/en/reference/cli-commands.md#eva-host) shows busy processes, disk usage, available sensors, recent logs and recorded changes. The gateway samples about once a minute. Run `eva host monitor` to record a sample immediately.

**EvaOS** integrates Eva with stock NetBSD. Its boot service and scheduler keep a local journal even when the gateway is down. Start with the [USB installation guide](apps/docs/content/en/guides/evaos.md#install-from-a-usb-drive) for a new machine or [provision an existing NetBSD host over SSH](apps/docs/content/en/getting-started/installation.md#remote-vps-over-ssh).

On Linux, [build an EvaOS installer image](apps/docs/content/en/guides/evaos.md#build-an-evaos-image) with `just evaos-image ./EvaOS.img`. The USB boots the NetBSD installer and carries the Eva setup script pinned to your checkout’s commit. You can include the terminal UI, dashboard and browser desktop on the same drive.

For example, if the dashboard goes down at night, the monitor records the missing worker. With recovery enabled, it can start the service after a second observation. A later sample verifies the worker, and a separate check tests the local web endpoint. In the morning you can inspect the evidence.

```sh
eva host check               # Is the appliance ready, and what needs attention?
eva host history --limit 12  # What changed while I was away?
eva host watch --limit 20    # Follow ten seconds of CPU and memory readings
eva host review              # Read the daily service check and trend proposals
eva host selfcheck           # Refresh the note on current health and the last 24 hours
eva host maintain --json     # What has Eva learned? Is a repair waiting for verification?
```

The [EvaOS integration kit](apps/docs/content/en/guides/evaos.md) covers native `rc.d` services, kernel counters, hardware sensors, NPF, service recovery and crash analysis. A local worker measures CPU and memory twice a second. Every two minutes Eva checks services and records a broader sample. Each day she reviews the journal, log counts and up to seven completed days of measurements. These checks run without an open chat or a model call. Optional Inbox summaries use your configured provider.

Over time Eva learns this machine’s normal load, memory use and local web response times. Her history shows when checks ran late, how long they took and which repairs held. A gap in monitoring resets the evidence needed to start a missing service. If a worker comes back but its web endpoint stays down, Eva records a failed recovery and backs off.

Eva also watches for repeated login failures, an SSH login following several failures and differences between the running firewall and the saved rules.

With [EvaOS maintenance](apps/docs/content/en/guides/evaos.md#maintain-the-appliance), Eva can save her code revision and profile before a repair, reclaim unused package cache space, tighten the appliance firewall, update from Akita Labs and bring an idle gateway onto the new revision. Each task previews its effect before `--apply`. The journal records what happened.

The gateway starts automatically when NetBSD boots, before anyone signs in. EvaOS also includes [opt-in Tor browsing](apps/docs/content/en/guides/evaos.md#tor-on-netbsd). If the proxy fails, Chromium can connect directly and expose your normal public IP.

### Hardware from Akita Labs

[Akita Labs Inc.](https://www.akitalabs.ca/) offers Eva on a range of hardware, including **1U rackmount servers**. For help choosing a configuration, tell us which models you want to run locally, how many people will use the host and how much storage you need for projects, backups and crash recovery.

## Eva Swarm

Use [Eva Swarm over A2A](apps/docs/content/en/user-guide/messaging/a2a.md) when a job needs more than one machine. For example, a NetBSD host can report service health and a second agent can turn the results into a morning brief. Each agent keeps its own profile, tools and credentials.

After adding peers under `a2a_agents` in your profile’s `config.yaml`, inspect the group from the terminal.

```sh
eva a2a health    # This machine’s load, memory and role
eva a2a nodes     # Configured peers, advertised skills and availability
eva a2a board     # Saved plans and progress
```

Eva ranks matching peers by availability, health and latency. You can [save and resume a plan](apps/docs/content/en/user-guide/messaging/a2a.md#run-a-plan-from-the-terminal), try peers one at a time with `failover` or [require agreement before sharing a result](apps/docs/content/en/user-guide/messaging/a2a.md#check-a-result-before-sharing-it). Preview recipients with `--dry-run` and use `--until` to pause for review. If a step needs another pass, `--rerun` refreshes it and its downstream tasks.

## Project instructions and skills

Save project rules in [`EVA.md` or `.eva.md`](apps/docs/content/en/user-guide/features/context-files.md#eva-project-rules).
Keep shared workflows in [`.eva/skills/`](apps/docs/content/en/user-guide/features/skills.md#project-local-skills).
Review the repository before running `eva skills trust`. Existing Hermes rules and skills continue to work.
Use `eva config path` to check which profile is active.

## Eva Market

Eva starts with [built-in skills](apps/docs/content/en/reference/skills-catalog.md) for everyday work, including meeting notes, market briefs and code review. Browse the [optional catalog](apps/docs/content/en/reference/optional-skills-catalog.md) for specialist workflows. To add podcast production to the current profile, run

```sh
eva skills install official/media/podcast-studio
```

If you already use a skill that moved to the optional catalog, `eva update` keeps your copy and any edits.

In the web workspace or Desktop, open **Eva Market → Plugins**. Search by title or by the original package key. Check the publisher, source, requested access and version before installing. For example, inspect **Comms Digest** to see which chat exports and meeting notes it can combine into a local briefing.

```sh
eva plugins search obsidian
eva plugins info git-review
eva plugins info comms-digest
```

The catalog ships with Eva. A community plugin installs from the author's repository at a specific commit. Existing packages keep their original IDs, manifest fields and version checks. Compatibility depends on each plugin's operating system, tools and service requirements. Read the [Eva Market guide](apps/docs/content/en/user-guide/features/plugin-catalog.md) for installation, updates and how to adapt a plugin.

![Eva Market in the Webapp — Eva Native Apps, first-party plugins and the developer card](apps/docs/public/img/webapp/market-dark.png)

## Eva updates and support

[Akita Labs Inc.](https://www.akitalabs.ca/) maintains Eva in Niagara Falls, Ontario, Canada. Our office is at 4551 Zimmerman Ave., Niagara Falls, Ontario L2E 3M5.

Eva checks for application updates only in [the Eva repository](https://github.com/AkitaLabsInc/eva). Run `eva update --check` to check your installation. The default source channel is `main`.

The optional graphical sandbox uses a local image. Build it from this checkout
before choosing the desktop sandbox.

```sh
docker build -f docker/sandbox-desktop.Dockerfile -t localhost/eva-sandbox:desktop .
```

<details>
<summary><strong>Recent improvements to voice, remote sessions and backups</strong></summary>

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

</details>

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

Use `eva` for new commands. The `hermes` launcher and the `hermes_*.py` module
names keep older scripts, updaters and plugins working. Eva accepts `EVA_HOME`
and honors an existing `HERMES_HOME` first. Keep using the same profile directory
when switching commands.

For Python code in this checkout, start with `from eva import get_eva_home`.
The [Eva runtime imports](apps/docs/content/en/developer-guide/architecture.md#eva-runtime-imports)
share the same profile, logging and storage as existing callers. Run the CLI
from the activated checkout with `python -m eva`.

## Quick Install

| Where will Eva run? | Start here |
| --- | --- |
| This computer | [Install the CLI](#eva-cli) or follow the [BSD and Adamantium instructions](#freebsd-and-netbsd). |
| A remote Linux, FreeBSD or NetBSD server | [Preview the SSH installer](apps/docs/content/en/getting-started/installation.md#remote-vps-over-ssh) from your workstation. It sets up a dedicated profile and gateway service by default. |
| A new EvaOS appliance | [Prepare a NetBSD USB installer](apps/docs/content/en/guides/evaos.md#install-from-a-usb-drive), then [provision EvaOS](apps/docs/content/en/guides/evaos.md#provision-an-installed-netbsd-host) on the installed system. |
| A machine already running Hermes | [Preview migration](#migrate-from-hermes-to-eva) before installing. |

### Eva CLI

On Linux, macOS or WSL2, install Git, Bash and curl. For a fresh checkout, run

```sh
git clone https://github.com/AkitaLabsInc/eva.git
cd eva
```

From the root of a new or existing checkout, install the current branch in place.

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
export PATH="$HOME/.local/bin:$PATH"
eva --version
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
Eva supports [Adamantium](https://github.com/AkitaLabsInc/Adamantium) Workstation and Core. Follow the [Adamantium installation steps](apps/docs/content/en/getting-started/installation.md#adamantium) to get the build tools through `adam apps install`. Hosts with an [edition marker](https://github.com/AkitaLabsInc/Adamantium/blob/main/tools/adamantium/NAMING.md) identify their edition in `eva host --json`. Swarm tasks can select them with either `adamantium` or `freebsd`.

For the [EvaOS integration kit](apps/docs/content/en/guides/evaos.md), select the dedicated profile on a prepared NetBSD appliance. Preview the service, schedule and crash archive before applying any changes.

```sh
eva host setup
eva host setup --apply
eva host check
```

Setup keeps the existing monitoring policy. Fresh installs start with local observation. Use `eva host setup --policy heal` to preview service recovery, or `--policy both` to include model-backed Inbox summaries. Add `--apply` to confirm the chosen policy.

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
| `eva webapp` | Webapp — the redesigned browser workspace (recommended) |
| `eva desktop` | Desktop workspace |
| `eva dashboard` | Legacy web dashboard (deprecated; use `eva webapp`) |
| `eva model` | Provider and model selection |
| `eva tools` | Tool configuration |
| `eva gateway setup` | Messaging connections |
| `eva host` | Live vitals, recent logs and host changes |
| `eva a2a status` | Eva Swarm peers and saved plans |
| `eva doctor` | Installation and configuration checks |

## Dedicated host setup

Use a private profile on a machine you administer. Run **one** of these commands under the account that will operate Eva.

```sh
eva setup --standalone                  # OpenRouter, requires OPENROUTER_API_KEY for chat
eva setup --standalone ollama           # Selects the only model installed locally
eva setup --standalone ollama --model mymodel:7b  # Use your installed tag
```

This configures local execution and automatic command approval for local single queries and scheduled jobs. Commands inherit the service account's operating system permissions. A root-owned service can change the entire machine. Read the [host administration guide](apps/docs/content/en/getting-started/installation.md#administer-a-linux-freebsd-or-netbsd-host) before enabling boot startup.

The CLI, TUI, Webapp and Desktop use **Platinum** by default. It pairs a black background and silver borders with platinum text and baby-blue controls. Use Appearance to switch themes. Saved Plasma Red selections fall back to Platinum.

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
| [EvaOS integration kit](apps/docs/content/en/guides/evaos.md) | NetBSD appliance setup, hardware, readiness and rollback |
| [Eva Swarm](apps/docs/content/en/user-guide/messaging/a2a.md) | Peer setup, health, identity, voting and resumable plans |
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
