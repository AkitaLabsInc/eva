#!/bin/sh
# EvaOS monitor installer. --root stages the same files without running host commands.
set -eu
umask 077
root=
heal=NO
inbox=NO
mode=install
while [ "$#" -gt 0 ]; do
    case "$1" in
        --root) shift; root=${1:?supply a staging directory}
                case "$root" in /*) ;; *) exit 2;; esac
                root=$(cd "$root" && pwd -P)
                [ "$root" != / ] || exit 2 ;;
        --heal) heal=YES ;;
        --inbox) inbox=YES ;;
        --check|--plan) [ "$mode" = install ] || exit 2; mode=${1#--} ;;
        *) echo "Usage: $0 [--root DIR] [--check | --plan] [--heal] [--inbox]" >&2; exit 2 ;;
    esac
    shift
done

fail() { echo "$*" >&2; exit 1; }
if [ -z "$root" ]; then
    [ "$(uname -s)" = NetBSD ] && [ "$(id -u)" = 0 ] || fail "Run on the NetBSD appliance as root."
    [ -x /root/.local/bin/eva ] && [ -d /srv/eva-home ] || fail "Eva appliance installation missing."
    mount | grep -q ' on /srv ' || fail "Mount /srv before configuring savecore."
fi
template=$(dirname "$0")/netbsd/eva_body
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
marker='# Eva body monitor (managed by scripts/netbsd_body.sh)'
archive="$root/srv/crash"
etc="$root/etc"
table="$root/var/cron/tabs/root"
backups="$root/var/backups/evaos"
for path in /etc /etc/rc.d /etc/rc.conf.d /srv /var /var/backups /var/backups/evaos /var/cron /var/cron/tabs; do
    [ ! -L "$root$path" ] || fail "Refusing symlink $root$path"
done
[ ! -L "$table" ] && { [ ! -e "$table" ] || [ -f "$table" ]; } || fail "Unsafe cron table."
for target in "$etc/rc.conf.d/eva_body" "$etc/rc.conf.d/savecore" "$etc/rc.d/eva_body"; do
    [ ! -L "$target" ] || fail "Refusing symlink $target"
    if [ -e "$target" ]; then
        [ -f "$target" ] && grep -Fqx "$marker" "$target" || fail "Preserving unmanaged $target. Review before installing."
    fi
done
[ ! -L "$archive" ] && [ ! -L "$archive/minfree" ] || fail "Unsafe crash directory."
if [ -e "$archive/minfree" ]; then
    [ -f "$archive/minfree" ] && awk 'NR != 1 || !/^[0-9]+$/ || length > 31 { bad=1 }
        END { exit (bad || NR != 1) }' "$archive/minfree" || fail "Review $archive/minfree."
fi
read_table() {
    if ! crontab -l > "$1" 2>"$work/error"; then
        grep -qi 'no crontab' "$work/error" || fail "Unable to read root crontab."
    fi
}
if [ -z "$root" ]; then
    read_table "$work/old"
elif [ -e "$table" ]; then
    cp "$table" "$work/old"
else
    : > "$work/old"
fi
entry='*/2 * * * * /etc/rc.d/eva_body sample'
# Keep the first matching entry in its original environment. Later crontab
# assignments (MAILTO, PATH, etc.) can change a job moved to the end.
awk -v entry="$entry" '
    $0 == entry { if (seen) next; seen = 1 }
    { print }
    END { if (!seen) print entry }
' "$work/old" > "$work/tab"
cat >"$work/config" <<EOF
$marker
eva_body=YES
eva_body_heal=$heal
eva_body_inbox=$inbox
EOF
cat >"$work/savecore" <<EOF
$marker
savecore=YES
savecore_flags="-z"
savecore_dir="/srv/crash"
EOF
if [ -z "$root" ] && [ "$mode" = install ]; then
    # Register the dedicated profile before rendering the monitor's rcorder dependencies.
    # --if-missing preserves an existing service and an explicit decline during setup.
    HOME=/root HERMES_HOME=/srv/eva-home /root/.local/bin/eva gateway install \
        --if-missing --system --run-as-user root --start-now </dev/null
    sh "$(dirname "$0")/netbsd_tor.sh" || echo "Optional Tor setup skipped. Local browsing remains available." >&2
fi
after=
for service in "$etc"/rc.d/eva_gateway_* "$etc"/rc.d/eva_model "$etc"/rc.d/eva_dashboard "$etc"/rc.d/pulse; do
    [ -f "$service" ] || continue
    name=${service##*/}
    case "$name" in *[!a-zA-Z0-9_]*) continue;; esac
    after="$after $name"
done
sed "s/^# REQUIRE: LOGIN savecore$/# REQUIRE: LOGIN savecore$after/" "$template" > "$work/service"
sh -n "$work/service"
matches() {
    cmp -s "$1" "$2" && [ -n "$(find "$2" -prune -perm "$3" -print)" ]
}
drift() {
    matches "$work/config" "$etc/rc.conf.d/eva_body" 0600 || echo "drift: policy"
    matches "$work/savecore" "$etc/rc.conf.d/savecore" 0600 || echo "drift: savecore"
    matches "$work/service" "$etc/rc.d/eva_body" 0755 || echo "drift: service"
    [ -s "$archive/minfree" ] && [ -n "$(find "$archive" -prune -perm 0700 -print)" ] || echo "drift: archive"
    cmp -s "$work/tab" "$work/old" || echo "drift: schedule"
}
pending=$(drift)
if [ "$mode" = check ]; then
    if [ -n "$pending" ]; then
        printf '%s\n' "$pending"
        fail "Eva body configuration drift."
    fi
    exit 0
fi
if [ "$mode" = plan ]; then
    echo "EvaOS on NetBSD"
    echo "  Register the appliance gateway at boot if missing, respecting saved choices."
    echo "  Provision optional on-demand Tor separately from gateway startup."
    echo "  /etc/rc.d/eva_body after LOGIN savecore$after and before cron"
    echo "  Local half-second CPU and memory stream, daily review and seven-day drift checks"
    echo "  /etc/rc.conf.d/eva_body    heal=$heal  inbox=$inbox"
    echo "  /etc/rc.conf.d/savecore    compressed dumps in /srv/crash"
    echo "  Root cron    $entry"
    if [ -z "$pending" ]; then
        echo "The managed files and schedule match."
    else
        printf '%s\n' "$pending"
        echo "Changes pending. Installation backs up existing settings under /var/backups/evaos."
    fi
    echo "Preview only. No files installed or services started."
    exit 0
fi

if [ -n "$pending" ] && { [ -s "$work/old" ] || [ -e "$etc/rc.d/eva_body" ] ||
        [ -e "$etc/rc.conf.d/eva_body" ] || [ -e "$etc/rc.conf.d/savecore" ]; }; then
    mkdir -p "$backups"
    saved=$(mktemp -d "$backups/$(date -u +%Y%m%dT%H%M%SZ).XXXXXXXX")
    mkdir -p "$saved/etc/rc.d" "$saved/etc/rc.conf.d"
    for file in etc/rc.d/eva_body etc/rc.conf.d/eva_body etc/rc.conf.d/savecore; do
        if [ -f "$root/$file" ]; then cp -p "$root/$file" "$saved/$file"; fi
    done
    install -m 600 "$work/old" "$saved/root.crontab"
    echo "Previous EvaOS settings saved in $saved"
fi
mkdir -p "$etc/rc.d" "$etc/rc.conf.d" "$archive"
chmod 700 "$archive"
[ -e "$archive/minfree" ] || printf '%s\n' 1048576 > "$archive/minfree"
publish() {
    matches "$1" "$2" "$3" && return 0
    # Keep the old file readable throughout the update, even if a write fails.
    staged=$(mktemp "$2.XXXXXXXX")
    if ! install -m "$3" "$1" "$staged" || ! mv -f "$staged" "$2"; then
        rm -f "$staged"
        fail "Unable to update $2."
    fi
}
publish "$work/savecore" "$etc/rc.conf.d/savecore" 0600
publish "$work/config" "$etc/rc.conf.d/eva_body" 0600
publish "$work/service" "$etc/rc.d/eva_body" 0755
if [ -z "$root" ]; then
    if ! cmp -s "$work/old" "$work/tab"; then
        # Gateway and package setup may have taken minutes. Keep concurrent edits intact.
        read_table "$work/latest"
        cmp -s "$work/old" "$work/latest" || fail "Root crontab changed during setup. Review and run again."
        crontab "$work/tab"
    fi
    /etc/rc.d/eva_body start
else
    mkdir -p "$(dirname "$table")"
    publish "$work/tab" "$table" 0600
fi
