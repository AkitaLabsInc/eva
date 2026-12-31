#!/bin/sh
# Eva's NetBSD appliance baseline: verify or apply the host configuration a
# dedicated Eva box is installed with.
#
#   netbsd_appliance.sh              apply, then report what changed
#   netbsd_appliance.sh --check      report drift and exit 1, change nothing
#   netbsd_appliance.sh --root DIR   stage /etc and /boot.cfg under DIR, run no commands
#
# Managed: rc.conf services and a headless console, sysctl.conf redirects off
# with securelevel 1, a default-deny npf.conf with the blocklistd(8) hook and
# the QEMU webapp exception, sshd connection limits with the /etc/issue login
# banner, EvaOS MOTD and boot-menu branding, and no build-only packages left
# behind. Configuration files keep Eva's settings in a marked block, so a
# second run replaces only its own lines; /etc/motd and /etc/issue are generated
# display files. Sizing, sets and package contents are install-time decisions:
# see the NetBSD appliance section of
# apps/docs/content/en/getting-started/installation.md.
#
# EVA_EXT_IF names the external interface in npf.conf; otherwise it is read
# from the default route, and an empty value skips the npf.conf rewrite.
set -eu

BEGIN_MARK='# >>> eva appliance >>>'
END_MARK='# <<< eva appliance <<<'
SSH_KEYS='MaxAuthTries LoginGraceTime ClientAliveInterval ClientAliveCountMax AllowTcpForwarding Banner'
SSH_LINES='MaxAuthTries 3;LoginGraceTime 30;ClientAliveInterval 300;ClientAliveCountMax 2;AllowTcpForwarding local;Banner /etc/issue'
BUILD_ONLY='rust-bin go go127 cmake'

mode=apply
root=
while [ $# -gt 0 ]; do
    case "$1" in
        --check) mode=check ;;
        --root)
            shift
            root=${1:?--root needs a directory}
            ;;
        --help|-h)
            awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
            exit 0
            ;;
        *)
            echo "netbsd_appliance: unknown option $1" >&2
            exit 2
            ;;
    esac
    shift
done

if [ -n "$root" ]; then
    [ -d "$root" ] || { echo "netbsd_appliance: no such directory: $root" >&2; exit 2; }
    root=$(cd "$root" && pwd)
    etc=$root/etc
    boot_cfg=$root/boot.cfg
    if [ "$mode" = apply ]; then mkdir -p "$etc/ssh"; fi
elif [ "$mode" = apply ] && [ "$(id -u)" != 0 ]; then
    echo 'netbsd_appliance: run as root' >&2
    exit 2
else
    etc=/etc
    boot_cfg=/boot.cfg
fi

# A read-only check must also work when the caller cannot write to /etc.
tmp=$(mktemp -t eva-appliance.XXXXXXXX)
trap 'rm -f "$tmp"' EXIT

drift=no
blocked=no
note() { printf '%s\n' "$*"; }

# Install a staged file over the target, keeping the target's owner and mode.
replace() {
    target=$1
    if [ -f "$target" ] && cmp -s "$tmp" "$target"; then
        return 0
    fi
    drift=yes
    if [ "$mode" = check ]; then
        note "drift: $target"
        return 0
    fi
    if [ -f "$target" ]; then
        cat "$tmp" > "$target"
    else
        install -m 0644 "$tmp" "$target"
    fi
    note "updated: $target"
}

# Print the file without Eva's marked block.
strip_block() {
    awk -v b="$BEGIN_MARK" -v e="$END_MARK" '
        $0 == b { inblock = 1; next }
        inblock && $0 == e { inblock = 0; next }
        !inblock { print }
    ' "$1"
}

# Run the renderer in this shell so replace can propagate drift to the caller.
# Both files evaluate assignments in order, so the last block wins.
sync_block() {
    target=$1
    {
        if [ -f "$target" ]; then strip_block "$target"; fi
        printf '%s\n' "$BEGIN_MARK"
        "$2"
        printf '%s\n' "$END_MARK"
    } > "$tmp"
    replace "$target"
}

# Branded display files have no operator settings and carry no visible markers.
sync_file() {
    target=$1
    "$2" > "$tmp"
    replace "$target"
}

# True when the file holds rules outside Eva's marked block.
has_foreign_rules() {
    awk -v b="$BEGIN_MARK" -v e="$END_MARK" '
        $0 == b { inblock = 1; next }
        inblock && $0 == e { inblock = 0; next }
        inblock { next }
        !/^[ \t]*(#.*)?$/ { found = 1 }
        END { exit !found }
    ' "$1"
}

# True when boot.cfg already carries banner lines outside Eva's marked block.
has_foreign_banner() {
    awk -v b="$BEGIN_MARK" -v e="$END_MARK" '
        $0 == b { inblock = 1; next }
        inblock && $0 == e { inblock = 0; next }
        inblock { next }
        /^[ \t]*banner=/ { found = 1 }
        END { exit !found }
    ' "$1"
}

# A host may have disabled the tunnel after a kernel fault. Keep a local
# assignment in place, or retain the one in our block without sourcing rc.conf.
render_tailscaled() {
    [ -f "$etc/rc.d/tailscaled" ] || return 0
    if [ ! -f "$etc/rc.conf" ]; then
        printf '%s\n' 'tailscaled=YES'
        return 0
    fi
    awk -v b="$BEGIN_MARK" -v e="$END_MARK" '
        $0 == b { inblock = 1; next }
        $0 == e { inblock = 0; next }
        /^[[:space:]]*(export[[:space:]]+)?tailscaled=/ {
            if (!inblock) { custom = 1; exit }
            managed = $0
        }
        END { if (!custom) print (managed ? managed : "tailscaled=YES") }
    ' "$etc/rc.conf"
}

render_rc_conf() {
    cat <<'RC'
sshd=YES
ntpd=YES
ntpd_flags="-g"
ntpdate=NO
npf=YES
npf_rules="/etc/npf.conf"
npfd=YES
blocklistd=YES
RC
    render_tailscaled
    printf '%s\n' 'wscons=NO'
}

render_sysctl_conf() {
    cat <<'SYSCTL'
# Never accept or send ICMP redirects.
net.inet.icmp.rediraccept=0
net.inet.ip.redirect=0
# Do not wait for duplicate address detection at boot.
net.inet.ip.dad_count=0
net.inet6.ip6.dad_count=0
# Open-file ceiling above the 10000 default.
kern.maxfiles=32768
# Lock down /dev/mem, raw disks, module loading and sysctl writes. Applies at
# boot; a running system keeps the level it booted with until it reboots.
kern.securelevel=1
SYSCTL
}

render_motd() {
    cat <<'EVA_MOTD'
⠀⠀⠀⠀⠀⠀⠀⠀⠀⢀⣀⣤⠤⠖⠒⠒⠒⠂⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀  EvaOS
⠀⠀⠀⠀⠀⣀⣤⣴⠾⠋⠁⠀⠀⠀⠀⠀⠀⠀⡢⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀  Eva on NetBSD
⠀⠀⠀⠀⣠⣿⡿⠁⢀⣠⠖⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠑⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀  Akita Labs Inc.
⠀⠀⠀⣼⠟⠁⣠⣶⣿⣧⠄⠀⠀⠀⠀⠀⠀⠀⡀⠀⠀⠀⠀⠑⣄⠀⠀⠀⠀⠀⠀⠀
⠀⠀⣼⠃⠀⠘⡽⠋⠁⠀⠀⠀⠀⠀⠀⠀⠀⢰⣿⣆⠀⠀⠀⠀⠈⣧⠀⠀⠀⠀⠀⠀
⠀⢠⠃⠀⢀⡜⠀⠀⠀⠀⢠⠴⠖⠀⡠⠀⢀⣿⣿⣿⣆⠀⠀⠀⠠⣼⣧⠀⠀⠀⠀⠀
⠀⠈⠀⢀⣎⠄⠀⡀⡠⠚⠉⢀⣠⣄⣥⣾⣿⣿⣭⣭⣭⣄⠀⠀⠀⠈⠛⢧⠀⠀⠀⠀
⠀⠠⡴⠋⠀⠀⠀⠻⠀⠀⢀⠀⣤⢉⣿⣿⣿⣿⡏⠡⠀⡈⠁⠀⠀⠀⠲⣄⠙⠀⠀⠀
⠀⠀⠀⡀⠀⠀⠀⠈⠳⣶⣶⣶⣾⣿⣿⣿⣿⣿⣿⣿⣶⣷⣾⠀⠀⠀⠀⠈⢢⠀⠠⠀
⠀⢀⠘⠁⠀⠀⠀⠠⠀⠸⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡇⠀⡆⠀⠀⢤⡀⢡⡀⠀
⠀⠁⣤⡴⠀⠀⠀⠀⠑⠦⢻⣿⣿⣿⣿⣛⣟⣻⣿⣿⣿⣿⠷⠞⠀⠀⠀⠀⢙⠲⣇⠀
⠀⠀⡟⠀⠀⠀⠀⠀⠀⠀⠘⢿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠋⠀⠀⠀⠀⠀⢠⣼⡆⢹⠀
⠀⠀⠀⠂⢻⣆⠀⠀⠀⠀⠀⠀⠈⠙⠻⢿⣿⡿⢟⡏⠀⠀⠀⠀⠀⢀⣦⣾⠋⠇⠀⠀
⠀⠀⠀⠀⠈⠙⠆⠀⠀⡀⠀⠀⠀⣧⣄⣠⣴⣾⣿⡇⢀⢀⣤⣶⠞⠾⠋⠉⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠈⠁⠀⠀⠸⣿⣿⣿⣿⣿⡇⠀⠉⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀
⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠄⠀⠀⣿⣿⣿⣿⡟⠀⠢⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀
EVA_MOTD
}

render_issue() {
    cat <<'EVA_ISSUE'
⠀⠀⢀⣀⡤⠒⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀  EvaOS
⠀⢠⠞⣫⣴⠁⠀⠀⠀⠀⠀⠀⡀⠀⠀⠀  Eva on NetBSD
⠀⠋⠀⠋⠀⣀⠀⠀⢰⣷⡀⠀⢰⡄⠀⠀  Akita Labs Inc.
⠀⡠⠂⠠⠊⠁⠒⣾⣿⠟⠓⠀⠀⢙⠄⠀
⠀⠀⠀⠀⠙⣿⣿⣿⣿⣿⣿⡇⠀⢀⠀⠀
⠀⡖⠀⠀⠀⢻⣿⣿⣿⣿⡿⠋⠀⠀⡝⠆
⠀⠀⠳⠀⠀⠀⢨⣙⣛⣯⢀⣠⠤⠞⠁⠀
⠀⠀⠀⠀⠀⠁⠀⣿⣿⡟⠀⠀⠀⠀⠀⠀
EVA_ISSUE
}

# The NetBSD boot loader accepts at most 12 banner lines and prints each one
# verbatim. A serial console (UTF-8) gets Eva's 32x12 Braille portrait, the
# middle rows of the same canonical portrait used by the MOTD; VGA consoles
# get the plain-ASCII adaptation.
render_boot_cfg_serial() {
    cat <<'EVA_BOOT_SERIAL'
banner=⠀⠀⠀⠀⣠⣿⡿⠁⢀⣠⠖⠁⠀⠀⠀⠀⠀⠀⠀⠀⠀⠑⢄⠀⠀⠀⠀⠀⠀⠀⠀⠀  EvaOS
banner=⠀⠀⠀⣼⠟⠁⣠⣶⣿⣧⠄⠀⠀⠀⠀⠀⠀⠀⡀⠀⠀⠀⠀⠑⣄⠀⠀⠀⠀⠀⠀⠀  Eva on NetBSD
banner=⠀⠀⣼⠃⠀⠘⡽⠋⠁⠀⠀⠀⠀⠀⠀⠀⠀⢰⣿⣆⠀⠀⠀⠀⠈⣧⠀⠀⠀⠀⠀⠀  Akita Labs Inc.
banner=⠀⢠⠃⠀⢀⡜⠀⠀⠀⠀⢠⠴⠖⠀⡠⠀⢀⣿⣿⣿⣆⠀⠀⠀⠠⣼⣧⠀⠀⠀⠀⠀
banner=⠀⠈⠀⢀⣎⠄⠀⡀⡠⠚⠉⢀⣠⣄⣥⣾⣿⣿⣭⣭⣭⣄⠀⠀⠀⠈⠛⢧⠀⠀⠀⠀
banner=⠀⠠⡴⠋⠀⠀⠀⠻⠀⠀⢀⠀⣤⢉⣿⣿⣿⣿⡏⠡⠀⡈⠁⠀⠀⠀⠲⣄⠙⠀⠀⠀
banner=⠀⠀⠀⡀⠀⠀⠀⠈⠳⣶⣶⣶⣾⣿⣿⣿⣿⣿⣿⣿⣶⣷⣾⠀⠀⠀⠀⠈⢢⠀⠠⠀
banner=⠀⢀⠘⠁⠀⠀⠀⠠⠀⠸⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⣿⡇⠀⡆⠀⠀⢤⡀⢡⡀⠀
banner=⠀⠁⣤⡴⠀⠀⠀⠀⠑⠦⢻⣿⣿⣿⣿⣛⣟⣻⣿⣿⣿⣿⠷⠞⠀⠀⠀⠀⢙⠲⣇⠀
banner=⠀⠀⡟⠀⠀⠀⠀⠀⠀⠀⠘⢿⣿⣿⣿⣿⣿⣿⣿⣿⡿⠋⠀⠀⠀⠀⠀⢠⣼⡆⢹⠀
banner=⠀⠀⠀⠂⢻⣆⠀⠀⠀⠀⠀⠀⠈⠙⠻⢿⣿⡿⢟⡏⠀⠀⠀⠀⠀⢀⣦⣾⠋⠇⠀⠀
banner=⠀⠀⠀⠀⠈⠙⠆⠀⠀⡀⠀⠀⠀⣧⣄⣠⣴⣾⣿⡇⢀⢀⣤⣶⠞⠾⠋⠉⠀⠀⠀⠀
EVA_BOOT_SERIAL
}

render_boot_cfg_ascii() {
    cat <<'EVA_BOOT_BANNER'
banner=      .--::::.   EvaOS
banner=    **=..    .. .   Eva on NetBSD
banner=  -*=+#*     .  .::   Akita Labs Inc.
banner= := ==.      *#   .+
banner= : -:  :=-.:+%#+  .#=
banner= :-:.-: .+*@@@+--  .=:
banner=  :  .=##%@@@@@#%:  .-..
banner= ..  .:+@@@@@@@@@:- :==
banner= -=    .%@@%%@@%=.  .+=-
banner=  .*=    .=*##*   .=#-:
banner=    :  :  #*%@*.=+--
banner=        . =@@@-:
EVA_BOOT_BANNER
}

# sshd_config keeps the first value it reads for a keyword and settings after a
# Match line only apply to that match, so the block goes before the first Match
# and any earlier copy of our keywords is dropped.
sync_sshd_config() {
    target=$etc/ssh/sshd_config
    input=$target
    if [ ! -f "$target" ]; then
        if [ -z "$root" ]; then
            note "missing: $target"
            blocked=yes
            return 0
        fi
        input=/dev/null
    fi
    awk -v keys="$SSH_KEYS" -v lines="$SSH_LINES" -v begin="$BEGIN_MARK" -v end="$END_MARK" '
        BEGIN {
            nkey = split(keys, k, " ")
            for (i = 1; i <= nkey; i++) managed[k[i]] = 1
            nline = split(lines, l, ";")
            for (i = 1; i <= nline; i++) body = body l[i] "\n"
        }
        $0 == begin { inblock = 1; next }
        inblock && $0 == end { inblock = 0; next }
        inblock { next }
        /^[ \t]*Match[ \t]/ && !inserted {
            printf "%s\n%s%s\n", begin, body, end
            inserted = 1
        }
        !inserted && ($1 in managed) { next }
        { print }
        END {
            if (!inserted) printf "%s\n%s%s\n", begin, body, end
        }
    ' "$input" > "$tmp"
    replace "$target"
}

detect_ext_if() {
    if [ -n "${EVA_EXT_IF+x}" ]; then
        [ -n "$EVA_EXT_IF" ] || return 1
        printf '%s\n' "$EVA_EXT_IF"
        return 0
    fi
    iface=$(netstat -rn -f inet 2>/dev/null | awk '$1 == "default" { print $NF; exit }')
    if [ -z "$iface" ]; then
        return 1
    fi
    printf '%s\n' "$iface"
}

# npf matches the last matching rule, so `block all` precedes the passes.
sync_npf_conf() {
    target=$etc/npf.conf
    if [ -f "$target" ] && has_foreign_rules "$target"; then
        note "$target has rules of its own: merge the baseline by hand"
        blocked=yes
        return 0
    fi
    if ! iface=$(detect_ext_if); then
        note "$target untouched: set EVA_EXT_IF to the external interface"
        blocked=yes
        return 0
    fi
    # Reprovisioning must not reopen exceptions closed by eva host maintain.
    restricted=no
    if [ -f "$target" ] && grep -Fqx '    # EvaOS inbound diagnostics restricted' "$target"; then
        restricted=yes
    fi
    {
        printf '%s\n' "$BEGIN_MARK"
        sed "s/@EXT_IF@/$iface/g" <<'RULES'
# Default-deny firewall for an Eva appliance: SSH in and everything else shut,
# all outbound traffic stateful. Narrow the SSH source to your management
# network if untrusted hosts can reach this interface.
$ext_if = "@EXT_IF@"
$ext_addrs = ifaddrs($ext_if)

# securelevel 1 stops npfctl loading the bpfjit module, so take the
# interpreter up front instead of reloading with a warning every time.
set bpf.jit off

procedure "log" {
    log: npflog0
}

group "external" on $ext_if {
    pass stateful in on $ext_if proto tcp from any to $ext_addrs port ssh apply "log"
    # Eva Webapp (browser workspace) from the QEMU host side of the NAT link only;
    # the gateway gates it with the Webapp password sign-in.
    pass stateful in on $ext_if proto tcp from 10.0.2.2 to $ext_addrs port 9120 apply "log"
    # Hook for blocklistd(8) to insert blocked addresses.
    ruleset "blocklistd"
}

# Tailscale peers arrive on tun0, the WireGuard tunnel owned by tailscaled.
# Tailscale already authenticates and encrypts this traffic, so pass it all.
group "tailscale" on tun0 {
    pass all
}

group default {
    block all apply "log"
    pass on lo0 all
    # Tolerate a DHCP client if this interface is ever switched to DHCP.
    pass in family inet4 proto udp from any port bootps to any port bootpc
RULES
        if [ "$restricted" = yes ]; then
            printf '%s\n' '    # EvaOS inbound diagnostics restricted'
        else
            printf '%s\n' '    pass in family inet4 proto icmp icmp-type echo all' \
                '    pass in proto udp to any port 33434-33600'
        fi
        cat <<'RULES'
    pass stateful out all
}
RULES
        printf '%s\n' "$END_MARK"
    } > "$tmp"
    if command -v npfctl >/dev/null 2>&1 && ! npfctl validate "$tmp" >/dev/null; then
        note "$target untouched: npfctl rejected the generated ruleset"
        blocked=yes
        return 0
    fi
    replace "$target"
}

# A serial boot console can render the UTF-8 Braille portrait; VGA gets ASCII.
boot_cfg_is_serial() {
    grep -Eq '^[[:space:]]*consdev=com[0-9]+(kbd)?([[:space:],#].*)?$' "$1"
}

# The boot loader keeps every banner= line, so branding of its own must be
# merged by the operator instead of silently exceeding its 12-line limit.
sync_boot_cfg() {
    target=$boot_cfg
    if [ -f "$target" ] && has_foreign_banner "$target"; then
        note "$target has banner lines of its own: merge the baseline by hand"
        blocked=yes
        return 0
    fi
    if [ -f "$target" ] && boot_cfg_is_serial "$target"; then
        sync_block "$target" render_boot_cfg_serial
    else
        sync_block "$target" render_boot_cfg_ascii
    fi
}

prune_packages() {
    if ! command -v pkgin >/dev/null 2>&1; then
        note 'skip: pkgin is not on PATH'
        return 0
    fi
    installed=$(pkgin ls 2>/dev/null || true)
    for name in $BUILD_ONLY; do
        if printf '%s\n' "$installed" | awk -v n="$name" '$1 ~ "^" n "-[0-9]" { found = 1 } END { exit !found }'; then
            drift=yes
            if [ "$mode" = check ]; then
                note "drift: build-only package $name is installed"
            elif pkgin -y remove "$name" >/dev/null; then
                note "removed: build-only package $name"
            else
                note "could not remove $name"
                blocked=yes
            fi
        fi
    done
}

runtime_status() {
    securelevel=$(sysctl -n kern.securelevel 2>/dev/null || true)
    if [ -n "$securelevel" ] && [ "$securelevel" != 1 ]; then
        drift=yes
        note "drift: kern.securelevel is $securelevel now; the sysctl.conf value applies at the next boot"
    fi
}

sync_block "$etc/rc.conf" render_rc_conf
sync_block "$etc/sysctl.conf" render_sysctl_conf
sync_sshd_config
sync_npf_conf
sync_file "$etc/motd" render_motd
sync_file "$etc/issue" render_issue
sync_boot_cfg
if [ -z "$root" ]; then
    prune_packages
    runtime_status
fi

if [ "$blocked" = yes ]; then
    exit 1
fi
if [ "$mode" = check ] && [ "$drift" = yes ]; then
    exit 1
fi
if [ "$drift" = no ]; then
    note 'Eva NetBSD appliance baseline: ok'
fi
