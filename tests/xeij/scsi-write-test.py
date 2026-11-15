#!/usr/bin/env python3
"""Two independent XEiJ processes, media boot, raw writes and persistence.

Only the assigned worktree, fixed TCP port and explicitly named test images are
used. No signal/kill fallback: shutdown requests official prgTini and waits.
"""
import hashlib,json,os,pathlib,socket,subprocess,time
root=pathlib.Path(__file__).resolve().parents[2]
os.chdir(root)
run=root/'build/xeij';run.mkdir(parents=True,exist_ok=True)
port=int(os.environ['PRO68K_SERIAL_PORT'])
boot=root/'artifacts/pro68k-scsi0.hds';disk=root/'artifacts/scsi-write-id1.hds'
original=root/'artifacts/scsi-write-original.hds'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def wait_for(test,seconds,what):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  if test():return
  time.sleep(.1)
 raise TimeoutError(what)
def agent(text):
 p=run/'agent.cmd';wait_for(lambda:not p.exists(),10,'agent busy')
 q=p.with_suffix('.tmp');q.write_text(text+'\n');q.replace(p)
 wait_for(lambda:not p.exists(),10,'agent did not consume request')
def command(text):
 p=run/'console.log';offset=p.stat().st_size
 q=run/'serial.tmp';q.write_text('send '+text+'\n');q.replace(run/'serial.cmd')
 wait_for(lambda:p.read_bytes()[offset:].endswith(b'/ # ') or p.read_bytes().endswith(b'!'),120,'shell command timeout: '+text)
 output=p.read_bytes()[offset:]
 if output.endswith(b'!'):raise RuntimeError('68000 exception')
 return output
before={'ID0':sha(boot),'ID1':sha(disk)}
assert disk.read_bytes()==original.read_bytes(),'write test requires its unused original disk'
results={'before':before,'cpu':'MC68000','MHz':24,'RAM_MiB':12,'port':port,'phases':[]}
for phase in ['write','check']:
 for name in ['agent.cmd','serial.cmd','console.log']:(run/name).unlink(missing_ok=True)
 emulog=root/'build'/f'scsi-{phase}-emulator.log'
 with emulog.open('wb') as elog,(root/'build'/f'scsi-{phase}-capture.log').open('wb') as clog:
  emu=subprocess.Popen(['scripts/run-xeij.sh','-onatstartup=off','-boot=sc0','-fd0=none','-fd1=none','-hf0=none',f'-sc0={boot}',f'-sc1={disk}'],stdout=elog,stderr=subprocess.STDOUT)
  cap=None
  try:
   # Probe only the dedicated listener before connecting the real capture.
   def listening():
    try:
     with socket.create_connection(('127.0.0.1',port),.2):return True
    except OSError:return False
   wait_for(listening,30,'dedicated serial listener')
   cap=subprocess.Popen(['python3','tests/xeij/serial-capture.py',str(port),str(run)],stdout=clog,stderr=subprocess.STDOUT)
   wait_for(lambda:(run/'console.log').exists(),10,'capture ready')
   agent('power')
   def booted():
    b=(run/'console.log').read_bytes()
    if b.endswith(b'!'):raise RuntimeError('exception during boot')
    return b'pro68k: starting tty1-tty3 and ttyX0 shells' in b and b'/ # ' in b
   wait_for(booted,300,'media boot')
   print(phase,'Linux shell ready',flush=True)
   ro=command('cat /sys/class/block/sda/ro; cat /sys/class/block/sdb/ro')
   assert b'\r\n1\r\n0\r\n' in ro,ro
   applets=command('busybox --list')
   (root/'build'/f'scsi-{phase}-applets.log').write_bytes(applets)
   names=set(applets.replace(b'\r',b'').splitlines())
   assert b'mount' in names and b'umount' in names and b'sync' not in names
   out=command(f'/sbin/scsi-write-test {phase}; echo TEST_RC:$?')
   (root/'build'/f'scsi-{phase}-test.log').write_bytes(out)
   marker=b'SCSI_WRITE_PASS' if phase=='write' else b'SCSI_PERSIST_PASS'
   assert marker in out and b'TEST_RC:0' in out,out
   if phase=='check':
    screen=command('/sbin/scsi-write-test check > /dev/tty1; echo SCREEN_RC:$?')
    assert b'SCREEN_RC:0' in screen,screen
    agent(f'shot {root}/build/scsi-write-persist.png')
    wait_for(lambda:(root/'build/scsi-write-persist.png').exists(),10,'framebuffer shot')
   results['phases'].append({'phase':phase,'marker':marker.decode(),'success':True})
   print(phase,'PASS',flush=True)
  finally:
   if emu.poll() is None:
    agent('quit')
    emu.wait(timeout=20) # Never kill on timeout: let the owner diagnose.
   if cap is not None:cap.wait(timeout=20)
   (root/'build'/f'scsi-{phase}-serial.log').write_bytes((run/'console.log').read_bytes())
   assert emu.returncode==0 and (cap is None or cap.returncode==0)
  results['phases'][-1]['emulator_exit']=emu.returncode
  results['phases'][-1]['capture_exit']=cap.returncode
 after={'ID0':sha(boot),'ID1':sha(disk)}
 assert after['ID0']==before['ID0'],'ID0 changed'
 if phase=='write':written=after['ID1']
 else:assert after['ID1']==written,'read/rejection tests changed the disk after restart'
 results['phases'][-1]['hashes']=after
# Independently compare host bytes and prove only the 19 designated sectors changed.
a=original.read_bytes();b=disk.read_bytes();expected=set();checks=[]
for lba,blocks in [(17,1),(1021,8),(16383,1),(41,1),(57,8)]:
 value=bytearray((((lba+i//512)*37)^((i%512)*13)^(i>>8)^0xa5)&255 for i in range(blocks*512))
 for i in range(blocks):value[i*512:i*512+4]=(lba+i).to_bytes(4,'big')
 assert b[lba*512:(lba+blocks)*512]==value,(lba,blocks)
 expected.update(range(lba,lba+blocks))
 checks.append({'lba':lba,'blocks':blocks,'sha256':hashlib.sha256(value).hexdigest()})
changed={i for i in range(len(a)//512) if a[i*512:(i+1)*512]!=b[i*512:(i+1)*512]}
assert changed==expected,changed^expected
results['changed_sectors']=sorted(changed);results['host_pattern_matches']=checks
results['ID0_unchanged']=True;results['after_restart_ID1_unchanged']=True
(root/'build/scsi-write-validation.json').write_text(json.dumps(results,indent=2)+'\n')
print('PASS: two media boots, 19 persisted sectors, raw protection/sense, ID0 unchanged, graceful exits',flush=True)
