#!/bin/sh
# Install the pkgsrc client for opt-in local Chromium. No connection on install or boot.
set -eu
root=
if [ "$#" -eq 2 ] && [ "$1" = --root ]; then
    root=$(cd "${2:?staging directory required}" && pwd -P)
    [ "$root" != / ] || exit 2
elif [ "$#" -ne 0 ] || [ "$(uname -s)" != NetBSD ]; then
    echo "Usage on NetBSD: sh scripts/netbsd_tor.sh [--root STAGING_DIR]" >&2
    exit 2
elif [ "$(id -u)" != 0 ]; then
    echo "For on-demand Tor, run sh scripts/netbsd_tor.sh as the NetBSD administrator." >&2
    exit 1
fi

etc="$root/etc"
pkg="$root/usr/pkg"
service="$etc/rc.d/tor"
override="$etc/rc.conf.d/tor"
example="$pkg/share/examples/rc.d/tor"
for dir in "$etc" "$etc/rc.d" "$etc/rc.conf.d"; do
    [ ! -L "$dir" ] || exit 1
done
# Never opt an existing system service into Eva's automatic start policy.
if [ -e "$service" ] || [ -L "$service" ] || [ -e "$override" ] || [ -L "$override" ] ||
   { [ -f "$etc/rc.conf" ] && grep -Eq '^[[:space:]]*(export[[:space:]]+)?tor[[:space:]]*=' "$etc/rc.conf"; }; then
    echo "Preserving existing NetBSD Tor service settings."
    exit 0
fi

if [ -z "$root" ] && [ ! -x "$pkg/bin/tor" ]; then
    if [ -x "$pkg/bin/pkgin" ]; then
        # An optional browser feature must never silently replace the host's installed packages.
        plan=$(LC_ALL=C "$pkg/bin/pkgin" -n install tor 2>&1)
        if ! printf '%s\n' "$plan" | grep -Eq '^0 to remove, 0 to refresh, 0 to upgrade, [0-9]+ to install'; then
            echo "Review the pkgin plan for tor before installing." >&2
            exit 1
        fi
        "$pkg/bin/pkgin" -y install tor
    elif [ -x "$pkg/sbin/pkg_add" ]; then
        "$pkg/sbin/pkg_add" tor
    else
        /usr/sbin/pkg_add tor
    fi
fi
[ -f "$example" ] && [ ! -L "$example" ] || { echo "Missing pkgsrc service $example" >&2; exit 1; }
mkdir -p "$etc/rc.d" "$etc/rc.conf.d"
install -m 755 "$example" "$service"
# rc.d onestart is reserved for the first opted-in browser. Local edits cancel automatic starts.
(umask 022; set -C; printf '%s\n' '# EvaOS on-demand Tor client' ': ${tor:=NO}' > "$override")
echo "Tor is available on demand. Enable browsing with eva config set browser.use_tor true."
