---
title: "Hue Local Ops — Control Philips Hue lights locally via the bridge"
sidebar_label: "Hue Local Ops"
description: "Control Philips Hue lights locally via the bridge"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Hue Local Ops

Control Philips Hue lights locally via the bridge.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/research/hue-local-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `hue`, `philips-hue`, `lighting`, `smart-home`, `local-network`, `research` |
| Related skills | [`local-iot-ops`](../../bundled/research/research-local-iot-ops.md), [`home-security`](../../bundled/security/security-home-security.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Hue Local Ops

Direct LAN control of Philips Hue lights through the bridge's legacy v1 API via
the `hue-local` plugin. No cloud account, no cloud discovery, no telemetry.
The bridge host must be a private/local IPv4 address (`10/8`, `172.16/12`,
`192.168/16`, `127/8`, `169.254/16`) or a `.local`/`.localhost` hostname;
`hue_username` is a secret that is never printed.

## When to Use

- Turn Hue lights on/off, dim them, set a colour or a colour temperature.
- List the bridge's lights or rooms/zones (groups) with their current state.
- Set up or check the plugin configuration (`hue_status`), pair a new username
  with the physical link button, or verify the private-network policy.

Not for: Hue cloud accounts, remote control outside the LAN, discovery across
subnets, scenes, schedules, entertainment sync, firmware updates, or non-Hue
devices (use `local-iot-ops` for Tasmota/Shelly/WLED, Home Assistant/MQTT for
Matter/Zigbee/Tuya). Passwords and usernames stay out of chat.

## Pairing (link button) — one-time username

The v1 API authenticates with a username issued by the bridge after pressing
its physical link button. You need the bridge's LAN IP first (router lease
list, the Hue app's bridge info, or mDNS).

1. Ask the user to **press the physical link button** on top of the bridge and
   tell you when it's pressed (the window is ~30 seconds).
2. Immediately POST a device type to the bridge with Python (adjust the example
   RFC1918 address and host label):

```bash
python3 - <<'PY'
import json, urllib.request
req = urllib.request.Request(
    "http://192.168.1.23/api",
    data=json.dumps({"devicetype": "eva#host"}).encode(),
    headers={"Content-Type": "application/json"},
    method="POST",
)
print(urllib.request.urlopen(req, timeout=10).read().decode())
PY
```

3. Success prints `[{"success":{"username":"<40-hex>"}}]`. If you see
   `[{"error":{"type":101,"description":"link button not pressed"}}]`, ask the
   user to press the button again and retry once.
4. Save the username as the secret `HUE_LOCAL_HUE_USERNAME` in the profile
   `.env` (or `plugins.entries.hue-local.settings.hue_username`), never in chat
   or logs:

```bash
eva config set plugins.entries.hue-local.settings.hue_bridge_ip 192.168.1.23
# secret: stored in the profile .env through the credential route / UI, or add
# HUE_LOCAL_HUE_USERNAME=<username> to $HERMES_HOME/.env directly.
eva config set plugins.entries.hue-local.settings.request_timeout_seconds 10
eva config set plugins.entries.hue-local.settings.dry_run false
```

The username grants full bridge control; if it leaks, delete it from the
bridge whitelist and re-pair.

## Tools (`eva hue …`)

Toolset: `hue-local`. CLI: `eva hue status|lights|control|groups` (all accept
`--json`; errors print `✗ …` and exit 1).

- `hue_status` — no network. `bridge_configured`, `host_configured`,
  `bridge_ip`, `username_configured`, `username_source` (`settings`/`env`),
  `request_timeout_seconds`, `dry_run`, `guard`, `api`, `discovery`, and
  `config_error`/`note`. Never returns the username.
- `hue_lights` — `GET /api/<username>/lights` → `{bridge, count, lights}`;
  each light `{id, name, on, brightness_pct?, reachable, type?, model?}`.
  `brightness_pct` is `round(bri * 100 / 254)`.
- `hue_groups` — `GET /api/<username>/groups` → `{bridge, count, groups}`;
  each group `{id, name, lights?, on?, brightness_pct?}` (`on` from
  `state.any_on`, brightness from `state.bri` or `action.bri`).
- `hue_control` — `light_id` required; at least one of:
  - `on` (bool)
  - `brightness` 0–100 → `bri = round(pct * 254 / 100)` (0–254)
  - `rgb` `[r,g,b]` (0–255 each) → CIE `xy` via sRGB→linear→XYZ D65→xy
    (black falls back to D65 white `(0.3127, 0.3290)`)
  - `color_temp_kelvin` 2000–6535 → `ct = round(1e6 / K)` mireds (153–500)
  - optional `dry_run` (bool) overriding the setting for this call

  `rgb` and `color_temp_kelvin` are mutually exclusive. The tool PUTs only the
  fields you set to `/api/<username>/lights/<id>/state`, checks the
  `[{"success":…}]` / `[{"error":…}]` envelope, then re-reads the light.
  Result: `{ok, dry_run, sent, bridge, light_id, requested, applied, light,
  warning?}`. If the re-read fails, `ok` stays `true` with `light: null` and a
  `warning` — report that state was not confirmed.

Brightness alone does not turn an off light on; include `on: true` when you
mean to turn it on. A light id comes only from `hue_lights` — never guess.

## Safety

- **LAN-only guard, no override.** The host is accepted only from
  `hue_bridge_ip` as a private/local IPv4 literal or `.local`/`.localhost`
  name; public IPs, IPv6, URLs and `host:port` forms are rejected. Never try to
  work around a `config_error` or ask for a public relay.
- **Cloud discovery is never used.** `https://discovery.meethue.com/` is not
  called or trusted (it answered HTTP 200 with `[]` when checked 2027-01-02);
  always set the bridge IP explicitly from the user's LAN.
- **Explicit state changes only.** No hooks, polling, schedules or scenes.
  Call `hue_control` only when the user asked for a change; reads are safe.
- **Confirm physical actions first.** Lighting changes affect people, pets and
  sleep. Restate which light (name + id) and what you are about to do before
  switching lights that affect others; when unsure use `dry_run: true` (or the
  setting) to preview `{payload, requested}` without sending.
- **Never print or ask for the username in chat.** It lives in the profile
  `.env` (`HUE_LOCAL_HUE_USERNAME`) or plugin settings; results, errors and CLI
  output redact it, and error text never includes the request URL. If a user
  pastes a username, advise rotating it.
- **Errors are honest.** Bridge unreachable/timeout/auth/redirect/protocol
  failures return a ToolError with `{reason}` (or CLI exit 1). Report the
  actual returned state; never claim a light changed when `light` is null or
  the call failed.

## Verify

- `eva hue status --json` — configured yes/no, guard policy, timeout,
  `dry_run`, discovery note; no username.
- `eva hue lights --json` — light ids/names/state/brightness/reachability.
- `eva hue control 1 --on on --brightness 40 --dry-run --json` — preview.
- `eva hue control 1 --on on --brightness 40 --json` — real change; check
  `applied` and the re-read `light`.
- `eva hue control 1 --rgb 255,140,0 --json` / `--color-temp-kelvin 2700 --json`.
- `eva hue groups --json` — group ids/names/lights/on/brightness.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/hue-local/tests -q`.

Checked 2027-01-02: `developers.meethue.com` and `discovery.meethue.com` were
reachable, but no Hue bridge existed on this host — bridge behaviour rests on
published v1 API shapes and offline tests. If a bridge answers with an
unexpected shape, report the `protocol` error and the light id/firmware rather
than retrying blindly.
