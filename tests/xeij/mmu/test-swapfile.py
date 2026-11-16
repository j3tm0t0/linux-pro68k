#!/usr/bin/env python3
"""Owned ROM Debian swap proof. Host deadlines; cooperative cancel; honest cleanup."""
from pathlib import Path
import os,time,subprocess,hashlib,re,json,argparse

def finalize_owned_processes(cap,emu,command,save_serial,ef,cf):
 # Snapshot only after close/wait, including on failure; always close both FDs.
 try:
  try:
   if cap:
    try:
     command('serial.cmd','close');cap.wait(timeout=15);assert cap.returncode==0
    finally:save_serial()
  finally:
   command('agent.cmd','quit');emu.wait(timeout=15);assert emu.returncode==0
 finally:
  try:ef.close()
  finally:cf.close()

def request_snapshot(path,command,wait):
 path.unlink(missing_ok=True)
 command('serial.cmd','shot '+str(path))
 assert wait(path.exists,10),'snapshot not produced'

p=argparse.ArgumentParser();p.add_argument("--prepared-receipt",type=Path);args=p.parse_args()
r=Path(__file__).resolve().parents[3];os.chdir(r);run=r/'build/xeij';run.mkdir(parents=True,exist_ok=True);out=r/'build/swapfile';out.mkdir(exist_ok=True)
boot=r/'artifacts/mmu-swap-events-id0.hds';disk=r/'artifacts/debian-swap-id1.hds';port=54385

def sha(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
if disk.is_symlink() or boot.is_symlink() or disk.stat().st_nlink!=1 or disk.samefile(boot):raise ValueError('independent owned regular media required')
if disk.parent.resolve()!=(r/'artifacts').resolve():raise ValueError('outside owned artifacts')
initial0=sha(boot);initial1=sha(disk);proof_hash=None;swap_uuid=None;results=[]
prepared=json.loads(args.prepared_receipt.read_text()) if args.prepared_receipt else None
if prepared and not(prepared['root_RO_before_quit'] and prepared['emulator_exit']==0 and prepared['capture_exit']==0 and initial1==prepared['ID1_sha256']):raise ValueError('prepared receipt does not match clean owned root image')
def serial():return (run/'console.log').read_bytes() if (run/'console.log').exists() else b''
def wait(test,seconds=120):
 deadline=time.monotonic()+seconds
 while time.monotonic()<deadline:
  if test():return True
  time.sleep(.1)
 return False
def command(name,text):
 p=run/name
 if not wait(lambda:not p.exists(),15):raise TimeoutError(name)
 tmp=p.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(p)
def shell(text,marker,seconds=180):
 start=len(serial());command('serial.cmd','send '+text)
 if not wait(lambda:re.search(rb'(?:^|\n)'+re.escape(marker)+rb'\r?\n',serial()[start:]) is not None,seconds):raise TimeoutError(text)
 return serial()[start:]
for phase in ['pressure','restart']:
 for name in ['console.log','agent.cmd','serial.cmd']:(run/name).unlink(missing_ok=True)
 elog=out/(phase+'-emulator.log');ef=elog.open('w');cf=(out/(phase+'-capture.log')).open('w');cap=None;root_ro=False;active=False;foreground=False;gui=False;failure=None;phase_result={'phase':phase}
 env=dict(os.environ,PRO68K_SERIAL_PORT=str(port))
 emu=subprocess.Popen(['scripts/run-xeij.sh','-model=060turbo','-mpu=6','-clock=75','-localmemory=128','-onatstartup=off','-boot=sc0','-sc0='+str(boot),'-sc1='+str(disk),'-fd0=none','-fd1=none','-hf0=none','-frmstat=iconified','-xxxopen=off'],env=env,stdout=ef,stderr=subprocess.STDOUT)
 try:
  assert wait(lambda:'127.0.0.1:54385' in elog.read_text(),20)
  cap=subprocess.Popen(['python3','tests/xeij/mmu/serial-capture.py','--port',str(port)],stdout=cf,stderr=subprocess.STDOUT)
  assert wait(lambda:(run/'console.log').exists(),10);command('agent.cmd','power')
  assert wait(lambda:b'MMU_DISK_ROOT_READY pid=1' in serial() and serial().endswith(b'# '),240)
  data=shell("grep ' 8:16 / / ' /proc/self/mountinfo; cat /proc/swaps; printf 'ROOT_INFO_DONE\\n'",b'ROOT_INFO_DONE')
  assert re.search(rb'(?m)^[0-9]+ [0-9]+ 8:16 / / .* - ext2 ',data)
  assert not re.search(rb'(?m)^/[^\r\n]+\s+(?:file|partition)\s',data),'unexpected active swap'
  if phase=='pressure' and not prepared:
   data=shell('umask 077; test ! -e /var/swap/pro68k.swap && test ! -L /var/swap/pro68k.swap && test ! -e /var/tmp/pro68k-swap && mkdir -p /var/swap /var/tmp/pro68k-swap && chmod 700 /var/tmp/pro68k-swap && dd if=/dev/zero of=/var/swap/pro68k.swap bs=1048576 count=64 && chmod 600 /var/swap/pro68k.swap && sync; printf "CREATE_RC=%s\\n" "$?"',b'CREATE_RC=0',900)
   shell('mkswap /var/swap/pro68k.swap; printf "MKSWAP_RC=%s\\n" "$?"',b'MKSWAP_RC=0',180)
  data=shell("stat -c 'SWAP_FILE %s %b %a' /var/swap/pro68k.swap; blkid -p -s UUID -o value /var/swap/pro68k.swap; printf 'FILE_INFO_DONE\\n'",b'FILE_INFO_DONE')
  m=re.search(rb'SWAP_FILE ([0-9]+) ([0-9]+) ([0-9]+)\r?\n',data);assert m,data
  size,blocks,mode=map(int,m.groups());assert size==67108864 and blocks*512>=size and mode==600,data
  phase_result['swapfile_stat']={'bytes':size,'blocks512':blocks,'mode_octal':'0600'}
  uuid=re.search(rb'(?:^|\n)([0-9a-f]{8}-[0-9a-f-]{27})\r?\n',data);assert uuid,data
  if prepared:assert uuid.group(1).decode()==prepared['swap_uuid'] and [size,blocks,mode]==prepared['file_stat'],'prepared swapfile changed'
  if swap_uuid is None:swap_uuid=uuid.group(1)
  else:assert swap_uuid==uuid.group(1),'swap UUID changed on reboot'
  shell('swapon /var/swap/pro68k.swap; printf "SWAPON_RC=%s\\n" "$?"',b'SWAPON_RC=0',180);active=True
  data=shell("cat /proc/swaps; grep '^Swap' /proc/meminfo; printf 'SWAP_INFO_DONE\\n'",b'SWAP_INFO_DONE');rows=re.findall(rb'(?m)^(/[^\r\n]+?)\s+(file|partition)\s+([0-9]+)\s+([0-9]+)\s+(-?[0-9]+)\r?$',data)
  assert len(rows)==1 and rows[0][0]==b'/var/swap/pro68k.swap' and rows[0][1]==b'file',data
  if phase=='pressure':
   shell('umask 077; test ! -e /var/tmp/pro68k-swap/proof && test ! -L /var/tmp/pro68k-swap/proof; printf "PROOF_ABSENT_RC=%s\\n" "$?"',b'PROOF_ABSENT_RC=0')
   phase_result['preparation']='clean SHA-pinned prepared file' if prepared else 'new exclusive dd/mkswap'
   offset=len(serial());command('serial.cmd','send /usr/local/bin/pro68k-swap-pressure; printf "PROBE_RC=%s\\n" "$?"');foreground=True
   assert wait(lambda:b'SWAP_PRESSURE_BEGIN pid=' in serial()[offset:],90)
   began=time.monotonic();completed=wait(lambda:re.search(rb'(?:^|\n)PROBE_RC=[0-9]+\r?\n',serial()[offset:]) is not None,1200)
   phase_result['pressure_host_seconds']=time.monotonic()-began;phase_result['no_UART_during_pressure']=True
   if not completed:
    command('serial.cmd','send CANCEL')
    completed=wait(lambda:re.search(rb'(?:^|\n)PROBE_RC=[0-9]+\r?\n',serial()[offset:]) is not None,60)
    phase_result['watchdog_expired']=True
    if completed:foreground=False
    raise TimeoutError('pressure host deadline; cooperative cancellation requested')
   foreground=False;data=serial()[offset:]
   assert b'SWAP_PRESSURE_PASS ' in data and b'PROBE_RC=0\r\n' in data,data[-4000:]
   assert b'after_readback_before_free' in data
   phase_result['pressure_pass']=True
  data=shell("cat /var/tmp/pro68k-swap/proof; sha256sum /var/tmp/pro68k-swap/proof; printf 'PROOF_DONE\\n'",b'PROOF_DONE')
  h=re.search(rb'(?:^|\n)([0-9a-f]{64})  /var/tmp/pro68k-swap/proof\r?\n',data);assert h,data
  if proof_hash is None:proof_hash=h.group(1)
  else:assert proof_hash==h.group(1),'proof file changed after restart'
  phase_result['swap_uuid']=swap_uuid.decode();phase_result['proof_sha256']=proof_hash.decode();phase_result['acceptance']='real swapout/full-word readback/swapin' if phase=='pressure' else 'swapfile activation and proof persistence only; process RAM is not preserved'
 except BaseException as error:failure=repr(error)
 finally:
  if cap and not foreground:
   try:
    if active:shell('swapoff /var/swap/pro68k.swap; printf "SWAPOFF_RC=%s\\n" "$?"',b'SWAPOFF_RC=0',300);active=False
    data=shell("cat /proc/swaps; sync; mount -o remount,ro /; printf 'ROOT_RO_RC=%s\\n' \"$?\"",b'ROOT_RO_RC=0',180)
    assert not re.search(rb'(?m)^/[^\r\n]+\s+(?:file|partition)\s',data),'swap remains active'
    data=shell("grep ' / ext2 ' /proc/mounts; printf 'RO_TABLE_DONE\\n'",b'RO_TABLE_DONE');assert b' ext2 ro,' in data;root_ro=True
    if phase=='restart' and not failure:
     command('serial.cmd','close');cap.wait(timeout=15);assert cap.returncode==0;cap=None
     (out/(phase+'-serial.log')).write_bytes(serial());(run/'console.log').unlink()
     subprocess.run(['/opt/homebrew/opt/openjdk/bin/javac','-d','build/agent','tests/xeij/SerialConsole.java'],check=True)
     cap=subprocess.Popen(['/opt/homebrew/opt/openjdk/bin/java','-Dserial.title=MC68060 MMU Debian swapfile - persisted proof','-cp','build/agent','SerialConsole',str(port),str(run)],stdout=cf,stderr=subprocess.STDOUT);gui=True
     assert wait(lambda:(run/'console.log').exists(),10)
     shell("cat /var/tmp/pro68k-swap/proof; stat -c 'SWAP_FILE %s %b %a' /var/swap/pro68k.swap; cat /proc/swaps; grep ' / ext2 ' /proc/mounts; printf 'SNAPSHOT_DONE\\n'",b'SNAPSHOT_DONE')
     request_snapshot(out/'serial.png',command,wait)
   except BaseException as error:failure=(failure or '')+' cleanup: '+repr(error)
  try:
   offset=elog.stat().st_size;command('agent.cmd','mmustatus\nstatus')
   assert wait(lambda:b'mappedBytes=134217728' in elog.read_bytes()[offset:],10)
   state=elog.read_bytes()[offset:]
   assert all(v in state for v in [b'mmuTCR=32768',b'mmuEnabled=true',b'CPU=9 MHz=75.0 FPU=6',b'RAM base=12582912 local=134217728'])
   phase_result['runtime_MMU_CPU_RAM_checked']=True
  except BaseException as error:failure=(failure or '')+' diagnostic: '+repr(error)
  finally:
   phase_result.update(root_RO_before_quit=root_ro,guest_shutdown='clean sync/rootRO observed' if root_ro and not active else 'UNCLEAN or unconfirmed guest state; preserve image',failure=failure)
   finalize_owned_processes(cap,emu,command,lambda:(out/(phase+('-gui' if gui else '')+'-serial.log')).write_bytes(serial()),ef,cf)
  phase_result['emulator_exit']=0;phase_result['capture_exit']=0;results.append(phase_result)
  (out/'progress.json').write_text(json.dumps({'results':results,'ID0_sha256':sha(boot),'ID1_sha256':sha(disk)},indent=2)+'\n')
 assert sha(boot)==initial0,'ID0 changed'
 print(json.dumps(phase_result),flush=True)
 if failure:raise RuntimeError(failure)
(out/'validation.json').write_text(json.dumps({'CPU':'MC68060','MHz':75,'base_MiB':12,'local_MiB':128,'swapfile':'/var/swap/pro68k.swap','swapfile_MiB':64,'ID0_sha256':initial0,'ID1_before_sha256':initial1,'ID1_after_sha256':sha(disk),'results':results},indent=2)+'\n')
