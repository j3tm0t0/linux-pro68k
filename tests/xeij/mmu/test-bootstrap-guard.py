#!/usr/bin/env python3
"""An overlapping load must be rejected before altering a live Debian guest."""
from pathlib import Path
import time,argparse,re
p=argparse.ArgumentParser();p.add_argument('--emulator-log',type=Path,required=True);a=p.parse_args()
r=Path(__file__).resolve().parents[3];run=r/'build/xeij';log=run/'console.log'
def command(path,text):
 deadline=time.monotonic()+10
 while path.exists():
  if time.monotonic()>deadline:raise TimeoutError(str(path))
  time.sleep(.05)
 tmp=path.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(path)
offset=a.emulator_log.stat().st_size
command(run/'agent.cmd',f'linuxmmu {r}/artifacts/linux-mmu-debian.bin 0x300000 8 {r}/artifacts/linux-stub.bin local128 {r}/artifacts/debian-stage1.cpio.gz')
end=time.monotonic()+10
while time.monotonic()<end:
 state=a.emulator_log.read_bytes()[offset:]
 if b'overlaps reserved bootstrap/stack area' in state:break
 time.sleep(.1)
else:raise AssertionError('overlap was not rejected')
offset=log.stat().st_size
command(run/'serial.cmd','send printf "DEBIAN_GUARD_ALIVE=%s\\n" "$((20+22))"')
end=time.monotonic()+30
while time.monotonic()<end:
 data=log.read_bytes()[offset:]
 if re.search(rb'(?:^|\n)DEBIAN_GUARD_ALIVE=42\r?\n',data):break
 time.sleep(.1)
else:raise AssertionError('guest did not survive rejected load')
(r/'build/debian-stage1/guard-rejection.log').write_bytes(state)
(r/'build/debian-stage1/guard-serial.log').write_bytes(data)
print('PASS: overlap rejected before mutation; live Debian guest remains responsive')
