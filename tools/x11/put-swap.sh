#!/bin/sh
# put-swap.sh IMAGE MIB: add /swapfile (MIB MiB, mkswap'd) to an ext2 image copy.
# debugfs stores all-zero blocks as holes and swapon refuses a file with
# holes, so the file is filled with 0xff before mkswap writes its header.
# Refuses an image that already has /swapfile. debugfs does not report its
# errors in the exit status, so the file is read back and compared, and its
# type and mode are checked.
set -eu
docker run --rm -i -v "$PWD:/project" pro68k-build-env sh -s "$1" "$2" <<'IN'
set -eu
img=/project/$1 n=$2
case $n in ''|*[!0-9]*|0) echo "put-swap: size must be a positive number of MiB" >&2; exit 1;; esac
if debugfs -R 'stat /swapfile' "$img" 2>/dev/null | grep -q '^Inode:'; then
  echo "put-swap: $1 already has /swapfile" >&2; exit 1
fi
t=$(mktemp -d)
dd if=/dev/zero of="$t/zero" bs=1M count="$n" 2>/dev/null
tr '\000' '\377' < "$t/zero" > "$t/swap"
rm "$t/zero"
[ "$(wc -c < "$t/swap")" -eq $((n*1048576)) ]
chmod 600 "$t/swap"
mkswap "$t/swap" >/dev/null
printf 'write %s swapfile\nsif swapfile mode 0100600\n' "$t/swap" | debugfs -w -f - "$img" >/dev/null 2>&1
# a hole reads back as zeros and fails the comparison
debugfs -R 'cat /swapfile' "$img" 2>/dev/null | cmp - "$t/swap"
debugfs -R 'stat /swapfile' "$img" 2>/dev/null | grep -q 'Type: regular *Mode: *0600'
rm -r "$t"
echo "put-swap: /swapfile ($n MiB) added to $1"
IN
