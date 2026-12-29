# VPN with Eva (WireGuard and Tailscale)

Eva treats this host's network links as part of her body. The bundled `eva vpn` command detects, installs, reports and controls WireGuard and Tailscale without printing private keys or authentication secrets.

## Install tooling

Fresh installs run `eva vpn install --from-installer` as a best-effort completion step. To opt out, add `vpn.install_on_setup: false` to `config.yaml` before running setup (a pre-existing config file is honored; the installer's config stage runs before completion). Run the command manually at any time:

```bash
eva vpn install
```

Eva prefers the host package manager (`pkgin` on NetBSD, `pkg`/`pkg_add` on BSD, `apt-get`, `dnf`, `zypper`, `apk`, `pacman`, Homebrew, winget or Chocolatey). When a provider has no package, Eva builds the latest Go module (`@latest`) when the Go toolchain is available.

## Inspect and configure

```bash
eva vpn status
eva vpn status --json
```

Configuration lives in `config.yaml` under `vpn`:

```yaml
vpn:
  install_on_setup: true
  wireguard:
    enabled: false
    interface: wg0
    config: ""
    auto_start: true
  tailscale:
    enabled: false
    hostname: ""
    accept_routes: false
    auto_start: true
```

WireGuard configs are read from `vpn.wireguard.config` or `/etc/wireguard/<interface>.conf`. Keep them at mode `0600`; Eva warns when a config is group or world readable. Tailscale authentication uses the `TAILSCALE_AUTHKEY` (or `TS_AUTHKEY`) environment variable, never an argument or config file.

## Bring links up and down

Preview commands first with `--dry-run`:

```bash
eva vpn up wireguard --dry-run
eva vpn up wireguard --interface wg0 --config /etc/wireguard/wg0.conf
eva vpn up tailscale --hostname eva-host --accept-routes
eva vpn down wireguard
eva vpn down tailscale
```

`up` and `down` need root or passwordless `sudo`; non-interactive sessions report when privilege escalation is unavailable instead of prompting.

### On NetBSD

NetBSD has no `wg` cloner, so a WireGuard link is a `tun(4)` device (`tun0`, `tun1`, …) owned by `wireguard-go`, not a `wgN` interface. `eva vpn up wireguard` takes the first free `tunN` (unless `--interface` already names a `tun` device), assigns the config's `Address` and MTU 1420 to it, starts `wireguard-go tunN`, then applies the peers with `wg setconf`. The config still needs an `Address:` line — an unaddressed `tun` carries no traffic.

`eva vpn down wireguard` resolves the device by `--interface`, by the config's address, or by the single running `wireguard-go`, stops the daemon and only then destroys the device: destroying a `tun` that a daemon still holds panics the kernel. If the daemon does not exit, the device is left up and the reason reported.
