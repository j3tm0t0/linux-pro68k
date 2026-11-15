#!/usr/bin/env python3
"""Run the real builder on temporary outputs; no VM or real disk mutations."""
from pathlib import Path
import hashlib,json,shutil,subprocess,sys,tempfile
r=Path(__file__).resolve().parents[3]
names=['storage-id0.hds','storage-id1.hds','storage-disks-initial.json']
real={name:hashlib.sha256((r/'artifacts'/name).read_bytes()).hexdigest() for name in names}
results=[]
for kind in ['existing-file','existing-link','dangling-link','racing-file','racing-link']:
 for name in names:
  with tempfile.TemporaryDirectory(prefix='storage-builder-',dir=r/'build') as tmp:
   base=Path(tmp);(base/'scripts/mmu').mkdir(parents=True);out=base/'artifacts';out.mkdir()
   script=base/'scripts/mmu/make-storage-disks.py';shutil.copyfile(r/'scripts/mmu/make-storage-disks.py',script)
   # Formatting is irrelevant to output-creation protection; never invoke Docker.
   helper=base/'scripts/docker-exec.sh';helper.write_text('#!/bin/sh\nexit 0\n');helper.chmod(0o755)
   sentinel=base/'sentinel';sentinel.write_bytes(b'protected sentinel\n');target=out/name
   if kind=='existing-file':target.write_bytes(b'protected output\n')
   elif kind=='existing-link':target.symlink_to(sentinel)
   elif kind=='dangling-link':target.symlink_to(base/'missing')
   if kind.startswith('racing-'):
    # Inject another actor immediately before the real exclusive open, after
    # preflight. The original Path.open still enforces x/xb atomically.
    code='''import pathlib,runpy,sys
script,target,sentinel,kind=sys.argv[1:];original=pathlib.Path.open
fired=False
def race(self,mode='r',*a,**kw):
 global fired
 if str(self)==target and mode in ('x','xb') and not fired:
  fired=True
  if kind=='racing-link':self.symlink_to(sentinel)
  else:
   with original(self,'wb') as f:f.write(b'protected output\\n')
 return original(self,mode,*a,**kw)
pathlib.Path.open=race
runpy.run_path(script,run_name='__main__')
'''
    cmd=[sys.executable,'-c',code,str(script),str(target),str(sentinel),kind]
   else:cmd=[sys.executable,str(script)]
   p=subprocess.run(cmd,capture_output=True,text=True)
   assert p.returncode!=0,(kind,name,p.stdout,p.stderr)
   assert sentinel.read_bytes()==b'protected sentinel\n'
   if kind in ['existing-file','racing-file']:assert target.read_bytes()==b'protected output\n'
   elif kind!='dangling-link':assert target.is_symlink() and target.resolve()==sentinel
   else:assert target.is_symlink() and not target.exists()
   if kind.startswith('existing') or kind=='dangling-link':
    assert all(not (out/n).exists() and not (out/n).is_symlink() for n in names if n!=name)
    assert 'refusing existing output' in p.stderr
   else:assert 'FileExistsError' in p.stderr
   results.append({'case':kind,'target':name,'exit':p.returncode,'protected':True})
assert real=={name:hashlib.sha256((r/'artifacts'/name).read_bytes()).hexdigest() for name in names}
result={'tests':results,'method':'isolated real builder; formatting helper is a no-op; deterministic competing creation immediately before real exclusive open','verified_artifact_sha256_before_after':real,'VM_retest':False}
(r/'docs/mmu-storage/builder-protection.json').write_text(json.dumps(result,indent=2)+'\n')
print('PASS 15 existing/file/link/racing output cases; verified disks/manifest SHA256 unchanged')
