#!/usr/bin/env python3
"""Actual copy-helper preflight/exclusive-open tests on temporary small files."""
from pathlib import Path
import tempfile,shutil,hashlib,subprocess,sys,json
r=Path(__file__).resolve().parents[2];results=[]
for label in ['file-data','file-receipt','link-data','link-receipt','dangling-data','dangling-receipt','wrong-sha','outside','source-link','case-alias','race-file-data','race-link-data','race-file-receipt','race-link-receipt']:
 with tempfile.TemporaryDirectory(prefix='swap-copy-',dir=r/'build') as tmp:
  base=Path(tmp);(base/'scripts/mmu').mkdir(parents=True);(base/'artifacts').mkdir();script=base/'scripts/mmu/copy-swap-seed.py';shutil.copyfile(r/'scripts/mmu/copy-swap-seed.py',script)
  source=base/'seed';source.write_bytes(b'known source payload\n');expected=hashlib.sha256(source.read_bytes()).hexdigest();dest=base/'artifacts/copy.hds';receipt=dest.with_suffix('.source.json');sentinel=base/'sentinel';sentinel.write_bytes(b'protected\n')
  target=receipt if label.endswith('receipt') else dest
  if label.startswith('file-'):target.write_bytes(b'protected\n')
  elif label.startswith('link-'):target.symlink_to(sentinel)
  elif label.startswith('dangling-'):target.symlink_to(base/'missing')
  elif label=='wrong-sha':expected='0'*64
  elif label=='outside':dest=base/'outside.hds'
  elif label=='source-link':link=base/'seed-link';link.symlink_to(source);source=link
  elif label=='case-alias':source=base/'artifacts/Case.hds';source.write_bytes(b'known source payload\n');dest=base/'artifacts/case.hds'
  args=['--source',str(source),'--output',str(dest),'--sha256',expected]
  if label.startswith('race-'):
   code='''import pathlib,runpy,sys
script,target,sentinel,kind,*args=sys.argv[1:];original=pathlib.Path.open;done=False
def race(self,mode='r',*a,**kw):
 global done
 if str(self)==target and mode in ('x','xb') and not done:
  done=True
  if kind=='link':self.symlink_to(sentinel)
  else:
   with original(self,'wb') as f:f.write(b'protected\\n')
 return original(self,mode,*a,**kw)
pathlib.Path.open=race;sys.argv=[script,*args];runpy.run_path(script,run_name='__main__')
'''
   cmd=[sys.executable,'-c',code,str(script),str(target),str(sentinel),'link' if '-link-' in label else 'file',*args]
  else:cmd=[sys.executable,str(script),*args]
  p=subprocess.run(cmd,capture_output=True,text=True);assert p.returncode!=0,(label,p.stdout,p.stderr)
  assert source.read_bytes()==b'known source payload\n' and sentinel.read_bytes()==b'protected\n'
  if label.startswith(('file-','race-file-')):assert target.read_bytes()==b'protected\n'
  if label.startswith(('link-','dangling-','race-link-')):assert target.is_symlink()
  results.append({'case':label,'rejected':True,'source_and_sentinel_unchanged':True,'exit':p.returncode})
(r/'docs/swapfile/copy-guards.json').write_text(json.dumps({'tests':results,'method':'real helper on temporary small files; racing file/link creation injected immediately before real exclusive open'},indent=2)+'\n')
print('PASS',len(results),'copy guard cases')
