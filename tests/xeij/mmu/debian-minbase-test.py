#!/usr/bin/env python3
"""Check actual configured minbase markers, package state, and UART programs."""
from pathlib import Path
import argparse, hashlib, json, re, time
p=argparse.ArgumentParser();p.add_argument('--emulator-log',type=Path,required=True);p.add_argument('--timeout',type=int,default=3600);p.add_argument('--boot',action='store_true');a=p.parse_args()
r=Path(__file__).resolve().parents[3];run=r/'build/xeij';log=run/'console.log';out=r/'build/debian-minbase';out.mkdir(exist_ok=True)
def command(path,text):
 deadline=time.monotonic()+10
 while path.exists():
  if time.monotonic()>deadline:raise TimeoutError(str(path))
  time.sleep(.1)
 tmp=path.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(path)
def wait(marker,start=0,timeout=120):
 deadline=time.monotonic()+timeout
 while time.monotonic()<deadline:
  data=log.read_bytes()[start:]
  if re.search(rb'(?:^|\n)'+re.escape(marker)+rb'\r?(?:\n|$)',data):return data
  if b'Kernel panic' in data or b'Out of memory:' in data:raise AssertionError(data.decode('ascii','replace'))
  time.sleep(.5)
 raise TimeoutError(marker.decode())
started=time.monotonic()
if a.boot:
 assert not log.exists() or log.stat().st_size==0,'use a new serial log for an independent boot'
 end=next(int(x.split()[0],16) for x in (r/'artifacts/System-mmu-minbase.map').read_text().splitlines() if x.endswith(' _end'))
 command(run/'agent.cmd',f'linuxmmu {r}/artifacts/linux-mmu-minbase.bin {hex(end)} 8 {r}/artifacts/linux-stub.bin local128 {r}/artifacts/debian-minbase-lean-perl-modules.cpio.gz ramfs')
data=wait(b'DEBIAN_MINBASE_INTERACTIVE',timeout=a.timeout)
boot_seconds=time.monotonic()-started if a.boot else None
assert b'DEBIAN_MINBASE_SECOND_STAGE_EXIT=0\r\n' in data
assert b'DEBIAN_MINBASE_AUDIT_EXIT=0\r\n' in data
manifest=json.loads((r/'docs/debian/minbase-packages.json').read_text())
rows=re.findall(rb'^DEBIAN_PACKAGE ii\s+(\S+) (\S+)\r?$',data,re.M)
states={name.decode().split(':')[0]:version.decode() for name,version in rows}
expected={x['Package']:x['Version'] for x in manifest['packages']}
assert states==expected,(states.keys()^expected.keys(),states)
checks=[('printf "MINBASE_RX=%s\\n" "$((6*7))"',b'MINBASE_RX=42'),
 ('printf data > /tmp/minbase-probe; sha256sum /tmp/minbase-probe',hashlib.sha256(b'data').hexdigest().encode()+b'  /tmp/minbase-probe'),
 ("/usr/bin/mawk 'BEGIN {print \"MINBASE_MAWK=\" (40+2)}'",b'MINBASE_MAWK=42'),
 ("perl -e 'print \"MINBASE_PERL=\", (6*7), \"\\n\"'",b'MINBASE_PERL=42'),
 ('apt --version; printf "MINBASE_APT_EXIT=%s\\n" "$?"',b'MINBASE_APT_EXIT=0'),
 ('dpkg --audit > /tmp/audit; r=$?; n=$(wc -c < /tmp/audit); printf "MINBASE_AUDIT=%s_BYTES=%s\\n" "$r" "$n"',b'MINBASE_AUDIT=0_BYTES=0')]
for text,marker in checks:
 start=log.stat().st_size;command(run/'serial.cmd','send '+text);wait(marker,start);print('PASS '+marker.decode(),flush=True)
start=a.emulator_log.stat().st_size;command(run/'agent.cmd','mmustatus\nstatus');deadline=time.monotonic()+15
while time.monotonic()<deadline:
 state=a.emulator_log.read_bytes()[start:].decode('utf8',errors='replace')
 if 'mappedBytes=134217728' in state:break
 time.sleep(.1)
else:raise TimeoutError('MMU state')
assert 'mmuEnabled=true' in state and 'mmuTCR=32768' in state and 'CPU=9 MHz=75.0 FPU=6' in state
assert 'RAM base=12582912 local=134217728 mappedStart=268435456 mappedBytes=134217728' in state
(out/'serial.log').write_bytes(log.read_bytes());(out/'state.log').write_text(state)
result={'host_wall_seconds_debugger_boot_to_configured_prompt':boot_seconds,'trial_count':1,'configured':True,'package_count':len(states),'packages':states,'CPU':'MC68060','MHz':75,'base_RAM_MiB':12,'local_RAM_MiB':128,'MMU':True,'root':'RAM only; debugger load, not persistent/media boot','tests':['real debootstrap second stage exit0','all selected packages ii at authenticated version','dpkg audit exit0']+[x[1].decode() for x in checks]}
(out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print('PASS Debian minbase configured and UART programs')
