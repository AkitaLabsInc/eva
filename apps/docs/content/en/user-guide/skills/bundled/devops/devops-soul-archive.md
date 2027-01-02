---
title: "Soul Archive — Use when exporting or restoring Eva's soul archive"
sidebar_label: "Soul Archive"
description: "Use when exporting or restoring Eva's soul archive"
---

<!-- This page is auto-generated from the skill's SKILL.md by apps/docs/scripts/generate-skill-docs.py. Edit the source SKILL.md, not this page. -->

# Soul Archive

Use when exporting or restoring Eva's soul archive.

## Skill metadata

| | |
|---|---|
| Source | Bundled (installed by default) |
| Path | `skills/devops/soul-archive` |
| Version | `1.2.0` |
| Author | Akita Labs + Eva |
| License | MIT |
| Platforms | linux, macos, windows, freebsd, netbsd |
| Tags | `soul`, `backup`, `export`, `import`, `portable`, `profile` |
| Related skills | [`eva`](../../bundled/autonomous-ai-agents/autonomous-ai-agents-eva.md), [`host-administration`](../../bundled/devops/devops-host-administration.md) |

## Reference: full SKILL.md

:::info
The following is the complete skill definition that Eva loads when this skill is triggered. This is what the agent sees as instructions when the skill is active.
:::

# Soul Archive: export, ship, restore

A soul archive is a profile export (`config.yaml`, `SOUL.md`, `MEMORY.md`, `USER.md`, `memories/`, `skills/`, `scripts/`, `cron/`, `plugins/`, `sessions/`) optionally with `body/` (journal, review, selfcheck) and `EVA-SOUL.txt`. Credentials (`.env`, auth) are dropped and secrets scrubbed — a restored box asks for API keys again.

## When to Use

- The operator asks to back up, export, move or clone Eva (to another box, a fresh VM, a profile).
- Before wiping/reinstalling a host that runs Eva, or before a risky upgrade.
- Setting up a new machine from an existing soul archive (`eva setup --import`, first-run offer).
- Reviewing or verifying the weekly host export (`/srv/backups/offbox/eva-*-soul.tar.gz`).

## Naming
`eva-<hostname>-<YYYYMMDD-HHMMSS>-soul.tar.gz` (or `.tgz`). Never invent another pattern.

## Export
```sh
eva profile export default -o eva-$(hostname)-$(date -u +%Y%m%d-%H%M%S)-soul.tar.gz --seal
```
- `--seal` (or an output name ending in `.eva`) seals with openssl AES-256-CBC/PBKDF2 under a passphrase asked twice at the terminal; scripts use `--passphrase-stdin` (first stdin line).
- Without `--seal`/`.eva` the file is a plain tar.gz anyone can read — use only for throwaway tests.
- openssl must be on PATH (`--seal` fails clearly if not).

## Host export job (this NetBSD box)
- `/srv/eva-home/scripts/eva_soul_export.sh` (root cron Sunday 05:05, after the 05:00 offbox backup) → `/srv/backups/offbox/eva-<hostname>-<stamp>-soul.tar.gz`, keeps newest 4, sealed with the key file `/root/.config/eva-offbox.key` (`openssl enc -pass file:...`). Log: `/srv/eva-home/logs/offbox-backup.log`.
- Copy the key file off the machine too — without it the archives are unreadable.

## Handing the operator a downloadable backup
When the operator asks for a copy of Eva to keep/download (e.g. before a risky change by another agent), make a fresh one and hand over archive + key together:
1. Run `/srv/eva-home/scripts/eva_soul_export.sh` now — do not hand over an existing weekly archive; its embedded `EVA-SOUL.txt` stamp/revision and `body/` journal copies would be stale.
2. Verify before handing over: decrypt a copy to scratch with `openssl enc -d -aes-256-cbc -pbkdf2 -in <file> -pass file:<key>`, confirm `tar -tzf` lists `default/SOUL.md`, `default/config.yaml`, `default/memories/`, `default/skills/`; read `default/EVA-SOUL.txt` and check its revision matches the checkout's current `git rev-parse --short HEAD`; confirm no `.env`/`auth` entries in the listing. Delete the scratch plaintext afterwards.
3. Deliver the archive and its key file as download cards side by side, and say plainly the two must travel together and the key stays private — an archive without its key is unreadable, and a key file shared carelessly is a credential.
4. On voice, keep the spoken reply a short gist (round size, no paths); the cards carry the filenames.

## Courier: the Soul Courier plugin
- `eva soul-courier status | export | send [TARGET] [--fresh] | target list | target add NAME KIND DEST [--port N] | target remove NAME | pull TARGET | key [PATH]`.
- Target kinds: `local` (a folder), `rsync` (`user@host:/path`), `scp`, `taildrop` (tailnet device), `rclone` (`remote:path`). `send` with no TARGET sends to all; `--fresh` exports first (cron: `eva soul-courier send --fresh`).
- Installed from the Eva Market catalog: `eva plugins install soul-courier --enable` → `eva plugins list --plain --no-bundled` shows `enabled  catalog:community@<sha>  <version>  soul-courier`.
- The seal key path is remembered in plugin state (0.1.1+): `eva soul-courier key PATH` sets it (state + plugin setting), `eva soul-courier key` shows it; resolution order setting → state → `~/.config/eva-soul.key`. It survives `eva plugins remove` / reinstall.
- Archives live in `/srv/eva-home/plugin-data/soul-courier/archives/`; the plugin's `key_file` setting points at `/root/.config/eva-offbox.key` so the weekly export and the courier share one key.
- Source: first-party monorepo `AkitaLabsInc/eva-market` → `plugins/soul-courier` (staged at `/srv/eva-market/plugins/soul-courier`); the catalog entry `plugin-catalog/soul-courier.yaml` pins `repo: …/eva-market`, `subdir: plugins/soul-courier`. Publishing flow: eva skill's `references/plugin-authoring.md`.

## Restore
- Fresh box / install: `eva setup --import eva-<host>-<date>-soul.tar.gz` — or `scripts/install.sh --import <archive>`. Also offered automatically on a first `eva setup` when an archive sits in `~/Downloads`, cwd or `$HOME` (`eva-*-soul.tar.gz|.tgz`, `*.eva`). After restoring, setup treats the install as existing and only asks for missing items (API keys) unless `--reconfigure`.
- Named profile on a live box: `eva profile import <archive> --name <name>` (passphrase asked, or `--passphrase-stdin`).
- Unsealed archives restore with `--non-interactive` (no TTY); sealed ones need a terminal for the passphrase.
- Decrypt manually: `openssl enc -d -aes-256-cbc -pbkdf2 -in <file> -out soul.tar.gz -pass file:/root/.config/eva-offbox.key` then `eva profile import soul.tar.gz --name restored`.

## Verify a restore
Restore into a scratch home/profile only — never over the live profile to "check" it. Compare counts, not contents: `SOUL.md` present, `memories/MEMORY.md` and skills count plausible, `config.yaml` parses, no `.env`/secrets came across, then delete the scratch copy. Restored home has no keys: `eva setup --quick` fills only what is missing.

## Pitfalls
- `--seal` is required for any name not ending in `.eva` (e.g. `...-soul.tar.gz`).
- `eva profile import` refuses `--name default`; install-time restore goes through `eva setup --import`.
- `eva plugins remove soul-courier` deletes `plugins.entries.soul-courier.settings` from config.yaml. Since 0.1.1 the key path is remembered in plugin state, so a reinstall keeps it — no `eva config set` needed; `eva soul-courier key` shows the active path after reinstalling.
- A fresh `HERMES_HOME` + `eva` launcher triggers a uv sync that can fail while building maturin wheels on BSD (`Unsupported platform: 314` from puccinialin). Test restore with the install venv python + `PYTHONPATH=/srv/eva-agent`, or install system Rust first (`pkgin -y install rust-bin` on NetBSD) and verify `cargo`/`rustc` are on PATH before retrying — do not loop a fresh launcher sync.
- PTY test harness: the eva skill's `scripts/soul_import_pty_test.py <archive> <passphrase> [--offer]` (default = scripted `--import`; `--offer` = first-run offer, drives the curses menu with Up-arrow then Enter and Ctrl-C after `Restored`).
- Raw `body/samples-*.jsonl` are not included in the archive (only journal/review/selfcheck).
