#!/usr/bin/env python3
"""Owned, sequential ROM/SCSI test. No RAM load, register mutation or signals."""
import argparse,hashlib,json,os,re,subprocess,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--bad',action='store_true');p.add_argument('--gui',action='store_true');p.add_argument('--port',type=int,default=54376);a=p.parse_args()
r=Path(__file__).resolve().parents[3];os.chdir(r);run=r/'build/xeij';run.mkdir(parents=True,exist_ok=True)
case='bad' if a.bad else ('gui' if a.gui else 'boot');out=r/'build'/('media-'+case);out.mkdir(exist_ok=True)
disk=r/'artifacts/mmu-debian-scsi0.hds'
if a.bad:
 data=bytearray(disk.read_bytes());data[64*512+1024]^=1
 disk=r/'artifacts/mmu-debian-bad.hds'
 if disk.exists():
  assert not disk.is_symlink() and disk.read_bytes()==data, 'existing negative image differs'
 else:
  with disk.open('xb') as f:f.write(data)
for name in ['console.log','agent.cmd','serial.cmd']:
 (run/name).unlink(missing_ok=True)
def command(name,text):
 path=run/name;deadline=time.monotonic()+15
 while path.exists():
  if time.monotonic()>deadline:raise TimeoutError(name)
  time.sleep(.05)
 tmp=path.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(path)
def wait_for(check,limit=120):
 end=time.monotonic()+limit
 while time.monotonic()<end:
  if check():return
  time.sleep(.1)
 raise TimeoutError(case)
def serial():return (run/'console.log').read_bytes() if (run/'console.log').exists() else b''
env=dict(os.environ,PRO68K_SERIAL_PORT=str(a.port))
emulog=out/'emulator.log';emufile=emulog.open('w');termfile=(out/'terminal.log').open('w')
proc=subprocess.Popen(['scripts/run-xeij.sh','-model=060turbo','-mpu=6','-clock=75','-localmemory=128','-boot=sc0','-sc0='+str(disk),'-fd0=none','-fd1=none','-hf0=none','-frmstat=iconified','-xxxopen=off','-onatstartup=off'],env=env,stdout=emufile,stderr=subprocess.STDOUT)
(out/'pid').write_text(str(proc.pid));term=None
try:
 wait_for(lambda: f'127.0.0.1:{a.port}' in emulog.read_text(),20)
 if a.gui:
  java='/opt/homebrew/opt/openjdk/bin/java';javac='/opt/homebrew/opt/openjdk/bin/javac'
  subprocess.run([javac,'-d','build/agent','tests/xeij/SerialConsole.java'],check=True)
  term=subprocess.Popen([java,'-Dserial.title=X68060 / 75 MHz / 140 MiB / ROM SCSI MMU Debian','-cp','build/agent','SerialConsole',str(a.port),str(run)],stdout=termfile,stderr=subprocess.STDOUT)
 else:term=subprocess.Popen(['python3','tests/xeij/mmu/serial-capture.py','--port',str(a.port)],stdout=termfile,stderr=subprocess.STDOUT)
 wait_for(lambda:(run/'console.log').exists(),10)
 start=time.monotonic();command('agent.cmd','power')
 if a.bad:
  wait_for(lambda:b'kernel checksum mismatch; reset' in serial(),90)
  assert b'entering Linux' not in serial() and b'DEBIAN_STAGE1' not in serial()
 else:
  tokens=[b'MMU media: relocated; Debian initrd ready; entering Linux',b'DEBIAN_STAGE1_DASH_START pid=1',b'ld.so (Debian GLIBC 2.43-7)',b'DEBIAN_STAGE1_LOADER_EXIT=0',b'DEBIAN_DASH_EXEC_OK',b'DEBIAN_DASH_CHILD_OK',b'DEBIAN_DASH_WAIT_OK',b'DEBIAN_STAGE1_EXEC_EXIT=0',b'DEBIAN_STAGE1_INTERACTIVE']
  wait_for(lambda:all(t in serial() for t in tokens) and serial().endswith(b'# '))
  boot=time.monotonic()-start
  checks=[('printf "MMU_MEDIA_ARITH=%s\\n" "$((6*7))"',b'MMU_MEDIA_ARITH=42'),("/usr/bin/mawk 'BEGIN { print \"MMU_MEDIA_MAWK=\" (40+2) }'",b'MMU_MEDIA_MAWK=42')]
  for text,expected in checks:
   offset=len(serial());command('serial.cmd','send '+text)
   wait_for(lambda:re.search(rb'(?:^|\n)'+re.escape(expected)+rb'\r?\n',serial()[offset:]) is not None,40)
 command('agent.cmd','mmustatus\nstatus')
 wait_for(lambda:'mappedBytes=134217728' in emulog.read_text(),10)
 state=emulog.read_text()
 assert 'CPU=9 MHz=75.0 FPU=6' in state
 assert 'RAM base=12582912 local=134217728 mappedStart=268435456 mappedBytes=134217728' in state
 if not a.bad:assert 'mmuTCR=32768' in state and 'mmuEnabled=true' in state
 else:assert 'mmuEnabled=false' in state and 'PC=00002170 SR=2700' in state
 if a.gui:
  command('serial.cmd','shot '+str(out/'serial.png'))
  wait_for(lambda:(out/'serial.png').exists(),10)
 (out/'serial.log').write_bytes(serial())
 result={'case':case,'entry':'ROM -> SCSI0 standalone IPL -> relocated 68060 stage2 -> normal MMU Linux -> Debian stage1','CPU':'MC68060','MHz':75,'base_MiB':12,'local_MiB':128,'serial':'SCC-A 78125 8N1','samples':1,'media_sha256':hashlib.sha256(disk.read_bytes()).hexdigest(),'RAM_injection':False,'Human68k':False,'FD':False,'HFS':False,'result':'checksum rejection before stage2' if a.bad else 'Debian loader + dash fork/wait + UART arithmetic/mawk PASS'}
 if not a.bad:result.update(power_to_prompt_host_seconds=boot,timing='host monotonic wall clock; power request through 100ms polling agent to observed # prompt; one sample')
 (out/'validation.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)
finally:
 try:
  if term is not None:
   command('serial.cmd','close');term.wait(timeout=15);assert term.returncode==0
 finally:
  command('agent.cmd','quit');proc.wait(timeout=15);assert proc.returncode==0
  emufile.close();termfile.close()
 print('Owned terminal and XEiJ closed normally: exit 0',flush=True)
