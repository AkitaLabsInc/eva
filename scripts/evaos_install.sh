#!/bin/sh
# Install EvaOS on this NetBSD host.
#
#   sh scripts/evaos_install.sh [options]
#
# Run as root on a freshly installed NetBSD machine. Installs the native
# packages, clones Eva into /srv/eva-agent, runs the source installer with
# HERMES_HOME=/srv/eva-home, applies the standalone host profile, installs the
# gateway system service and the EvaOS monitor, then runs the commissioning
# check. With --dry-run it prints the commands and changes nothing.
#
# Options:
#   --dir PATH              Checkout directory (default: /srv/eva-agent)
#   --eva-home PATH         Eva home (default: /srv/eva-home)
#   --repo URL              Eva git repository
#   --branch NAME           Check out this branch
#   --commit SHA            Pin one commit
#   --provider NAME         openrouter (default) or ollama
#   --model NAME            Model for eva setup --standalone
#   --ui-bundle PATH        Portable UI bundle to unpack over the checkout
#   --appliance             Also apply scripts/netbsd_appliance.sh
#   --skip-browser          Do not install Chromium
#   --skip-computer-use     Do not install the computer-use driver
#   --no-service            Do not install or start the gateway service
#   --no-setup              Do not apply eva setup --standalone
#   --dry-run               Print the commands without running them
#   -h, --help              Show this help
set -eu

usage() {
    awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
    exit "${1:-0}"
}

die() {
    printf 'evaos_install: %s\n' "$*" >&2
    exit 2
}

say() {
    printf '==> %s\n' "$*"
}

dir=/srv/eva-agent
eva_home=/srv/eva-home
repo=https://github.com/AkitaLabsInc/eva.git
branch=
commit=
provider=openrouter
model=
ui_bundle=
appliance=false
service=true
setup_host=true
skip_browser=false
skip_computer_use=false
dry_run=false

while [ $# -gt 0 ]; do
    case "$1" in
        --dir) dir=${2:?--dir needs a value}; shift 2 ;;
        --eva-home) eva_home=${2:?--eva-home needs a value}; shift 2 ;;
        --repo) repo=${2:?--repo needs a value}; shift 2 ;;
        --branch) branch=${2:?--branch needs a value}; shift 2 ;;
        --commit) commit=${2:?--commit needs a value}; shift 2 ;;
        --provider) provider=${2:?--provider needs a value}; shift 2 ;;
        --model) model=${2:?--model needs a value}; shift 2 ;;
        --ui-bundle) ui_bundle=${2:?--ui-bundle needs a value}; shift 2 ;;
        --appliance) appliance=true; shift ;;
        --skip-browser) skip_browser=true; shift ;;
        --skip-computer-use) skip_computer_use=true; shift ;;
        --no-service) service=false; shift ;;
        --no-setup) setup_host=false; shift ;;
        --dry-run) dry_run=true; shift ;;
        -h|--help) usage 0 ;;
        *) die "unknown option $1" ;;
    esac
done

[ -z "$branch" ] || [ -z "$commit" ] || die "--branch and --commit are mutually exclusive"
case "$provider" in openrouter|ollama) ;; *) die "--provider must be openrouter or ollama, not $provider" ;; esac

[ "$(uname -s)" = NetBSD ] || die "evaos_install runs on NetBSD only."
[ "$(id -u)" = 0 ] || die "Run as root."
if [ -n "$ui_bundle" ] && [ ! -f "$ui_bundle" ]; then die "no such UI bundle: $ui_bundle"; fi

run() {
    if $dry_run; then
        printf '  %s\n' "$*"
    else
        "$@"
    fi
}

say "Installing the NetBSD packages EvaOS needs"
PATH="$PATH:/usr/pkg/bin:/usr/pkg/sbin:/usr/sbin"
export PATH
set --
for package in bash python314 py314-uv git-base curl rust-bin pkgconf libffi libjpeg-turbo libheif ripgrep gmake cmake daemonize; do
    if ! pkg_info -qe "$package-[0-9]*" 2>/dev/null; then
        set -- "$@" "$package"
    fi
done
if [ "$#" -gt 0 ]; then
    # A stock system may only have the base package tools. Respect the operator's package mirror.
    pkg_add=$(command -v pkg_add || printf '%s' /usr/sbin/pkg_add)
    if [ -x /usr/pkg/sbin/pkg_add ]; then pkg_add=/usr/pkg/sbin/pkg_add; fi
    release=$(uname -r)
    packages=${PKG_PATH:-https://cdn.netbsd.org/pub/pkgsrc/packages/NetBSD/$(uname -p)/${release%%_*}/All/}
    run env PKG_PATH="$packages" "$pkg_add" "$@"
fi

say "Fetching the Eva checkout into $dir"
if [ -d "$dir/.git" ]; then
    say "Using the existing checkout at $dir"
else
    run mkdir -p "$(dirname "$dir")"
    set -- git clone --filter=blob:none
    if [ -n "$branch" ]; then set -- "$@" --branch "$branch"; fi
    run "$@" "$repo" "$dir"
    if [ -n "$commit" ]; then run git -C "$dir" checkout "$commit"; fi
fi

set -- --dir "$dir" --eva-home "$eva_home" --non-interactive --no-gateway-service
if $skip_browser; then set -- "$@" --skip-browser; fi
if $skip_computer_use; then set -- "$@" --skip-computer-use; fi
if [ -n "$branch" ]; then set -- "$@" --branch "$branch"; fi
if [ -n "$commit" ]; then set -- "$@" --commit "$commit"; fi

say "Running the Eva installer"
run env HERMES_HOME="$eva_home" bash "$dir/scripts/install.sh" "$@"

if [ -n "$ui_bundle" ]; then
    say "Unpacking the portable UI bundle"
    run tar -xzf "$ui_bundle" -C "$dir"
fi

eva_bin="$dir/.hermes/bin/eva"
if ! $dry_run && [ ! -x "$eva_bin" ]; then eva_bin="$dir/.hermes/bin/hermes"; fi

if $setup_host; then
    say "Applying the standalone host profile ($provider)"
    set -- setup --standalone "$provider"
    if [ -n "$model" ]; then set -- "$@" --model "$model"; fi
    run env HERMES_HOME="$eva_home" "$eva_bin" "$@"
fi

if $service; then
    say "Installing the gateway system service"
    if $dry_run; then
        printf '  env HERMES_HOME=%s %s gateway install --system --run-as-user root --start-now\n' "$eva_home" "$eva_bin"
    else
        HERMES_HOME="$eva_home" "$eva_bin" gateway install --system --run-as-user root --start-now
    fi
fi

if [ "$dir" = /srv/eva-agent ] && [ "$eva_home" = /srv/eva-home ]; then
    say "Acknowledging the root role and installing the EvaOS monitor"
    if $dry_run; then
        printf '  env HERMES_HOME=%s %s config set security.root_access_acknowledged true\n' "$eva_home" "$eva_bin"
        printf '  env HERMES_HOME=%s %s host setup --apply\n' "$eva_home" "$eva_bin"
        if $appliance; then printf '  sh %s/scripts/netbsd_appliance.sh\n' "$dir"; fi
        printf '  sh %s/scripts/evaos_memory.sh --eva-home %s\n' "$dir" "$eva_home"
        printf '  env HERMES_HOME=%s %s host check\n' "$eva_home" "$eva_bin"
    else
        HERMES_HOME="$eva_home" "$eva_bin" config set security.root_access_acknowledged true
        HERMES_HOME="$eva_home" "$eva_bin" host setup --apply
        if $appliance; then sh "$dir/scripts/netbsd_appliance.sh"; fi
        say "Provisioning the memory archive tier"
        EVA_BIN="$eva_bin" sh "$dir/scripts/evaos_memory.sh" --eva-home "$eva_home"
        if ! HERMES_HOME="$eva_home" "$eva_bin" host check; then
            say "eva host check reported attention needed; rerun it on this host for the details"
        fi
    fi
else
    say "EvaOS monitor setup needs the /srv/eva-agent and /srv/eva-home layout; skipped"
fi

if $dry_run; then
    say "Dry run: nothing was changed"
    exit 0
fi

cat <<EOF

EvaOS is installed.

  Eva home   $eva_home
  Checkout   $dir

Next steps
  1. Store the provider key in the Eva home .env (secrets only):
       OPENROUTER_API_KEY=...
  2. Start the classic CLI or serve the webapp:
       eva
       eva webapp --no-open
EOF
