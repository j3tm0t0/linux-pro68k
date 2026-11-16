#!/bin/sh
# Runs in the owned RAM GNUtools environment; original debs live on ID1.
set -eu
mode=${1:?install, verify or check};epoch=${2:?host UTC epoch}
case "$mode" in install|verify|check) ;; *) exit 2;; esac
case "$epoch" in *[!0-9]*|'') exit 2;; esac
export PATH=/usr/sbin:/usr/bin:/sbin:/bin LC_ALL=C
export DEBIAN_FRONTEND=noninteractive DEBCONF_NONINTERACTIVE_SEEN=true DPKG_DEB_THREADS_MAX=1
date -u -s "@$epoch"
printf 'DISK_HOST_UTC_EPOCH=%s\n' "$epoch"
mkdir -p /mnt/debian
mount -t ext2 -o rw /dev/sdb /mnt/debian
cleanup() {
 set +e
 sync
 cleanup_result=0
 for name in sys proc dev; do
  if mountpoint -q "/mnt/debian/$name"; then umount "/mnt/debian/$name" || cleanup_result=$?; fi
 done
 if mountpoint -q /mnt/debian; then umount /mnt/debian || cleanup_result=$?; fi
 printf 'DISK_CLEANUP_EXIT=%s\n' "$cleanup_result"
 set -e
 return "$cleanup_result"
}
trap 'code=$?; trap - EXIT; cleanup; exit "$code"' EXIT
for name in dev proc sys; do
 mount --bind "/$name" "/mnt/debian/$name"
done
chroot /mnt/debian /bin/true
printf 'DISK_CHROOT_READY mode=%s\n' "$mode"
if [ "$mode" = install ]; then
 printf 'DISK_ORIGINAL_ARCHIVES_BEGIN\n'
 sha256sum /mnt/debian/var/cache/apt/archives/*.deb
 printf 'DISK_ORIGINAL_ARCHIVES_END\n'
 rm -f /tmp/disk-stage-finished /tmp/disk-monitor.exit
 (
  trap 'monitor_rc=$?; printf "%s\n" "$monitor_rc" > /tmp/disk-monitor.exit' EXIT
  elapsed=0
  while [ ! -e /tmp/disk-stage-finished ]; do
   sleep 1
   elapsed=$((elapsed+1))
   if [ "$((elapsed%60))" -ne 0 ] || [ -e /tmp/disk-stage-finished ]; then continue; fi
   printf 'DISK_PROGRESS seconds=%s\n' "$elapsed"
   head -n 5 /proc/meminfo
   tail -n 5 /mnt/debian/debootstrap/debootstrap.log
  done
 ) &
 monitor=$!
 set +e
 chroot /mnt/debian /debootstrap/debootstrap --second-stage
 result=$?
 set -e
 mkdir -p /mnt/debian/var/lib/pro68k
 printf '%s\n' "$result" > /mnt/debian/var/lib/pro68k/second-stage.exit
 printf 'DISK_SECOND_STAGE_EXIT=%s\n' "$result"
 touch /tmp/disk-stage-finished
 if [ "$result" -ne 0 ]; then
  tail -n 60 /mnt/debian/debootstrap/debootstrap.log
  exit "$result"
 fi
fi
chroot /mnt/debian dpkg --audit > /tmp/disk-audit
printf 'DISK_AUDIT_EXIT=%s\n' "$?"
cat /tmp/disk-audit
printf 'DISK_AUDIT_BYTES=%s\n' "$(wc -c < /tmp/disk-audit)"
chroot /mnt/debian dpkg-query -W -f='DISK_STATE\t${Package}\t${Architecture}\t${Version}\t${db:Status-Abbrev}\n'
chroot /mnt/debian perl -Mstrict -Mwarnings -e 'print "DISK_PERL=",(6*7),"\n"'
chroot /mnt/debian /bin/sh -c 'printf "DISK_DASH=%s\n" "$((6*7))"'
chroot /mnt/debian dpkg --version
chroot /mnt/debian sha256sum --version | head -n 1
chroot /mnt/debian apt --version
if [ "$mode" != check ]; then
 mkdir -p /mnt/debian/var/lib/pro68k
 printf 'Debian minbase configured on X68060 disk\n' > /mnt/debian/var/lib/pro68k/disk-proof.txt
fi
sha256sum /mnt/debian/var/lib/pro68k/disk-proof.txt /mnt/debian/var/lib/dpkg/status
if [ "$mode" = install ]; then
 if [ -r /tmp/disk-monitor.exit ]; then
  set +e
  wait "$monitor"
  monitor_result=$?
  set -e
  printf 'DISK_MONITOR_EXIT=%s\n' "$monitor_result"
 else
  printf 'DISK_MONITOR_EXIT=unobserved-stop-requested\n'
 fi
fi
chroot /mnt/debian /bin/sh -c 'test -s /usr/lib/m68k-linux-gnu/perl-base/unicore/lib/Gc/Pi.pl && test -s /usr/share/locale/ja/LC_MESSAGES/coreutils.mo && printf "DISK_FULL_PAYLOAD_OK\n"'
printf 'DISK_KEY_PACKAGES_BEGIN\n'
chroot /mnt/debian dpkg-query -W -f='${db:Status-Abbrev} ${binary:Package} ${Version}\n' apt base-files coreutils dash dpkg libc6 perl-base
head -n 5 /proc/meminfo
cleanup
trap - EXIT
printf 'DISK_UMOUNT_EXIT=0\n'
printf 'DISK_STAGE_PASS mode=%s\n' "$mode"
