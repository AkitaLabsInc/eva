#!/usr/bin/env bash
# Install Eva on a remote host over SSH.
#
#   scripts/vps_install.sh [options] [user@]host
#
# Runs from the operator's workstation. It probes the remote host, installs
# the missing prerequisites (git, curl, and bash on BSD), runs the source
# installer non-interactively, applies the standalone host profile, and
# installs the gateway as a system service. Nothing is elevated unless the
# SSH account is not root: then passwordless sudo is required on the host.
#
# Options:
#   --channel stable|main    Installer channel (default: main)
#   --branch NAME            Git branch to install
#   --commit SHA             Pin one commit (mutually exclusive with --branch)
#   --dir PATH               Remote checkout (default: <eva-home>/hermes-agent)
#   --eva-home PATH          Remote Eva home (default: ~/.eva)
#   --provider NAME          Standalone provider: openrouter (default) or ollama
#   --model NAME             Model for eva setup --standalone
#   --skip-browser           Do not install Chromium
#   --skip-computer-use      Do not install the computer-use driver
#   --include-desktop        Install the Desktop bundle too
#   --no-service             Do not install or start the gateway service
#   --no-setup               Do not apply eva setup --standalone
#   --ssh-opt OPTION         Extra ssh option, one argument (repeatable),
#                            e.g. --ssh-opt=-p2222 --ssh-opt=-oBatchMode=no
#   --dry-run                Print the remote commands without running them
#   -h, --help               Show this help
set -euo pipefail

usage() {
    awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
    exit "${1:-0}"
}

die() {
    printf 'vps_install: %s\n' "$*" >&2
    exit 2
}

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)

host=
channel=main
branch=
commit=
dir=
eva_home=
provider=openrouter
model=
skip_browser=false
skip_computer_use=false
include_desktop=false
service=true
setup_host=true
dry_run=false
ssh_opts=()

while [ $# -gt 0 ]; do
    case "$1" in
        --channel=*|--branch=*|--commit=*|--dir=*|--eva-home=*|--provider=*|--model=*|--ssh-opt=*)
            set -- "${1%%=*}" "${1#*=}" "${@:2}" ;;
    esac
    case "$1" in
        --channel) channel=${2:?--channel needs a value}; shift 2 ;;
        --branch) branch=${2:?--branch needs a value}; shift 2 ;;
        --commit) commit=${2:?--commit needs a value}; shift 2 ;;
        --dir) dir=${2:?--dir needs a value}; shift 2 ;;
        --eva-home) eva_home=${2:?--eva-home needs a value}; shift 2 ;;
        --provider) provider=${2:?--provider needs a value}; shift 2 ;;
        --model) model=${2:?--model needs a value}; shift 2 ;;
        --skip-browser) skip_browser=true; shift ;;
        --skip-computer-use) skip_computer_use=true; shift ;;
        --include-desktop) include_desktop=true; shift ;;
        --no-service) service=false; shift ;;
        --no-setup) setup_host=false; shift ;;
        --ssh-opt) ssh_opts+=("${2:?--ssh-opt needs a value}"); shift 2 ;;
        --dry-run) dry_run=true; shift ;;
        -h|--help) usage 0 ;;
        -*) die "unknown option $1" ;;
        *)
            [ -z "$host" ] || die "one host at a time (got $host and $1)"
            host=$1
            shift
            ;;
    esac
done

[ -n "$host" ] || usage 2
case "$channel" in main|stable) ;; *) die "--channel must be main or stable, not $channel" ;; esac
case "$provider" in openrouter|ollama) ;; *) die "--provider must be openrouter or ollama, not $provider" ;; esac
[ -z "$branch" ] || [ -z "$commit" ] || die "--branch and --commit are mutually exclusive"

SSH=(ssh -o BatchMode=yes)
if [ ${#ssh_opts[@]} -gt 0 ]; then SSH+=("${ssh_opts[@]}"); fi

say() { printf '==> %s\n' "$*"; }

probe_value() { printf '%s\n' "$probe" | sed -n "s/^$1=//p" | head -n 1; }

say "Probing $host"
probe=$("${SSH[@]}" "$host" 'printf "os=%s\n" "$(uname -s)"
printf "uid=%s\n" "$(id -u)"
printf "user=%s\n" "$(id -un)"
printf "home=%s\n" "$HOME"
for c in git curl bash sudo; do printf "%s=%s\n" "$c" "$(command -v "$c" 2>/dev/null || true)"; done
for p in apt-get dnf yum zypper pacman apk pkg_add pkg; do if command -v "$p" >/dev/null 2>&1; then printf "pkgmgr=%s\n" "$p"; break; fi; done') \
    || die "cannot reach $host over ssh"

os=$(probe_value os)
uid=$(probe_value uid)
remote_user=$(probe_value user)
remote_home=$(probe_value home)
pkgmgr=$(probe_value pkgmgr)
[ -n "$os" ] && [ -n "$remote_user" ] || die "could not read the remote host facts"

# Root owns a system service and package installs; other accounts need passwordless sudo.
SUDO=""
if [ "$uid" != 0 ]; then
    [ -n "$(probe_value sudo)" ] || die "$host: ssh as root, or install sudo on the host"
    SUDO="sudo -n "
fi

# Remote paths, resolved against the remote account's home.
expand_remote() {
    case "$1" in
        "~") printf '%s' "$remote_home" ;;
        "~/"*) printf '%s/%s' "${remote_home%/}" "${1#\~/}" ;;
        *) printf '%s' "$1" ;;
    esac
}
[ -z "$eva_home" ] || eva_home=$(expand_remote "$eva_home")
[ -z "$dir" ] || dir=$(expand_remote "$dir")
if [ -z "$eva_home" ]; then eva_home="${remote_home%/}/.eva"; fi
if [ -z "$dir" ]; then dir="${eva_home%/}/hermes-agent"; fi
evabin="$dir/.hermes/bin/hermes"

say "Remote: $os, account $remote_user (uid $uid), Eva home $eva_home"

# Missing prerequisites, installed with the host's own package manager.
missing=()
for tool in git curl bash; do
    [ -n "$(probe_value "$tool")" ] || missing+=("$tool")
done

prereq_command() {
    local names=() tool list
    for tool in "${missing[@]}"; do
        case "$os:$tool" in
            NetBSD:git) names+=(git-base) ;;
            *) names+=("$tool") ;;
        esac
    done
    list="${names[*]}"
    case "$pkgmgr" in
        apt-get) printf '%senv DEBIAN_FRONTEND=noninteractive apt-get update -y && %senv DEBIAN_FRONTEND=noninteractive apt-get install -y %s' "$SUDO" "$SUDO" "$list" ;;
        dnf) printf '%sdnf install -y %s' "$SUDO" "$list" ;;
        yum) printf '%syum install -y %s' "$SUDO" "$list" ;;
        zypper) printf '%szypper --non-interactive install %s' "$SUDO" "$list" ;;
        pacman) printf '%spacman -Sy --noconfirm --needed %s' "$SUDO" "$list" ;;
        apk) printf '%sapk add --no-cache %s' "$SUDO" "$list" ;;
        pkg_add) printf '%spkg_add %s' "$SUDO" "$list" ;;
        pkg) printf '%senv ASSUME_ALWAYS_YES=yes pkg install -y %s' "$SUDO" "$list" ;;
        *) printf '' ;;
    esac
}

if [ ${#missing[@]} -gt 0 ]; then
    command=$(prereq_command)
    [ -n "$command" ] || die "$host: no package manager found to install ${missing[*]} (install them and re-run)"
    say "Installing prerequisites: ${missing[*]}"
    if $dry_run; then
        printf '  ssh %s %s\n' "$host" "$command"
    else
        "${SSH[@]}" "$host" "$command"
        refresh=$("${SSH[@]}" "$host" 'for c in git curl bash; do printf "%s=%s\n" "$c" "$(command -v "$c" 2>/dev/null || true)"; done')
        for tool in git curl bash; do
            if [ -z "$(printf '%s\n' "$refresh" | sed -n "s/^$tool=//p")" ]; then
                die "$host: $tool is still missing after the package install"
            fi
        done
    fi
fi

quoted() { printf '%q ' "$@"; }

env_prefix="HERMES_HOME=$(printf '%q' "$eva_home")"

installer_args=(--non-interactive --channel "$channel" --no-gateway-service
    --eva-home "$eva_home" --dir "$dir")
if $skip_browser; then installer_args+=(--skip-browser); fi
if $skip_computer_use; then installer_args+=(--skip-computer-use); fi
if $include_desktop; then installer_args+=(--include-desktop); fi
if [ -n "$branch" ]; then installer_args+=(--branch "$branch"); fi
if [ -n "$commit" ]; then installer_args+=(--commit "$commit"); fi

installer_command="$env_prefix bash -s -- $(quoted "${installer_args[@]}")"
if $dry_run; then
    printf '  ssh %s %s < scripts/install.sh\n' "$host" "$installer_command"
else
    say "Installing Eva (channel $channel${branch:+, branch $branch}${commit:+, commit $commit})"
    "${SSH[@]}" "$host" "$installer_command" < "$here/install.sh"
fi

if $setup_host; then
    setup_command="$env_prefix $(printf '%q' "$evabin") setup --standalone $provider"
    if [ -n "$model" ]; then setup_command+=" --model $(printf '%q' "$model")"; fi
    if $dry_run; then
        printf '  ssh %s %s\n' "$host" "$setup_command"
    else
        say "Applying the standalone host profile ($provider)"
        "${SSH[@]}" "$host" "$setup_command"
    fi
fi

if $service; then
    service_command="${SUDO}$env_prefix $(printf '%q' "$evabin") gateway install --system --run-as-user $(printf '%q' "$remote_user") --start-now"
    if $dry_run; then
        printf '  ssh %s %s\n' "$host" "$service_command"
    else
        say "Installing the gateway system service"
        "${SSH[@]}" "$host" "$service_command"
    fi
fi

if $dry_run; then
    say "Dry run: nothing was changed on $host"
    exit 0
fi

say "Verifying"
"${SSH[@]}" "$host" "$env_prefix $(printf '%q' "$evabin") gateway service-status --json" || true
"${SSH[@]}" "$host" "$env_prefix $(printf '%q' "$evabin") gateway status" || true

gateway_line="system service"
if ! $service; then gateway_line="not installed (--no-service)"; fi
model_line="$provider"
if [ -n "$model" ]; then model_line="$provider ($model)"; fi

cat <<EOF

Eva is installed on $host.

  Eva home   $eva_home
  Checkout   $dir
  Gateway    $gateway_line
  Model      $model_line

Next steps
  1. Store the provider key in the Eva home .env (secrets only):
       OPENROUTER_API_KEY=...        # openrouter
  2. Serve the webapp on the host's loopback and tunnel it from here:
       ssh $host 'HERMES_HOME=$eva_home $evabin webapp --no-open'
       ssh -N -L 9120:127.0.0.1:9120 $host      # then open http://127.0.0.1:9120
  3. Inspect the host:
       ssh $host 'HERMES_HOME=$eva_home $evabin host'
EOF
