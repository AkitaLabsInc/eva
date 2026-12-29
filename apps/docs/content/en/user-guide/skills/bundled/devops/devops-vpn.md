---
title: "Vpn — Own WireGuard and Tailscale links on this host"
sidebar_label: "Vpn"
description: "Own WireGuard and Tailscale links on this host"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Vpn

Own WireGuard and Tailscale links on this host.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/vpn` |
| Version | `1.0.0` |
| Author | sh4un (@sh4un-dot-com) + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd |
| Tags | `host`, `vpn`, `wireguard`, `tailscale`, `networking`, `security` |
| Related skills | [`host-awareness`](../../bundled/devops/devops-host-awareness.md), [`host-administration`](../../bundled/devops/devops-host-administration.md), [`self-healing`](../../bundled/devops/devops-self-healing.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# VPN Skill

`eva vpn` lets Eva inspect, install, start and stop this host's WireGuard and Tailscale links as part of the machine's body. It reports status read-only, runs privileged changes only with root or passwordless sudo, and never prints private or auth keys.

## When to Use

- Before exposing a service or diagnosing unreachable peers, to confirm tunnel and Tailscale state.
- When the operator asks to install, enable, raise or tear down WireGuard or Tailscale.
- During host setup when multiple isolated networks or remote operator access are needed.
- When the network path feels wrong and you need evidence whether the host VPN link is the cause.

## Prerequisites

- `terminal` on the local backend. Remote terminal backends are not this host.
- Root or passwordless `sudo` for `install`, `up` and `down` on POSIX hosts.
- WireGuard needs a config file (default `/etc/wireguard/<interface>.conf`) with private keys kept at mode `0600`.
- Tailscale authentication uses `TAILSCALE_AUTHKEY` or `TS_AUTHKEY` from the environment; do not place keys in command arguments, chat or config files tracked by others.
- On NetBSD, `pkgin` provides `wireguard-tools`, `wireguard-go` and `tailscale`. When no package is available, Eva can build the Go modules at `@latest` if the Go toolchain is installed.

## How to Run

Inspect both providers and configured intent:

```bash
eva vpn status --json
```

Install the latest available tooling (package manager first, Go module build as fallback):

```bash
eva vpn install
```

Raise, lower or inspect one provider. Preview the exact commands first when the change is risky:

```bash
eva vpn up wireguard --dry-run
eva vpn up tailscale --hostname eva-node --accept-routes
eva vpn down all
```

Configuration lives under `vpn.*` in `config.yaml`: `vpn.install_on_setup`, `vpn.wireguard.enabled`, `vpn.wireguard.interface`, `vpn.wireguard.config`, `vpn.wireguard.auto_start`, `vpn.tailscale.enabled`, `vpn.tailscale.hostname`, `vpn.tailscale.accept_routes`, and `vpn.tailscale.auto_start`.

## Quick Reference

| Action | Effect | Reversible with |
| --- | --- | --- |
| `eva vpn status` | Read-only tool, interface, backend, IP and version summary. | Nothing changes. |
| `eva vpn install` | Installs or builds WireGuard/Tailscale tooling. | Remove packages or binaries with the host package manager. |
| `eva vpn up wireguard` | Raises the configured interface using `wg-quick` or native interface setup. | `eva vpn down wireguard`. |
| `eva vpn up tailscale` | Ensures `tailscaled` is running and calls `tailscale up`. | `eva vpn down tailscale`. |
| `eva vpn down` | Tears down the selected provider. | `eva vpn up`. |

`--dry-run` prints the commands without executing them. `--json` is available on `status` and all mutating actions for scripts.

## Procedure

1. Run `eva vpn status` and read the installed tools, interfaces and backend state before changing anything.
2. Check the request against host intent: a disabled `vpn.wireguard.enabled` or `vpn.tailscale.enabled` is not permission to enable a tunnel. Confirm with the operator when intent is unclear.
3. Use `--dry-run` for any first-time or privileged change and inspect the exact argv list. Refuse config paths outside expected locations or interfaces that fail validation.
4. Install tooling with `eva vpn install`. If the package manager fails, check its sanitized error and whether the Go fallback succeeded before retrying.
5. Bring up WireGuard with `eva vpn up wireguard --interface <name> --config <path>`. Verify the interface appears in `eva vpn status`.
6. Bring up Tailscale with `eva vpn up tailscale`; supply an auth key only through the environment. If login is required, report the sanitized state rather than pasting credentials.
7. After any change, re-run `eva vpn status` and the relevant network check, then record what changed for the operator.

## Pitfalls

- `wg-quick` and `tailscale up` need elevated rights; without root or passwordless sudo Eva reports that instead of prompting for a password in a non-interactive job.
- `tailscale up` may need an auth key or interactive login and can time out; a timeout is not proof of failure until status is checked.
- A WireGuard config readable by group or others leaks private keys; Eva warns but you must still ask the operator to fix permissions.
- Installing packages updates host-wide tooling. Do not bypass the package manager or replace system binaries with unverified downloads.
- `/etc/wireguard/*.conf` and environment auth keys are secrets: never include them in logs, chat messages, screenshots or commits.
- On hosts where `wg-quick` is absent, native setup uses `ifconfig`/`ip` and `wg setconf`; validate that the config has `[Interface]` and at least one address before retrying.

## Verification

Run `eva vpn status --json` after every action. For WireGuard, confirm the interface is listed and its config exists; for Tailscale, confirm `backend_state` is `Running` or the expected login/stopped state, `online` reflects reality, and the reported hostname/IPs match intent. Re-run the original connectivity check (or ask the operator to) before declaring success.
