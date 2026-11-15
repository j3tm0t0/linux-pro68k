#!/usr/bin/env python3
"""Two separate owned XEiJ processes: MMU Debian -> SCSI ext2 persistence.
RAM-load handover, deliberately distinct from ROM/media boot.
"""
from pathlib import Path
import os,subprocess,time,hashlib,re,json,argparse
p=argparse.ArgumentParser();p.add_argument("--gui",action="store_true");args=p.parse_args()
r=Path(__file__).resolve().parents[3];os.chdir(r);run=r/'build/xeij';run.mkdir(parents=True,exist_ok=True)
out=r/'build/mmu-storage';out.mkdir(exist_ok=True);port=54380
disk0=r/'artifacts/storage-id0.hds';disk1=r/'artifacts/storage-id1.hds'
expected=hashlib.sha256(b'MMU Debian SCSI ext2 persistence\n').hexdigest();zero=hashlib.sha256(bytes(16384)).hexdigest()
initial0=hashlib.sha256(disk0.read_bytes()).hexdigest();results=[]
inputs={name:hashlib.sha256((r/'artifacts'/name).read_bytes()).hexdigest() for name in ['linux-mmu-storage.bin','System-mmu-storage.map','mmu-storage.config','linux-stub.bin','storage-root.cpio.gz','storage-sg','storage-options.txt']}
def wait_for(test,seconds=120):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  if test():return
  if b'Kernel panic' in serial():raise RuntimeError(serial().decode('ascii','replace'))
  time.sleep(.1)
 raise TimeoutError('missing MMU storage result')
def command(name,text):
 p=run/name;wait_for(lambda:not p.exists(),15);tmp=p.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(p)
def serial():return (run/'console.log').read_bytes() if (run/'console.log').exists() else b''
def shell(text,marker):
 offset=len(serial());command('serial.cmd','send '+text)
 wait_for(lambda: re.search(rb'(?:^|\n)'+re.escape(marker)+rb'\r?\n',serial()[offset:]) is not None,180)
 return serial()[offset:]
for phase in (['check'] if args.gui else ['write','check']):
 case=phase+('-gui' if args.gui else '')
 for name in ['console.log','agent.cmd','serial.cmd']:(run/name).unlink(missing_ok=True)
 elog=out/(case+'-emulator.log');ef=elog.open('w');cf=(out/(case+'-capture.log')).open('w');cap=None
 env=dict(os.environ,PRO68K_SERIAL_PORT=str(port))
 emu=subprocess.Popen(['scripts/run-xeij.sh','-model=060turbo','-mpu=6','-clock=75','-localmemory=128','-onatstartup=off','-boot=sc0','-sc0='+str(disk0),'-sc1='+str(disk1),'-fd0=none','-fd1=none','-hf0=none','-frmstat=iconified','-xxxopen=off'],env=env,stdout=ef,stderr=subprocess.STDOUT)
 (out/(case+'-pid')).write_text(str(emu.pid))
 try:
  wait_for(lambda:f'127.0.0.1:{port}' in elog.read_text(),20)
  if args.gui:
   subprocess.run(['/opt/homebrew/opt/openjdk/bin/javac','-d','build/agent','tests/xeij/SerialConsole.java'],check=True)
   cap=subprocess.Popen(['/opt/homebrew/opt/openjdk/bin/java','-Dserial.title=X68060 75MHz MMU Debian SCSI ext2 persistence','-cp','build/agent','SerialConsole',str(port),str(run)],stdout=cf,stderr=subprocess.STDOUT)
  else:cap=subprocess.Popen(['python3','tests/xeij/mmu/serial-capture.py','--port',str(port)],stdout=cf,stderr=subprocess.STDOUT)
  wait_for(lambda:(run/'console.log').exists(),10)
  command('agent.cmd','power')
  wait_for(lambda:'MC68060 を起動します' in elog.read_text(),15)
  time.sleep(2)
  command('agent.cmd','mmustatus')
  wait_for(lambda:'CPU=9 MHz=75.0 FPU=6' in elog.read_text() and 'mappedBytes=134217728' in elog.read_text(),15)
  end=next(int(s.split()[0],16) for s in (r/'artifacts/System-mmu-storage.map').read_text().splitlines() if s.endswith(' _end'))
  command('agent.cmd',f'linuxmmu {r}/artifacts/linux-mmu-storage.bin {hex(end)} 8 {r}/artifacts/linux-stub.bin local128 {r}/artifacts/storage-root.cpio.gz @{r}/artifacts/storage-options.txt')
  wait_for(lambda:b'MMU_STORAGE_DEBIAN_READY pid=1' in serial() and serial().endswith(b'# '),150)
  print(phase+' Debian ready',flush=True)
  data=shell("printf 'TIMER_BEFORE '; cat /proc/uptime; printf 'TIMER_A_DONE\\n'",b'TIMER_A_DONE')
  timer_before=float(re.search(rb'TIMER_BEFORE ([0-9.]+)',data).group(1))
  data=shell('mount -t ext2 -o rw /dev/sdb /mnt/test; printf "MOUNT_RC=%s\\n" "$?"',b'MOUNT_RC=0')
  if phase=='write':
   data=shell("printf 'MMU Debian SCSI ext2 persistence\\n' > /mnt/test/mmu-proof.txt; dd if=/dev/zero of=/mnt/test/zero.bin bs=4096 count=4; sync; printf 'WRITE_DONE\\n'",b'WRITE_DONE')
   data=shell('dd if=/dev/zero of=/dev/sda bs=512 count=1 conv=notrunc; printf "ID0_WRITE_RC=%s\\n" "$?"',b'ID0_WRITE_RC=1')
  data=shell('storage-sg; printf "SG_RC=%s\\n" "$?"',b'SG_RC=0')
  assert b'MMU_STORAGE_SG_PASS' in data,data
  data=shell('sha256sum /mnt/test/mmu-proof.txt /mnt/test/zero.bin; printf "HASH_DONE\\n"',b'HASH_DONE')
  assert expected.encode()+b'  /mnt/test/mmu-proof.txt' in data and zero.encode()+b'  /mnt/test/zero.bin' in data,data
  data=shell('sync; umount /mnt/test; printf "UMOUNT_RC=%s\\n" "$?"',b'UMOUNT_RC=0')
  data=shell("printf 'TIMER_AFTER '; cat /proc/uptime; printf 'TIMER_B_DONE\\n'",b'TIMER_B_DONE')
  timer_after=float(re.search(rb'TIMER_AFTER ([0-9.]+)',data).group(1));assert timer_after>timer_before
  offset=elog.stat().st_size
  command('agent.cmd','mmustatus\nstatus')
  wait_for(lambda:b'mappedBytes=134217728' in elog.read_bytes()[offset:],15)
  state=elog.read_bytes()[offset:].decode('utf-8',errors='replace');assert 'mmuEnabled=true' in state and 'mmuTCR=32768' in state
  assert 'CPU=9 MHz=75.0 FPU=6' in state and 'RAM base=12582912 local=134217728' in state
  if args.gui:
   command('serial.cmd','shot '+str(out/'serial.png'))
   wait_for(lambda:(out/'serial.png').exists(),10)
  (out/(case+'-serial.log')).write_bytes(serial())
  results.append({'phase':phase,'PID':emu.pid,'proof_sha256':expected,'zero_sha256':zero,'MMU_enabled':True,'umount':0,'timer_before':timer_before,'timer_after':timer_after,'SG_errors_then_recovery':True})
 finally:
  try:
   if cap:
    command('serial.cmd','close');cap.wait(timeout=15);assert cap.returncode==0
  finally:
   command('agent.cmd','quit');emu.wait(timeout=15);assert emu.returncode==0;ef.close();cf.close()
 assert hashlib.sha256(disk0.read_bytes()).hexdigest()==initial0
 print(phase+' complete; own emulator/capture exit0; ID0 unchanged',flush=True)
result={'CPU':'MC68060','MHz':75,'base_MiB':12,'local_MiB':128,'port':port,'entry':'debugger RAM load; not ROM media boot','userland':'authenticated Debian GNUtools package payload, not configured minbase','ID0_before_after_sha256':initial0,'ID1_after_sha256':hashlib.sha256(disk1.read_bytes()).hexdigest(),'results':results,'input_sha256':inputs}
(out/('validation-gui.json' if args.gui else 'validation.json')).write_text(json.dumps(result,indent=2)+'\n');print('PASS MMU Debian ext2 independent restart persistence')
