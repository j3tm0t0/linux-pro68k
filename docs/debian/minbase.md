# Debian minbase on the 140MiB MMU target

Issue #43 continues the authenticated stage1 from PRs #47/#48. This branch
uses an independent worktree, containers/volumes and XEiJ TCP port 54374.
Target: MC68060 75MHz, 12MiB base + 128MiB local RAM. Execution uses debugger
RAM loading; it does not demonstrate a persistent rootfs or media handover.

**Result: configured RAM minbase was not achieved.** Genuine Debian core
programs and package maintainer scripts ran, but original-archive Perl
unpack/re-unpack hit OOM within this140MiB RAM-only layout. The next step is
[Issue59](https://github.com/j3tm0t0/linux-pro68k-private/issues/59), standard configuration
on SCSI/ext2 using the unchanged authenticated original archives.

[Structured result and hashes](minbase-ram-validation.json) and the actual
raw logs record this failure. Preparing files or running `dpkg --version`
alone is not configured minbase success. The runtime test requires second-stage exit0, all selected
packages in `ii` state at the authenticated version, dpkg audit exit0 and real
UART command responses.

## Authenticated package set

`scripts/debian/foreign-minbase.sh` runs official debootstrap1.0.141 with
`--foreign --variant=minbase --arch=m68k --force-check-sig` against HTTPS
Debian Ports unstable. It selected 77 required packages plus 3 base packages,
including coreutils9.12-0.3, dpkg1.23.12, glibc2.43-7 and dash0.5.12-13.
Foreign extraction does not execute target maintainer scripts on the host.

`scripts/debian/prepare-minbase-ram.py` independently verifies the captured
InRelease signature, identity and Date/Valid-Until; the full m68k Packages
size/SHA256 from that signed Release; and each selected .deb's control
identity, exact version, architecture, size and SHA256. Archive contents are
not modified. The complete signed indexes remain outside the guest.

The guest keeps byte-identical paragraphs for its already selected package
closure, with a separate derived-index SHA. This shortened file is **not**
the signed complete index. It is removed after successful configuration,
before any future apt update. Signature/checksum/expiry checks remain enabled.

## RAM profile

The untouched foreign root occupied about215MiB, including a 79MiB plaintext
index and 30MiB of .debs. Even removing locale/man/doc produced a 95MiB tree
with 54MiB gzip input, too large to retain both during kernel unpacking.

The tested lean bootstrap retains GNU tools and shared libraries, original .debs,
debootstrap, and a reduced package index. It retains Perl and core Perl modules for debootstrap/debconf, and initially
omits Unicode data, bash, gconv modules and unused apt/libstdc++ libraries; genuine dpkg installs the needed
payloads in its normal order. There is no full preliminary unpack of all80
packages. The prepared directory occupies about77MiB and its gzip cpio about
48MiB. The kernel releases that input before PID1 begins package installation.

This is a trimmed **LC_ALL=C RAM profile**. Dpkg path-exclude rules omit gconv
modules, locale translations, manuals and non-copyright documentation. This
reduces the peak when dpkg holds an old payload, its replacement and an XZ
working dictionary. Charset conversion through omitted gconv modules is not
available; a future disk rootfs can install the full payload. All74 physical
copyright texts were checked byte-for-byte against the untouched foreign tree
and their hashes are [recorded](minbase-evidence/copyright-manifest.json).

PID1 mounts dev/proc/sys/devpts/shm, runs standard target
`/debootstrap/debootstrap --second-stage`, records exit status, audits dpkg,
and emits package states. It exports DPKG_DEB_THREADS_MAX=1. A diagnostic child
reports memory and debootstrap log tail every60seconds. It reads process
comm and attempts optional wchan/syscall files; those two were unavailable in
this minimal kernel, so no syscall/stack trace is claimed. A flag stops it normally after second stage; PID1 waits for it.

## Kernel and debugger path

`configs/debian/minbase-kernel.config` enables normal facilities omitted by
the first ELF profile: multiuser permissions, legacy time32/futex ABI, POSIX
timers, file locking, epoll/eventfd/signalfd/timerfd, memfd/inotify and shared
memory. Existing noMMU configuration and the default MMU profile are unchanged.

```sh
scripts/docker-exec.sh env MMU_CONFIG=/project/configs/debian/minbase-kernel.config \
 MMU_ARTIFACT_PREFIX=mmu-minbase /project/scripts/mmu/build-kernel.sh
```

This build uses an owned copy of the previously verified MMU source/toolchain
volume, not a new clean source build. The kernel and external newc gzip initrd
use BootAgent `linuxmmu` and standard BI_RAMDISK at physical`0x14000000`.
The optional `ramfs` argument appends `rootfstype=ramfs`, avoiding tmpfs's
default rootfs size cap while retaining tmpfs for /dev/shm. Existing callers
retain their command line. An optional `@ASCII-options-file` supports extra
kernel options for other MMU tests; the total line is limited to255ASCII bytes
plus NUL and checked before stopping the CPU or changing memory.

The 48MiB input exceeds the separate media-loader's low-RAM staging capacity.
Persistent SCSI/ext2 rootfs and direct streaming into local RAM are separate
tasks. Neither this RAM test nor the emulator establishes physical-machine
success.

## Observed failures and corrections

- First boot reached genuine Debian uname/getconf/dpkg, but tmpfs rootfs hit
  its size cap (`Initramfs unpacking failed: write error`). Foreign `/proc`
  was a self-symlink. The profiler makes real mount directories, and ramfs
  removes the tmpfs capacity limit.
- Dpkg-deb initially aborted with an unexpected futex error. Enabling
  COMPAT_32BIT_TIME let the same archive decompress successfully.
- A trial full restoration used `tar --unlink-first`, which failed on
  non-empty directories. `--skip-old-files` restored missing files from the
  same authenticated archives, but retaining all payloads before dpkg proved
  too expensive in RAM and was removed from the final profile.
- That trial reached real core package installation and configured base-files,
  dpkg and libc6, then OOM killed the Perl decompressor: managed139908kB,
  unevictable109868kB, anon21116kB, free5264kB; child anonRSS19152kB. This was
  an observed OOM, not an inferred entropy wait. Removing old Perl/gconv data
  and retrying the same authentic Perl package returned PERL_RETRY_EXIT=0;
  real Perl printed PERL_REAL_OK. This partial repair is not a configured
  minbase result.


- Fresh trial4 passed the core Perl installation and reached the required
  package set, but its second Perl unpack was OOM-killed again (PID2422,
  anonRSS19540kB, unevictable109008kB, free4512kB). Standard debootstrap's
  repeated unpack still held old/new RAM-backed files alongside XZ work
  memory. Its automatic retry started; the owner then used official emulator
  shutdown rather than waiting for five repeats. No final second-stage exit
  status was observed in trial4. This is an observed limit of the tested layout, not proof that
  every possible RAM bootstrap on140MiB must fail.

The positive configured-minbase acceptance checker exited1 on the actual OOM.
That is an explicitly failed integration attempt, not a successful install.
`check-minbase-ram-evidence.py` separately checks the recorded failure,
Perl control experiment, guard evidence and lifecycle. All four owned XEiJ
and capture processes were observed exiting0 through normal cleanup.
No screenshot was acquired for these failed RAM trials. No terminal image
has been reconstructed from their logs.

[First raw boot](../../logs/debian/minbase/attempt1.log),
[second raw boot including OOM and Perl control experiment](../../logs/debian/minbase/attempt2.log).
A third trial showed that debootstrap needs Perl for pkgdetails before package
configuration. Its attempted UART repair at a shortened0.03s character delay
lost input bytes; this was recorded, and the tested0.15s delay restored. Baud
configuration78125 is not a claim of lossless continuous receive throughput.
[Third raw boot](../../logs/debian/minbase/attempt3.log),
[fourth raw boot including required-phase OOM](../../logs/debian/minbase/attempt4.log).
These owned XEiJ instances exited through official prgTini with code0, as did
their socket/log capture processes; no bulk or signal-based shutdown was used.

## Evidence and reproduction

- [Signed InRelease](minbase-evidence/InRelease), [Release body](minbase-evidence/Release), [gpgv output](../../logs/debian/minbase/signature.log)
- [Package manifest and dependency fields](minbase-packages.json), [exact selected paragraphs](minbase-evidence/selected-Packages)
- [Required set](minbase-evidence/required), [base set](minbase-evidence/base), [deb paths](minbase-evidence/debpaths), [foreign output](../../logs/debian/minbase/foreign.log)
- [Live option-guard result](minbase-evidence/options-guard-test.txt), [rejections](../../logs/debian/minbase/options-guard-install.log), [continuing guest](../../logs/debian/minbase/options-guard-install-serial.log)
- [Effective kernel config](minbase-evidence/kernel.config), [dpkg ELF](minbase-evidence/dpkg-elf.txt), [dash ELF](minbase-evidence/dash-elf.txt)

Complete indexes are retained in the owned preparation volume at
`/work/minbase-audit/metadata/Packages-{m68k,all}.xz` and in ignored
`artifacts/minbase-metadata/`; the plaintext index and original .debs remain
in untouched `/work/minbase`. The profiler rejects existing output trees and sibling manifests, including
live or dangling symlinks, before preparation. Manifest creation is exclusive;
the foreign helper also rejects dangling output symlinks.
[Output-protection tests](minbase-evidence/output-protection-test.txt).

```sh
scripts/setup-debian-rootfs.sh
# Inside that owned preparation container:
/project/scripts/debian/foreign-minbase.sh /work/minbase
python3 /project/scripts/debian/prepare-minbase-ram.py --output /work/minbase-lean-perl-modules
/project/scripts/debian/pack-rootfs.sh /work/minbase-lean-perl-modules /project/artifacts/debian-minbase-lean-perl-modules.cpio
# This reproduces the RAM trial, which is known to OOM:
# build with MMU_CONFIG above and start one owned XEiJ plus a fresh serial log:
python3 tests/xeij/mmu/debian-minbase-test.py --boot --emulator-log build/xeij-minbase-final.log
```

This uses Debian Ports **unstable**, not an official stable release
architecture. [Debian's m68k page](https://www.debian.org/ports/m68k/) describes
the unofficial port and MMU requirements. The [debootstrap manual](https://manpages.debian.org/trixie/debootstrap/debootstrap.8.en.html)
distinguishes foreign extraction from target configuration. Later preparation
must authenticate its then-current release rather than disable expiry for
this snapshot.


## Handoff to disk configuration

The untouched foreign tree is in owned Docker volume`pro68k-debian-minbase`
at `/minbase` (container path`/work/minbase`), including every original
`.deb` under `var/cache/apt/archives`. Complete signed metadata is at
`/minbase-audit/metadata`. Copy those read-only into a new owned volume;
never use this RAM profile's path exclusions for the disk installation.
The derived lean trees and experimental images remain separate siblings.
No configured-rootfs archive was exported: the tested kernel has no BLOCK or
NET path, and its RAM filesystem is lost on emulator exit. Re-running the
standard target second stage on the disk is the handoff route.

Issue59 owns disk configuration/audit; Issue60 owns independent IPL/root boot;
Issue58 integrates both. The agreed disk protocol uses an empty embedded
initramfs, `root=/dev/sdb rootfstype=ext2 rootwait rw`,
`init=/sbin/pro68k-init x68k_scsi_write_id=1`, and kernel devtmpfs automount.
The package-external wrapper mounts proc/sys and launches Debian dash.
With an absolute usrmerge `/sbin` symlink, stage it via the host root's
`usr/sbin/pro68k-init` path, rather than following `/sbin` out of that tree.
