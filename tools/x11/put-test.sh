#!/bin/sh
# put-test.sh IMAGE: replace /sbin/x11-test on an ext2 image copy
docker run --rm -v $PWD:/project pro68k-build-env sh -c "debugfs -w -R 'rm /sbin/x11-test' /project/$1 >/dev/null 2>&1; printf 'cd /sbin\nwrite /project/tools/x11/x11-test x11-test\nsif x11-test mode 0100755\n' | debugfs -w -f - /project/$1 >/dev/null 2>&1"
