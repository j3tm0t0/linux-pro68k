# Whole-disk ext2 on an independent SCSI ID 1 (#29)

> #79 以降: ext2 は既定のビルドに入り (`PRO68K_STORAGE_PROFILE` の既定は `ext2`、FD 版は `baseline`)、書き込める ID は `PRO68K_SCSI_WRITE_ID` (既定 4) で選ぶ。現在の構成は `docs/data-disk.md`。以下は #29 時点の記録。

The two-process media-boot test passed on MC68000/noMMU, 24 MHz, 12 MiB.
Linux mounted ID 1 read-write, read the host seed, created a 64-KiB binary file
and a text file, called sync and unmounted. A separate XEiJ process reopened the
same media, mounted read-only and verified every file. Host fsck passed after
each shutdown, and debugfs dumps matched all four files byte for byte. ID 0
stayed unchanged; the read-only restart also left ID 1's whole-image hash intact.

ID 0 is an independently generated Human68k/current LOADLIN.X boot disk; no
existing HDD or earlier raw-sector persistence disk was changed. Both XEiJ
processes and both captures exited zero through official prgTini cleanup; TCP
54379 was closed. This is HDD-path validation, not a new FD2 or hardware result.

## Why ext2 first, and what ext4 still needs

The first test selects ext2 format and the ext2 driver, with no journal, ACL,
xattr or security-label support. On this build, enabling the ext2 kernel profile
adds 49,440 bytes to linux.bin with identical userland, compiler, video and SCSI
write opt-in. This is a kernel binary-size measurement, not a RAM or performance
comparison with ext4. The baseline profile retains its original applet/kernel
configuration. The opt-in profile adds BusyBox sync and sha256sum.

Linux's [ext2 documentation](https://www.kernel.org/doc/html/latest/filesystems/ext2.html)
places the primary superblock at byte 1024. That leaves the first 1024-byte boot
area for the 16-byte visible X68SCSI1 header required by XEiJ; it is not a hidden
prefix. The generator checks that every other byte, including the superblock,
is unchanged by adding the header. It creates 8 MiB, 1-KiB blocks, 256-byte
inodes and only filetype/sparse_super/large_file features, without a journal.

The [ext4 documentation](https://docs.kernel.org/admin-guide/ext4.html) describes
extents, delayed allocation and journal features, and notes that journal replay
can write even during a read-only mount unless noload is selected. These are
useful features to evaluate separately. No ext4 build, mount, crash recovery,
RAM cost or speed result is claimed by the ext2 test.

Linux 7.3.4 [ext2 Kconfig](ext2-evidence/linux-ext2-kconfig.txt) marks its driver
deprecated because of the 2038 timestamp limit and recommends the ext4 driver
for ext2 media; ext4 can also use a filesystem without journal or extents.
Accordingly, this is a small staged bring-up profile, not a permanent filesystem
recommendation. The 256-byte inode choice leaves room for a later ext4-driver
trial with larger timestamps. The decision for that next stage should use
actual kernel size, memory and workload measurements on the 12-MiB machine.

## Build and create new media

In the assigned container with the usual matching 68000 toolchain:

```sh
scripts/docker-exec.sh make -C /work/buildroot O=/work/buildroot-out busybox-dirclean
scripts/docker-exec.sh env PRO68K_STORAGE_PROFILE=ext2 /project/scripts/build-userland.sh
scripts/docker-exec.sh env PRO68K_STORAGE_PROFILE=ext2 PRO68K_SCSI_WRITE_ID1=1 /project/scripts/build-kernel.sh
make -C bootloader
scripts/docker-exec.sh python3 /project/scripts/make-ext2-fixture.py
```

The fixture generator refuses existing disk/manifest outputs, including live
and dangling symlinks. All three outputs use exclusive creation to reject a
file that appears after the precheck. The [12-case output-protection check](ext2-evidence/output-protection.json)
uses temporary copies, preserves the actual validated media hashes, and is
separate from filesystem/emulator validation. It uses e2fsprogs in the
build container, seeds a 64-KiB deterministic file and a text file, adds the
XEiJ header, then runs read-only e2fsck and dumpe2fs. It retains a pristine copy.
Filesystem operations do not require host mounting or partitioning.

Use a private bootable Human68k template with make-media.py --hdd-only. This
profile is verified by HDD boot only; earlier FD2 validation belongs to its
original smaller configuration. The write opt-in is still limited to ID 1;
ID 0 always stays read-only after Linux takes over.

The worktree/container/volume are ext2-storage / pro68k-ext2-storage; serial TCP
is 54379. The toolchain and existing Buildroot tree were copied read-only from
previous validation, Linux source was newly extracted, and BusyBox was rebuilt
with busybox-dirclean. This is not a clean-from-empty userland/toolchain build. The kernel builds
completed without warnings. The BusyBox build completed with a hush.c warning
for its existing `char *exp_word = exp_word` compiler idiom, plus a make jobserver
warning; the [actual warning](ext2-evidence/userland-warnings.txt) is preserved.
Neither warning is presented as a warning-free userland build.

## Validation route and evidence

Two distinct XEiJ processes boot MC68000/noMMU, 24 MHz, 12 MiB through SCSI ID 0,
Human68k and LOADLIN.X, with FD/HFS disconnected and no debugger RAM injection.
First mount ID 1 read-write, verify the host seed SHA256, copy the binary seed
into a new file, write text from Linux, sync and unmount. After official emulator
shutdown, host fsck and debugfs dump must confirm clean metadata and exact bytes.
Then reopen the same media in a new XEiJ process, mount read-only, verify every
file, unmount and shut down normally. ID 0 SHA256 must remain unchanged across
both processes. Keep raw logs, the real framebuffer and the before/after hashes.


The final [validation record](ext2-validation.json) includes disk hashes and
host exact-byte comparisons. [Fixture](ext2-fixture.json),
[build/size comparison](ext2-build.json), and [boot media](ext2-media.json)
identify the generated outputs. Real [write serial](../logs/2026-11-16-ext2-write-serial.log),
[restart serial](../logs/2026-11-16-ext2-restart-serial.log),
[write cleanup](../logs/2026-11-16-ext2-write-emulator.log),
[restart cleanup](../logs/2026-11-16-ext2-restart-emulator.log),
[write fsck](../logs/2026-11-16-ext2-write-fsck.log), and
[restart fsck](../logs/2026-11-16-ext2-restart-fsck.log) are saved.

![Actual XEiJ framebuffer after ext2 remount/read/unmount](images/ext2-persist.png)

This establishes a clean sync/unmount/restart path. Power-loss/crash recovery,
physical hardware, large workloads and ext4 remain untested. The SCSI host's
existing raw-command and legacy-sense limits remain as documented for #49.
