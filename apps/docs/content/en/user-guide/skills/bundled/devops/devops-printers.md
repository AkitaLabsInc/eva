---
title: "Printers — Control 3D printers via OctoPrint and Moonraker"
sidebar_label: "Printers"
description: "Control 3D printers via OctoPrint and Moonraker"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Printers

Control 3D printers via OctoPrint and Moonraker.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/printers` |
| Version | `1.0.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd, adamantium |
| Tags | `printers`, `3d-printing`, `octoprint`, `moonraker`, `klipper`, `hardware` |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Printers Skill

`eva printers` and the `printers` toolset control 3D printers over the network with two
dialects: OctoPrint REST (OctoPi, a LAN URL, or an OctoEverywhere shared-connection URL as
the base URL) and Moonraker/Klipper. Printers are configured as a JSON list (`name`, `kind`,
`url`, `api_key`, `verify_tls`) in `printers.json` under the plugin data directory, or in the
`printers` plugin setting, which overrides the file when non-empty. API keys are never
printed by the tools or CLI.

## When to Use

- Checking whether a print is running, paused, finished or in error, and its temperatures.
- Listing files stored on a printer and starting one the user named.
- Pausing, resuming or cancelling a print at the user's request.
- Setting hotend/bed target temperatures or sending a specific G-code command the user asked
  for (homing, diagnostics, a macro).

## Prerequisites

- The first-party `printers` plugin enabled for this profile, and the `printers` toolset
  enabled (both are on by default after `eva plugins install printers --enable`).
- At least one configured printer, shown by `eva printers list`. Add one with
  `printf '%s' "$KEY" | eva printers add NAME --kind octoprint|moonraker --url URL --api-key-stdin`
  or write `printers.json` in the plugin data directory.
- For an OctoPrint printer: its API key (`X-Api-Key`). For OctoEverywhere remote access, use
  the shared-connection URL (`https://<unique_id>.octoeverywhere.com`) as `--url`; the plugin
  calls the normal OctoPrint REST paths through it.
- For Moonraker: `api_key` is optional; leave it empty for a `trusted_clients` LAN Moonraker.
- For a LAN printer: Eva's network policy blocks private addresses by default. Run
  `eva config set security.allow_private_urls true` once. A public OctoEverywhere URL needs
  no exception.
- `verify_tls` defaults to true. Setting it false on an `https` printer is an explicit opt-out
  of certificate verification (the plugin then uses a direct stdlib HTTPS request after the
  fetch-policy check); only do that for a printer on your own network.

## How to Run

```bash
eva printers list
eva printers status
eva printers files
printf '%s' "$OCTOPRINT_KEY" | eva printers add mk3 --kind octoprint --url https://abc123.octoeverywhere.com --api-key-stdin
eva printers add voron --kind moonraker --url http://192.168.1.50:7125
eva printers start 3DBenchy.gcode
eva printers preheat --hotend 215 --bed 60
eva printers pause
eva printers resume
eva printers cancel
eva printers gcode "G28 X Y"
```

Add `--printer NAME` whenever more than one printer is configured (omitting it is an error
that lists the names). Every action accepts `--json`; use it for parsing or automation.
`--location` on `files`/`start` is OctoPrint's storage location (`local` by default, or
`sdcard`) and is ignored for Moonraker. `eva printers remove NAME` edits `printers.json` and
is refused while the `printers` plugin setting is overriding the file.

The same actions are available as tools: `printers_list`, `printer_status`, `printer_files`,
`printer_start`, `printer_pause`, `printer_resume`, `printer_cancel`, `printer_preheat`,
`printer_gcode`.

## Quick Reference

| Action | Command | Notes |
| --- | --- | --- |
| List configured printers | `eva printers list` | No network. Shows `api_key_set`, never the key. |
| Status | `eva printers status [--printer NAME]` | State, job file/progress/elapsed time, hotend/bed temperatures. |
| Files | `eva printers files [--location local]` | Sorted paths; use the `path` value for `start`. |
| Start | `eva printers start FILE` | Begins a physical print; confirm the file and printer first. |
| Pause / resume / cancel | `eva printers pause\|resume\|cancel` | Cancelling cannot be undone from Eva. |
| Preheat | `eva printers preheat --hotend C --bed C` | Non-blocking target temperatures; 0 turns a heater off. Hotend 0-350, bed 0-150. |
| G-code | `eva printers gcode CODE` | Raw lines, max 100 lines / 8192 chars; moves axes and changes heaters. |
| Add / remove | `eva printers add ...` / `eva printers remove NAME` | Writes `printers.json` mode 0600; add replaces a same-name printer. |

## Procedure

1. Run `eva printers list` (or `printers_list`) to confirm the printer name and `kind`. Do not
   guess a name when several printers exist.
2. Read `eva printers status --printer NAME` before acting. Know whether it is idle, printing,
   paused, complete or in error, and check the current job file.
3. For `start` or `cancel`, make sure the user asked for that file on that printer; starting
   the wrong file or cancelling a long print is disruptive and usually physical. List files
   with `eva printers files` and pass an exact `path` from the result.
4. Prefer `pause`/`resume` for temporary stops. After pause, re-check status if the outcome
   matters; the printer may finish the current move before reporting paused.
5. Preheat sets targets only. Use `--hotend`/`--bed` (at least one), then poll
   `eva printers status` to see actual temperatures; do not report the printer as "at
   temperature" from the preheat response alone.
6. Send G-code only for commands the user asked for. Keep snippets small; for a long macro or
   file, suggest running it from the printer's own UI instead.
7. After any action, re-run `eva printers status` to confirm the resulting state. A successful
   request means the printer accepted the command, not that the print is proceeding correctly.

## Pitfalls

- **OctoPrint idle/closed returns 409 for temperatures.** `GET /api/printer` answers 409 when
  the printer is not operational; `printer_status` still returns the job state and puts the
  reason in `notes` with null temperatures. That is normal, not a failed status call.
- **Moonraker Klipper shutdown.** `/printer/info` can say `klippy_state: "shutdown"` while the
  Moonraker server itself is `"ready"`. The plugin maps it to `error` and reports the warning
  as `state_detail`; do not try to start a print until Klipper is ready again.
- **Remaining time on Moonraker is null.** The objects queried do not expose an ETA; only
  `progress_pct` and `elapsed_seconds` are reported for that dialect.
- **LAN policy refusal.** An error mentioning `security.allow_private_urls` means the printer
  URL is private and the profile blocks it. Set the setting (user's call) or use an
  OctoEverywhere URL; do not try to work around it with a direct address.
- **`verify_tls: false` skips certificate checks.** Only for trusted local printers; do not
  enable it for a public URL.
- **Secret handling.** Pass OctoPrint keys with `--api-key-stdin`, not `--api-key` (shell
  history). Keys live in `printers.json` (0600) or, if the `printers` setting is used,
  `config.yaml`; never paste them into chat, logs or commits. Tool results and errors redact
  them.
- **Setting overrides the file.** If `eva printers add/remove` says the `printers` setting
  overrides `printers.json`, edit the setting or clear it instead of hand-editing the file.
- **`.local` names may not resolve** from this host; an IP address or DNS name is more
  reliable. Timeouts default to 15 seconds (`timeout_seconds`, 1-120).

## Verification

- `eva printers status --json --printer NAME` exits 0 and reports the expected `state`, `job`
  and `temperatures`; parse the JSON rather than trusting the human summary alone.
- For start/pause/resume/cancel, the command exits 0 and a follow-up status shows the printer
  moved to (or back to) the expected state.
- For preheat, actual temperatures in status trend toward the requested targets.
- For add/remove, `eva printers list --json` reflects the change and `api_key_set` is true
  when a key was supplied, without the key appearing in output.
