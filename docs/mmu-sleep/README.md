# Independent GNU sleep diagnosis

Issue #65 investigates the unreturned GNU sleep seen by #59's install monitor.
The live #59 VM, PID, disks and command files are never operated by this task.
Owner-permitted read-only copies of the exact kernel, System.map, config, RAM
root and stub are kept in this worktree; their hashes are recorded by the runner.
The independent target remains MC68060/75MHz/base12MiB/local128MiB, TCP54384.
The disks are separate copies of the old #55 fixtures; no debootstrap/monitor
runs in this VM. Those differences from the busy install are explicit.

The runner launches GNU sleep1 in a background subshell, records before/after
and its wrapper PID, and keeps the foreground shell available. A host monotonic
15-second deadline begins after the launch-PID marker is observed, independently
of guest sleep or wall-clock changes. UART transmission gets its own deadline.
It records /proc task status/wchan/syscall, uptime and timer_list before date
setting, after the #59 epoch1794788621, and after a captured host UTC epoch.
Background output can follow the shell's `# ` prompt; that is accepted by the
marker parser rather than confused with an unreturned task.

The actual Linux7.3.4 source shows legacy_timer_tick(1) -> do_timer/update_wall_time
-> update_process_times -> run_local_timers -> hrtimer_run_queues. The BSP uses
100Hz and the supplied config is HZ100/POSIX_TIMERS/PREEMPT_NONE. This establishes
the static call path; it does not prove correct runtime expiry or identify a bug.
No change to the BSP or ABI is made without a measured cause.

The prepared time-probe C diagnostic prints REALTIME/MONOTONIC from libc and
explicit m68k time32/time64 syscalls, sizeof(time_t/timespec), and the exact
request bytes. Sleep modes are designed for background invocation: libc
nanosleep, libc clock_nanosleep, raw time32 nanosleep/clock_nanosleep, and raw
clock_nanosleep_time64. Builds with and without _TIME_BITS=64 compare the selected libc interface
with explicitly typed raw kernel requests; the actual header sizes are reported. The GNU sleep binary in the supplied
root references __nanosleep64@GLIBC_2.34; this alone is not an ABI diagnosis.

All testing uses owned containers/volume/config/control files and one emulator
at a time. Normal completion closes the capture socket/log, requests official
XEiJ.prgTini and waits for exit0. It does not terminate guest processes or use
signals/kill as a watchdog. Exact observations and any runner failures are
preserved separately from a confirmed kernel/userland failure.

## Observed outcome: no independent reproduction

The exact-kernel/original-root first trial emitted all3 actual AFTER_RC=0
markers: before setting date, after the source epoch and after a host UTC epoch.
The initial parser rejected them because the idle prompt preceded background
output. Its false flags are explicitly invalidated and kept as runner-failure
evidence. The regression test uses those actual bytes and also rejects echoed
commands/nonzero status/unrelated case; nonzero completion is now recorded as
an exit status, distinct from no completion.

A second run with only the two local probe ELFs added to the same root confirms
GNU sleep1 completion in1.136/1.145/1.034 host seconds after the launch marker.
No UART input or guest query is sent between observing STARTED_PID and observing
AFTER or reaching the host deadline. The shell/proc/timer queries come later;
the observed return is not caused by a diagnostic keystroke waking an idle CPU.

Libc nanosleep and clock_nanosleep and explicit raw m68k syscalls162/262/407 all
return0 in the tested1-second requests. The raw request bytes are:

```text
K32: 0000000100000000
K64: 00000000000000010000000000000000
```

The default/no-TIME_BITS-flag and explicit_TIME_BITS64 probe builds both select
time64 with these Debian cross headers: time_t8bytes, timespec16bytes, and even
the resulting ELF hashes are identical. The filenames32/64 are retained build
labels, **not proof of two different libc ABIs**. The raw32/raw64 paths instead
use distinct explicit8/16-byte structs and syscall numbers. The observed
libc/raw REALTIME/MONOTONIC values agree within the sequential100Hz tick reads.

## Minimal PIO condition

A final independent run sets epoch1794788621, reads32MiB from its own ID1
(`dd if=/dev/sdb of=/dev/null bs=32768 count=1024`), then repeats clocks/GNU
sleep. dd reports102.24seconds/328kB/s,1024records and exit0. Before/after clocks
show the same +126seconds (including UART-command overhead):

- MONOTONIC119.47→245.47seconds;
- REALTIME1794788641.83→1794788767.83seconds.

GNU sleep1 then returns0 in1.139host seconds. The full debootstrap workload,
monitor process tree and long-lived original VM are not replicated. Thus this
does not explain or refute #59's separate giant-request observation. No kernel,
BSP, timer or ABI fix is justified by these independent cases, and none is made.
No active GNU expiry was captured in this trial because the calls had completed
before the subsequent task/timer dump. It does not claim the original request
or any EINTR/retry path has been corrected.

Both old55 disk copies remain byte-for-byte unchanged. All3 owned capture/XEiJ
process pairs, including the one short GUI session, close normally with exit0.
The GUI screenshot is the actual post-I/O timer_list view, not a reconstructed
terminal or a picture of the original blocked #59 task. GNU results are in the
real UART bytes. The original #59 VM/media/control files were never operated.

- [Original-root run and invalid parser classification](initial-parser.json)
  / [actual UART](../../logs/mmu-sleep/initial-parser-serial.log)
- [Corrected date/clock/probe results](probes.json)
  / [actual UART](../../logs/mmu-sleep/probes-serial.log)
  / [MMU state](../../logs/mmu-sleep/probes-state.log)
- [32MiB PIO run](io.json) / [actual UART](../../logs/mmu-sleep/io-serial.log)
  / [MMU state](../../logs/mmu-sleep/io-state.log)
- [Actual timer-list GUI image](../images/mmu-sleep-timers.png)
- [Input hashes, unchanged disks and probe ABI caveat](artifacts.json)
- [Original-root lifecycle](../../logs/mmu-sleep/initial-parser-emulator.log),
  [probe lifecycle](../../logs/mmu-sleep/probes-emulator.log),
  [PIO/GUI lifecycle](../../logs/mmu-sleep/io-emulator.log)

## Reproduction

Read-only copies from the owner are required; do not connect to their live VM.
After placing the exact artifacts named in artifacts.json into the owned
worktree, set build/env.sh to its own container/volume and prepare independent
disk copies. The probe build needs libc6-dev-m68k-cross2.41-11cross1 and GCC14.2;
its runtime is the supplied Debian libc2.43-7.

```sh
# A fresh own root directory/output set is required by the generator.
scripts/docker-exec.sh /project/scripts/mmu/build-time-probes.sh
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-sleep.py
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-sleep.py --probes
XEIJ_HOME=/path/to/xeij python3 tests/xeij/mmu/test-sleep.py --probes --load --gui
python3 tests/xeij/mmu/test-sleep-markers.py
```

`--load` requires the probe root (`--probes`). The only clocks used for host
watchdogs are monotonic deadlines; `time.sleep(.1)` merely paces host polling.
Actual after-launch timings include host capture polling and output latency,
so they are diagnostics, not emulator-cycle benchmarks or new baud-rate claims.
