#!/usr/bin/env python3
"""Check real MMU boot and isolated user SIGSEGV through the serial stream.
Requires an independent running XEiJ plus SerialConsole connection.
"""
from pathlib import Path
import argparse,time,re,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--local-memory',type=int,choices=[0,128],default=128);p.add_argument('--emulator-log',type=Path,required=True);p.add_argument('--timeout',type=float,default=90);a=p.parse_args()
r=Path(__file__).resolve().parents[3];run=r/'build/xeij';serial=run/'console.log';offset=serial.stat().st_size;emu_offset=a.emulator_log.stat().st_size
end=next(int(x.split()[0],16) for x in (r/'artifacts/System-mmu.map').read_text().splitlines() if x.endswith(' _end'))
def command(text):
 target=run/'agent.cmd';until=time.monotonic()+10
 while target.exists():
  if time.monotonic()>until:raise TimeoutError('agent command busy')
  time.sleep(.03)
 tmp=target.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(target)
extra=' local128' if a.local_memory else ''
command(f'linuxmmu {r}/artifacts/linux-mmu.bin {hex(end)} 8 {r}/artifacts/linux-stub.bin'+extra)
until=time.monotonic()+a.timeout
while time.monotonic()<until:
 data=serial.read_bytes()[offset:]
 if b'MMU ELF init: fork + child SIGSEGV isolation PASS' in data:break
 if any(s in data for s in [b'Kernel panic',b'MMU bootstrap FAULT',b'isolation test FAILED']):raise AssertionError(data.decode('ascii','replace'))
 time.sleep(.1)
else:raise TimeoutError('ELF PID1 isolation test did not complete')
if a.local_memory:
 assert b'143360K' in data and b'0x0000000010000000-0x0000000017ffffff' in data
command('mmustatus\nstatus')
until=time.monotonic()+15
while time.monotonic()<until:
 state=a.emulator_log.read_bytes()[emu_offset:].decode("utf-8",errors="replace")
 if 'mmuEnabled=true' in state and 'FPU=6' in state:break
 time.sleep(.1)
else:raise AssertionError('missing enabled MMU state')
assert 'mmuTCR=32768' in state and 'CPU=9 MHz=75.0 FPU=6' in state
name='mmu-060-'+str(12+a.local_memory)+'m'
(r/'build'/f'{name}-serial.log').write_bytes(data)
(r/'build'/f'{name}-state.log').write_text(state)
result={'kernel':'7.3.4','CONFIG_MMU':True,'CPU':'MC68060','MHz':75,'base_RAM_MiB':12,'local_RAM_MiB':a.local_memory,'RAM_chunks':[{'base':'0x00000000','bytes':0xc00000}]+([{'base':'0x10000000','bytes':0x8000000}] if a.local_memory else []),'mmuTCR':'0x8000','mmuEnabled':True,'entry_route':'debugger physical RAM load; standard Linux/m68k bootinfo; not LOADLIN/media boot','userspace':'libc-free static ELF PID1','tests':['ELF PID1','fork','child SIGSEGV on unmapped 0x40000000','parent wait4 confirms SIGSEGV and survives'],'sha256':{f:hashlib.sha256((r/'artifacts'/f).read_bytes()).hexdigest() for f in ['linux-mmu.bin','mmu-elf-init','linux-stub.bin']}}
(r/'build'/f'{name}-validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
