#!/usr/bin/env python3
"""Verify genuine Debian stage1 boot markers and interactive UART commands."""
from pathlib import Path
import argparse,time,re,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--emulator-log',type=Path,required=True);p.add_argument('--boot',action='store_true');a=p.parse_args()
r=Path(__file__).resolve().parents[3];run=r/'build/xeij';log=run/'console.log';out=r/'build/debian-stage1';out.mkdir(exist_ok=True)
def command(path,text):
 deadline=time.monotonic()+10
 while path.exists():
  if time.monotonic()>deadline:raise TimeoutError(str(path))
  time.sleep(.05)
 tmp=path.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(path)
if a.boot:
 offset=log.stat().st_size
 end=next(int(x.split()[0],16) for x in (r/'artifacts/System-mmu-debian.map').read_text().splitlines() if x.endswith(' _end'))
 command(run/'agent.cmd',f'linuxmmu {r}/artifacts/linux-mmu-debian.bin {hex(end)} 8 {r}/artifacts/linux-stub.bin local128 {r}/artifacts/debian-stage1.cpio.gz')
else:offset=int((r/'build/debian-offset').read_text())
markers=[b'DEBIAN_STAGE1_DASH_START pid=1',b'ld.so (Debian GLIBC 2.43-7)',b'DEBIAN_STAGE1_LOADER_EXIT=0',b'DEBIAN_DASH_EXEC_OK',b'DEBIAN_DASH_CHILD_OK',b'DEBIAN_DASH_WAIT_OK',b'DEBIAN_STAGE1_EXEC_EXIT=0',b'DEBIAN_STAGE1_INTERACTIVE']
deadline=time.monotonic()+120
while time.monotonic()<deadline:
 data=log.read_bytes()[offset:]
 if all(m in data for m in markers):break
 if b'Kernel panic' in data:raise AssertionError(data.decode('ascii','replace'))
 time.sleep(.1)
else:raise TimeoutError('Debian boot markers')
checks=[
 ('printf "DEBIAN_RX_ARITH=%s\\n" "$((6*7))"',b'DEBIAN_RX_ARITH=42'),
 ('printf data > /tmp/probe; read v < /tmp/probe; printf "DEBIAN_FILE=%s\\n" "$v"',b'DEBIAN_FILE=data'),
 ("/usr/bin/mawk 'BEGIN { print \"DEBIAN_MAWK=\" (40+2) }'",b'DEBIAN_MAWK=42'),
]
for text,expected in checks:
 start=log.stat().st_size;command(run/'serial.cmd','send '+text);deadline=time.monotonic()+45
 while time.monotonic()<deadline:
  data=log.read_bytes()[start:]
  if re.search(rb'(?:^|\n)'+re.escape(expected)+rb'\r?(?:\n|$)',data):break
  if b'Kernel panic' in data:raise AssertionError(data.decode('ascii','replace'))
  time.sleep(.1)
 else:raise AssertionError(f'command failed: {text}\n'+data.decode('ascii','replace'))
 print('PASS '+expected.decode(),flush=True)
start=a.emulator_log.stat().st_size;command(run/'agent.cmd','mmustatus\nstatus');deadline=time.monotonic()+15
while time.monotonic()<deadline:
 state=a.emulator_log.read_bytes()[start:].decode('utf-8',errors='replace')
 if 'mappedBytes=134217728' in state:break
 time.sleep(.1)
else:raise AssertionError('missing emulator memory state')
assert 'mmuEnabled=true' in state and 'mmuTCR=32768' in state and 'CPU=9 MHz=75.0 FPU=6' in state
assert 'RAM base=12582912 local=134217728 mappedStart=268435456 mappedBytes=134217728' in state
(out/'serial.log').write_bytes(log.read_bytes()[offset:]);(out/'state.log').write_text(state)
result={'CPU':'MC68060','MHz':75,'CONFIG_MMU':True,'base_RAM_MiB':12,'local_RAM_MiB':128,'rootfs':'Debian Ports unstable stage1 package payload; not a configured minbase install','glibc':'2.43-7','init':'Debian dash script -> Debian interactive dash','entry_route':'debugger RAM load + standard BI_RAMDISK external gzip initrd at 0x14000000','tests':['all Debian init/loader/fork/wait markers']+[x[1].decode() for x in checks],'sha256':{f:hashlib.sha256((r/'artifacts'/f).read_bytes()).hexdigest() for f in ['linux-mmu-debian.bin','debian-stage1.cpio.gz','linux-stub.bin']},'known_limitations':['PID1 console shell has no job control','package maintainer scripts not run','no persistent disk rootfs','no LOADLIN media handover for MMU kernel']}
(out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS Debian stage1 MMU boot and interactive UART')
