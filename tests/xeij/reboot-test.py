#!/usr/bin/env python3
"""reboot test (#90) on an XEiJ started with -onatstartup=off and a bootable
medium: power on, wait for the serial shell, run `reboot`, and expect the IPL
ROM to boot Human68k and LOADLINU.X again up to a second shell prompt.

Writes <prefix>.raw/.ts (serial) and <prefix>.json. Time 0 is just before the
`power` command is written (host seconds). Exits non-zero if a check fails.
"""
import argparse, json, os, pathlib, socket, time
p = argparse.ArgumentParser()
p.add_argument('prefix', type=pathlib.Path)
p.add_argument('--limit', type=float, default=400)
a = p.parse_args()
root = pathlib.Path(__file__).resolve().parents[2]
cmd = root / 'build/xeij/agent.cmd'; tmp = cmd.with_suffix('.tmp')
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
def send(text):
    for c in text.encode() + b'\r':
        s.send(bytes([c])); time.sleep(0.15)
agent('power')
first = pump(a.limit, lambda d: d.rstrip().endswith(b'/ #'))
reboot_at = None; second = None; mark = None
if first is not None:
    time.sleep(2); reboot_at = time.monotonic() - start; send('reboot')
    mark = len(data)
    # The prompt can be followed by `random: crng init done` on the same line.
    second = pump(a.limit, lambda d: b'Run /init' in d[mark:] and d.rfind(b'/ # ') > d.rfind(b'Run /init'))
after = data[mark:] if mark is not None else b''
def in_order(*marks):
    pos = 0
    for m in marks:
        pos = after.find(m, pos)
        if pos < 0: return False
        pos += len(m)
    return True
checks = {
    'first_prompt': first is not None,
    'restart_message': b'X68000: restarting from the IPL ROM' in after,
    'loader_again': b'LOADLINU ENTER LINUX' in after,
    'kernel_again': b'Run /init as init process' in after,
    'second_prompt': second is not None,
    'in_order': in_order(b'X68000: restarting from the IPL ROM', b'LOADLINU ENTER LINUX',
                         b'Run /init as init process', b'/ # '),
}
prefix = a.prefix
prefix.with_suffix('.raw').write_bytes(data)
with open(prefix.with_suffix('.ts'), 'w') as f:
    for t, c in ts:
        f.write(f'{t:9.3f} {c!r}\n')
result = {'first_prompt_at': first, 'reboot_at': reboot_at, 'second_prompt_at': second,
          'checks': checks, 'ok': all(checks.values())}
prefix.with_suffix('.json').write_text(json.dumps(result, indent=1) + '\n')
print(json.dumps(result))
raise SystemExit(0 if result['ok'] else 1)
