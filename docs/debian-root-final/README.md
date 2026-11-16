# Configured Debian minbase from ROM and SCSI disk root

Two independent XEiJ processes booted a configured Debian Ports m68k minbase
from ROM, standalone SCSI ID0 IPL, and a whole-disk ext2 ID1 root. No Human68k,
FD, HFS, debugger RAM/register injection, initrd or embedded test /init was used.
The existing validated PR61 kernel and IPL are unchanged. This is an emulator
result, not a physical X68060 result.

Target: MC68060 / 75MHz, base RAM12MiB plus noncontiguous local128MiB, MMU enabled
(TCR32768 / 0x8000, local mapping134217728bytes). SCC-A is configured78125bps,
8N1/no flow control; commands use the existing paced input. This does not prove
continuous receive throughput. MMU Linux remains serial-only; the image below
is the actual SerialConsole receiving SCC-A, not a Linux framebuffer console.

## Observed results

Both processes (PID85361 and86176) reached `/sbin/pro68k-init`, then the real
disk's Debian dash shell. Numeric mountinfo fields identify root as device8:16,
ext2 `/dev/root`. Each boot checks **all80 rows** against the signed-package
manifest: Package, Architecture, exact Version, exactly `ii`, with no duplicate,
extra or missing rows. `dpkg --audit` returned0 and produced no output. Perl
with strict/warnings, getconf LONG_BIT32, dpkg1.23.12 and apt3.3.4 executed.
The manifest's original preparation `configured:false` is retained; runtime
configuration is independently established here and in PR62, not inferred
from downloading or unpacking deb files.

The first process wrote `/var/tmp/pro68k/proof`, sync'ed, checked its SHA and
remounted root read-only. The second process read the same SHA and again
remounted read-only. A write to ID0 was denied and its entire SHA stayed the
same. Both serial capture processes, the short GUI capture and both XEiJ
processes closed normally with exit0 through official XEiJ.prgTini. There was
no name-based kill, signal termination of XEiJ, or unclosed owned VM.

```text
VFS: Mounted root (ext2 filesystem) on device 8:16.
15 1 8:16 / / rw,relatime - ext2 /dev/root rw,errors=continue
DEBIAN_AUDIT_CLEAN
DEBIAN_AUDIT_RC=0
DEBIAN_CONFIGURED_PERL_OK
8aad1e03ebe361c876e13366d9ae24c0e015109442a5c68ab392049fa6e0e34c  /var/tmp/pro68k/proof
ROOT_RO_RC=0
```

These are excerpts, not a replacement for the complete raw streams below.
After all emulators closed, read-only e2fsck completed all five passes with
exit0 and no inconsistency messages. Final ID1 SHA256 is
`59a39a765c148ede7b38e21246346ea4bc492da5480e27c91c63b0576987f010`.

Power request to serial shell prompt took **107.738170583s** and
**107.707158041s** host monotonic wall time, one trial each. These are75MHz
emulator observations including host overhead, not guest cycle measurements,
24MHz results, or isolated CPU/assembler performance comparisons.

![Actual serial stream after second ROM boot: ext2 RO,80 installed,Perl](../images/debian-configured-root.png)

## Provenance and failures kept separate

PR62 supplies the authenticated80-package, untrimmed original Debian payload
configured on disk. Its first debootstrap run printed success, but a sleeping
monitor prevented observation of the installer exit and guest umount. That
attempt was closed through official emulator cleanup, preserving an unclean
first-stop original. A separate working copy received e2fsck counter corrections
and Pass3A directory optimization (48blocks released). Independent subsequent
RAM-tools verify/check boots established80 exact installed states, empty audit,
program execution, persistence and clean umount/fsck. We do not claim that the
original installer exit0 was observed or that the blocked sleep cause is fixed.
PR66's independent sleep tests did not reproduce it.

The owner stopped all VMs and authorized read-only copying of stable ID1 SHA
`15d19d7284f17db12199e026c5fea8a546e5ed4fd1e254cef7f079c8de6476f3`.
This task exclusively copied it, preserving that source. On its **own copy**,
debugfs added the tracked302-byte disk-root-init to `/usr/sbin/pro68k-init`,
mode0100755 (the Debian `/sbin` symlink resolves there). Readback matched SHA
`27a5d3ded380fca0ccb1f0e8ccc4e23859817ea78f1bbacedd202440b2dabf96` and
preboot fsck was clean. The wrapper mounts proc/sys, uses kernel devtmpfs,
redirects to ttyX0 and execs an interactive shell. This is minbase shell bringup,
not Debian's normal service/init startup or a tested network/online apt setup.

Our first ROM trial reached real root,80 matching packages,audit and Perl, but
the harness incorrectly required the word `Debian` in dpkg --version output.
The actual output is `dpkg version 1.23.12 (m68k)`. It was a predicate failure,
not a guest program failure. Official emulator/capture cleanup succeeded; root
RO was not reached. Its raw logs and512MiB media remain preserved separately.
A regression accepts actual anchored dpkg/apt lines and rejects command echo.
The successful two-boot run started with a **new copy** of the owner's source,
not that failed trial's disk.

The optional root-image selector rejects other-worktree/outside paths,
symlinks/non-files, hardlinks, ID0 aliases and saved original/first-stop names
before emulator startup. Seven negative cases were exercised without a VM;
the intended owned working image passes. Exact numeric mountinfo matching also
has a real-capture positive and command-echo-only negative check. Capture close
precedes final raw-log saving, and nested cleanup still requests official quit
on verification failures. GUI screenshot creation removes a stale target first.

## Evidence and reproduction

- [Runtime validation and timing](validation.json), [artifact sizes/SHA](artifacts.json), [owner handoff and wrapper](handoff.json).
- [First write boot raw UART](../../logs/debian-root-final/write-serial.log), [second boot raw UART](../../logs/debian-root-final/check-serial.log), [short actual GUI stream](../../logs/debian-root-final/check-gui-serial.log).
- [Write lifecycle](../../logs/debian-root-final/write-emulator.log), [check lifecycle](../../logs/debian-root-final/check-emulator.log), [preboot fsck](../../logs/debian-root-final/preboot-fsck.log), [postboot fsck](../../logs/debian-root-final/postboot-fsck.log).
- [Failed first predicate trial](attempt1.json), [actual UART](../../logs/debian-root-final/attempt1-serial.log), [normal emulator close](../../logs/debian-root-final/attempt1-emulator.log), [predicate regression](tools-predicate-regression.json).
- [Media guard cases](media-guards.json), [actual mountinfo/echo-only checks](mountinfo-check.json).

The preserved runnable images live in the owning worktree
`.codex/worktrees/debian-root-integration/artifacts/`: `mmu-root-final-id0.hds`
(8MiB) and `debian-configured-id1.hds` (512MiB). They are ignored artifacts,
not files assumed present in the root main checkout. Boot ID0 SHA is
`5610b0923b958a14ada2ccadfb89c1e0c5da03d84317719e2b6373d99c979c4e`.
Use fresh exclusive working copies rather than overwriting the preserved images
or any attached live media. Source preparation and authentication are documented
in PR62; disk-root kernel/IPL construction is documented in PR61.

With the owned boot inputs and a freshly prepared configured working copy:

```sh
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-disk-root.py \
  --port 54383 --root-image artifacts/debian-configured-id1.hds \
  --configured-manifest docs/debian/minbase-packages.json --snapshot-at-end
scripts/docker-exec.sh e2fsck -fn /project/artifacts/debian-configured-id1.hds
```

The container/volume is pro68k-debian-root-integration and TCP port54383;
other owners' resources and neighboring x68k sources/settings remain untouched.
The retained source59 image is not modified by the integration test.
