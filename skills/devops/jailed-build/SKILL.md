---
name: jailed-build
description: "Run untrusted commands in a throwaway FreeBSD jail sandbox."
version: 1.0.1
author: Akita Labs + Eva
license: MIT
platforms: [freebsd, adamantium]
metadata:
  hermes:
    tags: [FreeBSD, Jail, Sandbox, Safety, Untrusted Code]
    category: devops
    related_skills: [host-administration, dev-loop]
    requires_toolsets: [terminal]
---

# Jailed Build Skill

Run an untrusted command, script or dependency install inside a throwaway FreeBSD jail built
by the Jailbox plugin, then destroy it. The point is containment: whatever the code does to
its filesystem or network namespace stays inside the sandbox and disappears with it. It does
not make untrusted code safe to run on the host — it keeps it off the host entirely.

## When to Use

- "Try this script / install this package / run this setup from the internet — safely."
- Evaluating an unfamiliar dependency before installing it for real.
- Reproducing a build or test on a clean system without touching the host.

## Prerequisites

- FreeBSD or Adamantium Workstation/Core with ZFS, root and the `jailbox` plugin listed by `eva plugins list`. For Adamantium hosts tracking CURRENT, prepare the template separately with a compatible released FreeBSD userland (`--release`) or a local `--base-txz` archive.
- `jailbox_status` shows a dataset and at least one ready template (`@base` snapshot). If not,
  stop and say so — building a template is a separate, larger step (`eva jailbox init`).
- `terminal` for `eva jailbox ...` commands.

## How to Run

One command in, one report out. Run the command with `jailbox_run`, then always confirm the
sandbox is gone with `jailbox_status` (or `eva jailbox status`) before reporting.

## Quick Reference

| Case | Call |
|---|---|
| Basic run | `jailbox_run` with the command, no network |
| Needs network | `jailbox_run` with `network: true` |
| Needs host files | `jailbox_run` with `mounts: ["/path:ro"]` |
| Keep for inspection | `jailbox_run` with `keep: true`, then destroy later |

## Procedure

1. **Check the sandbox is ready.** Call `jailbox_status` or run `eva jailbox status`. Confirm
   the configured dataset exists and `templates` includes a ready template. If the dataset is
   unset, tell the user the exact config line (`eva config set --force
   plugins.entries.jailbox.settings.dataset zroot/jailbox`) and stop.
2. **Run isolated by default.** Call `jailbox_run` with the user's command. Leave `network`
   off unless the command genuinely needs the network (a package download, a fetch). VNET with
   no interfaces is the safe default — a command that fails for lack of network is information,
   not an error to "fix" silently.
3. **Mount read-only when files are needed.** Pass host paths as `mounts`, read-only unless
   the user explicitly wants writable. Each appears at `/mnt/<basename>` inside the jail.
4. **Read the result.** Report `exit_code`, `stdout` and `stderr` verbatim enough to act on,
   plus `seconds`. A timeout (`timed_out: true`) is a finding, not a retry loop — say what
   was running when time ran out.
5. **Verify cleanup.** `jailbox_run` destroys the jail and clone unless `keep` was set. Confirm
   with `jailbox_status`: no `jb-*` jail running, no leftover clone under `runs/`. If a clone
   remains, run `jailbox_gc` and say so.
6. **Only then conclude.** "It ran clean / it failed because X / it timed out" — never run the
   same command on the host to "check" the result.

## Pitfalls

- Never fall back to running the command on the host shell when the jail is unavailable or
  fails to start. Report the jail problem instead.
- `keep: true` leaves a live jail behind. Always offer (or perform, when asked) the destroy
  step, and never leave one running unmentioned.
- A template that embeds secrets in the command string will leak them into the sandbox;
  pass secrets via files or not at all, and never paste them into the report.
- Network on is a wider blast radius: say so in the report when it was used.

## Verification

- `jailbox_status` after the run shows zero `jb-*` jails and zero clones (unless `keep`).
- The report names the exit code and elapsed seconds, and states whether network was on.
