#!/usr/bin/env python3
"""Exercise the actual runner cleanup functions with fakes, never launch a VM."""
import ast,hashlib,json,tempfile
from pathlib import Path

root=Path(__file__).resolve().parents[2]
tree=ast.parse((root/'tests/xeij/mmu/test-swapfile.py').read_text())
namespace={}
functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('finalize_owned_processes','request_snapshot')]
assert len(functions)==2
exec(compile(ast.Module(body=functions,type_ignores=[]),'actual-runner-functions','exec'),namespace)
finish=namespace['finalize_owned_processes'];shot=namespace['request_snapshot']

def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()

artifacts=json.loads((root/'docs/swapfile/artifacts-final.json').read_text())['files']
paths={str(p.relative_to(root)):p for p in (root/'logs/swapfile').glob('*.log')}
paths.update({'artifacts/'+name:root/'artifacts'/name for name in artifacts})
before={name:sha(path) for name,path in paths.items()}
assert all(before['artifacts/'+name]==item['sha256'] for name,item in artifacts.items())

results=[]
for fault in [None,'capture-command','capture-wait','capture-status','save','quit-command','quit-wait','quit-status','ef-close','cf-close','absent-capture']:
 events=[];raw=bytearray(b'initial\r\n');saved=[]
 def event(name):
  events.append(name)
  if fault==name:raise RuntimeError(name)
 class Process:
  def __init__(self,name):self.name=name;self.returncode=1 if fault==name+'-status' else 0
  def wait(self,timeout):
   assert timeout==15
   # The final capture bytes become available only when its wait runs.
   if self.name=='capture':raw.extend(b'last bytes\r\n')
   event(self.name+'-wait')
 class File:
  def __init__(self,name):self.name=name;self.closed=False
  def close(self):self.closed=True;event(self.name+'-close')
 def command(name,text):
  assert (name,text) in [('serial.cmd','close'),('agent.cmd','quit')]
  event('capture-command' if name=='serial.cmd' else 'quit-command')
 def save():saved.append(bytes(raw));event('save')
 ef=File('ef');cf=File('cf');error=None
 try:finish(None if fault=='absent-capture' else Process('capture'),Process('quit'),command,save,ef,cf)
 except (RuntimeError,AssertionError) as exc:error=type(exc).__name__
 assert ef.closed and cf.closed,(fault,events)
 assert 'quit-command' in events,(fault,events)
 assert bool(error)==(fault not in (None,'absent-capture')),(fault,error)
 if fault!='absent-capture':
  assert 'save' in events
  if fault!='capture-command':
   assert events.index('capture-wait')<events.index('save')
   assert saved==[b'initial\r\nlast bytes\r\n']
 else:assert not saved
 results.append({'case':fault or 'success','events':events,'expected_failure':error,'both_log_FDs_closed':True})

with tempfile.TemporaryDirectory(prefix='swap-shot-') as tmp:
 target=Path(tmp)/'serial.png'
 for produce in (False,True):
  target.write_bytes(b'stale image')
  def command(name,text):
   assert not target.exists(),'stale image must be removed before shot'
   assert (name,text)==('serial.cmd','shot '+str(target))
   if produce:target.write_bytes(b'new fake image')
  def wait(predicate,timeout):assert timeout==10;return predicate()
  error=None
  try:shot(target,command,wait)
  except AssertionError as exc:error=str(exc)
  assert bool(error)==(not produce)
  if produce:assert target.read_bytes()==b'new fake image'
  results.append({'case':'snapshot-created' if produce else 'stale-snapshot-without-new-output','expected_failure':error})

after={name:sha(path) for name,path in paths.items()}
assert before==after,'actual accepted evidence or media changed'
report={'method':'AST-extracted actual runner functions; fake processes/FDs/snapshot producer; no VM or media writes','cases':results,'all_accepted_artifact_and_raw_SHA_unchanged':True,'sha256_before_and_after':after}
(root/'docs/swapfile/runner-cleanup-tests.json').write_text(json.dumps(report,indent=2)+'\n')
print('PASS',len(results),'cleanup/snapshot cases;',len(paths),'actual artifact/raw SHA unchanged')
