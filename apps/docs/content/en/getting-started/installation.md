---
sidebar_position: 2
title: "Installation"
seo_title: "Install Eva on Linux, FreeBSD, NetBSD or Adamantium"
description: "Install Eva locally or over SSH, prepare a NetBSD appliance and connect to the gateway from the Webapp, terminal or Desktop."
---

# Installation

If you already run Hermes, [back up your profiles before installing Eva](./migrate-from-hermes.md).
The guide covers both keeping the current data directory and moving to another machine.

Choose the path that matches your host.

| Starting point | Instructions |
| --- | --- |
| Local computer | [Linux, macOS or WSL2](#linux--macos--wsl2), [Windows](#windows-native) or [FreeBSD, NetBSD and Adamantium](#freebsd-and-netbsd) |
| Server with SSH access | [Preview a remote installation](#remote-vps-over-ssh), including the NetBSD `--evaos` option |
| Dedicated machine with an empty disk | [Install NetBSD from USB](../guides/evaos.md#install-from-a-usb-drive) |
| Fresh NetBSD installation with console access | [Provision EvaOS locally](../guides/evaos.md#provision-an-installed-netbsd-host) |
| Existing Eva gateway on a dedicated NetBSD host | [Preview the monitor setup](../guides/evaos.md#preview-and-install) |

## Quick Install

### Linux / macOS / WSL2

Install Git, Bash and curl. If you need a fresh copy of the [Eva repository](https://github.com/AkitaLabsInc/eva), run

```sh
git clone https://github.com/AkitaLabsInc/eva.git
cd eva
```

In the root of your checkout, run these stages to install from the current branch.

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

Continue with the [quickstart](./quickstart.mdx) for your first chat or
[dedicated host setup](#dedicated-host-profile) for unattended operation.

### Remote VPS over SSH

From a checkout on your **workstation**, use `scripts/vps_install.sh` to install
Eva on a Linux, FreeBSD or NetBSD server. Use an account that can sign in
without a prompt (`ssh -o BatchMode=yes`). A non-root account needs
passwordless sudo for package and system service installation.

Replace `deploy@203.0.113.10` with your SSH destination. Preview the commands
first. **`--dry-run` connects to the host** to check the OS, account and
prerequisites. It skips installation and configuration changes.

```sh
scripts/vps_install.sh --dry-run deploy@203.0.113.10
```

By default the script installs missing Git, curl and Bash packages, runs the
source installer noninteractively, applies [`eva setup --standalone`](#dedicated-host-profile)
and starts a system gateway service as the SSH account. This profile
auto-approves commands for local single queries and scheduled jobs. Check the
account and paths in the preview before proceeding.

| Option | When to use it |
| --- | --- |
| `--no-setup`, `--no-service` | Skip the standalone configuration or the gateway service step, respectively. |
| `--channel stable`, `--branch NAME`, `--commit SHA` | Select a release, branch or revision. The default is `main`. Choose only one of `--branch` and `--commit`. |
| `--eva-home PATH`, `--dir PATH` | Set the remote profile and checkout paths. For EvaOS keep the appliance defaults below. |
| `--provider ollama --model TAG` | Use an Ollama model installed on the server. The default provider is OpenRouter. |
| `--ssh-opt=-p2222 --ssh-opt=-i/home/me/.ssh/vps` | Pass one SSH argument per `--ssh-opt`. |

After reviewing your plan, repeat the command with the same options and omit
`--dry-run`. For a standard installation with the default paths, verify the
service from your workstation.

```sh
scripts/vps_install.sh deploy@203.0.113.10
ssh deploy@203.0.113.10 '~/.local/bin/eva gateway service-status --json'
```

#### EvaOS over SSH

For a **dedicated NetBSD host**, use `--evaos` in place of the standard
install above. This option requires a root SSH login and runs Eva as root.
For console access, use the [local installer](../guides/evaos.md#provision-an-installed-netbsd-host).

```sh
scripts/vps_install.sh --evaos --dry-run root@203.0.113.10
```

Keep `/srv/eva-agent` and `/srv/eva-home` for the checkout and profile.
The installer adds missing native packages, acknowledges the root role, runs
`eva host setup --apply` and finishes with `eva host check`. Add `--appliance`
only after reviewing the [optional firewall, SSH and system settings](#netbsd-appliance-baseline).
Keep console access available. Remove `--dry-run` to install, then
[verify readiness](../guides/evaos.md#verify-the-installation). The installer
can finish even when `eva host check` reports items needing attention.

#### Open the remote Webapp

For BSD, build the [portable UI](#build-and-use-the-tui-dashboard-and-desktop)
on Linux at the same revision. Pass `--ui-bundle PATH` to both the preview
and the install so the installer can check that the archive exists.

On a Linux workstation, `--build-ui` can build and transfer the archive
during installation. Combining it with `--dry-run` skips the build and then
stops with `no such UI bundle`. Use a prebuilt archive for a complete preview.

For OpenRouter, save `OPENROUTER_API_KEY` in the remote profile’s private
`.env` before chatting. Keep the listener on loopback. From the workstation,
forward the default port and leave the SSH session open.

```sh
ssh -N -L 127.0.0.1:9120:127.0.0.1:9120 deploy@203.0.113.10
```

In a second terminal, sign in to the server as the gateway account. Select
the installed profile (`export HERMES_HOME=/srv/eva-home` for EvaOS) and run
`eva webapp --no-open`. Open the **full printed link** in your workstation’s
browser before it expires. Keep the [one-use sign-in link](../user-guide/desktop.md#how-local-sign-in-and-sessions-work)
private. If the gateway uses another port, use that port at both ends of the
tunnel and run `eva webapp --no-open` again.

### Windows (native)

Open PowerShell in the root of this checkout and run `.\scripts\install.ps1`.
The installer uses this project's repository by default.

### Desktop packages on macOS, Windows and Linux [#desktop-packages-on-macos-windows-and-linux]

Use `eva webapp` for the browser workspace. For a native build, see the
[desktop build instructions](https://github.com/AkitaLabsInc/eva/blob/main/apps/desktop/BUILDING.md).
Use the same checkout for the backend and the frontend.

### FreeBSD and NetBSD

Install the native packages as root. Keep the base system's compiler, headers
and development libraries installed. The first install builds Python extensions
locally, including several Rust crates. Allow extra time and several GB of
free space for the build cache.

**FreeBSD** on amd64 uses the standard `/usr/local` package prefix.

```sh
pkg install bash python314 py314-sqlite3 uv git-lite curl rust pkgconf \
  libffi jpeg-turbo libheif ripgrep gmake cmake-core
```

**NetBSD** on amd64 uses the standard `/usr/pkg` prefix. With `PKG_PATH`
set to the binary package repository for your release and architecture, run

```sh
pkg_add bash python314 py314-uv git-base curl rust-bin pkgconf \
  libffi libjpeg-turbo libheif ripgrep gmake cmake daemonize tor
```

`rust-bin`, `cmake` and `gmake` only build the Python extensions and, when you
run a model locally, `llama.cpp`. After the install finishes they can be removed
with `pkgin -y remove rust-bin cmake gmake`, which is part of the
[appliance baseline](#netbsd-appliance-baseline).

On NetBSD, `daemonize` supports gateway startup at boot. The `tor` package provides
an optional local browser proxy. The NetBSD installer provisions it on root installs.
For a regular account, an administrator can run `sh scripts/netbsd_tor.sh` from a
trusted checkout. [Tor routing](../guides/evaos.md#tor-on-netbsd) starts off.

Switch back to your regular account. In a POSIX shell with the package
directory on `PATH`, enter the root of an Eva source checkout that
includes BSD support. Install that checkout in place to keep the current
branch and commit.

```sh
(
  set -e
  for stage in prerequisites venv python-deps config products complete; do
    bash scripts/install.sh --dir "$PWD" --stage "$stage"
  done
)
```

After installation run `"$HOME/.local/bin/eva" setup` or follow
[dedicated host setup](#dedicated-host-profile) for unattended operation.

Add the command directory to your shell's startup file if needed. To
start the classic CLI in the current shell, run

```sh
export PATH="$HOME/.local/bin:$PATH"
eva --version
eva
```

Use `eva gateway run` for a foreground gateway. The following features are optional.

#### Adamantium

[Adamantium](https://github.com/AkitaLabsInc/Adamantium) Workstation and Core
are FreeBSD-based — the kernel reports FreeBSD — so the installer stages and
commands above work unchanged. Adamantium R42 and later ship `python314`,
`py314-sqlite3` and `uv`; `/usr/local/bin/python3` stays the system Python
3.12 that Adamantium's own tools use. Adamantium disables the general FreeBSD
package repositories, so install the remaining build tools as managed
applications from its signed Ports catalog instead of running `pkg install`:

```sh
sudo adam apps refresh
sudo adam apps install git
sudo adam apps install curl
sudo adam apps install rust
sudo adam apps install pkgconf
sudo adam apps install libffi
sudo adam apps install jpeg-turbo
sudo adam apps install libheif
sudo adam apps install ripgrep
sudo adam apps install gmake
sudo adam apps install cmake-core
```

Then run the same six install stages from the checkout as your regular account.
An existing Adamantium installation can add the bundled runtime from the same
catalog with `sudo adam apps install python314`, `py314-sqlite3` and `uv`.

#### NetBSD appliance baseline

For dedicated hardware or a VM, the [EvaOS integration kit](../guides/evaos.md)
covers the NetBSD gateway, boot monitoring, crash archive and readiness checks.
The image configuration below is optional. Actual hardware and VM sizes vary.

The reference appliance uses NetBSD 11.1 GENERIC with the
`base`, `comp`, `etc`, `modules` and `man` sets and no `xbase`, `xcomp`, `xetc`,
`xfont`, `xserver` or `gpufw`; 16 GB of RAM; a 16 GB `/` and a 60 GB `/srv`;
`/tmp` as a tmpfs of about 1 GB and `/var/shm` of 256 MB; roughly 30–35 <!-- no-tmp: ok — the image's own /etc/fstab mount point -->
packages with no `rust-bin`, `go` or `cmake` left behind. Both filesystems carry
the `log` mount option (WAPBL metadata journaling), so an unclean shutdown
replays the journal instead of risking corruption of the root filesystem. The image uses
`kern.securelevel=1`, an npf default-deny ruleset and no `wscons` console.
Services run under the accounts configured in rc.d. A dedicated appliance may
deliberately run Eva as root. See [acknowledging root access](../guides/netbsd-body.md)
for the profile setting and maintenance precautions.

Those numbers belong to the image build. The host-side half lives in the
checkout, so an installed box can be converged and its drift reported:

```sh
sh scripts/netbsd_appliance.sh --check    # report drift, change nothing
sh scripts/netbsd_appliance.sh            # apply, as root
```

It keeps its settings in a `# >>> eva appliance >>>` block inside
`/etc/rc.conf`, `/etc/sysctl.conf`, `/etc/ssh/sshd_config`, `/etc/npf.conf` and
`/boot.cfg`, so a second run replaces only its own lines, and an `/etc/npf.conf`
that already holds rules of its own or a `/boot.cfg` with its own `banner=` lines
is left for you to merge. The managed sshd block sets `Banner /etc/issue`, and
`/etc/motd` and `/etc/issue` are replaced with the EvaOS face and wordmark. The
boot banner uses Eva's Braille portrait when the console is serial (`consdev=com…`)
and the plain-ASCII face otherwise. The
baseline npf ruleset includes the QEMU-host webapp exception to port 9120 from
10.0.2.2 alongside SSH. `EVA_EXT_IF` names the external interface for the ruleset,
and `--root DIR` stages `/etc` and `/boot.cfg` under a directory.
When `/etc/rc.d/tailscaled` exists, the script defaults to enabling Tailscale.
It respects an existing `tailscaled=NO` in `rc.conf`, including inside its managed
block. An assignment outside the block takes precedence. The script does not
reload services or restart the gateway; service, SSH banner and firewall changes
take effect at the next boot. Securelevel 1 can only be raised.

`rust-bin`, `cmake` and `gmake` are build-time dependencies of the install, and
`go` or `go127` come along with some image builds. The script removes them once
the install has finished.

With the [dedicated profile and launcher](../guides/evaos.md#start-with-a-working-gateway) in place,
preview the boot journal, root schedule and private crash archive with `eva host setup`.
Run `eva host setup --apply` to install and verify the files, then `eva host check`
to test live services. Setup preserves existing preferences. Choose a
[monitoring policy](../guides/evaos.md#preview-and-install) to enable service recovery or Inbox summaries.

#### Start the gateway at boot

FreeBSD uses the base system's [daemon(8)](https://man.freebsd.org/cgi/man.cgi?query=daemon&sektion=8).
On NetBSD, ensure `daemonize` is installed. Both platforms use
[rc.subr](https://man.netbsd.org/rc.subr.8). A service runs as the account that owns its Eva home.

From an administrator shell, use a trusted installation and select the
absolute path to the intended profile. In this example the account
`operator` owns the profile at `/var/db/hermes-operator`. Substitute your
values. The service account needs access to the checkout, launcher and
Python environment. If you set `HERMES_RUNTIME_DIR` during installation,
set it to the same absolute path here.

```sh
export HERMES_HOME=/var/db/hermes-operator
eva gateway install --system --run-as-user operator --start-now
eva gateway service-status --json
eva gateway status
```

The command creates a profile-specific script under `/usr/local/etc/rc.d`
on FreeBSD or `/etc/rc.d` on NetBSD and an enable file in `/etc/rc.conf.d`.
It prints the script path. Keep service credentials in the profile. They
are never copied into the script. To register without starting, omit
`--start-now`. The installer's `--install-gateway-service` option requests
boot startup without starting immediately when an administrator runs it
for an existing, non-root profile. It never elevates itself.

Use the same profile and administrator account for `eva gateway start`,
`restart`, `stop` and `uninstall`. Use `eva gateway uninstall --keep-running`
to disable startup while keeping the current process alive. If you already
use a supervisor, keep running `eva gateway run --external-supervisor`
under it and skip registration.

If the profile owner sees a stopped gateway while the administrator sees it
running, an older `rc.d` script may be installed. Updating the checkout leaves
installed scripts in place. To refresh the script, use the original
`HERMES_HOME`, runtime directory and service account. As an administrator,
stop the gateway and reinstall it during a planned interruption.

```sh
eva gateway stop
eva gateway install --system --run-as-user operator --force --start-now
```

Add `--no-start-on-login` to keep boot startup disabled. After the restart,
run `eva gateway status` as the profile owner with the same `HERMES_HOME`.

#### Build and use the TUI, dashboard and Desktop

The source installer skips frontend compilation. To build your own UI,
use a Linux checkout at the **same revision** with the pinned Node.js and
pnpm from `source ./activate`. In that checkout run

```sh
node scripts/portable-ui.mjs ../eva-bsd-ui.tar.gz
sha256sum ../eva-bsd-ui.tar.gz
```

The builder uses a temporary workspace and writes the archive beside the
checkout. Supply a fresh output filename as its first argument to keep
multiple builds. Transfer the archive to the BSD host, compare its SHA-256
with the build host's value and extract from the root of the matching
checkout as the installation owner. Install Node.js first with
`pkg install node24` on FreeBSD or `pkg_add 'nodejs>=24'` on NetBSD.

```sh
tar -xzf ../eva-bsd-ui.tar.gz
eva --tui
eva webapp --no-open
eva desktop --no-open
```

Run each interface separately. On BSD, `desktop` and `gui` open the same
browser workspace as `eva webapp`. The legacy `eva dashboard` serves the
deprecated dashboard pages; the Webapp serves the redesigned browser
workspace by default. The dashboard and Desktop use
different local servers. Keep sign-in links private. These builds exclude
Electron, native window controls and bundled browser and computer-use tools.
After a frontend update, move the old `ui-tui/dist`, `hermes_cli/web_dist`
and `apps/desktop/dist-webapp` directories aside before extracting a new
matching build. The launcher checks the source and output hashes.

#### Administer a Linux, FreeBSD or NetBSD host

The local terminal and file tools inherit the account running Eva.
Use a trusted installation, a private profile and an independent recovery
path. For a privileged service, root must own the checkout, launcher,
runtime and profile. Anyone who can change a job, plugin, startup file
or gateway configuration could control the host.

For interactive administration, start `eva --cli` with the local
terminal backend. Use `/host-administration` to load the maintenance
guide. Start a new session when changing authority. Eva identifies
effective UID 0 for local execution. SSH, jails, containers and device
permissions can give the target different access.

##### Dedicated host profile

Start with a new profile. If using a custom `HERMES_HOME`, export the
same absolute path for setup and service installation. In the intended
account's shell, choose **one** command.

```sh
eva setup --standalone
eva setup --standalone ollama
eva setup --standalone ollama --model mymodel:7b
```

* **OpenRouter** is the default. Set `OPENROUTER_API_KEY` in the profile's
  private `.env` file before starting chat. To pick a particular model,
  use `eva setup --standalone openrouter --model vendor/model`.
  Model requests, including tool results that enter the conversation,
  leave the host.
* **Ollama** uses `http://127.0.0.1:11434/v1`. Use a model installed
  on the host. Without `--model`, setup queries the local tag list and
  selects the only installed model. If it cannot determine a single
  model, it stops before changing your settings. Replace `mymodel:7b`
  with your actual tag to select one explicitly. No cloud key is needed.

This command updates the selected profile and backs up an existing
configuration first. It selects local execution and approves commands
automatically for **local single queries** (`eva chat -q`) and **scheduled
jobs**. Existing interactive and remote approval policies and built-in
destructive command checks still apply. Setup never elevates the process.
It disables automatic guest registration, remote catalog updates, shared
metrics, managed connectors, background update checks, plugin auto-updates,
automatic dependency installs and gateway profile sharing. Install required
dependencies up front. Existing keys, jobs, messaging channels, custom
routes and plugins may still use the network. Review them before reusing
a profile.

Verify the selected route and effective account before enabling startup.

```sh
eva status
eva chat -q 'Run id and uname -a and report the results.'
```

If you need a root service, run the following from the administrator
shell with the same profile. Linux uses systemd. FreeBSD and NetBSD use
the [rc.d setup described above](#start-the-gateway-at-boot).

```sh
eva gateway install --system --run-as-user root --start-now
eva gateway service-status --json
```

For an existing service, restart it after changing settings. Keep the
management UI on loopback. Test backups and a separate recovery path
before changing remote access, storage or firewall policy.

### Android / Termux

Use the [Termux APT package](./termux.md) on aarch64 Android devices.
Configure its signed repository before running `pkg install hermes-agent`.
The desktop/server scripts are not the Termux installation path.

### What the source installer does

The scripts clone the source, bootstrap uv, and delegate dependency preparation
to PM. PM provides pinned Python, Node.js, npm, pnpm, ripgrep, and FFmpeg. The source
installation selects the `all` Python extra, not every optional extra.
PM also installs the browser and computer-use tools by default: a pinned
Chromium (Chrome for Testing) that Eva launches for local browsing, and
`cua-driver` (the computer-use driver, on macOS, Windows and glibc Linux). If a
download fails, the install still completes and prints the command to retry.
The browser driver behind `browser_exec` (browser-harness, the engine of the
Browser Use CLI) is a regular Python dependency, so every install, the Desktop
app included, already has it. Where PM has no Chromium build (Android/Termux,
musl Linux), Eva uses a system `chromium` on `PATH` instead.
Other optional tools use their feature-specific installation paths.

Eva source installs follow `main` in `AkitaLabsInc/eva` by default.
For releases only, pass `--channel stable` to the shell installer or `-Channel stable`
to PowerShell. The installer looks for a release in the repository you chose.
See [Updating](./updating.md) for channel changes and rollback behavior.

If a pinned `uv` download stalls below 1 KiB/s for 30 seconds, the shell
installer retries once from the original publisher. A build with a configured
[artifact mirror](../reference/package-management.md#binary-downloads) retries there.
A checksum mismatch stops the install immediately.

To leave the browser tools out, pass `--skip-browser` on POSIX or `-SkipBrowser`
on Windows; for the computer-use driver, `--skip-computer-use` /
`-SkipComputerUse`. Eva remembers these choices: later installs and
`eva update` do not add them back. Run `eva pm install chromium` or
`eva pm install cua-driver` to install them and undo the choice.

The scripts create a launcher and prepare the data directory. Interactive runs
also invoke setup and gateway configuration. `--non-interactive` on POSIX, or
`-NonInteractive` on Windows, skips stages that need input. The optional
`--include-desktop` / `-IncludeDesktop` stage builds the desktop from source.

To decide about the background gateway service up front, pass
`--install-gateway-service` / `-InstallGatewayService` or
`--no-gateway-service` / `-NoGatewayService`; both work with
`--non-interactive`. The first runs
`eva gateway install --if-missing --start-on-login --no-start-now`: the
gateway is set to start at your next login (or with `eva gateway start`),
but the installer does not start it. A host with no service manager (a
container, Termux) prints a warning and the install still succeeds. The second
records that you do not want the service and installs nothing.

On a terminal the scripts show one status line per step and write the output
of git, uv and the builds to `logs/install.log` under the Eva data
directory; a failed step prints its last lines and the log path. CI (`CI` or
`GITHUB_ACTIONS` set), redirected output, `--verbose` / `-Verbose` or
`HERMES_INSTALL_VERBOSE=1` stream everything instead.

#### Install layout

| Method | Code | CLI entry point | Default user data |
|---|---|---|---|
| POSIX source script | `~/.eva/hermes-agent/` | `~/.local/bin/eva` wrapper | `~/.eva/` |
| Windows source script | `%LOCALAPPDATA%\eva\hermes-agent\` | `%LOCALAPPDATA%\eva\bin\` | `%LOCALAPPDATA%\eva\` |
| Desktop bundle (macOS / Windows) | Inside the installed app package | Packaged launchers; Windows execution aliases | Platform default Eva data directory |
| Linux AppImage bundle | `agent-payload` unpacked on each build's first FUSE-mounted launch into `$XDG_DATA_HOME/hermes/bundles/<version>-<commit>-<build time>/` (default `~/.local/share/hermes/bundles/`); an extracted AppImage runs it in place | Symlinks in `~/.local/bin/`: `eva` (stable), `hermes-canary` (canary), `hermes-<short-sha>` (local and other commit builds) | `~/.eva/` |
| Docker | `/opt/hermes/` | Image entrypoint and `eva` shim | Mounted `/opt/data/` |
| Termux APT | `$PREFIX/lib/hermes-agent/` | Symlinks in `$PREFIX/bin/` | `~/.eva/` |

These paths apply to fresh installs. If only the previous data directory exists
(`~/.hermes` or `%LOCALAPPDATA%\hermes`), Eva continues to use it in place.
When both directories exist, Eva uses the Eva directory by default. Each channel
checks its own directory suffix independently.

Use `--eva-home PATH` with the POSIX installer to select a data directory.
The existing `--hermes-home` alias still works. Use `--dir PATH` to choose
the source checkout independently. For later commands, set `EVA_HOME` to
the same data directory. A nonblank `HERMES_HOME` takes precedence over
`EVA_HOME`. Windows provides `-HermesHome` and `-InstallDir`.
Running the POSIX script as root does not select an automatic FHS layout:
it uses root's home unless you provide an explicit source path.

PM's tool store and per-install Python generations have separate lifetimes.
See [Package management](../reference/package-management.md) for their locations.
Do not remove the data root to repair an application installation.

### After Installation

Reload your shell and start chatting:

```bash
source ~/.bashrc   # or: source ~/.zshrc
eva             # Start chatting!
```

To reconfigure individual settings later, use the dedicated commands:

```bash
eva model          # Choose your LLM provider and model
eva tools          # Configure which tools are enabled
eva gateway setup  # Set up messaging platforms
eva config set     # Set individual config values
eva config get     # Inspect individual config values
eva setup          # Or run the full setup wizard to configure everything at once
```

Use `eva model` to select OpenRouter or a local Ollama model. If you already
have a profile, leave its directory in place. The `hermes` and `hermes-acp`
commands remain available to scripts that use them.

## Prerequisites

For the POSIX source script, provide Git, curl, tar, and SHA-256 utilities.
Windows can bootstrap its pinned Git for Windows archive when Git is absent.
The script always downloads its verified uv pin; a uv already on your PATH is never used.

Current first-party installations run on **Python 3.14**. The broader
`>=3.11,<3.15` range in `pyproject.toml` lets older Python installations
run the updater before PM switches them to 3.14; it does not promise current
runtime support on 3.11–3.13. PM selects the managed tool versions from
`pm/lock.json`; it does not adopt arbitrary system Node versions as the
installed runtime.

Source builds can require a native compiler and platform development libraries.
Building Electron from source adds Node native-module requirements. These
build prerequisites do not apply to installing a complete desktop package.
Linux Chromium also requires system libraries supplied by the distribution.

On glibc Linux, the managed Node.js links `libatomic.so.1`, which minimal
Debian, Ubuntu and RHEL-family images do not ship. When the library is
missing, the installer and `eva update` install the distro package
(`libatomic1` on apt and zypper, `libatomic` on dnf/yum and apk, `gcc-libs`
on pacman). They run the package manager directly as root, or as
`sudo -n` otherwise. An interactive run asks for your sudo password once,
before installing dependencies. `--non-interactive` runs never prompt. If
the install cannot run, the error names the exact command for the package
manager it found.

:::tip[Nix users]
Nix is **no longer an explicitly supported install path** (best-effort only). If you already use Nix (on NixOS, macOS, or Linux), there's a dedicated setup path with a Nix flake, declarative NixOS module, and optional container mode. See the **[Nix & NixOS Setup](./nix-setup.md)** guide.
:::

---

## Manual / Developer Installation

For a source checkout, start with the
[PM developer workflow](../reference/package-management.md#developer-workflow).
It covers activation, daily commands, dependency refresh, and current bootstrap limits.
[Development Setup](../developer-guide/contributing.md#development-setup) covers the separate test environment and checks.

---

## Non-Sudo / System Service User Installs

Run the source installer as the intended service user. Its home, tool store,
configuration, and launcher must belong to that user.

1. As an administrator, install the source-build prerequisites and any Linux
   libraries Chromium needs (only if the service will browse locally).
2. As the service user, follow [Quick Install](#quick-install) in this checkout.

3. Add the actual launcher directory to the service user's shell environment:

   ```bash
   export PATH="$HOME/.local/bin:$PATH"
   ```

4. Run `eva doctor` from that account. Use the installed wrapper, not a
   hardcoded `venv/bin/hermes` path.
5. For a Linux user service that must survive logout, `eva gateway install` tries non-root `loginctl enable-linger` automatically first. If your system denies non-root lingering, enable it once as an administrator:

   ```bash
   sudo loginctl enable-linger SERVICE_USER
   ```

The current source installer does not run Playwright's `--with-deps` step.
Apart from Node.js's `libatomic` (see Prerequisites), it does not install
system packages. PM manages tool binaries; the administrator supplies system
libraries. A service user without sudo gets the exact `libatomic` command to
ask an administrator to run. See
[Browser automation](../user-guide/features/browser.md) and
[Messaging Gateway](../user-guide/messaging/index.md).

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `eva: command not found` | Reload your shell (`source ~/.bashrc`) or check PATH |
| `API key not set` | Run `eva model` to configure your provider, or `eva config set OPENROUTER_API_KEY your_key` |
| Missing config after update | Run `eva config check` then `eva config migrate` |

For more diagnostics, run `eva doctor` — it will tell you exactly what's missing and how to fix it.

### Symlinked home directories and external storage

Eva supports a symlinked `HERMES_HOME` and symlinked home subdirectories,
including `hooks`, `skills`, `sessions`, and `logs`. During home initialization,
existing directory links are preserved, and permissions on linked directories
(and descendants such as `logs/curator`) are left to their owner.

If a link target is missing, inaccessible, or not a directory, initialization
stops with a storage error naming the path and link target. Eva does **not**
replace the link or create its missing target: doing so could write data onto
the local disk while an external or NAS volume is unmounted. Check the reported
link, restore the mount or correct its target, and verify access permissions
before retrying. For a deliberately new dotfiles target, create it yourself only
after confirming the intended storage is available.

`eva doctor` reports these failures as storage problems, not invalid YAML.
Keep your existing `config.yaml`; running `eva setup` is not the repair for an
unavailable directory. This is a directory-availability check, not a mount monitor:
an existing directory cannot establish that the intended volume is mounted.

## Install method auto-detection

The update owner depends on the running installation, not only its data home.
Source checkouts use the managed Git update path. Desktop bundles, Docker,
Nix, and Termux packages retain their package owner's update mechanism.
`eva doctor` reports installation provenance. See
[Updating & Uninstalling](./updating.md) before changing package-owned files.
