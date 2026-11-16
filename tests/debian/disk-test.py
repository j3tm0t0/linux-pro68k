#!/usr/bin/env python3
"""One owned VM per run; install on ID1 or independently verify persistence."""
from pathlib import Path
import argparse,hashlib,json,os,re,subprocess,time
from package_state import validate_states
from disk_input import writable_disk
from vm_lifecycle import write_control,close_owned
p=argparse.ArgumentParser();p.add_argument('phase',choices=['install','verify','check']);p.add_argument('--case',required=True);p.add_argument('--gui',action='store_true');p.add_argument('--timeout',type=int,default=7200);p.add_argument('--tools',default='debian-disk-tools-v4.cpio.gz');p.add_argument('--disk',default='debian-disk-id1-repaired.hds');p.add_argument('--prior',default='verify');a=p.parse_args()
assert re.fullmatch(r'[a-z0-9-]+',a.case)
r=Path(__file__).resolve().parents[2];disk=writable_disk(r,a.disk);os.chdir(r);run=r/'build/xeij';run.mkdir(parents=True,exist_ok=True);out=r/'build/debian-disk'/a.case;out.mkdir(parents=True)
port=54381
manifest=json.loads((r/'docs/debian/disk/source-authentication.json').read_text());initial=json.loads((r/'artifacts/debian-disks-initial.json').read_text())
def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def serial():return (run/'console.log').read_bytes() if (run/'console.log').exists() else b''
def wait(test,seconds=60):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  if test():return
  if b'Kernel panic' in serial():raise RuntimeError('guest kernel panic')
  time.sleep(.2)
 raise TimeoutError('missing guest result')
def command(name,text,cleanup=False):
 f=run/name
 if cleanup:write_control(f,text);return
 wait(lambda:not f.exists(),15)
 q=f.with_suffix('.tmp');q.write_text(text+'\n');q.replace(f)

def line(value,data=None):return re.search(rb'(?:^|\n)'+re.escape(value)+rb'\r?(?:\n|$)',serial() if data is None else data) is not None
for name in ['console.log','serial.cmd','agent.cmd']:(run/name).unlink(missing_ok=True)
elog=out/'emulator.log';ef=elog.open('x');cf=(out/'capture.log').open('x');cap=None;emu=None;error=None;result=None;started=time.monotonic()
try:
 env=dict(os.environ,PRO68K_SERIAL_PORT=str(port))
 emu=subprocess.Popen(['scripts/run-xeij.sh','-model=060turbo','-mpu=6','-clock=75','-localmemory=128','-onatstartup=off','-boot=sc0','-sc0='+str(r/'artifacts/debian-disk-id0.hds'),'-sc1='+str(disk),'-fd0=none','-fd1=none','-hf0=none','-frmstat=iconified','-xxxopen=off'],env=env,stdout=ef,stderr=subprocess.STDOUT)
 (out/'pid').write_text(str(emu.pid));wait(lambda:f'127.0.0.1:{port}' in elog.read_text(),30)
 if a.gui:
  subprocess.run(['/opt/homebrew/opt/openjdk/bin/javac','-d','build/agent','tests/xeij/SerialConsole.java'],check=True)
  cap=subprocess.Popen(['/opt/homebrew/opt/openjdk/bin/java','-Dserial.title=X68060 75MHz MMU Debian minbase on SCSI ext2','-cp','build/agent','SerialConsole',str(port),str(run)],stdout=cf,stderr=subprocess.STDOUT)
 else:cap=subprocess.Popen(['python3','tests/xeij/mmu/serial-capture.py','--port',str(port),'--directory',str(run),'--delay','.15'],stdout=cf,stderr=subprocess.STDOUT)
 wait(lambda:(run/'console.log').exists(),10);command('agent.cmd','power');wait(lambda:'MC68060 を起動します' in elog.read_text(),20);time.sleep(2)
 offset=elog.stat().st_size;command('agent.cmd','mmustatus');wait(lambda:'mappedBytes=134217728' in elog.read_bytes()[offset:].decode('utf8',errors='replace'),20)
 end=next(int(s.split()[0],16) for s in (r/'artifacts/System-mmu-debian-disk.map').read_text().splitlines() if s.endswith(' _end'))
 command('agent.cmd',f'linuxmmu {r}/artifacts/linux-mmu-debian-disk.bin {hex(end)} 8 {r}/artifacts/linux-stub.bin local128 {r}/artifacts/{a.tools} @{r}/artifacts/debian-disk-options.txt')
 wait(lambda:line(b'MMU_STORAGE_DEBIAN_READY pid=1') and serial().endswith(b'# '),300)
 epoch=int(time.time());stage_started=time.monotonic();command('serial.cmd',f'send debian-disk-stage {a.phase} {epoch}')
 def finished():
  if line(f'DISK_STAGE_PASS mode={a.phase}'.encode()):return True
  if b'DISK_CLEANUP_EXIT=' in serial() and serial().endswith(b'# '):raise RuntimeError('target stage failed after cleanup')
  return False
 wait(finished,a.timeout);data=serial()
 assert line(b'DISK_AUDIT_EXIT=0') and line(b'DISK_AUDIT_BYTES=0')
 assert line(b'DISK_PERL=42') and line(b'DISK_DASH=42') and line(b'DISK_UMOUNT_EXIT=0')
 assert b'Out of memory:' not in data and b'Initramfs unpacking failed' not in data
 states=validate_states(data,manifest['packages']);assert len(states)==80
 assert line(b'DISK_FULL_PAYLOAD_OK')
 if a.phase=='install':
  assert line(b'DISK_SECOND_STAGE_EXIT=0')
  for package in manifest['packages']:
   assert line((package['SHA256']+'  /mnt/debian'+package['cache_path']).encode()),package['Package']
 proof=hashlib.sha256(b'Debian minbase configured on X68060 disk\n').hexdigest()
 assert line((proof+'  /mnt/debian/var/lib/pro68k/disk-proof.txt').encode())
 status=re.search(rb'^([a-f0-9]{64})  /mnt/debian/var/lib/dpkg/status\r?$',data,re.M).group(1).decode()
 if a.phase=='check':
  prior=json.loads((r/'build/debian-disk'/a.prior/'validation.json').read_text());assert prior['status_sha256']==status
 offset=elog.stat().st_size;command('agent.cmd','mmustatus\nstatus');wait(lambda:b'mappedBytes=134217728' in elog.read_bytes()[offset:],20)
 state=elog.read_bytes()[offset:].decode('utf8',errors='replace');assert 'mmuEnabled=true' in state and 'mmuTCR=32768' in state and 'CPU=9 MHz=75.0 FPU=6' in state and 'RAM base=12582912 local=134217728' in state
 (out/'state.log').write_text(state)
 if a.gui:
  command('serial.cmd','shot '+str(out/'serial.png'));wait(lambda:(out/'serial.png').exists(),15)
 result={'phase':a.phase,'CPU':'MC68060','MHz':75,'base_MiB':12,'local_MiB':128,'MMU_enabled':True,'package_count':len(states),'states':states,'audit_exit':0,'audit_bytes':0,'status_sha256':status,'proof_sha256':proof,'host_UTC_epoch_injected':epoch,'clock_note':'epoch sampled before UART typing at0.15s/char; no RTC synchronization claimed','host_seconds_stage':time.monotonic()-stage_started,'host_seconds_boot_through_stage':time.monotonic()-started,'entry':'debugger RAM boot, chroot on whole-disk ID1 ext2; not IPL/root boot','PID':emu.pid,'configured':True,'original_archive_hashes_on_guest_verified':a.phase=='install','tools_input':a.tools,'disk_input':a.disk,'first_install_exit':'unobserved; original helper stalled after installer success message; first-stop repair recorded separately'}
 print('PASS audit/exact80/programs/umount: '+a.phase,flush=True)
except BaseException as e:
 error=e
finally:
 cleanup_errors=close_owned(cap,emu,command,ef,cf,out,serial)

 if cleanup_errors and error is None:error=RuntimeError('cleanup failure: '+repr(cleanup_errors))

 if result and not cleanup_errors:
  result['emulator_exit']=emu.returncode;result['capture_exit']=cap.returncode
  for name in ['debian-disk-id0.hds','debian-disk-id1-original.hds']:
   assert digest(r/'artifacts'/name)==initial['outputs'][name]['sha256'],name+' changed'
  result['ID1_post_close_sha256']=digest(disk)
  with (out/'fsck.log').open('x') as f:fsck=subprocess.run(['scripts/docker-exec.sh','e2fsck','-f','-n','/project/artifacts/'+a.disk],stdout=f,stderr=subprocess.STDOUT)
  assert fsck.returncode==0;result['post_close_host_fsck']=0
  with (out/'validation.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
 else:
  with (out/'failure.json').open('x') as f:json.dump({'error':repr(error),'emulator_exit':None if emu is None else emu.returncode,'capture_exit':None if cap is None else cap.returncode},f,indent=2);f.write('\n')
if error:raise error
print('PASS owned emulator/capture normal exit0 and hostfsck0',flush=True)
