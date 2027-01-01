---
title: "Tailscale — Operate this host's Tailscale tailnet link"
sidebar_label: "Tailscale"
description: "Operate this host's Tailscale tailnet link"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Tailscale

Operate this host's Tailscale tailnet link.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/tailscale` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `host`, `vpn`, `tailscale`, `tailnet`, `networking`, `serve`, `taildrop` |
| Related skills | [`vpn`](../../bundled/devops/devops-vpn.md), [`host-awareness`](../../bundled/devops/devops-host-awareness.md), [`host-administration`](../../bundled/devops/devops-host-administration.md), [`self-healing`](../../bundled/devops/devops-self-healing.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Tailscale Skill

The `tailscale` plugin drives the official `tailscale` CLI: tailnet status, device inventory,
Tailscale-layer ping, Serve handlers, connect/disconnect, exit-node selection and Taildrop file
send. It is a thin wrapper — tailscaled owns the configuration, and the plugin reads state back
from `tailscale status --json` after every change.

## When to Use

- Before exposing a service to the tailnet or diagnosing an unreachable peer, to confirm
  backend state, this host's IPs and device presence.
- When the operator asks to bring the tailnet link up/down, rename the node, advertise routes
  or tags, or run a Tailscale Serve handler.
- When checking whether a peer path is direct or relayed (DERP) and what latency it has.
- When routing this host's internet traffic through an exit node, or sending a file to a
  tailnet device over Taildrop.
- Not for WireGuard configs or installing the VPN stack — that is `eva vpn` and the `vpn` skill.

## Prerequisites

- The plugin `tailscale` enabled (`eva plugins enable tailscale`; install from the Eva Market
  with `eva plugins install tailscale --enable` if the command is unknown). Tools are hidden
  when no `tailscale` binary is installed — install the host package (`pkgin install tailscale`
  on NetBSD, `pkg install tailscale` on FreeBSD) and make sure `tailscaled` is running.
- Root or passwordless `sudo -n`: the plugin prefixes commands with `sudo -n` when Eva is not
  root and reports a clear error when neither is available.
- Non-interactive login needs the optional secret `EVA_TAILSCALE_AUTHKEY` (legacy
  `TAILSCALE_AUTHKEY` / `TS_AUTHKEY` env also read). Never paste keys into chat or argv; the
  plugin passes them to `tailscale up` through a `0600` temp file deleted immediately.

## How to Run

```bash
eva tailscale status                         # backend state, host, IPs, exit node, peer counts
eva tailscale devices --online --json        # device inventory (also --tag, --no-self, --query)
eva tailscale ping nas                       # direct vs DERP route, latency
eva tailscale serve 3000                     # expose 127.0.0.1:3000 to the tailnet (background)
eva tailscale serve status | reset
eva tailscale up --accept-routes --hostname eva-node
eva tailscale down
eva tailscale exit-node list
eva tailscale exit-node use nyc-exit --allow-lan-access
eva tailscale exit-node clear
eva tailscale send /tmp/report.pdf nas       # Taildrop file send
```

Every command supports `--json`; `eva tailscale status` exits `1` when tailscale is missing or
the daemon is unreachable. Tools mirror the CLI plus `tailscale_exit_node` and `tailscale_send`:
`tailscale_status`, `tailscale_devices`, `tailscale_ping`, `tailscale_serve`, `tailscale_up`,
`tailscale_down`, `tailscale_exit_node`, `tailscale_send` (toolset `tailscale`).

Settings live at `plugins.entries.tailscale.settings.*` (`hostname`, `accept_routes`,
`exit_node`, `exit_node_allow_lan_access`, `advertise_exit_node`, `advertise_routes`,
`advertise_tags`, `ssh`, `shields_up`, `up_timeout_seconds`, `ping_count`,
`ping_timeout_seconds`, `socket_path`). Prefer them over long flag lists, and remember
`up` reads them as its defaults.

## Quick Reference

| Action | Effect | Reversible with |
| --- | --- | --- |
| `eva tailscale status` | Read-only state summary; never changes anything. | — |
| `eva tailscale devices` | Read-only device list from status JSON. | — |
| `eva tailscale ping TARGET` | Read-only Tailscale-layer ping; reports direct/relayed + ms. | — |
| `eva tailscale serve TARGET` | Publishes a local target to the **tailnet only** in the background. | `eva tailscale serve reset` |
| `eva tailscale up` | Connects this host (`tailscale up`); may start tailscaled first. | `eva tailscale down` |
| `eva tailscale down` | Disconnects this host from the tailnet. | `eva tailscale up` |
| `eva tailscale exit-node use NODE` | Routes this host's internet traffic through NODE. | `eva tailscale exit-node clear` |
| `eva tailscale send PATH DEVICE` | Sends one local file to DEVICE via Taildrop. | Receiver deletes the file; not recallable |

## Procedure

1. **Look first.** Run `eva tailscale status` and read `backend_state` (`Running` is
   connected; `NeedsLogin` carries a login URL; `Stopped` means `up` is needed) plus `error`
   when the daemon is down.
2. **Match intent to action.** A stopped backend because of an earlier `down` is not an
   invitation to reconnect — confirm with the operator unless standing intent says so.
3. **Check the target before reaching.** `eva tailscale devices --query NAME` confirms a peer
   exists and its exact hostname/IP; `eva tailscale ping NAME` proves reachability and says
   whether traffic goes direct or via DERP.
4. **For Serve**, confirm the local service is listening on the target port first, then
   `eva tailscale serve <port>`; note it is tailnet-only (Funnel is not offered) and that
   `--bg --yes` is passed so it does not block. `eva tailscale serve status` verifies and
   `eva tailscale serve reset` removes all handlers.
5. **For `up`**, pass only the flags you intend: `--hostname`, `--accept-routes`,
   `--exit-node`, `--advertise-exit-node`, `--advertise-routes`, `--advertise-tags`, `--ssh`,
   `--shields-up`, `--reset`, `--timeout`. If tailscale refuses with "requires mentioning all
   non-default flags", either supply the missing non-default values or use `--reset`
   deliberately (it resets unspecified settings to defaults).
6. **For exit nodes**, `eva tailscale exit-node list` shows the candidates and the current
   selection; `use`/`clear` change it via `tailscale set` and the plugin reads status back into
   `verified`. Warn the operator: all of this host's internet traffic changes egress path.
7. **For Taildrop**, check the peer is online and accepts files, then
   `eva tailscale send PATH DEVICE`. Sending copies the file's bytes to the peer
   irreversibly; confirm the path and device before sending anything sensitive.
8. **Read back after changes.** Every mutating action returns read-back state
   (`backend_state`, `online`, `current`, `verified`); report any `status_error` or
   `verified: false` instead of claiming success.

## Pitfalls

- `tailscale up` with any setting flag must mention **all** non-default settings or tailscale
  errors out; the plugin passes your flags through untouched and does not silently `--reset`.
- `tailscaled` not running looks like a connection error (`Failed to connect to local
  Tailscale daemon`). `up` tries to start it (`systemctl`/`service tailscaled start`); other
  commands do not — start it first or run `up`.
- `serve` exposes a local service to every device in the tailnet; it is not the public
  internet, and this plugin never enables Funnel. Reset when finished if it was temporary.
- `exit-node use` changes the host's egress route (and can hide the host's real IP); `clear`
  restores direct routing. `allow_lan_access` keeps local LAN reachable while tunnelled.
- `send` requires Taildrop on the receiver; a "Taildrop is not enabled" error is a receiver
  setting, not a path problem. Only regular files are sent by this plugin; directories are
  refused.
- Auth keys are secrets: never pass one as a CLI argument, and never echo what is in
  `EVA_TAILSCALE_AUTHKEY`. The plugin scrubs it from errors and deletes its temp file.
- On multi-profile tailscaled setups, set `socket_path` so the plugin targets the right
  daemon (`--socket=...` must precede the subcommand; the plugin does that for you).
- `eva tailscale status` returns exit status 1 when the daemon is down or the binary is
  missing, even though it prints a useful summary — check the status code in scripts.

## Verification

After any change: `eva tailscale status --json` (or the `tailscale_status` tool) and confirm
`backend_state`, `online`, `hostname`, `ips` and `exit_node` match the intent; for Serve, run
`eva tailscale serve status --json`; for exit-node changes, confirm `current` and `verified`;
for ping, confirm `ok: true` with the expected `direct` route. Re-run the operator's original
connectivity check (or ask them to) before declaring success.
