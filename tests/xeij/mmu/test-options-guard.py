#!/usr/bin/env python3
"""Reject invalid MMU options before reading initrd or stopping a live guest."""
from pathlib import Path
import argparse,re,time
p=argparse.ArgumentParser();p.add_argument('--emulator-log',type=Path,required=True);p.add_argument('--during-install',action='store_true');a=p.parse_args()
r=Path(__file__).resolve().parents[3];run=r/'build/xeij';log=run/'console.log';out=r/'build/debian-minbase';out.mkdir(exist_ok=True)
def command(path,text):
 deadline=time.monotonic()+10
 while path.exists():
  if time.monotonic()>deadline:raise TimeoutError(str(path))
  time.sleep(.1)
 q=path.with_suffix('.tmp');q.write_text(text+'\n');q.replace(path)
end=next(int(x.split()[0],16) for x in (r/'artifacts/System-mmu-minbase.map').read_text().splitlines() if x.endswith(' _end'))
missing=out/'must-not-read-initrd';assert not missing.exists()
base='console=ttyX0,78125 loglevel=8 rdinit=/init'
cases=[('nul',b'\0rootfstype=ramfs\n',b'single ASCII line'),
 ('newline',b'rootfstype=ramfs\nx68k_scsi_write_id=1\n',b'single ASCII line'),
 ('nonascii',b'rootfstype=ramfs\xff',b'MalformedInputException'),
 ('total256',b'x'*(256-len(base)-1),b'exceeds 255 ASCII characters')]
start=a.emulator_log.stat().st_size
for name,payload,expected in cases:
 f=out/(name+'-options.txt');f.write_bytes(payload);offset=a.emulator_log.stat().st_size
 command(run/'agent.cmd',f'linuxmmu {r}/artifacts/linux-mmu-minbase.bin {hex(end)} 8 {r}/artifacts/linux-stub.bin local128 {missing} @{f}')
 deadline=time.monotonic()+10
 while time.monotonic()<deadline:
  state=a.emulator_log.read_bytes()[offset:]
  if expected in state:break
  if b'NoSuchFileException' in state:raise AssertionError('initrd read before option validation')
  time.sleep(.1)
 else:raise AssertionError('option rejection missing: '+name)
 assert b'MPUBOOT' not in state and b'MMUBOOT' not in state
 assert 'MPU を停止します'.encode() not in state
 print('PASS rejected '+name+' before initrd read or CPU stop',flush=True)
offset=log.stat().st_size
if not a.during_install:command(run/'serial.cmd','send printf "DEBIAN_OPTIONS_GUARD_ALIVE=%s\\n" "$((20+22))"')
deadline=time.monotonic()+(180 if a.during_install else 45)
while time.monotonic()<deadline:
 data=log.read_bytes()[offset:]
 if a.during_install and re.search(rb'(?:^|\n)I: Unpacking [^\r\n]+\r?\n',data):break
 if not a.during_install and re.search(rb'(?:^|\n)DEBIAN_OPTIONS_GUARD_ALIVE=42\r?\n',data):break
 time.sleep(.1)
else:raise AssertionError('live guest did not respond after rejected options')
name='options-guard-install' if a.during_install else 'options-guard'
(out/(name+'.log')).write_bytes(a.emulator_log.read_bytes()[start:]);(out/(name+'-serial.log')).write_bytes(data)
print('PASS live Debian installation continues' if a.during_install else 'PASS live configured Debian remains responsive')
