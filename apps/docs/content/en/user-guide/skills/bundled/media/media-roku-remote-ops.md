---
title: "Roku Remote Ops — Control local Roku devices over ECP safely"
sidebar_label: "Roku Remote Ops"
description: "Control local Roku devices over ECP safely"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Roku Remote Ops

Control local Roku devices over ECP safely.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/media/roku-remote-ops` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `roku`, `remote`, `tv`, `ecp`, `local-network`, `media` |
| Related skills | [`tv-guide-ops`](../../bundled/media/media-tv-guide-ops.md), [`iptv-guide-ops`](../../bundled/media/media-iptv-guide-ops.md), [`local-iot-ops`](../../bundled/research/research-local-iot-ops.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Roku Remote Ops

Local-network control of Roku players and Roku TVs through the `roku-remote` plugin
(Roku External Control Protocol, ECP, HTTP on port 8060). Tools address Rokus only by
`device_id` from a configured registry; hosts must be private/local IPv4 addresses or
`.local`/`.localhost` names. No cloud account, no API key, no telemetry.

## When to Use

- Check which Rokus are configured, or whether they are reachable:
  `roku_status`, `roku_devices` (with `probe=true` for device-info).
- List installed apps on a Roku: `roku_apps`.
- Launch an app by id or name: "put Netflix on the living room TV" → `roku_launch`.
- Send remote keys: `roku_key` (navigation, playback, volume, `PowerOff`, channel).
- Send a legacy ECP search request: `roku_search` (best-effort; see caveats).
- Diagnose an unreachable Roku or a rejected keypress (`403`).

Not for: discovery/scanning, pairing, firmware updates, deep links, text entry
(`Lit_*`), `keydown`/`keyup`, `FindRemote`, TV input switching, powering a player on,
or anything not already in the `devices` registry. If a Roku is missing from
`roku_status`, ask the user to add it to the registry — never guess hosts or try
arbitrary IPs.

## Tools (toolset `roku-remote`, CLI `eva roku …`)

CLI: `eva roku status|devices|apps|launch|key|search` (all accept `--json`; errors
print `✗ …` and exit 1).

- `roku_status` — no arguments, no network. Device count/ids/names, timeout, default
  port, invalid-entry count, guard policy and ECP notes (Control by mobile apps,
  search sunset, allowed keys/search types). Never includes hosts.
- `roku_devices` — `probe` (bool, default false). Lists `{device_id, name, host,
  port, url}` per registry entry; `probe=true` fetches `GET /query/device-info` for
  each Roku. Each probe result is normalized device-info `{reachable: true,
  friendly_name, model_name, model_number, serial_number, software_version,
  software_build, power_mode, is_tv, network_type, vendor_name,
  supports_tv_power_control, supports_audio_volume_control}` or `{reachable: false,
  error}`; one failing device does not fail the list.
- `roku_apps` — `device_id`. Returns `{ok, device_id, name, count, apps: [{id, name,
  version, type}], skipped}` from `GET /query/apps`. Malformed entries are skipped.
- `roku_launch` — `device_id`, and either `app_id` (e.g. `"12"`, `"dev"`) or
  `app_name` (e.g. `"Netflix"`), not both. **State-changing.** By id it sends
  `POST /launch/{appId}`; by name it fetches `/query/apps`, matches case-insensitively
  (exact name), and launches the matched id. Unknown names return a ToolError with
  `suggestions` (similar installed apps) — use `roku_apps` to pick the right one.
  Result: `{ok, device_id, action: "launch", sent: true, state_changing: true,
  app_id, app_name}` (`app_name` null when launched by id). A 404 says the app id may
  not be installed.
- `roku_key` — `device_id`, `key` from the allowlist (case-insensitive, canonicalized):
  `Home`, `Rev`, `Fwd`, `Play`, `Select`, `Left`, `Right`, `Down`, `Up`, `Back`,
  `InstantReplay`, `Info`, `Backspace`, `Search`, `Enter`, `VolumeDown`, `VolumeUp`,
  `VolumeMute`, `PowerOff`, `ChannelUp`, `ChannelDown`. **State-changing.** Anything
  else (`Lit_*`, `PowerOn`, `FindRemote`, paths) → `invalid_key` ToolError listing
  allowed keys. Volume/mute/power/channel keys work on Roku TVs only. `PowerOff`
  returns a `note` because it turns the TV off.
- `roku_search` — `device_id`, `query`, `search_type` (`movie` default, `tv-show`,
  `person`, `channel`, `game`). **State-changing / legacy.** Sends
  `POST /search?title=…&type=…`. **Roku OS 12.0 removed the ECP search command**;
  newer devices return 404/410 → `unsupported` ToolError explaining the sunset. On
  success the result includes `note` with the same caveat — a 200 only means the
  request was accepted (the body is empty), not that results are on screen.

CLI argument notes: `eva roku launch DEVICE APP` treats `APP` as an app id when it is
numeric or `dev`, otherwise as an app name (case-insensitive). `eva roku search
DEVICE QUERY [--type …]` defaults to `movie`.

## Settings and Registry Example

`plugins.entries.roku-remote.settings`:

- `devices` (JSON array, default `[]`) — the only allowlist. Example with neutral
  RFC1918 addresses:

```json
[
  {"id": "living-room", "name": "Living Room TV", "host": "192.168.1.60", "port": 8060},
  {"id": "bedroom", "name": "Bedroom TV", "host": "192.168.1.61"}
]
```

- `id` required: letters/digits/`_`/`.`/`-`, starts alphanumeric, max 64. Tools
  accept only this id.
- `host` required: private/local IPv4 (`10/8`, `172.16/12`, `192.168/16`, `127/8`,
  `169.254/16`) or `localhost` / `*.localhost` / `*.local`. Public IPs, IPv6,
  arbitrary hostnames and URL-shaped hosts are rejected at parse time.
- `port` optional (default `8060`). `name` optional (defaults to id).
- `request_timeout_seconds` (default `10`, clamped 1–30).
- Invalid entries are skipped and shown in `roku_status` `config_errors`; a
  malformed `devices` value makes device tools return a `config` ToolError while
  `roku_status` still works.

**Prefer the Roku's IPv4 address.** Some Roku firmware validates the `Host` header
and answers HTTP 403 when it is a hostname instead of the device's IP. `.local` names
pass the guard but may be rejected by the device.

## ECP Enablement and LAN-Only Caveats

- **ECP is plain HTTP on port 8060, with no authentication.** Any device on the LAN
  can control the Roku; anyone who can reach port 8060 from the internet could too.
  Never expose or port-forward port 8060 to the internet, and keep the Roku on a
  trusted network.
- **"Control by mobile apps" (Roku OS 14.1+):** keypress commands require
  **Settings > System > Advanced system settings > Control by mobile apps** to be
  **Enabled** (often shown as Settings > System > Advanced > Control by mobile apps;
  some community reports describe the "Network access" option as Default/Permissive).
  If `/query/device-info` works but keypresses fail with HTTP 403, this setting is
  the first thing to check. Blocked commands are rejected with an HTTP error; the
  status can vary by device. `query/device-info`, `query/apps` and `launch` do not
  require that setting per the current docs.
- **Search sunset (Roku OS 12.0):** the ECP `search` command is documented as no
  longer available. `roku_search` still issues `POST /search?title=…&type=…` but
  expect 404/410 on current firmware; treat an `unsupported` ToolError as a normal
  firmware answer, not a bug in the registry.
- **POST for actions:** `launch`, `keypress` and `search` use POST with an empty
  body. A `GET` on launch returns 404. Action responses are normally empty (keypress
  may answer 202 Accepted); the plugin accepts any 2xx. Even a 200 for `roku_search`
  does not prove results appeared.
- **`query/apps`** is not in the current official ECP command table but is a
  long-standing real endpoint returning `<apps><app id="…" type="appl"
  version="…">Name</app>…</apps>`; missing/malformed entries are skipped.
- **Check device-info, not assumptions:** use `roku_devices` with `probe=true` to
  confirm reachability, friendly name, model, software version, `power_mode` and
  whether the device is a Roku TV (`is_tv`) before sending TV-only keys.

## Safety

- **Explicit state changes only.** No hooks, polling, schedules or automatic actions.
  Only call `roku_launch`, `roku_key` or `roku_search` when the user actually asked
  for a change; reads (`roku_status`, `roku_devices`, `roku_apps`) are safe.
- **Confirm disruptive actions first.** Before `PowerOff`, volume changes, channel
  changes, or launching an app over what someone is watching, confirm with the user
  and restate which device (`name`/`device_id`) and action. `PowerOff` turns the TV
  off; there is no universal ECP power-on. Never send a burst of keys "to see what
  happens".
- **Registry-only, private-network guard.** Tools accept only device ids; hosts come
  only from `devices` and must be private/local. Redirects are refused, response
  bodies capped at 256 KiB, timeout 1–30 s. If a host is rejected in `config_errors`,
  report it — do not work around the guard.
- **Don't put Roku hosts or device info on the public internet.** Device info
  includes serial numbers and network names; keep it in chat/notes, not public posts.
- **Errors are honest.** Failed actions return a ToolError with `{reason}` (`unreachable`,
  `timeout`, `blocked`, `not_found`, `unsupported`, `protocol`, `invalid_key`,
  `app_not_found`, `invalid_args`, `unknown_device`, …). A 200 from `roku_launch`,
  `roku_key` or `roku_search` means the Roku accepted the request; it does not prove
  the screen changed. If a call fails or is blocked, report it instead of claiming
  the TV changed.
- **No physical Roku verified in development.** Endpoints and caveats come from
  public Roku docs and device captures plus offline tests. If a device returns an
  unexpected shape (`protocol` error), report the device id and software version
  instead of retrying blindly.

## Verify

- `eva roku status --json` — configured count/ids/names, timeout, policy and ECP
  notes (no hosts).
- `eva roku devices --json` — registry rows; add `--probe` to read device-info per
  Roku (unreachable devices show `info.reachable: false` + `error`).
- `eva roku apps living-room --json` — installed apps with ids for `roku_launch`.
- `eva roku launch living-room Netflix --json` (or `eva roku launch living-room 12 --json`)
  — state-changing; confirm `ok` and `app_id` in the reply.
- `eva roku key living-room Home --json` — state-changing; `key` echoes the canonical
  allowlisted name. `eva roku key living-room PowerOff --json` only on explicit
  request.
- `eva roku search living-room "Star Wars" --type movie --json` — legacy; expect a
  sunset `note` on success or an `unsupported` error on Roku OS 12.0+.
- Offline tests: `cd /srv/eva-agent && timeout 300 uv run --with pytest --no-project python -m pytest /srv/eva-market/plugins/roku-remote/tests -q`.
