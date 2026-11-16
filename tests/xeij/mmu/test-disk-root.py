#!/usr/bin/env python3
"""ROM-only disk-root proof, two independent VMs; no RAM/register injection."""
from pathlib import Path
import os,subprocess,time,hashlib,re,json,argparse
p=argparse.ArgumentParser();p.add_argument('--gui',action='store_true');p.add_argument('--bad',action='store_true')
p.add_argument('--port',type=int,default=54382)
p.add_argument('--root-image',type=Path)
p.add_argument('--configured-manifest',type=Path)
p.add_argument('--snapshot-at-end',action='store_true',help='Brief real GUI capture after the second headless trial')
a=p.parse_args()
if not 1<=a.port<=65535:p.error('invalid port')
if a.snapshot_at_end and (a.gui or a.bad):p.error('snapshot-at-end requires the two headless trials')
if a.snapshot_at_end and not a.configured_manifest:p.error('snapshot-at-end requires a configured package manifest')
r=Path(__file__).resolve().parents[3];os.chdir(r);run=r/'build/xeij';run.mkdir(parents=True,exist_ok=True)
out=r/'build/disk-root';out.mkdir(exist_ok=True);port=a.port
boot=r/'artifacts/mmu-root-final-id0.hds';disk=r/'artifacts/gnu-root-wrapper-id1.hds'
if a.root_image:
 disk=a.root_image.resolve()
 if not disk.is_relative_to((r/'artifacts').resolve()) or a.root_image.is_symlink() or not disk.is_file():
  p.error('root-image must be a regular owned file inside this worktree artifacts directory')
 if disk.stat().st_nlink!=1 or disk.samefile(boot) or any(token in disk.name.lower() for token in ('original','first-stop','firststop')):
  p.error('root-image must be an independent working copy, excluding ID0 and saved originals')
expected={}
if a.configured_manifest:
 manifest=json.loads(a.configured_manifest.read_text())
 expected={(x['Package'],x['Architecture']):x['Version'] for x in manifest['packages']}
 if not expected or len(expected)!=manifest['package_count']:p.error('invalid package manifest')
def file_sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()
initial0=file_sha(boot);results=[]
proof=hashlib.sha256(b'ROM MMU block-root persistence\n').hexdigest()
inputs={name:file_sha(r/'artifacts'/name) for name in ['linux-mmu-root.bin','mmu-root.config','mmu-root-final-id0.bin','mmu-root-final-id0.hds']}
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
def cleanup_command(name,text):
 # A failed guest may be panicking; cleanup must not use wait_for's panic check.
 path=run/name;end=time.monotonic()+15
 while path.exists():
  if time.monotonic()>end:raise TimeoutError('owned cleanup command was not consumed')
  time.sleep(.1)
 tmp=path.with_suffix('.tmp');tmp.write_text(text+'\n');tmp.replace(path)
def shell(text,marker,seconds=90):
 start=len(serial());command('serial.cmd','send '+text)
 wait_for(lambda:re.search(rb'(?:^|\n)'+re.escape(marker)+rb'\r?\n',serial()[start:]) is not None,seconds)
 return serial()[start:]
def configured_checks():
 data=shell("LC_ALL=C dpkg-query -W -f='DPKG_ROW|${Package}|${Architecture}|${Version}|${db:Status-Abbrev}\\n'; printf 'DEBIAN_STATUS_DONE\\n'",b'DEBIAN_STATUS_DONE',180)
 rows={}
 for line in data.replace(b'\r',b'').splitlines():
  if not line.startswith(b'DPKG_ROW|'):continue
  _,name,arch,version,status=line.decode('ascii').split('|')
  key=(name,arch);assert key not in rows,key
  rows[key]=(version,status.strip())
 assert set(rows)==set(expected),(set(rows)-set(expected),set(expected)-set(rows))
 for key,version in expected.items():assert rows[key]==(version,'ii'),(key,rows[key],version)
 data=shell("LC_ALL=C dpkg --audit >/tmp/pro68k-audit 2>&1; r=$?; if [ \"$r\" -eq 0 ] && [ ! -s /tmp/pro68k-audit ]; then echo DEBIAN_AUDIT_CLEAN; else cat /tmp/pro68k-audit; fi; printf 'DEBIAN_AUDIT_RC=%s\\n' \"$r\"; echo DEBIAN_AUDIT_DONE",b'DEBIAN_AUDIT_DONE',180)
 assert b'\nDEBIAN_AUDIT_CLEAN\r\n' in data and b'\nDEBIAN_AUDIT_RC=0\r\n' in data,data
 shell("perl -Mstrict -Mwarnings -e 'print \"DEBIAN_CONFIGURED_PERL_OK\\n\"'",b'DEBIAN_CONFIGURED_PERL_OK',180)
 tools=shell("getconf LONG_BIT; dpkg --version | head -n1; apt-get --version | head -n1; echo DEBIAN_TOOLS_DONE",b'DEBIAN_TOOLS_DONE',180)
 assert b'\n32\r\n' in tools and re.search(rb'(?m)^dpkg version [^\r\n]+ \(m68k\)\r?$',tools) and re.search(rb'(?m)^apt [^\r\n]+ \(m68k\)\r?$',tools),tools
 return {'package_count':len(rows),'exact_versions_architectures_status_ii':True,'audit_exit':0,'audit_output_empty':True,'perl_strict_warnings':True}
if a.bad:
 bad=r/'artifacts/mmu-root-bad-id0.hds';b=bytearray(boot.read_bytes());b[64*512+1024]^=1
 if bad.exists():assert not bad.is_symlink() and bad.read_bytes()==b
 else:
  with bad.open('xb') as f:f.write(b)
 boot=bad
 before_bad_root=file_sha(disk)
for phase in (['bad'] if a.bad else ['check-gui'] if a.gui else ['write','check']):
 for name in ['console.log','agent.cmd','serial.cmd']:(run/name).unlink(missing_ok=True)
 elog=out/(phase+'-emulator.log');ef=elog.open('w');cf=(out/(phase+'-terminal.log')).open('w');cap=None;gui_tail=False;configured_result=None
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
   wait_for(lambda:b'MMU_DISK_ROOT_READY pid=1' in serial() and serial().endswith(b'# '),240)
   boot_seconds=time.monotonic()-start
   assert b'MMU media: relocated; no initrd; entering Linux' in serial()
   assert re.search(rb'[^\n ]+ / ext2 rw[, ]',serial()),serial()
   data=shell("grep ' 8:16 / / ' /proc/self/mountinfo; printf 'BLOCK_ROOT_DONE\\n'",b'BLOCK_ROOT_DONE')
   assert re.search(rb'(?m)^[0-9]+ [0-9]+ 8:16 / / [^\r\n]+ - ext2 [^\r\n]+\r?$',data),data
   if expected:configured_result=configured_checks()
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
  if a.snapshot_at_end and phase=='check':
   # Preserve the complete first stream before SerialConsole opens its new log.
   cleanup_command('serial.cmd','close');cap.wait(timeout=15);assert cap.returncode==0;cap=None
   (out/(phase+'-serial.log')).write_bytes(serial())
   (run/'console.log').unlink();gui_tail=True
   subprocess.run(['/opt/homebrew/opt/openjdk/bin/javac','-d','build/agent','tests/xeij/SerialConsole.java'],check=True)
   cap=subprocess.Popen(['/opt/homebrew/opt/openjdk/bin/java','-Dserial.title=Debian m68k configured disk root - real SCC-A stream','-cp','build/agent','SerialConsole',str(port),str(run)],stdout=cf,stderr=subprocess.STDOUT)
   wait_for(lambda:(run/'console.log').exists(),10)
   summary=shell("grep ' / ext2 ' /proc/mounts; printf 'INSTALLED_II_COUNT='; dpkg-query -W -f='${db:Status-Abbrev}\\n' | grep -c '^ii '; perl -Mstrict -Mwarnings -e 'print \"PERL_REAL_OK\\n\"'; echo SNAPSHOT_DONE",b'SNAPSHOT_DONE',180)
   assert b' ext2 ro' in summary and b'PERL_REAL_OK\r\n' in summary,summary
  if a.gui or gui_tail:
   (out/'serial.png').unlink(missing_ok=True)
   command('serial.cmd','shot '+str(out/'serial.png'));wait_for(lambda:(out/'serial.png').exists(),10)
  (out/(phase+('-gui-serial.log' if gui_tail else '-serial.log'))).write_bytes(serial())
  results.append({'phase':phase,'PID':emu.pid,'result':'checksum rejection' if a.bad else 'actual ext2 ID1 root + Debian GNU shell + persistence hash + root remount RO','configured_checks':configured_result,'proof_sha256':None if a.bad else proof,**({} if a.bad else {'power_to_prompt_host_seconds':boot_seconds,'samples':1})})
 finally:
  try:
   try:
    if cap:cleanup_command('serial.cmd','close');cap.wait(timeout=15);assert cap.returncode==0
   finally:
    # The capture has closed its file, including bytes received during close.
    (out/(phase+('-gui-serial.log' if gui_tail else '-serial.log'))).write_bytes(serial())
  finally:
   try:
    cleanup_command('agent.cmd','quit');emu.wait(timeout=15);assert emu.returncode==0
   finally:ef.close();cf.close()
 assert 'MMUBOOT' not in elog.read_text() and 'BOOT bytes=' not in elog.read_text()
 assert file_sha(r/'artifacts/mmu-root-final-id0.hds')==initial0
 if a.bad:assert file_sha(disk)==before_bad_root
 print(phase+' PASS; terminal and XEiJ exit0; ID0 unchanged',flush=True)
result={'CPU':'MC68060','MHz':75,'base_MiB':12,'local_MiB':128,'entry':'ROM -> standalone SCSI0 IPL -> no-initrd 68060 stage2 -> Linux -> ext2 ID1 root','RAM_injection':False,'initrd':False,'embedded_init':False,'payload':'configured Debian minbase verified against package manifest' if expected and not a.bad else 'authenticated unconfigured Debian GNUtools seed; not configured minbase','configured_manifest_sha256':file_sha(a.configured_manifest) if a.configured_manifest else None,'input_sha256':inputs,'results':results,'ID0_sha256':initial0,'boot_media_sha256':file_sha(boot),'ID1_unchanged_on_bad_boot':True if a.bad else None,'ID1_final_sha256':file_sha(disk)}
(out/('validation-bad.json' if a.bad else 'validation-gui.json' if a.gui else 'validation.json')).write_text(json.dumps(result,indent=2)+'\n')
