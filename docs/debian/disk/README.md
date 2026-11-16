# Debian minbase on SCSI/ext2 (Issue59)

The original signed Debian Ports/m68k unstable payload is installed on a new
512MiB whole-disk ext2 ID1 image. The first target debootstrap second stage
printed `Base system installed successfully.`; its exit value was **not
observed**. A background GNU `sleep 1` monitor remained blocked, and the old
helper waited for that monitor before printing the installer result. That run
is not claimed as a clean, exit-zero installer test.

The emulator and serial capture were subsequently closed through their official
control commands (both exit0). The mounted guest filesystem was stopped without
an observed guest sync/umount. An exclusive `debian-disk-id1-first-stop.hds`
snapshot preserves that state. Read-only e2fsck reported inconsistent free block
and inode counters. Only a new exclusive copy was repaired; its repair output
contains the counter corrections and `Pass 3A: Optimizing directories`, which
also released48blocks; this was not counter-only repair. A subsequent full
read-only check has no
reported inconsistency. See [first-stop.json](first-stop.json),
[repair.json](repair.json), and the exact logs in `logs/debian/disk/`.
The original initial image and first-stop snapshot remain unchanged.

Independent `verify` and `check` runs use the repaired working copy. `verify`
does not rerun debootstrap: it queries dpkg audit and all package states, runs
Perl/dash/GNU/dpkg/apt, creates a persistence proof and syncs/unmounts. `check`
opens the disk in a different XEiJ process and compares the same dpkg status
hash and proof. The host parser requires exactly the authenticated80
Package+Architecture identities, exact versions and exact `ii ` status; it
rejects duplicates, extra non-ii rows and `iiiR`. The independent `verify` run passed all80 exact states, empty audit, genuine
programs, sync/umount and post-close fsck. Its record is
[verify-validation.json](verify-validation.json); the separate restart passed in another process with the same dpkg status and
proof hashes: [check-validation.json](check-validation.json). Both processes
closed capture/emulator normally with exit0, cleanly unmounted in the guest,
and passed post-close read-only fsck without reported inconsistency. The target stage took63.59host
seconds and the whole RAM boot through verification158.23host seconds, one
trial on this host; these are not debootstrap duration or physical-machine
timings.

Original authenticated80.debs and the unfiltered foreign root are copied from
Issue43 through a read-only source mount. No archive repacking or locale,
Unicode or gconv pruning is used for this disk. Full signed metadata and every
original archive remain in the dedicated source volume. The initial target
run read all80 archive hashes over real guest SCSI/ext2; they match
[source-authentication.json](source-authentication.json), which retains the
signed-selection record. Package copyright files remain in the unfiltered
root. Debian Ports m68k here is unstable, not a current stable release arch.
PR54's failed RAM-only minbase result remains unchanged.

Runtime profile: Linux7.3.4, MC68060/75MHz, MMU enabled, 12MiB base+128MiB local
RAM, SCC-A78125 8N1. The initramfs holds genuine Debian GNUtools; the chroot root
is ID1. The kernel profile is `configs/debian/disk-kernel.config`, including the
Debian-required settings and MMU SCSI/ext2 support. Dedicated containers/volumes
are `pro68k-debian-disk-source` and `pro68k-debian-disk-build`, serial TCP54381.
Their sources were copied with owner permission; this is not a from-download
clean-build claim. All images and logs are under this worktree.

This task uses debugger RAM loading, not independent IPL/root boot. The display
remains firmware768x512 and this MMU profile is serial-only; no VGA framebuffer
or physical-machine success is claimed. Independent IPL/root boot and its
`/sbin/pro68k-init` wrapper belong to Issues60/58. The handover for that work is a
configured disk and its independent audit/persistence evidence, once verified.

A separate Issue65 reproducer found normal GNU/libc/raw32/raw64 sleep behavior
before/after UTC changes and after32MiB PIO. The original long-running monitor's
cause is unresolved; no generic timer/ABI fix was inferred from the hang.

![Actual serial GUI after independent check](../../images/debian-disk-serial.png)

[Actual XEiJ framebuffer](../../images/debian-disk-framebuffer.png) shows the
unchanged firmware display, not a Linux graphical console.

[artifacts.json](artifacts.json) records exact sizes/hashes and the preserved
source volume. The final512MiB configured disk SHA256 is
`15d19d7284f17db12199e026c5fea8a546e5ed4fd1e254cef7f079c8de6476f3`.

## Rechecking the configured image

Use a new owned worktree/container/volume/port and exclusive image copy, never
an image mounted by another process. The recorded harness invocations were:

```sh
XEIJ_HOME=/path/to/XEiJ python3 tests/debian/disk-test.py verify --case verify
XEIJ_HOME=/path/to/XEiJ python3 tests/debian/disk-test.py check --case check --gui
```

These use `debian-disk-id1-repaired.hds` and `debian-disk-tools-v4.cpio.gz` by
default. `verify` establishes the proof after audit/program queries; `check`
requires the earlier `verify/validation.json` and compares its status hash.
The directories are exclusive and should not be overwritten to repeat a run.
The raw PASS sentence from the recorded harness also says "real second stage";
for verify/check it means the configured-state checks only, not a second-stage
rerun or a recovered initial installer exit. That wording is corrected in the
current harness. Guest helper and predicate semantics are otherwise the same.

To regenerate a new fixture from the authenticated source, expose only the
owned source copy at `/source:ro` in the owned build container and run
`scripts/debian/make-disk-fixture.py` there. It refuses existing outputs and
root trees, including dangling symlinks. The initial ID1 copy must then be
configured with `install`; this may take a long time at75MHz. The current
helper saves the real second-stage result before monitor handling, unlike the
first recorded helper. None of that rewrites the initial run's unknown exit.

The writable `--disk` guard runs before creating run directories or control/log
changes. It accepts only an own-artifacts basename naming a regular non-symlink
file with one hard link; ID0, original and first-stop names are protected
case-insensitively, including aliases on the host macOS filesystem.
Absolute/traversal/subdirectory paths, symlinks (including the artifacts
directory), missing paths, non-regular files and hard-link aliases are rejected.
[disk-input-test.txt](disk-input-test.txt) exercises these without a VM.
