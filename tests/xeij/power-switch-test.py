#!/usr/bin/env python3
"""Front power switch test (#86) on an XEiJ started with -onatstartup=off and
a bootable medium. Modes:

  switch   wait for the serial shell, turn the front switch off
  command  wait for the serial shell, run `poweroff` with the switch on
           (power must stay on), then turn the switch off
  early    turn the switch off as soon as `Run /init` appears, before
           BusyBox init is ready

Writes <prefix>.raw/.ts (serial) and <prefix>.json. Time 0 is just before the
`power` command is written. VCC1 comes from the BootAgent `vcc` command, whose
output goes to XEiJ's stdout (--xeij-log). Exits non-zero if a check fails.
"""
import argparse, json, os, pathlib, socket, sys, time
p = argparse.ArgumentParser()
p.add_argument('prefix', type=pathlib.Path)
p.add_argument('--mode', choices=['switch', 'command', 'early'], default='switch')
p.add_argument('--xeij-log', type=pathlib.Path, required=True)
p.add_argument('--limit', type=float, default=300)
a = p.parse_args()
root = pathlib.Path(__file__).resolve().parents[2]
cmd = root / 'build/xeij/agent.cmd'; tmp = cmd.with_suffix('.tmp')
def agent(line):
    tmp.write_text(line + '\n'); tmp.replace(cmd)
    for _ in range(100):
        if not cmd.exists(): return
        time.sleep(0.1)
    raise SystemExit(f'BootAgent did not take: {line}')
def vcc():
    n = a.xeij_log.stat().st_size; agent('vcc'); time.sleep(0.5)
    lines = [l for l in a.xeij_log.read_text(errors='replace')[n:].splitlines() if l.startswith('VCC1 ')]
    return lines[-1] if lines else ''
s = socket.create_connection(('127.0.0.1', int(os.environ.get('PRO68K_SERIAL_PORT', '54369'))), 5)
s.settimeout(0.2)
data = b''; ts = []; start = time.monotonic()
def pump(seconds, until=None, since=0):
    global data
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try: c = s.recv(4096)
        except socket.timeout: c = b''
        if c: ts.append((time.monotonic() - start, c)); data += c
        if until and until(data[since:]): return True
    return False
def send(text):
    for c in text.encode():
        s.send(bytes([c])); time.sleep(0.15)
checks = {}
def wait_off():
    v = ''
    for _ in range(90):
        pump(1); v = vcc()
        if 'on=false' in v: break
    return v
agent('power')
r = {'mode': a.mode}
if a.mode == 'early':
    checks['run_init_seen'] = pump(a.limit, lambda d: b'Run /init' in d)
else:
    checks['prompt'] = pump(a.limit, lambda d: d.rstrip().endswith(b'/ #'))
r['vcc_before'] = vcc(); checks['on_before'] = 'on=true' in r['vcc_before']
if a.mode == 'command':
    mark = len(data); send('poweroff\r')
    checks['poweroff_message'] = pump(60, lambda d: b'turn off the front power switch' in d, mark)
    pump(2); r['vcc_after_command'] = vcc()
    checks['still_on_after_command'] = 'on=true' in r['vcc_after_command'] and 'systemOffStep=3' in r['vcc_after_command']
mark = len(data); agent('switchoff'); r['switchoff_at'] = round(time.monotonic() - start, 3)
if a.mode != 'command':
    checks['shutdown_message'] = pump(60, lambda d: b'front power switch turned off' in d, mark)
r['vcc_final'] = wait_off(); r['off_at'] = round(time.monotonic() - start, 3)
checks['off_after_switch'] = 'on=false' in r['vcc_final']
after = data[mark:] if a.mode != 'command' else data
checks['power_down_message'] = b'reboot: Power down' in after and b'power-off requested' in after
r['fallback_used'] = b'shutdown did not finish' in data
if a.mode == 'early':
    # This mode exists to exercise the 30 s fallback and its completed sync.
    checks['fallback_used'] = r['fallback_used'] and b'X68000: sync done' in data
else:
    # A normal shutdown must not degrade into the fallback.
    checks['no_fallback'] = not r['fallback_used']
r['checks'] = checks; r['ok'] = all(checks.values())
pathlib.Path(str(a.prefix) + '.raw').write_bytes(data)
with open(str(a.prefix) + '.ts', 'w') as f:
    for t, c in ts: f.write(f'{t:9.3f} {c!r}\n')
pathlib.Path(str(a.prefix) + '.json').write_text(json.dumps(r, indent=1) + '\n')
print(json.dumps(r))
sys.exit(0 if r['ok'] else 1)
