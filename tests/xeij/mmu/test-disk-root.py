#!/usr/bin/env python3
"""ROM-only disk-root proof, two independent VMs; no RAM/register injection."""
from pathlib import Path
import os,subprocess,time,hashlib,re,json,argparse
p=argparse.ArgumentParser();p.add_argument('--gui',action='store_true');p.add_argument('--bad',action='store_true');a=p.parse_args()
r=Path(__file__).resolve().parents[3];os.chdir(r);run=r/'build/xeij';run.mkdir(parents=True,exist_ok=True)
out=r/'build/disk-root';out.mkdir(exist_ok=True);port=54382
boot=r/'artifacts/mmu-root-final-id0.hds';disk=r/'artifacts/gnu-root-wrapper-id1.hds'
initial0=hashlib.sha256(boot.read_bytes()).hexdigest();results=[]
proof=hashlib.sha256(b'ROM MMU block-root persistence\n').hexdigest()
inputs={name:hashlib.sha256((r/'artifacts'/name).read_bytes()).hexdigest() for name in ['linux-mmu-root.bin','mmu-root.config','mmu-root-final-id0.bin','mmu-root-final-id0.hds']}
def serial():return (run/'console.log').read_bytes() if (run/'console.log').exists() else b''
def wait_for(test,seconds=120):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  if test():return
  if b'Kernel panic' in serial():raise RuntimeError(serial().decode('ascii','replace'))
  time.sleep(.1)
 raise TimeoutError('disk-root verification')
def command(name,text):
 path=run/name;wait_for(lambda:not path.exists(),15);tmp=path.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(path)
def shell(text,marker):
 start=len(serial());command('serial.cmd','send '+text)
 wait_for(lambda:re.search(rb'(?:^|\n)'+re.escape(marker)+rb'\r?\n',serial()[start:]) is not None,90)
 return serial()[start:]
if a.bad:
 bad=r/'artifacts/mmu-root-bad-id0.hds';b=bytearray(boot.read_bytes());b[64*512+1024]^=1
 if bad.exists():assert not bad.is_symlink() and bad.read_bytes()==b
 else:
  with bad.open('xb') as f:f.write(b)
 boot=bad
 before_bad_root=hashlib.sha256(disk.read_bytes()).hexdigest()
for phase in (['bad'] if a.bad else ['check-gui'] if a.gui else ['write','check']):
 for name in ['console.log','agent.cmd','serial.cmd']:(run/name).unlink(missing_ok=True)
 elog=out/(phase+'-emulator.log');ef=elog.open('w');cf=(out/(phase+'-terminal.log')).open('w');cap=None
 env=dict(os.environ,PRO68K_SERIAL_PORT=str(port))
 emu=subprocess.Popen(['scripts/run-xeij.sh','-model=060turbo','-mpu=6','-clock=75','-localmemory=128','-onatstartup=off','-boot=sc0','-sc0='+str(boot),'-sc1='+str(disk),'-fd0=none','-fd1=none','-hf0=none','-frmstat=iconified','-xxxopen=off'],env=env,stdout=ef,stderr=subprocess.STDOUT)
 try:
  wait_for(lambda:f'127.0.0.1:{port}' in elog.read_text(),20)
  if a.gui:
   subprocess.run(['/opt/homebrew/opt/openjdk/bin/javac','-d','build/agent','tests/xeij/SerialConsole.java'],check=True)
   cap=subprocess.Popen(['/opt/homebrew/opt/openjdk/bin/java','-Dserial.title=X68060 75MHz Linux MMU disk root - ROM SCSI IPL','-cp','build/agent','SerialConsole',str(port),str(run)],stdout=cf,stderr=subprocess.STDOUT)
  else:cap=subprocess.Popen(['python3','tests/xeij/mmu/serial-capture.py','--port',str(port)],stdout=cf,stderr=subprocess.STDOUT)
  wait_for(lambda:(run/'console.log').exists(),10);start=time.monotonic();command('agent.cmd','power')
  if a.bad:
   wait_for(lambda:b'kernel checksum mismatch; reset' in serial(),60)
   assert b'entering Linux' not in serial() and b'MMU_DISK_ROOT_READY' not in serial()
  else:
   wait_for(lambda:b'MMU_DISK_ROOT_READY pid=1' in serial() and serial().endswith(b'# '))
   boot_seconds=time.monotonic()-start
   assert b'MMU media: relocated; no initrd; entering Linux' in serial()
   assert re.search(rb'[^\n ]+ / ext2 rw[, ]',serial()),serial()
   data=shell("grep ' 8:16 / / ' /proc/self/mountinfo; printf 'BLOCK_ROOT_DONE\\n'",b'BLOCK_ROOT_DONE')
   assert b' 8:16 / / ' in data,data
   if phase=='write':
    shell("mkdir -p /var/tmp/pro68k; printf 'ROM MMU block-root persistence\\n' > /var/tmp/pro68k/proof; sync; printf 'ROOT_WRITE_DONE\\n'",b'ROOT_WRITE_DONE')
    shell('dd if=/dev/zero of=/dev/sda bs=512 count=1 conv=notrunc; printf "ID0_RC=%s\\n" "$?"',b'ID0_RC=1')
   data=shell("sha256sum /var/tmp/pro68k/proof; printf 'ROOT_HASH_DONE\\n'",b'ROOT_HASH_DONE')
   assert proof.encode()+b'  /var/tmp/pro68k/proof' in data,data
   shell('sync; mount -o remount,ro /; printf "ROOT_RO_RC=%s\\n" "$?"',b'ROOT_RO_RC=0')
   data=shell("cat /proc/mounts; printf 'ROOT_MOUNTS_DONE\\n'",b'ROOT_MOUNTS_DONE')
   assert re.search(rb'[^\n ]+ / ext2 ro[, ]',data),data
  offset=elog.stat().st_size;command('agent.cmd','mmustatus\nstatus');wait_for(lambda:b'mappedBytes=134217728' in elog.read_bytes()[offset:],10)
  state=elog.read_bytes()[offset:].decode('utf-8',errors='replace')
  if not a.bad:assert 'mmuTCR=32768' in state and 'mmuEnabled=true' in state
  else:assert 'PC=00002170 SR=2700' in state and 'mmuEnabled=false' in state
  assert 'CPU=9 MHz=75.0 FPU=6' in state and 'RAM base=12582912 local=134217728' in state
  if a.gui:
   command('serial.cmd','shot '+str(out/'serial.png'));wait_for(lambda:(out/'serial.png').exists(),10)
  (out/(phase+'-serial.log')).write_bytes(serial())
  results.append({'phase':phase,'PID':emu.pid,'result':'checksum rejection' if a.bad else 'actual ext2 ID1 root + Debian GNU shell + persistence hash + root remount RO','proof_sha256':None if a.bad else proof,**({} if a.bad else {'power_to_prompt_host_seconds':boot_seconds,'samples':1})})
 finally:
  try:
   if cap:command('serial.cmd','close');cap.wait(timeout=15);assert cap.returncode==0
  finally:
   command('agent.cmd','quit');emu.wait(timeout=15);assert emu.returncode==0;ef.close();cf.close()
 assert 'MMUBOOT' not in elog.read_text() and 'BOOT bytes=' not in elog.read_text()
 assert hashlib.sha256((r/'artifacts/mmu-root-final-id0.hds').read_bytes()).hexdigest()==initial0
 if a.bad:assert hashlib.sha256(disk.read_bytes()).hexdigest()==before_bad_root
 print(phase+' PASS; terminal and XEiJ exit0; ID0 unchanged',flush=True)
result={'CPU':'MC68060','MHz':75,'base_MiB':12,'local_MiB':128,'entry':'ROM -> standalone SCSI0 IPL -> no-initrd 68060 stage2 -> Linux -> ext2 ID1 root','RAM_injection':False,'initrd':False,'embedded_init':False,'payload':'authenticated unconfigured Debian GNUtools seed; not configured minbase','input_sha256':inputs,'results':results,'ID0_sha256':initial0,'boot_media_sha256':hashlib.sha256(boot.read_bytes()).hexdigest(),'ID1_unchanged_on_bad_boot':True if a.bad else None,'ID1_final_sha256':hashlib.sha256(disk.read_bytes()).hexdigest()}
(out/('validation-bad.json' if a.bad else 'validation-gui.json' if a.gui else 'validation.json')).write_text(json.dumps(result,indent=2)+'\n')
