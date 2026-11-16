# Real ext2 swapfile eviction and readback on MMU Debian

Issue #67 adds an **opt-in** MMU disk-root profile with CONFIG_SWAP=y and
CONFIG_VM_EVENT_COUNTERS=y. The existing disk-root/noMMU profiles, BSP and
MB89352 PIO driver are unchanged. Tested target: XEiJ MC68060/75MHz, base12MiB
plus local128MiB, ROM→new SCSI0 IPL→normal MMU Linux7.3.4→configured Debian
SCSI ID1 ext2 root. This is not a noMMU or a68030 validation.

## Actual proof, before free or swapoff

The single active backend is `/var/swap/pro68k.swap`:64MiB file,0600, fully
written by dd. Zswap is disabled in the actual config; /proc/swaps contains no
zram/other backend. The test does not stop at swapon success.

One process (PID36) allocates private anonymous mappings in8MiB steps, fills
all words with a nonzero offset/seed-derived pattern, and retains every mapping
while verifying all data. No same-size oracle is allocated. Allocation stops
as soon as the observed private VmSwap reaches the8MiB threshold and pswpout
increases. Maximum20chunks and a24MiB combined MemAvailable+SwapFree reserve
check bound the test. This reserve is not a promise of24MiB physically free RAM.
No DONTNEED or data-dropping advice is used.

The observed trial stopped at17chunks =136MiB (142606336bytes):

| Checkpoint | Private VmSwap | pswpout | pswpin |
|---|---:|---:|---:|
| Before anonymous allocation |0KiB|0pages|0pages|
| Before readback |16932KiB|4254pages|0pages|
| After full readback, before free |11760KiB|7107pages|3287pages|

All35651584words matched their recomputed values. With4096-byte pages, the
pre-readback swapout is17424384bytes and the readback swapin increment is
13463552bytes. The latter is sampled while the buffers still exist, before
munmap or swapoff, so swapoff I/O is not used as the recovery proof. All mappings
are checked sequentially; the working set exceeds RAM, so the test does not
claim every checked page remains resident simultaneously at the end.

Readback visits chunks in reverse allocation order to avoid needlessly evicting
not-yet-checked old chunks. Within each chunk every32-bit word is read/checked.
The reported `peak_VmSwap_kB=16656` is the maximum of the allocation-checkpoint
samples; the separate pre-readback sample is16932KiB and is authoritative for
that checkpoint. It is not described as a continuously observed absolute peak.

An independent host checker verifies the raw same-PID samples, out/in deltas,
word/byte coverage, single file, no mismatch, swapoff and actual rootRO table.
The C process fsyncs its summary proof on ID1; its SHA is
`0c6bc97b41f4d930c3ae4c507f8c3807271d24aa10cd25f530987db7f16a5825`.

## Pressure limits and cleanup

The kernel reported allocation stalls of10 and11seconds under PIO reclaim.
They are preserved in the raw log. No OOM kill was observed; the probe recovered,
verified all data and exited0. This is a controlled pressure test, not a claim
of interactive performance or immunity to OOM with arbitrary loads.

After SWAP_PRESSURE_BEGIN, the host sends no further UART input until the
program's exit marker or a1200-second host-monotonic deadline. The measured
load duration was219.524host seconds, one actual pressure trial. The coordinator
reported a concurrent host MAME-j4 build. This is neither cycle timing nor an
isolated PIO/real-machine benchmark. Polling reads the captured file; it does
not wake the guest with diagnostic keystrokes.

At a deadline the runner requests cooperative cancellation, then accepts clean
shutdown only after actual swapoff0, empty /proc/swaps, sync and a read-only
root mount table. A recovery failure is recorded as unclean/unconfirmed and
must be preserved and retried on a fresh copy, not called clean because Java
exits0. The C probe polls stdin at bounded word boundaries and frees mappings/
restores stdin flags on ordinary exit; no host signal/kill fallback is used.

## Restart and file persistence

Both successful processes swapoff the file, show no remaining active swap,
sync/remount rootRO and use official XEiJ.prgTini with exit0. A new independent
ROM-booted process sees the same file size/mode/allocated block count and UUID
`fe2a7857-f5d9-4281-afa2-7d4d5deff5c1`, activates it without rerunning mkswap,
and reads the exact same proof SHA. The second run validates activation/file
persistence only. It does not claim live process RAM, SwapUsed, or a second
pressure cycle survives/repeats across reboot.

After all owned processes close, host e2fsck -fn completes all5passes/exit0.
ID0 is unchanged. The original configured source remains SHA
`59a39a765c148ede7b38e21246346ea4bc492da5480e27c91c63b0576987f010`.
Only this worktree's copied ID1 and newly generated IPL0 are written.

## Why64MiB yields64012KiB usable

The file is67108864bytes and has131586allocated512-byte blocks. Ext2 includes
indirect metadata blocks in st_blocks; equality to the data byte count is not
the nonsparse test. Actual dd wrote64full1MiB records, swapon accepted the file,
and final debugfs filefrag covers logical1KiB blocks0..65535 with no gaps.

The filesystem uses1KiB blocks; Linux pages are4KiB. The actual Linux7.3.4
mm/page_io.c generic_swapfile_activate requires physically4KiB-aligned,
contiguous groups and excludes the header page. Replaying this algorithm on
the real blockmap yields exactly the kernel's64012KiB,455swap extents and
225844KiB physical span. The544data extents remain nonsparse; some physical
runs cannot be used as complete aligned swap pages. The span is address range,
not225844KiB allocated to a64MiB file. We report the actual usable capacity,
not an assumed65532KiB.

## Attempts retained, including failures

1. **Preparation:** dd, chmod and mkswap succeeded. The first harness incorrectly
   required allocated blocks to equal data bytes, overlooking indirect metadata.
   It failed before swapon or pressure. The guest was remounted read-only and
   normally closed; host fsck passed. This was a harness failure, not swap proof.
2. **Without event counters:** corrected stat accepted the prepared file and
   swapon succeeded. The probe refused missing pswpout counters before mapping
   anonymous memory. CONFIG_VM_EVENT_COUNTERS was then enabled in the opt-in
   profile. Swapoff, rootRO, official exit0 and fsck were observed for this
   attempt too. Neither early attempt is counted as an eviction test.
3. **Accepted:** the event-enabled kernel, final probe, actual pressure, independent
   ROM restart and final fsck described above. Only this attempt proves eviction
   and readback. The previously prepared file was reused through a SHA-pinned
   receipt recording clean shutdown; it was not reformatted on restart.

## Reproduction and provenance

The seed is the configured Debian disk from #63, copied read-only with the
owner's permission. This work does not perform another Debian installation.
The owned Docker container/volume is `pro68k-mmu-swapfile`, TCP54385. Linux7.3.4
source was seeded read-only from an existing owned build volume and compiled
into separate output; this is not described as a pristine-source clean build.
The source/BSP/driver hashes and filesystem/compiler versions are recorded in
[the tools log](../../logs/swapfile/accepted-filesystem-tools-source.log).

From an isolated worktree with its own build environment, create a new copy
using the helper (the named output and receipt must not exist):

```sh
python3 scripts/mmu/copy-swap-seed.py --source /path/to/stopped/debian-configured-id1.hds --output "$PWD/artifacts/debian-swap-id1.hds" --sha256 59a39a765c148ede7b38e21246346ea4bc492da5480e27c91c63b0576987f010
scripts/docker-exec.sh env MMU_CONFIG=/project/configs/mmu/x68k-mmu-swap.config MMU_ARTIFACT_PREFIX=mmu-swap-events /project/scripts/mmu/build-kernel.sh
scripts/docker-exec.sh m68k-linux-gnu-gcc -Wall -Wextra -m68020 -Os -Wl,--build-id=none /project/tests/swap/pressure.c -o /project/artifacts/swap-pressure
```

Stage the resulting kernel, System.map and actual config under the runner's
`linux-mmu-swap-events.bin`, `System-mmu-swap-events.map` and
`mmu-swap-events.config` names. With the owned image **stopped**, use debugfs
to create `/usr/local/bin` if needed and write the ELF there as
`pro68k-swap-pressure`, mode0755. Dump it back and compare byte-for-byte with
the source ELF; run read-only fsck before boot. Never edit a mounted image.
The final acceptance uses the unchanged existing ROM-media builder:

```sh
scripts/docker-exec.sh python3 /project/scripts/mmu/build-root-media.py --kernel /project/artifacts/linux-mmu-swap-events.bin --system-map /project/artifacts/System-mmu-swap-events.map --output /project/artifacts/mmu-swap-events-id0.hds
python3 tests/xeij/mmu/test-swapfile.py
```

The fresh runner writes all64MiB, runs mkswap and then tests two independent
ROM boots. The saved accepted run instead supplied `--prepared-receipt` for
the clean prepared image from the two early attempts; that mode verifies the
exact disk SHA, UUID, stat and prior rootRO/exit0 receipt before reuse. An
unconfirmed or writable shutdown must be preserved as such and retried using
a fresh copy. There is no automatic fstab activation in this change.

## Saved evidence

- [Actual runtime validation](validation.json), [independent counter/data checker result](pressure-evidence.json), [actual final config](kernel-with-events.config).
- [Final media, ELF, kernel and map SHA256](artifacts-final.json), [copy guard tests](copy-guards.json), [blockmap replay](final-blockmap-analysis.json).
- [Pressure raw UART](../../logs/swapfile/accepted-pressure-serial.log), [restart raw UART](../../logs/swapfile/accepted-restart-serial.log), [final read-only fsck](../../logs/swapfile/accepted-fsck.log).
- Preparation/no-events raw UART, actual configs and progress receipts remain in this directory and `logs/swapfile/`; failure output is not replaced with a successful transcript.

The screenshot is an actual short-lived serial GUI after the second boot,
showing the **persisted proof**, file stat, empty active-swap table and rootRO.
Its long proof line is clipped by the real terminal width. It is not a picture
of the original live pressure process and is not reconstructed from text.

![Actual restart terminal with saved swap proof](../images/swapfile-restart-proof.png)

The independent checks can be rerun without starting an emulator:

```sh
python3 tests/swap/test-copy-guards.py
python3 tests/swap/test-runner-cleanup.py
python3 tests/swap/check-evidence.py logs/swapfile/accepted-pressure-serial.log --output docs/swapfile/pressure-evidence.json
python3 tests/swap/analyze-blockmap.py logs/swapfile/accepted-final-blockmap.log logs/swapfile/accepted-pressure-serial.log --output docs/swapfile/final-blockmap-analysis.json
git diff --check
```

Review follow-up: final raw UART is saved after capture close/wait, including
failure paths; nested finally blocks close both host log descriptors even if
capture shutdown, snapshot save, or emulator quit fails. A snapshot request
removes the previous PNG first so a stale file cannot satisfy the wait. The
[fake-process tests](runner-cleanup-tests.json) cover late capture bytes,
command/wait/save/FD-close failures, absent capture, and stale/new snapshots.
All nine accepted artifact hashes and all nineteen raw-log hashes remain
unchanged. No additional VM or guest-media operation was needed for this fix.
