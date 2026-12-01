#!/bin/sh
# put-test.sh IMAGE: replace /sbin/x11-test on an ext2 image copy. debugfs
# does not report its errors in the exit status, so the script is read back
# and compared, and its type and mode are checked.
set -eu
docker run --rm -i -v "$PWD:/project" pro68k-build-env sh -s "$1" <<'IN'
set -eu
img=/project/$1
debugfs -w -R 'rm /sbin/x11-test' "$img" >/dev/null 2>&1 || true
printf 'cd /sbin\nwrite /project/tools/x11/x11-test x11-test\nsif x11-test mode 0100755\n' | debugfs -w -f - "$img" >/dev/null 2>&1
debugfs -R 'cat /sbin/x11-test' "$img" 2>/dev/null | cmp - /project/tools/x11/x11-test
debugfs -R 'stat /sbin/x11-test' "$img" 2>/dev/null | grep -q 'Type: regular *Mode: *0755'
echo "put-test: /sbin/x11-test replaced in $1"
IN
