#!/bin/sh
# Run only in the owned Debian preparation container. No target code is executed.
set -eu
root=${1:-/work/minbase}
if [ -e "$root" ] || [ -L "$root" ]; then echo "Refusing to overwrite $root" >&2; exit 2; fi
exec debootstrap --foreign --variant=minbase --arch=m68k \
 --include=debian-ports-archive-keyring \
 --keyring=/usr/share/keyrings/debian-ports-archive-keyring.gpg \
 --force-check-sig --log-extra-deps unstable "$root" https://deb.debian.org/debian-ports
