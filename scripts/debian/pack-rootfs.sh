#!/bin/sh
# Run as root in the dedicated container to retain device nodes and symlinks.
set -eu
root=${1:?rootfs directory required}
out=${2:?absolute output .cpio path required}
case "$out" in /*) ;; *) echo 'Output path must be absolute' >&2; exit 2;; esac
cd "$root"
find . -print0 | LC_ALL=C sort -z | cpio --null -o --format=newc --owner=0:0 --reproducible > "$out"
gzip -n -9 -c "$out" > "$out.gz"
sha256sum "$out" "$out.gz"
