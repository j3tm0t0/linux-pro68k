"""Owned VM control and cleanup which remain usable after guest panic."""
from pathlib import Path
import json,time

def write_control(path,text,timeout=15):
 deadline=time.monotonic()+timeout
 while path.exists():
  if time.monotonic()>deadline:raise TimeoutError('cleanup command file not consumed: '+str(path))
  time.sleep(.1)
 temp=path.with_suffix('.tmp');temp.write_text(text+'\n');temp.replace(path)

def close_owned(cap,emu,command,emulator_log,capture_log,out,read_serial):
 errors=[]
 try:
  try:
   if cap:
    command('serial.cmd','close',cleanup=True);cap.wait(timeout=20)
    if cap.returncode!=0:raise RuntimeError('capture exit '+str(cap.returncode))
  except BaseException as e:errors.append(repr(e))
 finally:
  try:
   if emu:
    command('agent.cmd','quit',cleanup=True);emu.wait(timeout=20)
    if emu.returncode!=0:raise RuntimeError('emulator exit '+str(emu.returncode))
  except BaseException as e:errors.append(repr(e))
  finally:
   try:emulator_log.close()
   finally:
    try:capture_log.close()
    finally:
     (out/'serial.log').write_bytes(read_serial())
     with (out/'lifecycle.json').open('x') as f:json.dump({'emulator_exit':None if emu is None else emu.returncode,'capture_exit':None if cap is None else cap.returncode,'cleanup_errors':errors,'shutdown':'official close/quit, no signal fallback'},f,indent=2);f.write('\n')
 return errors
