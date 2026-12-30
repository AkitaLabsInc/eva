---
title: "Migrate from Hermes to Eva"
description: "Move a Hermes installation to Eva on the same host or a new VM, verify profiles and conversations, and switch the gateway without running jobs twice."
---

# Migrate from Hermes to Eva

For a clean Git installation on the same machine, use the migration script below.
It installs Eva in the existing checkout location, keeps the original code for
rollback and reuses the data directory. Your profiles, settings, skills, memories,
chat history and schedules stay together. **No importer plugin is required.**

## Install and migrate in one step

Run as the account that owns the installation. You need Git, Bash, curl and
Python 3.11 or newer. On FreeBSD and NetBSD, prepare the
[native packages and Python 3.14](./installation.md#freebsd-and-netbsd) first.
Allow space for a temporary clone, the installed Eva build and a backup of your data.

1. Choose a maintenance window. Finish active jobs, close clients and stop any
   manually launched gateways. The installer can stop and restart recognized services.
2. Save the [migration script](https://github.com/AkitaLabsInc/eva/blob/main/scripts/migrate-from-hermes.sh)
   outside your old checkout. Inspect it and preview the paths and services.

```sh
curl -fsSLo migrate-from-hermes.sh https://raw.githubusercontent.com/AkitaLabsInc/eva/main/scripts/migrate-from-hermes.sh
sh migrate-from-hermes.sh --dry-run
```

The preview fetches a temporary copy of Eva. It leaves your installation,
services and data alone. For the default layout, the checkout is
`~/.hermes/hermes-agent` and the data root is `~/.hermes`. If you have set
`HERMES_HOME`, the script uses that directory. Check the path against
`hermes -p default config path`. **If both home directories exist**, keep
`HERMES_HOME` set to the intended data directory in the shell and services
so that subsequent launches keep using your original profiles.

3. When the paths match, run the script and confirm the plan.

```sh
sh migrate-from-hermes.sh
```

For separate code and data directories, specify both on the preview and the
real run. For example, to inspect the result before starting any services,
use the following commands.

```sh
export HERMES_HOME=/srv/hermes-home
sh migrate-from-hermes.sh --old-install /srv/hermes-agent --dry-run
sh migrate-from-hermes.sh --old-install /srv/hermes-agent --no-start-services
```

The installer takes a private backup, stages Eva from
[AkitaLabsInc/eva](https://github.com/AkitaLabsInc/eva) on `main`, installs
dependencies, builds the interfaces and checks the launcher. It prints the
backup and original checkout paths. Keep them private. By default it restarts
only services that were active. The completion stage can install VPN tools
unless `vpn.install_on_setup` is false. For unattended use after reviewing
the plan, pass `--yes`. Run `sh migrate-from-hermes.sh --help` for build options.

```sh
export PATH="$HOME/.local/bin:$PATH"
eva --version
eva -p default config path
eva profile list
eva update --check
```

[Verify each profile](#verify-your-profiles) and [check the gateway](#switch-the-gateway).
If an older model provider no longer works, choose OpenRouter or Ollama with
`eva model`. Eva cannot turn a subscription into a provider API key.

## Other installation types

- **Local patches, linked worktrees, shared installations or a packaged app.**
  [Back up first](#back-up-hermes) and [install in a separate checkout](#install-eva-in-a-separate-checkout).
  Keep the data directory in place. A bundled app or container still launches its own backend.
- **New machine or account.** [Create a full backup](#back-up-hermes) and
  [restore it on the new host](#move-to-a-new-machine-or-vm).
- **Already have Eva.** Follow [Updating Eva](./updating.md#source-installs-and-update-channels).
- **Already have an Eva source checkout.** You can use the
  [advanced replacement command](#replace-a-checkout-in-place-automated) below.

## Back up Hermes

Run these commands **before installing Eva**, under the account that runs Hermes.
Record the install directory, the path to the default configuration and the names
of the profiles you use.

```sh
hermes --version
hermes -p default config path
hermes profile list
hermes -p default gateway status
```

Close Desktop, dashboards and chat sessions. Let active jobs finish. If the default
gateway is running, stop it with `hermes -p default gateway stop`. Stop any
separately managed gateways through their service manager, including any
configured to restart automatically. A shared gateway can serve several profiles.

Choose an unused filename outside the data directory. Keep the ZIP private
because it can contain `.env`, `auth.json`, conversations and bot tokens.

```sh
(
  set -e
  umask 077
  backup="$HOME/before-eva.zip"
  if test -e "$backup"; then
    echo "Choose a new backup filename"
    exit 1
  fi
  hermes -p default backup -o "$backup"
  test -s "$backup"
)
```

Continue only after a successful full backup. Check for skipped files and confirm
the ZIP contains the expected profiles. A quick snapshot omits data such as
skills. Save any changes in the old source checkout separately. Keep the old
installation and a copy of its service configuration for rollback.

If an older Hermes release lacks `backup`, stop all writers and take a private
filesystem snapshot of the complete data directory, including hidden files.
Use the same-machine procedure first. Once you have verified Eva there, you
can create a portable ZIP with `eva -p default backup -o "$HOME/before-eva.zip"`.

## Install Eva in a separate checkout

Use the account that will run Eva on the destination. For the default layout,
leave `HERMES_HOME` unset. For a custom location, export the absolute path to the
**directory containing the default `config.yaml`** before installation. For example,
use `export HERMES_HOME=/srv/eva-home` only if that is your intended data directory.
Use that same setting in the login shell and service configuration.

Install Git, Bash and curl first. On FreeBSD or NetBSD, install the
[native packages](./installation.md#freebsd-and-netbsd). Choose a fresh
checkout path.

```sh
git clone --branch main https://github.com/AkitaLabsInc/eva.git "$HOME/eva-agent"
cd "$HOME/eva-agent"
```

From that checkout, run the installation stages for [Linux](./installation.md#quick-install)
or [FreeBSD and NetBSD](./installation.md#freebsd-and-netbsd). Skip first-time
setup and gateway registration until you have checked the data.

```sh
export PATH="$HOME/.local/bin:$PATH"
command -v eva
eva --version
eva -p default config path
```

Check that the version identifies Eva and the install directory points to the
new checkout. If your shell still finds an older launcher, open a fresh shell,
restore your custom `HERMES_HOME` if needed and repeat the checks.

## Replace a checkout in place (automated)

When the old Hermes install is a clean, standalone git checkout and `HERMES_HOME`
is a separate directory, `scripts/replace-hermes-with-eva.py` automates the safe
in-place replacement. Run it from the Eva checkout, as the service owner or with
the privileges the service manager needs (on BSD, root for `rc.d` services).

Preview first; `--dry-run` validates and prints the plan without changing anything:

```sh
python3 scripts/replace-hermes-with-eva.py \
  --old-install /srv/eva-agent \
  --hermes-home /srv/eva-home \
  --source "$PWD" \
  --dry-run
```

Then run it for real, using `--yes` for an unattended run:

```sh
python3 scripts/replace-hermes-with-eva.py \
  --old-install /srv/eva-agent \
  --hermes-home /srv/eva-home \
  --source "$PWD" \
  --yes --verbose
```

What it does:

- **Backs up user state first.** It writes a private `0600` `tar.gz` archive,
  SHA-256 manifest and service-script snapshots under the backup directory
  (default: `.eva-migration-backups` beside `HERMES_HOME`; override with
  `--backup-dir`). Caches, installed models, `tools`, `node` and the old
  checkout are excluded. The data directory itself is preserved in place.
- **Swaps the checkout atomically and installs Eva.** It stages a clean clone at
  the requested commit, moves the old checkout aside, runs the installer stages
  (`prerequisites`, `venv`, `python-deps`, `config`, `products`, `complete`),
  verifies the launcher and bootstrap marker, and retains the old checkout beside it.
- **Handles services and processes.** It discovers Eva/Hermes `rc.d`, systemd,
  launchd or scheduled services plus processes launched from the old checkout.
  Close unmanaged processes before continuing. Previously active services are started again
  unless you pass `--no-start-services`.
- **Rolls back on failure.** An installer, verification or start failure restores
  the old checkout and service snapshots, restarts the services that were active,
  keeps the backup, and leaves an actionable error.
- **Installs VPN tooling by default.** The completion stage runs
  `eva vpn install --from-installer` best effort for WireGuard and Tailscale.
  Set `vpn.install_on_setup: false` in `config.yaml` before running, or run
  `eva vpn install` later.

Useful options:

| Flag | Effect |
| --- | --- |
| `--source PATH` | Local Eva checkout to install (default: the checkout containing the script). |
| `--repo-url URL` | Use the official Eva Git URL instead of a local checkout. |
| `--branch NAME` / `--commit SHA` | Install a specific branch or commit. |
| `--force` | Allow local code changes, stashes, a nonstandard origin or an unreachable HEAD in the old checkout. User state is still backed up. |
| `--force-stop` | Stop non-gateway processes from the old checkout (for example an interactive TUI). |
| `--include-desktop` | Also stage the optional desktop product. |
| `--skip-browser` / `--skip-computer-use` | Skip those optional installer products. |
| `--no-start-services` | Do not restart services after installation; verify manually first. |

The script refuses to run when `HERMES_HOME` is inside the old checkout, when a
previous replacement journal exists, when the old checkout is a linked worktree,
or when another update holds the install lock. Inspect the backup manifest and
test one conversation before deleting the backup. For a manual rollback after a
successful replacement, stop Eva, [restore the saved checkout and data](#roll-back), then restore the service script
from the backup's `.services` snapshot directory if needed. Keep only one
gateway responsible for each bot and schedule.

## Reuse the existing data directory

Eva uses your existing `~/.hermes` directory when `~/.eva` is absent. On Windows,
the corresponding directories are `%LOCALAPPDATA%\hermes` and `%LOCALAPPDATA%\eva`.
If both exist, set `HERMES_HOME` to the existing Hermes directory to keep using it.
Compare both `config path` results before writing any settings. They should match
exactly for the same account and profile.

Leave the directory and its `profiles/` tree in place. Eva can read them directly.
You can skip `eva import` and [verify your profiles](#verify-your-profiles).
Existing scripts can still call `hermes` and `hermes-acp`. Check any absolute
paths in scripts or editor settings that still point inside the old checkout.

## Move to a new machine or VM

Copy the ZIP to the destination account over a private connection. For example,
from the old host, replace `operator@new-host` with your SSH destination and
choose an unused filename there.

```sh
scp "$HOME/before-eva.zip" operator@new-host:before-eva.zip
```

On the destination, close clients and stop the gateway. Prefer a fresh data
directory. If the destination already has data you want to keep, make a separate
full backup with `eva -p default backup -o "$HOME/before-restore.zip"` first.

**Import overwrites matching files**, including model settings and conversation
databases. It does not combine two chat histories. Keep the source gateway
stopped throughout the transfer. Import can restart an installed gateway on
some systems, so review bots and scheduled jobs before restoring to a host
with a registered service.

```sh
eva -p default config path
eva -p default import "$HOME/before-eva.zip"
```

Check the printed target before confirming an overwrite. The explicit
`-p default` directs the full archive to the data root even if a named profile
was selected previously. Use `eva import` for this ZIP. The separate
`eva profile import` command accepts a single-profile export, and
`eva import-agent` handles other products.

Check the [backup exclusions](../reference/cli-commands.md#eva-backup).
Install local models, OS packages and external tools on the destination.
Review absolute paths in jobs and skills. A model endpoint at `127.0.0.1`
now refers to the new machine or VM.

## Verify your profiles

```sh
eva profile list
eva -p default sessions list
eva -p default cron list
eva -p default config get model.provider
eva -p default doctor
```

Repeat the checks for each [named profile](../user-guide/profiles.md), for
example `eva -p work sessions list`. Look for a familiar conversation and check
your memories, skills, schedules and messaging destinations.

- **Identity.** Eva can update recognized stock `SOUL.md` templates. It keeps
  custom personas. If the agent still introduces itself as Hermes, compare the
  profile's file with `SOUL.md` in the Eva checkout. Keep the instructions you
  want and start a new conversation.
- **Model.** If the old provider is unavailable or you want to switch, run
  `eva -p default model`. Choose OpenRouter with your own `OPENROUTER_API_KEY`
  or local Ollama with an installed model. An old provider login cannot supply
  an OpenRouter key. Check fallback and auxiliary settings too.
  Restoring a ZIP onto a preconfigured VM can replace its local model selection.
- **Permissions.** Keep the intended service account. Review imported plugins,
  hooks and scheduled commands before running them as root. The optional
  [dedicated host setup](./installation.md#dedicated-host-profile) changes
  command approvals for local single queries and scheduled jobs. Migration
  alone does not require that setup.

## Switch the gateway

If you only use interactive chat, run `eva` and send a short test message.
For messaging or scheduled jobs, first check `eva -p default gateway status`.
Keep only one gateway responsible for each bot and schedule.

- **Linux.** Inspect the existing service's executable and data directory.
  For a stopped user service that still launches the old checkout, use
  `eva -p default gateway install --force --start-now` under its owner.
  If it already points to Eva, use `eva -p default gateway start`.
  Keep a [system service](../user-guide/messaging/index.md) in its existing
  scope with the same account.
- **FreeBSD and NetBSD.** Retire any old hand-written startup script before
  enabling its replacement. For a new [rc.d service](./installation.md#start-the-gateway-at-boot),
  run `eva -p default gateway install --system --run-as-user operator --start-now`
  as an administrator. Set `HERMES_HOME` to the intended data directory first
  and replace `operator` with its owner.

Check `eva -p default gateway status` again. Send one test message and confirm
you get one reply. Verify the next scheduled run in `eva -p default cron list`.
Keep your backup until you have checked each profile.

## Roll back

For automated replacements, an installation or verification failure switches the
code and service definitions back. The backup remains available. The installer
does not overwrite changed data during rollback. If you need to restore it,
use the private `.tar.gz` archive and the SHA-256 in its manifest. Extract it
into a **new, private directory**, inspect the result and point `HERMES_HOME`
there. This archive is different from an `eva import` ZIP.

For a manual reversal, stop all services and clients. Move the Eva checkout to
a spare path, then rename the saved original checkout back to its original path.
The manifest records both paths in `previous_checkout` and `old_install`.
Check the launcher and service configuration before restarting any jobs.

For a separate installation, stop Eva's gateway and close all clients. Save any new work separately.
Use the original Hermes installation recorded earlier. Check its version and
install directory because the `hermes` command on your PATH may now launch Eva.

- **New host.** Leave Eva stopped and switch back to the untouched source host.
- **Same data directory.** Older versions may be unable to read databases
  that Eva has upgraded. Save the current data separately. Restore your
  pre-migration filesystem snapshot or point the original Hermes installation
  at a clean `HERMES_HOME`. Verify `hermes -p default config path` before running
  `hermes -p default import "$HOME/before-eva.zip"` there.

Restore the original launcher and check that the service points to the
restored directory. Confirm only the old gateway is running before resuming jobs.
