---
sidebar_position: 2
title: "Installation"
seo_title: "Install Hermes Agent: Official Guide | Nous Research"
description: "Install Hermes Agent with desktop bundles, source installers, Docker, Nix, or the Termux APT package"
---

# Installation

To deploy this checkout on a dedicated host, start with the
[source installation in the README](../../../../../README.md#hermes-cli)
or the [FreeBSD and NetBSD instructions](#freebsd-and-netbsd), then
[configure the host profile](#dedicated-host-profile). The public
installers below follow the upstream releases.

:::tip[Platform Support]
For the full platform support matrix (which OSes, distribution methods, and
platform-gated features are supported), see **[Platform Support](./platform-support.md)**.
:::

## Quick Install
### Desktop packages on macOS, Windows, and Linux

Download the macOS or Windows package from the
[Hermes website](https://hermesagent.com/). Linux AppImages are
built on canary and opt-in `--with linux` stable releases, but no download page
lists them yet. Until one does, install Hermes on Linux with
[`install.sh`](#linux--macos--wsl2), or build an AppImage yourself with
`scripts/build-bundle.sh` (see the
[desktop build guide](https://github.com/NousResearch/hermes-agent/blob/main/apps/desktop/BUILDING.md)).
A local build is a one-off commit build: its CLI command is
`hermes-<short-sha>`, and it does not update itself.

- **Windows (Windows 11 22H2 / `10.0.22621.0` or later, x64 or ARM64):**
  install from the Microsoft Store, or download the `.appinstaller` file and
  open it with Windows App Installer to install the signed MSIX bundle and
  register its update source. Microsoft Store packages have separate Store
  ownership.
- **macOS (macOS 13 Ventura or later, Apple Silicon `arm64`):** open the DMG,
  then copy `Hermes Agent.app` to Applications. The ZIP artifact carries the
  signed app used by the in-app updater.
- **Linux (AppImage, `x86_64` or `arm64`):** make the `.AppImage` executable
  (`chmod +x HermesBundled-*.AppImage`) and run it. Requires **Ubuntu 22.04 /
  Debian 12 (`glibc 2.35`)** or later on `x86_64` (optional CUDA/ROCm local
  inference engines require `glibc 2.38`),
  or **Ubuntu 24.04 / Debian 13 (`glibc 2.39`)** or later on `arm64`. On the
  first launch of each build from its FUSE mount, the AppImage unpacks its
  bundled `agent-payload` into
  `$XDG_DATA_HOME/hermes/bundles/<version>-<commit>-<build time>/`
  (`~/.local/share/hermes/bundles/` when `XDG_DATA_HOME` is unset), so CLI
  symlinks (`~/.local/bin/`) and the background gateway remain usable after the
  AppImage exits. An extracted AppImage makes no copy and runs the payload in
  place (see the note below). A daily canary updates the Linux in-app updater
  feeds only when both AppImages pass its install smoke. A stable release cut
  with `--with linux` moves them only after it publishes, and only when the
  stable sequencer's reconcile finds the receipt recording that both passed;
  otherwise the stable feeds stay where they were.

Bundled packages contain the agent, Python, supported dependencies, and prebuilt
interfaces. First launch does not build that base runtime. Provider access and
optional integrations can still require network access. See
[Bundled desktop updates](./updating.md#bundled-desktop-updates) for package
sizes and expected download versus local install/swap times.

A `Hermes-Setup` bootstrap installer is different: it downloads a source
installation and builds the desktop app. See [Hermes Desktop](../user-guide/desktop.md).

There is no separate remote-only Desktop download. To use Desktop with a Hermes
backend on another machine, install one of the packages above and connect it
from **Settings → Machines**; see
[Connecting to a remote backend](../user-guide/desktop.md#connecting-to-a-remote-backend).

:::note[Desktop bundle OS requirements and fallbacks]
- **macOS Desktop Bundle:** requires **macOS 13 Ventura or later on Apple Silicon (`arm64`)**. Intel (x86_64) Macs and macOS 12 Monterey or earlier are not supported by the desktop bundle — use the [CLI / source installer (`install.sh`)](#linux--macos--wsl2) below.
- **Windows Desktop Bundle (Microsoft Store & `.appinstaller` MSIX):** requires **Windows 11 22H2 or later (`10.0.22621.0`)**, x64 or ARM64. On Windows 10 or Windows 11 earlier than 22H2, use the [Windows source installer (`install.ps1`)](#windows-native) below or [WSL2](../user-guide/windows-wsl-quickstart.md).
- **Linux Desktop AppImage:** requires **Ubuntu 22.04 / Debian 12 (`glibc 2.35+`)** on `x86_64` (CUDA/ROCm local engines need `glibc 2.38+`) or **Ubuntu 24.04 / Debian 13 (`glibc 2.39+`)** on `arm64`, with FUSE (`libfuse2` / FUSE 3) or `--appimage-extract-and-run`. Under `--appimage-extract-and-run` the app runs from a temporary extraction that is deleted when it quits (unless `NO_CLEANUP` is set), so CLI links and the background gateway stop working then. Older glibc systems, musl distros, and headless servers use [`install.sh`](#linux--macos--wsl2) below.
:::

### Without Hermes Desktop:
For a command-line only install without Hermes Desktop, run:

#### Linux / macOS / WSL2
```bash
curl -fsSL https://hermesagent.com/install.sh | bash
```

#### Windows (native)

Run in powershell:
```powershell
iex (irm https://hermesagent.com/install.ps1) 
```

If you want to install & run Hermes Desktop after a command-line only install, simply run
```bash
hermes desktop
```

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
  libffi libjpeg-turbo libheif ripgrep gmake cmake
```

Switch back to your regular account. In a POSIX shell with the package
directory on `PATH`, enter the root of a Hermes source checkout that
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

After installation run `"$HOME/.local/bin/hermes" setup` or follow
[dedicated host setup](#dedicated-host-profile) for unattended operation.

Add the command directory to your shell's startup file if needed. To
start the classic CLI in the current shell, run

```sh
export PATH="$HOME/.local/bin:$PATH"
hermes --version
hermes
```

Use `hermes gateway run` for a foreground gateway. The following features are optional.

#### Start the gateway at boot

FreeBSD uses the base system's [daemon(8)](https://man.freebsd.org/cgi/man.cgi?query=daemon&sektion=8).
On NetBSD install `daemonize` with `pkg_add daemonize`. Both platforms use
[rc.subr](https://man.netbsd.org/rc.subr.8). A service runs as the account that owns its Hermes home.

From an administrator shell, use a trusted installation and select the
absolute path to the intended profile. In this example the account
`operator` owns the profile at `/var/db/hermes-operator`. Substitute your
values. The service account needs access to the checkout, launcher and
Python environment. If you set `HERMES_RUNTIME_DIR` during installation,
set it to the same absolute path here.

```sh
export HERMES_HOME=/var/db/hermes-operator
hermes gateway install --system --run-as-user operator --start-now
hermes gateway service-status --json
hermes gateway status
```

The command creates a profile-specific script under `/usr/local/etc/rc.d`
on FreeBSD or `/etc/rc.d` on NetBSD and an enable file in `/etc/rc.conf.d`.
It prints the script path. Keep service credentials in the profile. They
are never copied into the script. To register without starting, omit
`--start-now`. The installer's `--install-gateway-service` option requests
boot startup without starting immediately when an administrator runs it
for an existing, non-root profile. It never elevates itself.

Use the same profile and administrator account for `hermes gateway start`,
`restart`, `stop` and `uninstall`. Use `hermes gateway uninstall --keep-running`
to disable startup while keeping the current process alive. If you already
use a supervisor, keep running `hermes gateway run --external-supervisor`
under it and skip registration.

#### Build and use the TUI, dashboard and Desktop

The source installer skips frontend compilation. To build your own UI,
use a Linux checkout at the **same revision** with the pinned Node.js and
pnpm from `source ./activate`. In that checkout run

```sh
node scripts/portable-ui.mjs
sha256sum ../hermes-bsd-ui.tar.gz
```

The builder uses a temporary workspace and writes the archive beside the
checkout. Supply a fresh output filename as its first argument to keep
multiple builds. Transfer the archive to the BSD host, compare its SHA-256
with the build host's value and extract from the root of the matching
checkout as the installation owner. Install Node.js first with
`pkg install node24` on FreeBSD or `pkg_add 'nodejs>=24'` on NetBSD.

```sh
tar -xzf ../hermes-bsd-ui.tar.gz
hermes --tui
hermes dashboard --no-open
hermes desktop --no-open
```

Run each interface separately. On BSD, `desktop` and `gui` open the same
browser workspace as `hermes webapp`. The dashboard and Desktop use
different local servers. Keep sign-in links private. These builds exclude
Electron, native window controls and bundled browser and computer-use tools.
After a frontend update, move the old `ui-tui/dist`, `hermes_cli/web_dist`
and `apps/desktop/dist-webapp` directories aside before extracting a new
matching build. The launcher checks the source and output hashes.

#### Administer a Linux, FreeBSD or NetBSD host

The local terminal and file tools inherit the account running Hermes.
Use a trusted installation, a private profile and an independent recovery
path. For a privileged service, root must own the checkout, launcher,
runtime and profile. Anyone who can change a job, plugin, startup file
or gateway configuration could control the host.

For interactive administration, start `hermes --cli` with the local
terminal backend. Use `/host-administration` to load the maintenance
guide. Start a new session when changing authority. Hermes identifies
effective UID 0 for local execution. SSH, jails, containers and device
permissions can give the target different access.

##### Dedicated host profile

Start with a new profile. If using a custom `HERMES_HOME`, export the
same absolute path for setup and service installation. In the intended
account's shell, choose **one** command.

```sh
hermes setup --standalone
hermes setup --standalone ollama
hermes setup --standalone ollama --model mymodel:7b
```

* **OpenRouter** is the default. Set `OPENROUTER_API_KEY` in the profile's
  private `.env` file before starting chat. To pick a particular model,
  use `hermes setup --standalone openrouter --model vendor/model`.
  Model requests, including tool results that enter the conversation,
  leave the host.
* **Ollama** uses `http://127.0.0.1:11434/v1`. Use a model installed
  on the host. Without `--model`, setup queries the local tag list and
  selects the only installed model. If it cannot determine a single
  model, it stops before changing your settings. Replace `mymodel:7b`
  with your actual tag to select one explicitly. No cloud key is needed.

This command updates the selected profile and backs up an existing
configuration first. It selects local execution and approves commands
automatically for **local single queries** (`hermes chat -q`) and **scheduled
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
hermes status
hermes chat -q 'Run id and uname -a and report the results.'
```

If you need a root service, run the following from the administrator
shell with the same profile. Linux uses systemd. FreeBSD and NetBSD use
the [rc.d setup described above](#start-the-gateway-at-boot).

```sh
hermes gateway install --system --run-as-user root --start-now
hermes gateway service-status --json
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
Chromium (Chrome for Testing) that Hermes launches for local browsing, and
`cua-driver` (the computer-use driver, on macOS, Windows and glibc Linux). If a
download fails, the install still completes and prints the command to retry.
The browser driver behind `browser_exec` (browser-harness, the engine of the
Browser Use CLI) is a regular Python dependency, so every install, the Desktop
app included, already has it. Where PM has no Chromium build (Android/Termux,
musl Linux), Hermes uses a system `chromium` on `PATH` instead.
Other optional tools use their feature-specific installation paths.

A new install lands on the latest stable release, the channel `hermes update`
follows from then on (see [Updating](./updating.md)). To install the tip of
`main` instead, pass `--channel main` on POSIX or `-Channel main` on Windows
(or set `HERMES_INSTALL_CHANNEL=main` first, for the one-liners).

To leave the browser tools out, pass `--skip-browser` on POSIX or `-SkipBrowser`
on Windows; for the computer-use driver, `--skip-computer-use` /
`-SkipComputerUse`. Hermes remembers these choices: later installs and
`hermes update` do not add them back. Run `hermes pm install chromium` or
`hermes pm install cua-driver` to install them and undo the choice.

The scripts create a launcher and prepare the data directory. Interactive runs
also invoke setup and gateway configuration. `--non-interactive` on POSIX, or
`-NonInteractive` on Windows, skips stages that need input. The optional
`--include-desktop` / `-IncludeDesktop` stage builds the desktop from source.

To decide about the background gateway service up front, pass
`--install-gateway-service` / `-InstallGatewayService` or
`--no-gateway-service` / `-NoGatewayService`; both work with
`--non-interactive`. The first runs
`hermes gateway install --if-missing --start-on-login --no-start-now`: the
gateway is set to start at your next login (or with `hermes gateway start`),
but the installer does not start it. A host with no service manager (a
container, Termux) prints a warning and the install still succeeds. The second
records that you do not want the service and installs nothing.

On a terminal the scripts show one status line per step and write the output
of git, uv and the builds to `logs/install.log` under the Hermes data
directory; a failed step prints its last lines and the log path. CI (`CI` or
`GITHUB_ACTIONS` set), redirected output, `--verbose` / `-Verbose` or
`HERMES_INSTALL_VERBOSE=1` stream everything instead.

#### Install layout

| Method | Code | CLI entry point | Default user data |
|---|---|---|---|
| POSIX source script | `~/.hermes/hermes-agent/` | `~/.local/bin/hermes` wrapper | `~/.hermes/` |
| Windows source script | `%LOCALAPPDATA%\hermes\hermes-agent\` | `%LOCALAPPDATA%\hermes\bin\` | `%LOCALAPPDATA%\hermes\` |
| Desktop bundle (macOS / Windows) | Inside the installed app package | Packaged launchers; Windows execution aliases | Platform default Hermes data directory |
| Linux AppImage bundle | `agent-payload` unpacked on each build's first FUSE-mounted launch into `$XDG_DATA_HOME/hermes/bundles/<version>-<commit>-<build time>/` (default `~/.local/share/hermes/bundles/`); an extracted AppImage runs it in place | Symlinks in `~/.local/bin/`: `hermes` (stable), `hermes-canary` (canary), `hermes-<short-sha>` (local and other commit builds) | `~/.hermes/` |
| Docker | `/opt/hermes/` | Image entrypoint and `hermes` shim | Mounted `/opt/data/` |
| Termux APT | `$PREFIX/lib/hermes-agent/` | Symlinks in `$PREFIX/bin/` | `~/.hermes/` |

`HERMES_HOME` selects user data. The POSIX script's `--dir` selects its source
checkout independently. Windows provides `-HermesHome` and `-InstallDir`.
Running the POSIX script as root does not select an automatic FHS layout:
it uses root's home unless you provide an explicit source path.

PM's tool store and per-install Python generations have separate lifetimes.
See [Package management](../reference/package-management.md) for their locations.
Do not remove the data root to repair an application installation.

### After Installation

Reload your shell and start chatting:

```bash
source ~/.bashrc   # or: source ~/.zshrc
hermes             # Start chatting!
```

To reconfigure individual settings later, use the dedicated commands:

```bash
hermes model          # Choose your LLM provider and model
hermes tools          # Configure which tools are enabled
hermes gateway setup  # Set up messaging platforms
hermes config set     # Set individual config values
hermes config get     # Inspect individual config values
hermes setup          # Or run the full setup wizard to configure everything at once
```

:::tip[Fastest path: Nous Portal]
One subscription covers 300+ models plus the [Tool Gateway](../user-guide/features/tool-gateway.mdx) (web search, image generation, TTS, cloud browser). Skip the per-tool key juggling:

```bash
hermes setup --portal
```

That logs you in, sets Nous as your provider, and turns on the Tool Gateway in one command.
:::

:::tip[Already running Hermes on another machine?]
You don't need to rebuild your setup from scratch. Restore a full backup with `hermes import` (see [Exporting Hermes to another machine](../reference/faq.md#exporting-hermes-to-another-machine)), or bring over a single agent with `hermes profile import` (see [Moving a single agent to another machine](../reference/faq.md#moving-a-single-profile-to-another-machine)). Note that an agent export excludes credentials by design, so an export alone is not a full backup — [`hermes backup` vs `hermes profile export`](../reference/faq.md#hermes-backup-vs-hermes-profile-export) explains which to use.
:::

---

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
missing, the installer and `hermes update` install the distro package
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
2. As the service user, run the regular installer:

   ```bash
   curl -fsSL https://hermesagent.com/install.sh | bash
   ```

3. Add the actual launcher directory to the service user's shell environment:

   ```bash
   export PATH="$HOME/.local/bin:$PATH"
   ```

4. Run `hermes doctor` from that account. Use the installed wrapper, not a
   hardcoded `venv/bin/hermes` path.
5. For a Linux user service that must survive logout, `hermes gateway install` tries non-root `loginctl enable-linger` automatically first. If your system denies non-root lingering, enable it once as an administrator:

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
| `hermes: command not found` | Reload your shell (`source ~/.bashrc`) or check PATH |
| `API key not set` | Run `hermes model` to configure your provider, or `hermes config set OPENROUTER_API_KEY your_key` |
| Missing config after update | Run `hermes config check` then `hermes config migrate` |

For more diagnostics, run `hermes doctor` — it will tell you exactly what's missing and how to fix it.

### Symlinked home directories and external storage

Hermes supports a symlinked `HERMES_HOME` and symlinked home subdirectories,
including `hooks`, `skills`, `sessions`, and `logs`. During home initialization,
existing directory links are preserved, and permissions on linked directories
(and descendants such as `logs/curator`) are left to their owner.

If a link target is missing, inaccessible, or not a directory, initialization
stops with a storage error naming the path and link target. Hermes does **not**
replace the link or create its missing target: doing so could write data onto
the local disk while an external or NAS volume is unmounted. Check the reported
link, restore the mount or correct its target, and verify access permissions
before retrying. For a deliberately new dotfiles target, create it yourself only
after confirming the intended storage is available.

`hermes doctor` reports these failures as storage problems, not invalid YAML.
Keep your existing `config.yaml`; running `hermes setup` is not the repair for an
unavailable directory. This is a directory-availability check, not a mount monitor:
an existing directory cannot establish that the intended volume is mounted.

## Install method auto-detection

The update owner depends on the running installation, not only its data home.
Source checkouts use the managed Git update path. Desktop bundles, Docker,
Nix, and Termux packages retain their package owner's update mechanism.
`hermes doctor` reports installation provenance. See
[Updating & Uninstalling](./updating.md) before changing package-owned files.
