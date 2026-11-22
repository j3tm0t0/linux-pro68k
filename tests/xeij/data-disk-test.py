#!/usr/bin/env python3
"""/data persistence test (#79) on an XEiJ started with -onatstartup=off, a
bootable SCSI ID 0 and the ext2 data disk (label pro68k-data) on the writable ID.

  data-disk-test.py write <prefix>   power on, check /data is mounted rw, write
                                     a text file and a 64 KiB file, print their
                                     sha256, then `poweroff` (init unmounts)
  data-disk-test.py read <prefix> --run ID   power on (a new XEiJ process), check the
                                     same files and hashes, then `poweroff`

Writes <prefix>.raw/.ts (serial) and <prefix>.json; exits non-zero on failure.
Time 0 is just before the `power` command is written (host seconds).
"""
import argparse, hashlib, json, os, pathlib, re, secrets, socket, time
p = argparse.ArgumentParser()
p.add_argument('phase', choices=('write', 'read'))
p.add_argument('prefix', type=pathlib.Path)
p.add_argument('--limit', type=float, default=400)
p.add_argument('--run', help='read phase: the run id printed by the write phase')
a = p.parse_args()
root = pathlib.Path(__file__).resolve().parents[2]
cmd = root / 'build/xeij/agent.cmd'; tmp = cmd.with_suffix('.tmp')
TEXT = 'written on MC68000 Linux to ext2 /data (#79)'
# The binary file is a copy of /bin/busybox: it is the same in both boots
# because both run the same rootfs, so its hash can be compared on the target.
def agent(line):
    tmp.write_text(line + '\n'); tmp.replace(cmd)
    for _ in range(100):
        if not cmd.exists(): return
        time.sleep(0.1)
    raise SystemExit(f'BootAgent did not take: {line}')
s = socket.create_connection(('127.0.0.1', int(os.environ.get('PRO68K_SERIAL_PORT', '54369'))), 5)
s.settimeout(0.2)
data = b''; ts = []; start = time.monotonic()
def pump(seconds, until):
    global data
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            chunk = s.recv(4096)
        except socket.timeout:
            chunk = b''
        if chunk:
            ts.append((time.monotonic() - start, chunk)); data += chunk
        if until(data): return time.monotonic() - start
    return None
def run(line, seconds=120):
    """Send one shell line and wait for the next prompt after its echo."""
    mark = len(data)
    for c in line.encode() + b'\r':
        s.send(bytes([c])); time.sleep(0.15)
    got = pump(seconds, lambda d: d[mark:].rstrip().endswith(b'/ #') and d[mark:].count(b'/ #') >= 1
               and len(d[mark:].rstrip()) > len(line))
    return data[mark:].decode('latin-1') if got is not None else None
if a.phase == 'read' and not a.run:
    raise SystemExit('read needs --run <id from the write phase>')
run_id = a.run or 'run-' + secrets.token_hex(6)
agent('power')
checks = {}
checks['prompt'] = pump(a.limit, lambda d: d.rstrip().endswith(b'/ #')) is not None
log = data.decode('latin-1')
checks['mounted_rw'] = 'on /data rw' in log
outs = {}
if checks['prompt']:
    time.sleep(2)
    if a.phase == 'write':
        outs['write'] = run(f"echo '{TEXT}' > /data/note.txt && echo {run_id} > /data/run.txt && cp /bin/busybox /data/busybox.copy && sync && echo WRITE-\"\"OK", 300)
    outs['ls'] = run('ls -l /data')
    outs['sum'] = run('sha256sum /data/note.txt /data/busybox.copy /bin/busybox', 300)
    outs['note'] = run('cat /data/note.txt')
    outs['run'] = run('cat /data/run.txt')
    mark = len(data)
    for c in b'poweroff\r':
        s.send(bytes([c])); time.sleep(0.15)
    checks['power_down'] = pump(120, lambda d: b'reboot: Power down' in d[mark:]) is not None
sums = {}
for line in (outs.get('sum') or '').splitlines():
    f = line.split()
    if len(f) == 2 and len(f[0]) == 64: sums[f[1]] = f[0]
if a.phase == 'write':
    # WRITE-OK appears only if the shell ran the whole chain; the echo of the
    # command line shows WRITE-""OK instead (this shell has no $((...))).
    checks['write_ok'] = re.search(r'(?m)^WRITE-OK\r?$', outs.get('write') or '') is not None
checks['note_text'] = TEXT in (outs.get('note') or '')
checks['run_id'] = re.search(rf'(?m)^{run_id}\r?$', outs.get('run') or '') is not None
checks['copy_matches'] = bool(sums.get('/data/busybox.copy')) and sums.get('/data/busybox.copy') == sums.get('/bin/busybox')
checks['note_sha256'] = sums.get('/data/note.txt') == hashlib.sha256((TEXT + '\n').encode()).hexdigest()
a.prefix.with_suffix('.raw').write_bytes(data)
with open(a.prefix.with_suffix('.ts'), 'w') as f:
    for t, c in ts:
        f.write(f'{t:9.3f} {c!r}\n')
result = {'phase': a.phase, 'run': run_id, 'checks': checks, 'sha256': sums, 'ok': all(checks.values())}
a.prefix.with_suffix('.json').write_text(json.dumps(result, indent=1) + '\n')
print(json.dumps(result))
raise SystemExit(0 if result['ok'] else 1)
