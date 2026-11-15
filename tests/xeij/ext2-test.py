#!/usr/bin/env python3
"""Two media boots: ext2 rw/write/sync/umount, then ro/read/umount.

Use a newly generated private fixture. Official prgTini only; no kill fallback.
Host fsck/debugfs happen only after the emulator has closed the backing files.
"""
import hashlib,json,os,pathlib,socket,subprocess,time
root=pathlib.Path(__file__).resolve().parents[2];os.chdir(root)
run=root/'build/xeij';run.mkdir(parents=True,exist_ok=True)
port=int(os.environ['PRO68K_SERIAL_PORT'])
boot=root/'artifacts/pro68k-scsi0.hds';disk=root/'artifacts/pro68k-ext2-id1.hds'
fixture=json.loads((root/'artifacts/ext2-fixture.json').read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def wait(test,seconds,what):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  if test():return
  time.sleep(.1)
 raise TimeoutError(what)
def agent(text):
 p=run/'agent.cmd';wait(lambda:not p.exists(),10,'agent busy')
 q=p.with_suffix('.tmp');q.write_text(text+'\n');q.replace(p)
 wait(lambda:not p.exists(),10,'agent request not consumed')
def command(text):
 p=run/'console.log';offset=p.stat().st_size
 q=run/'serial.tmp';q.write_text('send '+text+'\n');q.replace(run/'serial.cmd')
 wait(lambda:p.read_bytes()[offset:].endswith(b'/ # ') or p.read_bytes().endswith(b'!'),180,'shell command: '+text)
 b=p.read_bytes()[offset:]
 if b.endswith(b'!'):raise RuntimeError('68000 exception')
 return b
def checked(text,tag):
 b=command(text+f'; echo {tag}_RC:$?')
 if f'{tag}_RC:0'.encode() not in b:raise AssertionError(b)
 return b
def hashes(names):
 b=command('sha256sum '+' '.join('/mnt/data/'+n for n in names))
 for n in names:
  expected=(fixture['files'][n]['sha256']+'  /mnt/data/'+n).encode()
  assert expected in b,b
 return b.decode(errors='replace')
def host_check(phase):
 results={}
 for args,name in [(['e2fsck','-fn','/project/artifacts/'+disk.name],'fsck'),(['dumpe2fs','-h','/project/artifacts/'+disk.name],'super')]:
  r=subprocess.run(['scripts/docker-exec.sh',*args],capture_output=True,timeout=60)
  (root/'build'/f'ext2-{phase}-{name}.log').write_bytes(r.stdout+r.stderr)
  assert r.returncode==0,(phase,name,r.stdout,r.stderr)
  results[name+'_exit']=r.returncode
 for name in ['seed.bin','seed.txt','linux-copy.bin','mission.txt']:
  dest=root/'build'/f'ext2-{phase}-{name}';dest.unlink(missing_ok=True)
  request=f'dump /{name} /project/build/{dest.name}'
  r=subprocess.run(['scripts/docker-exec.sh','debugfs','-R',request,'/project/artifacts/'+disk.name],capture_output=True,timeout=60)
  (root/'build'/f'ext2-{phase}-dump-{name}.log').write_bytes(r.stdout+r.stderr)
  assert r.returncode==0 and dest.exists(),(name,r.stdout,r.stderr)
  actual=dest.read_bytes()
  expected=(root/'build/ext2-seed'/('seed.bin' if name=='linux-copy.bin' else name)).read_bytes() if name!='mission.txt' else b'Linux wrote this after mounting ext2 on MC68000.\n'
  assert actual==expected,name
  results[name]={'bytes':len(actual),'sha256':sha(dest),'exact_match':True}
 return results
with socket.socket() as claim:claim.bind(('127.0.0.1',port))
before={'ID0':sha(boot),'ID1':sha(disk)}
assert before['ID1']==fixture['sha256'],'Requires unused ext2 fixture'
results={'cpu':'MC68000','MHz':24,'RAM_MiB':12,'serial':'SCC-A 78125 8N1','port':port,'before':before,'phases':[]}
for phase in ['write','restart']:
 for name in ['agent.cmd','serial.cmd','console.log']:(run/name).unlink(missing_ok=True)
 (root/'build/ext2-persist.png').unlink(missing_ok=True)
 entry={'phase':phase,'commands':[]}
 with (root/'build'/f'ext2-{phase}-emulator.log').open('wb') as elog,(root/'build'/f'ext2-{phase}-capture.log').open('wb') as clog:
  emu=subprocess.Popen(['scripts/run-xeij.sh','-onatstartup=off','-boot=sc0','-fd0=none','-fd1=none','-hf0=none',f'-sc0={boot}',f'-sc1={disk}'],stdout=elog,stderr=subprocess.STDOUT)
  cap=None
  try:
   def listening():
    try:
     with socket.create_connection(('127.0.0.1',port),.2):return True
    except OSError:return False
   wait(listening,30,'serial listener')
   cap=subprocess.Popen(['python3','tests/xeij/serial-capture.py',str(port),str(run)],stdout=clog,stderr=subprocess.STDOUT)
   wait(lambda:(run/'console.log').exists(),10,'capture ready');agent('power')
   def booted():
    b=(run/'console.log').read_bytes()
    if b.endswith(b'!'):raise RuntimeError('exception during boot')
    return b'pro68k: starting tty1-tty3 and ttyX0 shells' in b and b'/ # ' in b
   wait(booted,300,'media boot');print(phase,'shell ready',flush=True)
   applets=command('busybox --list');names=set(applets.replace(b'\r',b'').splitlines())
   assert {b'mount',b'umount',b'sync',b'sha256sum'}<=names
   checked('mkdir -p /mnt/data','MKDIR')
   checked('mount -t ext2 -o '+('rw' if phase=='write' else 'ro')+' /dev/sdb /mnt/data','MOUNT')
   mounts=command('cat /proc/mounts')
   assert ('/dev/sdb /mnt/data ext2 '+('rw' if phase=='write' else 'ro')).encode() in mounts,mounts
   entry['host_seed_hashes']=hashes(['seed.bin','seed.txt'])
   if phase=='write':
    checked('cp /mnt/data/seed.bin /mnt/data/linux-copy.bin','COPY')
    checked("printf 'Linux wrote this after mounting ext2 on MC68000.\\n' > /mnt/data/mission.txt",'FILE')
   entry['persisted_file_hashes']=hashes(['linux-copy.bin','mission.txt'])
   if phase=='restart':
    checked('cat /mnt/data/mission.txt > /dev/tty1; sha256sum /mnt/data/linux-copy.bin > /dev/tty1','SCREEN')
   checked('sync','SYNC')
   checked('umount /mnt/data','UMOUNT')
   assert b'/mnt/data' not in command('cat /proc/mounts').split(b'\r\n',1)[1]
   checked('echo EXT2_'+phase.upper()+'_PASS','PHASE')
   if phase=='restart':
    checked('echo EXT2_PERSIST_PASS > /dev/tty1','SCREEN_DONE')
    agent(f'shot {root}/build/ext2-persist.png')
    wait(lambda:(root/'build/ext2-persist.png').exists(),10,'framebuffer capture')
   entry['success']=True;print(phase,'guest PASS',flush=True)
  finally:
   if emu.poll() is None:agent('quit');emu.wait(timeout=20)
   if cap is not None:cap.wait(timeout=20)
   if (run/'console.log').exists():(root/'build'/f'ext2-{phase}-serial.log').write_bytes((run/'console.log').read_bytes())
   assert emu.returncode==0 and (cap is None or cap.returncode==0)
  entry['emulator_exit']=emu.returncode;entry['capture_exit']=cap.returncode
 entry['host_checks']=host_check(phase)
 entry['hashes']={'ID0':sha(boot),'ID1':sha(disk)}
 assert entry['hashes']['ID0']==before['ID0'],'ID0 changed'
 assert disk.read_bytes()[:16].hex()==fixture['header_hex'],'XEiJ sector-zero header changed'
 if phase=='write':written=entry['hashes']['ID1'];assert written!=before['ID1']
 else:assert written==entry['hashes']['ID1'],'Read-only remount changed disk bytes'
 results['phases'].append(entry);print(phase,'host fsck and exact-byte dumps PASS',flush=True)
results['ID0_unchanged']=True;results['read_only_restart_ID1_unchanged']=True
(root/'build/ext2-validation.json').write_text(json.dumps(results,indent=2)+'\n')
print('PASS ext2: seed read, file writes, sync/umount, process restart, guest hashes, host exact bytes/fsck, ID0 unchanged',flush=True)
