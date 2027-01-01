---
title: "Unifi Network — Use when checking a UniFi Network console, read-only"
sidebar_label: "Unifi Network"
description: "Use when checking a UniFi Network console, read-only"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Unifi Network

Use when checking a UniFi Network console, read-only.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/unifi-network` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `network`, `unifi`, `ubiquiti`, `lan`, `devices`, `clients`, `vlan`, `read-only` |
| Related skills | [`host-awareness`](../../bundled/devops/devops-host-awareness.md), [`vpn`](../../bundled/devops/devops-vpn.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# UniFi Network Skill

The `unifi-network` plugin gives Eva read-only visibility into a local UniFi Network console through the official **Integration API** (`https://<console>/proxy/network/integration/v1`, `X-API-KEY` header). Tools (toolset `unifi`): `unifi_sites`, `unifi_devices`, `unifi_clients`, `unifi_networks`, `unifi_client_lookup`; CLI: `eva unifi sites|devices|clients|networks|lookup`. It never restarts, blocks, authorizes or reconfigures anything — the classic cookie/CSRF API and all write/action endpoints are out of scope.

## When to Use

- The operator asks what UniFi hardware is on a site, whether an AP/switch/gateway is online, or what firmware it runs.
- They ask who is connected to Wi-Fi or wired, what IP/MAC a device has, or which uplink device a client uses.
- They ask which VLANs/networks exist, or whether a guest client is authorized.
- Troubleshooting "this device can't get on the network": confirm whether the client is actually connected and through which device before touching anything.
- They ask to find one client by name, IP, MAC address or client UUID.

## Prerequisites

- The `unifi-network` plugin is installed and enabled (`eva plugins list --plain --no-bundle` shows it; `eva unifi --help` answers).
- `unifi_host` is set to the local console address (`eva config set --force plugins.entries.unifi-network.settings.unifi_host 192.168.1.1`). Bare host, `host:port` and `https://...` all work; plain `http://` is refused.
- The local API key is saved as `UNIFI_API_KEY` in the profile `.env` (declared `optional_env`; create it in the UniFi console under Integrations → API Keys; `.env` path: `eva config env-path`). Never ask the operator to paste a key into chat.
- For a LAN console, Eva needs `security.allow_private_urls true` in the profile. A refusal error names this setting.
- `verify_tls` defaults to `true`. UniFi OS consoles often use a self-signed certificate; that surfaces as a TLS error with instructions, not a silent bypass. Only set `verify_tls false` if the operator explicitly accepts that certificate checks are disabled — every result then carries a warning. Disclose that warning when you report results.
- If the console has more than one site, commands need `--site` (name, internalReference like `default`, or site UUID); with one site it is automatic.

## How to Run

Tools (model-facing; `site` is optional when the console has one site):

| Tool | Arguments | Use |
|---|---|---|
| `unifi_sites` | — | List sites: `id`, `internalReference`, `name` |
| `unifi_devices` | `site?` | Adopted gateways/switches/APs: `state`, `online`, `model`, `ipAddress`, `macAddress`, `firmwareVersion`, `features`, `interfaces` |
| `unifi_clients` | `site?` | Currently connected clients: `type` (WIRED/WIRELESS/VPN/TELEPORT), `ipAddress`, `macAddress`, `connectedAt`, `uplinkDeviceId`, `access` |
| `unifi_networks` | `site?` | Networks/VLANs: `vlanId`, `management` (GATEWAY/SWITCH/UNMANAGED), `enabled`, `metadata.origin`; `deviceId` for switch-managed |
| `unifi_client_lookup` | `query`, `site?` | Find one connected client by name substring, IP, MAC (any case/separator), or UUID; returns detail plus `matchedBy` and `detailUnavailable` |

CLI equivalents:

```bash
eva unifi sites
eva unifi devices --site default
eva unifi clients --site default --json
eva unifi networks --site default
eva unifi lookup "living room tv" --site default
eva unifi lookup aa:bb:cc:dd:ee:01 --site default --json
```

All CLI commands accept `--json`. `eva unifi lookup` exits 1 on no match; other errors print `✗ <message>` and exit 1.

## Procedure

1. Start with `eva unifi sites` (or `unifi_sites`) to confirm connectivity, auth and the site identifier. If this fails, fix config/network/TLS before running other queries — details are in the error message (`config`, `auth`, `refused`, `tls`, `network`, `not_found`, ...).
2. Run the narrowest query for the question: `unifi_devices` for hardware health/firmware, `unifi_clients` for who is online, `unifi_networks` for VLAN layout.
3. For a specific client, use `unifi_client_lookup` with the name fragment, IP, MAC or id. Prefer a site when known; without `site` it searches every site. If `truncated` is true, narrow the query or pass `site`.
4. Read the fields as a snapshot: device `state` is the API enum (`ONLINE`, `OFFLINE`, `UPDATING`, `GETTING_READY`, `ISOLATED`, ...); `online` is derived from `state == "ONLINE"`. Clients are **currently connected only** — absence does not prove a device is broken or never connected.
5. If a lookup match has `detailUnavailable: true`, the client disconnected between the list and detail request; report the list fields and the warning rather than pretending details were fetched.
6. Report site name, counts and the relevant fields. Mention any `warnings` (especially the `verify_tls=false` notice). Do not claim anything was changed: this plugin is read-only.

## Pitfalls

- **Self-signed TLS:** do not flip `verify_tls false` on your own initiative. Explain that the console certificate is not trusted; if the operator accepts the risk, set it explicitly and repeat the warning in your answer. Prefer trusting the certificate on the host when practical.
- **`security.allow_private_urls`:** a LAN console is a private address; without the profile opt-in every request is refused (`reason: refused`). Point the operator at the setting named in the error.
- **401/403:** the `UNIFI_API_KEY` is missing, expired, revoked, or lacks permission. Guide the operator to create a new local API key; never echo the key or read `.env` aloud.
- **404:** `unifi_host` is wrong or the console does not expose the Integration API at that address; confirm the console runs UniFi Network and the Integration API is enabled. A 404 from lookup details can also just mean the client disconnected.
- **Multiple sites:** "pass site=" errors list the available sites. Do not guess which site the operator meant.
- **Pagination:** all list pages are followed automatically (bounded at 100 pages; a repeated page or oversized response errors as `bad_response`). `count`/`totalCount` come from the console; don't report a partial list as complete.
- **Not historical, not a security verdict:** `unifi_clients` is the live connected list; `access.authorized`/guest type is a point-in-time API field, not proof of network security.
- **Out of scope:** restarting devices, power-cycling ports, blocking/authorizing clients, editing networks or vouchers, and anything through the classic `/api/login` cookie API. If asked, say the plugin is read-only and the change belongs in the UniFi console UI (or a separate deliberate tool).
- **Unofficial:** this plugin is not affiliated with Ubiquiti; do not present it as an official Ubiquiti integration.

## Verification

After configuring or troubleshooting, verify with `eva unifi sites --json` (exit 0, `sites` non-empty, `warnings: []` unless `verify_tls` is false) and re-run the specific query. For a client lookup, confirm `matchedBy` and `siteId` match what the operator described, and check `truncated` before summarizing matches.
