# MMU Debian userland and whole-disk SCSI ext2

Issue #55 connects the normal Motorola-MMU kernel to the existing MB89352 PIO
SCSI driver, Linux sd, and ext2. This is an independent configuration from the
MC68000/noMMU storage tests. The default MMU ELF bring-up profile is unchanged;
`MMU_CONFIG` selects `configs/mmu/x68k-mmu-storage.config` for this integration.

## Implementation

`scripts/mmu/enable-scsi.py` wires the shared `kernel/x68k-scsi.c` into the MMU
BSP without a divergent driver copy. The driver remains byte-for-byte the PR53
implementation: default read-only, explicit `x68k_scsi_write_id=1` enables only
ID1, and ID0 is never writable. Format and unsupported writes remain blocked.
The existing MMU head.S mapping covers physical0xe00000..0xffffff identically,
supervisor-only and uncached; the MB89352 register window0xe96020 is in that
mapping. PIO uses no DMA addresses. The BSP retains its MFP-C100Hz timer and
SCC-A78125bps interrupt-driven receive path.

The optional BootAgent eighth argument is compatible with the parallel Debian
profile: literal `ramfs` or `@/absolute/ASCII-options-file`. Options are checked
for ASCII, embedded NUL/CR/LF, length and the final m68k255-byte command line
limit before CPU stop or RAM mutation. The shared default arguments remain.
The test uses `rootfstype=ramfs x68k_scsi_write_id=1`.

## Input provenance and scope

The Debian GNU tools were copied, with the owner's read-only permission, from
`pro68k-debian-minbase:/minbase-lean`, then modified only in this task's volume.
[Source authentication/package manifest](payload-source.json) records the
Debian Ports InRelease/index/deb hashes and key fingerprint. The producer is
PR54 (`07ff376fd272895cdaaf75237343275476601ac9` observed during integration). This is the lean
foreign/package payload, **not a successfully configured Debian minbase**.
Archives, apt lists and the debootstrap directory are removed from the copy.
A normal shell `/init` mounts proc/sys/devtmpfs and starts genuine Debian dash.
GNU mount, dd, sync, umount and sha256sum are actual Debian executables.

The small `storage-sg` executable is our own test source, dynamically compiled
with GCC14.2 and cross glibc2.41-11cross1 against the running Debian glibc2.43-7;
it is not described as an authenticated Debian package. It tests raw SG_IO
protection/errors separately from the genuine Debian filesystem commands.

The kernel source was seeded read-only from the old task's Linux7.3.4 source
into a new volume, then rebuilt in this task. This is not an empty-volume clean
kernel reproduction. Inputs and resulting binary/config hashes are preserved.

## Owned environment and reproduction

Worktree `mmu-storage`, container/volume `pro68k-mmu-storage`, TCP54380. All
writable images are new files in this worktree. ID0 is a dedicated1MiB fixture,
not the user's disk; ID1 is a new32MiB whole-disk ext2 image. The XEiJ header
occupies the reserved first boot-block bytes; ext2 starts at its standard
superblock offset1024. There are no partitions, existing disks or ext4 involved.

```sh
# After permission to read/copy the producer's authenticated payload into our
# own /work/storage-root; never modify or run the producer's environment:
scripts/docker-exec.sh /project/scripts/mmu/pack-storage-root.sh
scripts/docker-exec.sh env MMU_CONFIG=/project/configs/mmu/x68k-mmu-storage.config \
  MMU_ARTIFACT_PREFIX=mmu-storage /project/scripts/mmu/build-kernel.sh
python3 scripts/mmu/make-storage-disks.py
printf 'rootfstype=ramfs x68k_scsi_write_id=1\n' > artifacts/storage-options.txt
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-storage.py
# Sequential, temporary real serial GUI for screenshot evidence:
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-storage.py --gui
```

The build container additionally needs e2fsprogs1.47.2 and
libc6-dev-m68k-cross2.41-11cross1 for the fixture/helper. The disk builder creates
files exclusively and refuses existing outputs. Keep the generated disks and
ignored artifacts after validation. `linux-stub.bin` is the independent MMU
bootstrap from `scripts/mmu/build-stubs.sh`.

Each run starts one owned XEiJ 060turbo/MC68060/75MHz/base12MiB/local128MiB,
initializes it through official power, then RAM-loads the kernel and external
initrd. **This is debugger RAM loading, not ROM/IPL/LOADLIN media boot.**
The ID0 fixture is not a bootable system. FD and HFS are disconnected.
Terminal/socket/log and emulator are closed normally, with `prgTini` and exit0;
there is no signal/kill fallback or operation on other owners' processes.

## Failure diagnosis

The first attempt RAM-loaded while `-onatstartup=off` had not initialized power:
CPU clock0, local mappedBytes0, bootstrap SCC polling at PC0x300086 and no serial
bytes. Official power before RAM load initializes75MHz and local128MiB and fixes
this harness issue. A later two-process test mounted/wrote/read/hashed/unmounted
successfully but its final MMU assertion raced against a pre-load status line.
The harness now waits for fresh state bytes after its read-only request.
These failures are separate from filesystem or disk corruption.

## Limits

Linux MMU framebuffer/keyboard, configured Debian minbase, disk-root init and
ROM-to-disk-root boot are separate work. The current Linux path is serial-only;
firmware retains768×512/about31.5kHz, as recorded by the read-only display state.
PID1's console shell has no job control. No physical X68060 result is claimed.

## Validation and evidence

The two-process test writes a text file and16KiB of allocated data to ID1,
syncs, unmounts and normally closes the first emulator. A new XEiJ process
RAM-boots the same kernel/userland, mounts the same filesystem and checks both
SHA256 values before sync/unmount. This is independent-process persistence,
not a claim of sudden-power-loss durability or a disk-root boot.

The same runs exercise SG_IO through `/dev/sg0` (ID0) and `/dev/sg1` (ID1):
ID0 WRITE10 must return DATA PROTECT7/27; ID1 unsupported FUA must return5/24;
a READ10 beyond the32MiB target must return CHECK CONDITION; a valid READ10
must then return the actual XEiJ header and no residual. The out-of-range
target's legacy sense response is all zero in XEiJ, as already documented in
PR53; we assert CHECK CONDITION and recovery, not a fabricated standard sense.
Normal block writes to ID0 also fail readonly, and the entire ID0 image hash
is checked unchanged after each emulator exits. The shared driver has not been
relaxed to make these tests pass. GNU sha256sum after the raw errors verifies
that regular filesystem I/O still succeeds.

The timer is checked using `/proc/uptime` before and after I/O. Enabled TCR0x8000,
CPU9/FPU6/75MHz and separate12+128MiB mapping are read after the tests. The sd
messages report ID0 write-protected and ID1 writable only with the explicit
opt-in. XEiJ does not implement the requested caching mode page, so sd logs
"Asking for cache data failed" and assumes write-through. This is preserved in
the stream rather than treated as successful cache probing.

## Saved result

The final headless write/check runs use different XEiJ processes and both pass.
The proof file SHA256 is
`edd13856a91f2d60bc29c536bda567ea064385526528af1782a132faf050566a`;
the16KiB file is
`4fe7b59af6de3b665b67788cc2f99892ab827efae3a467342b3bb4e3bc8e5bfe`.
ID0 remains
`7453695a2069f106ccf60c48a9c1056c567ab313cd12f83835043cac58d901a7`.
The headless timer samples progress99.06→195.74 and99.18→157.51 seconds.

- [Conditions, input hashes and two-process results](validation.json)
- [Actual write-phase UART](../../logs/mmu-storage/write-serial.log)
  / [emulator state and cleanup](../../logs/mmu-storage/write-emulator.log)
- [Actual independent-check UART](../../logs/mmu-storage/check-serial.log)
  / [emulator state and cleanup](../../logs/mmu-storage/check-emulator.log)
- [Initial disk hashes](disks-initial.json)
- [Initial power failure state](../../logs/mmu-storage/initial-power-state.log)
- [Earlier successful file checks with the harness state race](../../logs/mmu-storage/initial-check-serial.log)

The final kernel `_end` is0x22c000, safely below the RAM-loader's0x300000
bootstrap reservation. Shared driver source SHA256 is
`68de93734912638081ea117c3f778b27b676f46249d64d659bf6c029a25a502c`,
matching the exact file copied into the MMU kernel source tree.

- [Real temporary serial GUI screenshot](../images/mmu-storage-serial.png)
  / [GUI validation](validation-gui.json)
  / [actual GUI stream](../../logs/mmu-storage/check-gui-serial.log)
- [Post-close readonly e2fsck: exit0, all5 passes](../../logs/mmu-storage/fsck.log)
  / [host ext2 inode read](../../logs/mmu-storage/proof-stat.log)
- [Final preserved artifact hashes](artifacts-final.json)

The filesystem's mount/unmount metadata changes its whole-image hash between
runs. The per-file hashes are invariant; each saved validation JSON identifies
that run's disk state, while artifacts-final.json identifies the preserved
post-GUI image. The source/options API is identical to PR54, whose live-guest
NUL/LF/non-ASCII/overlong guard test also confirms continued Debian execution.

The shared guard result is preserved at [PR54 dc92d3f](https://github.com/j3tm0t0/linux-pro68k-private/blob/dc92d3fa6e8160fdbdbf819e4b9691654427dac0/docs/debian/minbase-evidence/options-guard-test.txt).

The builder now preflights ID0, ID1 and the initial manifest together, rejecting
existing files and any symlink (including dangling links) before creating an
output. Disks retain `xb`, and the manifest uses `x` for exclusive creation.
[The temporary-copy protection test](builder-protection.json) exercises all3
outputs as existing files, links, dangling links and competing file/link
creation after preflight (15 cases). Formatting is a no-op in this isolated
protection test; actual ext2 validity is covered by the VM/fsck results above.
All verified media and manifest SHA256 values remain unchanged. This targeted
builder fix requires no new VM run.
