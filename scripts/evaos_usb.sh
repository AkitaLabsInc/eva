#!/bin/sh
# Write the NetBSD install image to a USB stick for an EvaOS install.
#
#   sh scripts/evaos_usb.sh --device /dev/sdX [options]
#
# Downloads the NetBSD install image (verified against the release SHA512) unless --image names a
# local copy, checks the target is an unmounted block device, and writes the image with dd. Then
# boot the target machine from the stick and follow "Install from a USB drive" in the EvaOS guide.
#
# Options:
#   --device PATH     Block device to overwrite (required)
#   --image PATH      Local install image (.img or .img.gz); downloaded when omitted
#   --version VER     NetBSD release to download (default: 11.1)
#   --arch ARCH       NetBSD architecture (default: amd64)
#   --yes             Really write the device; without it the plan is printed and nothing changes
#   -h, --help        Show this help
set -eu

usage() {
    awk 'NR > 1 && /^#/ { sub(/^# ?/, ""); print; next } NR > 1 { exit }' "$0"
    exit "${1:-0}"
}

die() {
    printf 'evaos_usb: %s\n' "$*" >&2
    exit 2
}

say() {
    printf '==> %s\n' "$*"
}

device=
image=
version=11.1
arch=amd64
yes=false

while [ $# -gt 0 ]; do
    case "$1" in
        --device) device=${2:?--device needs a value}; shift 2 ;;
        --image) image=${2:?--image needs a value}; shift 2 ;;
        --version) version=${2:?--version needs a value}; shift 2 ;;
        --arch) arch=${2:?--arch needs a value}; shift 2 ;;
        --yes) yes=true; shift ;;
        -h|--help) usage 0 ;;
        *) die "unknown option $1" ;;
    esac
done

[ -n "$device" ] || die "--device is required (the USB stick's block device)"
[ -e "$device" ] || die "no such device: $device"
if [ -n "$image" ] && [ ! -f "$image" ]; then die "no such image: $image"; fi

fetch() {
    if command -v curl >/dev/null 2>&1; then curl -fL --retry 3 -o "$2" "$1"
    elif command -v ftp >/dev/null 2>&1; then ftp -o "$2" "$1"
    else return 1; fi
}

sha512_of() {
    if command -v sha512sum >/dev/null 2>&1; then sha512sum "$1" | awk '{print $1}'
    elif command -v shasum >/dev/null 2>&1; then shasum -a 512 "$1" | awk '{print $1}'
    elif command -v cksum >/dev/null 2>&1; then cksum -a sha512 "$1" | awk '{print $NF}'
    else return 1; fi
}

if [ -z "$image" ]; then
    file="NetBSD-$version-$arch-install.img.gz"
    image="${XDG_CACHE_HOME:-$HOME/.cache}/evaos/$file"
    base="https://cdn.netbsd.org/pub/NetBSD/NetBSD-$version/images"
fi

mounted=$(mount 2>/dev/null | awk -v dev="$device" 'index($1, dev) == 1 { print $1 }' | head -n 1)
if [ -n "$mounted" ]; then die "$mounted is mounted; unmount it before writing $device"; fi

write_image() {
    if [ "${image%.gz}" != "$image" ]; then
        gunzip -c "$image" | dd of="$device" bs=4m
    else
        dd if="$image" of="$device" bs=4m
    fi
    sync
}

if ! $yes; then
    say "Plan only (pass --yes to write $device)"
    if [ -n "${file:-}" ]; then
        if [ -f "$image" ]; then
            printf '  using cached image %s\n' "$image"
        else
            printf '  download %s/%s to %s\n' "$base" "$file" "$image"
        fi
    fi
    if [ "${image%.gz}" != "$image" ]; then
        printf '  gunzip -c %s | dd of=%s bs=4m\n' "$image" "$device"
    else
        printf '  dd if=%s of=%s bs=4m\n' "$image" "$device"
    fi
    exit 0
fi

if [ ! -b "$device" ]; then die "$device is not a block device"; fi

if [ -n "${file:-}" ] && [ ! -f "$image" ]; then
    mkdir -p "$(dirname "$image")"
    say "Downloading $base/$file"
    fetch "$base/$file" "$image" || die "could not download $base/$file"
    say "Verifying SHA512"
    fetch "$base/SHA512" "$image.sha512" || die "could not download $base/SHA512"
    expected=$(awk -v f="$file" 'index($0, f) { if (index($0, " = ")) print $NF; else print $1; exit }' "$image.sha512")
    actual=$(sha512_of "$image") || die "no SHA512 tool found (sha512sum, shasum or cksum)"
    if [ "$expected" != "$actual" ]; then
        rm -f "$image"
        die "SHA512 mismatch for $file"
    fi
    rm -f "$image.sha512"
fi

say "Writing $image to $device (this erases the stick)"
write_image
say "Done. Remove the stick, boot the target machine from it, then follow the EvaOS USB guide."
