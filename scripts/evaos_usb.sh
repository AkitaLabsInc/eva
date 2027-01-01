#!/bin/sh
# Prepare bootable media for an EvaOS install.
#
#   sh scripts/evaos_usb.sh --output EvaOS.img [--ui-bundle FILE] [options]
#   sh scripts/evaos_usb.sh --device /dev/sdX [--image EvaOS.img] [options]
#
# Options:
#   --output PATH     Build a new NetBSD/amd64 installer with the EvaOS setup files (Linux)
#   --ui-bundle PATH  Include a portable UI archive in the new image
#   --device PATH     Whole unmounted block device to overwrite instead of building a file
#   --image PATH      Local .img or .img.gz (default: verified NetBSD download)
#   --sha512 HEX      Check a local image against this SHA512 before use
#   --version VER     NetBSD release to download (default: 11.1)
#   --arch ARCH       NetBSD architecture (default: amd64)
#   --yes             Really build or write. Omit for a plan without writes or downloads.
#   -h, --help        Show this help
set -eu

die() {
    printf 'evaos_usb: %s\n' "$*" >&2
    exit 2
}

say() {
    printf '==> %s\n' "$*"
}

device=
output=
bundle=
image=
expected=
file=
version=11.1
arch=amd64
yes=false

while [ $# -gt 0 ]; do
    case "$1" in
        --device) device=${2:?--device needs a value}; shift 2 ;;
        --output) output=${2:?--output needs a value}; shift 2 ;;
        --ui-bundle) bundle=${2:?--ui-bundle needs a value}; shift 2 ;;
        --image) image=${2:?--image needs a value}; shift 2 ;;
        --sha512) expected=${2:?--sha512 needs a value}; shift 2 ;;
        --version) version=${2:?--version needs a value}; shift 2 ;;
        --arch) arch=${2:?--arch needs a value}; shift 2 ;;
        --yes) yes=true; shift ;;
        -h|--help) awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"; exit 0 ;;
        *) die "unknown option $1" ;;
    esac
done

check_netbsd_disk() {
    # A mounted GPT wedge is named dkN even when the parent is named sdN.
    raw_index=$(sysctl -n kern.rawpartition) || die "cannot identify the raw disk partition"
    raw=$(awk -v i="$raw_index" 'BEGIN { printf "%c", 97 + i }')
    name=${device##*/}
    disk=${name%"$raw"}
    case "$disk" in *[0-9]) ;; *) die "$device must be a whole disk" ;; esac
    [ "$device" = "/dev/$disk$raw" ] || die "use the whole disk /dev/$disk$raw"
    wedges=$(dkctl "$disk" listwedges) || die "cannot check wedges on $device"
    listing=$(mount) || die "cannot check mounts"
    mounts=$(printf '%s\n' "$wedges" "$listing" | awk -v disk="/dev/$disk" '
        $1 ~ /^dk[0-9]+:$/ {
            sub(/:$/, "", $1)
            child["/dev/" $1] = 1
        }
        (index($1, disk) == 1 && substr($1, length(disk) + 1) ~ /^[a-z]?$/) || ($1 in child)
    ')
}

check_device() {
    [ -b "$device" ] || die "$device is not a block device"
    if [ "$(uname -s)" = NetBSD ]; then
        check_netbsd_disk
    elif command -v lsblk >/dev/null 2>&1; then
        kind=$(lsblk -dnro TYPE "$device") || die "cannot inspect $device"
        [ "$kind" = disk ] || die "$device must be a whole disk"
        mounts=$(lsblk -nro MOUNTPOINT "$device") || die "cannot check mounts on $device"
    else
        listing=$(mount) || die "cannot check mounts"
        mounts=$(printf '%s\n' "$listing" | awk -v dev="$device" 'index($1, dev) == 1')
    fi
    [ -z "$mounts" ] || die "$device or a partition is mounted; unmount it before writing"
}

if [ -n "$output" ]; then
    [ -z "$device" ] || die "choose either --device or --output"
    [ "$arch" = amd64 ] || die "--output supports amd64 only"
    [ ! -e "$output" ] && [ ! -L "$output" ] || die "output already exists: $output"
    [ -d "$(dirname "$output")" ] || die "missing output directory"
    [ -z "$bundle" ] || [ -f "$bundle" ] || die "no such UI bundle: $bundle"
    case "$output" in *.gz) die "--output creates an uncompressed image, use .img" ;; esac
else
    [ -n "$device" ] || die "--device or --output is required"
    [ -z "$bundle" ] || die "--ui-bundle requires --output"
    [ -e "$device" ] || die "no such device: $device"
    if $yes || [ -b "$device" ]; then check_device; fi
fi

if [ -z "$image" ]; then
    [ -z "$expected" ] || die "--sha512 requires --image"
    case "$version$arch" in *[!a-zA-Z0-9._-]*) die "invalid version or architecture" ;; esac
    file="NetBSD-$version-$arch-install.img.gz"
    cache="${XDG_CACHE_HOME:-$HOME/.cache}/evaos"
    image="$cache/$file"
    base="https://cdn.netbsd.org/pub/NetBSD/NetBSD-$version/images"
else
    [ -f "$image" ] && [ -s "$image" ] || die "no such image or empty file: $image"
fi

if ! $yes; then
    say "Plan only (pass --yes to write $output$device)"
    if [ -n "$file" ]; then
        if [ -f "$image" ]; then say "Verify cached image $image against $base/SHA512"
        else say "Download $base/$file to $image and verify SHA512"; fi
    fi
    if [ -n "$output" ]; then
        say "Build $output from $image with the EvaOS installer${bundle:+ and $bundle}"
    elif [ "${image%.gz}" != "$image" ]; then
        printf '  gunzip -c %s | dd of=%s bs=4194304\n' "$image" "$device"
    else
        printf '  dd if=%s of=%s bs=4194304\n' "$image" "$device"
    fi
    exit 0
fi

fetch() {
    if command -v curl >/dev/null 2>&1; then curl -fL --proto '=https' --retry 3 -o "$2" "$1"
    elif command -v ftp >/dev/null 2>&1; then ftp -o "$2" "$1"
    else return 1; fi
}

verify() {
    say "Verifying SHA512"
    case "$expected" in *[!0-9a-fA-F]*) die "invalid SHA512" ;; esac
    [ "${#expected}" = 128 ] || die "missing or invalid SHA512 for $file"
    if command -v sha512sum >/dev/null 2>&1; then digest=$(sha512sum < "$1")
    elif command -v shasum >/dev/null 2>&1; then digest=$(shasum -a 512 < "$1")
    elif command -v cksum >/dev/null 2>&1; then digest=$(cksum -a sha512 < "$1")
    else die "no SHA512 tool found (sha512sum, shasum or cksum)"; fi
    actual=$(printf '%s\n' "$digest" | awk '{print tolower($1)}')
    [ "$actual" = "$(printf '%s' "$expected" | tr A-F a-f)" ] || die "SHA512 mismatch for $image"
}

if [ -n "$file" ]; then
    mkdir -p "$cache"
    tempdir=$cache
else
    tempdir=${TMPDIR:-/tmp}
fi
work=$(mktemp -d "$tempdir/evaos.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
trap 'exit 1' HUP INT TERM

if [ -n "$file" ]; then
    fetch "$base/SHA512" "$work/SHA512" || die "could not download $base/SHA512"
    expected=$(awk -v f="$file" '
        $1 == "SHA512" && $2 == "(" f ")" && $3 == "=" && NF == 4 { print $4 }
        ($2 == f || $2 == "*" f) && NF == 2 { print $1 }
    ' "$work/SHA512")
    if [ -f "$image" ]; then
        verify "$image"
    else
        say "Downloading $base/$file"
        fetch "$base/$file" "$work/$file" || die "could not download $base/$file"
        verify "$work/$file"
        mv "$work/$file" "$image"
    fi
elif [ -n "$expected" ]; then
    verify "$image"
fi

if [ -n "$output" ]; then
    set -- --source "$image" --output "$output"
    if [ -n "$bundle" ]; then set -- "$@" --ui-bundle "$bundle"; fi
    python3 "$(dirname "$0")/evaos_image.py" "$@"
    exit 0
fi

if [ "${image%.gz}" != "$image" ]; then
    gzip -t < "$image" || die "invalid gzip image"
    mkfifo "$work/pipe"
    # POSIX sh reports only the last pipeline status. Check both ends before claiming success.
    check_device
    say "Writing $image to $device (this erases the stick)"
    gunzip -c > "$work/pipe" < "$image" &
    producer=$!
    result=0
    dd if="$work/pipe" of="$device" bs=4194304 || result=$?
    wait "$producer" || die "decompression failed, USB incomplete"
    [ "$result" = 0 ] || die "write failed, USB incomplete"
else
    check_device
    say "Writing $image to $device (this erases the stick)"
    dd if="$image" of="$device" bs=4194304
fi
sync
say "Done. Remove the stick, boot the target machine from it, then follow the EvaOS USB guide."
