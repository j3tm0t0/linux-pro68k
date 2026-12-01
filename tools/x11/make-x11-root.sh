#!/bin/sh
# Build a Debian Ports m68k root disk with X (Xvfb and Xorg fbdev).
# Run in a privileged debian:trixie container; the m68k maintainer scripts
# run under qemu-m68k-static through binfmt_misc.
# Usage: make-x11-root.sh OUTPUT.hds SIZE_MIB
set -eu
out=$1 size=$2
# Refuse every output that exists, dangling symlinks included.
for f in "$out" "$out.packages.txt"; do
  if [ -e "$f" ] || [ -L "$f" ]; then echo "$f exists; choose a new path" >&2; exit 1; fi
done
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
  mmdebstrap qemu-user-static debian-ports-archive-keyring e2fsprogs ca-certificates python3 arch-test >/dev/null
reg=/proc/sys/fs/binfmt_misc
[ -e $reg/register ] || mount -t binfmt_misc binfmt_misc $reg
# binfmt_misc belongs to the kernel shared with the host (the Docker VM), so
# remove the entry on exit if this run added it.
added= t=
trap '[ -z "$t" ] || rm -rf "$t"; [ -z "$added" ] || echo -1 > '$reg'/qemu-m68k' EXIT
if [ ! -e $reg/qemu-m68k ]; then
  printf '%s' ':qemu-m68k:M::\x7fELF\x01\x02\x01\x00\x00\x00\x00\x00\x00\x00\x00\x00\x00\x02\x00\x04:\xff\xff\xff\xff\xff\xff\xff\x00\xff\xff\xff\xff\xff\xff\xff\xff\xff\xfe\xff\xff:/usr/bin/qemu-m68k-static:F' > $reg/register
  added=1
fi
t=$(mktemp -d)
pk=xvfb,x11-apps,x11-utils,xterm,twm,xfonts-base,xserver-xorg-core,xserver-xorg-video-fbdev,xinit,procps
mmdebstrap --variant=minbase --arch=m68k --include=$pk \
  --keyring=/usr/share/keyrings/debian-ports-archive-keyring.gpg \
  --customize-hook='chroot "$1" dpkg-query -W -f="\${Package} \${Version} \${Architecture}\n" > "$1/root/packages.txt"' \
  --customize-hook='install -m 755 /project/tools/x11/pro68k-init "$1/sbin/pro68k-init"' \
  --customize-hook='install -m 644 /project/tools/x11/xorg.conf "$1/etc/X11/xorg.conf"' \
  --customize-hook='install -m 755 /project/tools/x11/x11-test "$1/sbin/x11-test"' \
  unstable "$t/root" https://deb.debian.org/debian-ports
mke2fs -q -t ext2 -L pro68k-x11 -d "$t/root" "$t/root.img" "${size}M"
# Exclusive creation of both outputs.
python3 -c 'import sys; [open(d,"xb").write(open(s,"rb").read()) for s,d in ((sys.argv[1],sys.argv[2]),(sys.argv[3],sys.argv[4]))]' \
  "$t/root/root/packages.txt" "$out.packages.txt" "$t/root.img" "$out"
echo "$out: $(sha256sum "$out" | cut -d' ' -f1)"
