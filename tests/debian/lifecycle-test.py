#!/usr/bin/env python3
"""Fault injection uses fake owned processes; no emulator is opened."""
from pathlib import Path
import json,subprocess,tempfile,threading,time
from vm_lifecycle import write_control,close_owned
class Process:
 def __init__(self,timeout=False):self.timeout=timeout;self.returncode=None;self.waited=False
 def wait(self,timeout):
  self.waited=True
  if self.timeout:raise subprocess.TimeoutExpired('fake-owned',timeout)
  self.returncode=0
with tempfile.TemporaryDirectory() as d:
 base=Path(d);pending=base/'control.cmd';pending.write_text('old')
 t=threading.Thread(target=lambda:(time.sleep(.05),pending.unlink()));t.start();write_control(pending,'quit',1);t.join();assert pending.read_text()=='quit\n'
 print('PASS cleanup slot waits for pending command without reading guest panic log')
 for failure in ['none','capture-wait','emulator-wait','close-command','quit-command']:
  out=base/failure;out.mkdir();elog=(out/'emulator.log').open('x');clog=(out/'capture.log').open('x');cap=Process(failure=='capture-wait');emu=Process(failure=='emulator-wait');commands=[]
  def command(name,text,cleanup=False):
   assert cleanup;commands.append((name,text))
   if (failure=='close-command' and text=='close') or (failure=='quit-command' and text=='quit'):raise RuntimeError('injected control failure')
  errors=close_owned(cap,emu,command,elog,clog,out,lambda:b'actual captured bytes\r\n')
  assert ('agent.cmd','quit') in commands
  assert elog.closed and clog.closed and (out/'serial.log').read_bytes()==b'actual captured bytes\r\n'
  assert bool(errors)==(failure!='none')
  assert len(json.loads((out/'lifecycle.json').read_text())['cleanup_errors'])==len(errors)
  print('PASS always attempted quit and saved raw/fds: '+failure)
