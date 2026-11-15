#!/usr/bin/env python3
"""Exercise output refusal on a temporary copy; never access actual media.

External mkfs/fsck/dpkg tools are mocked for race tests, solely to reach the
real exclusive opens. This is an output-protection test, not filesystem QA.
"""
import contextlib,hashlib,io,json,pathlib,runpy,shutil,subprocess,tempfile
from unittest.mock import patch
root=pathlib.Path(__file__).resolve().parents[2]
outputs=['pro68k-ext2-id1.hds','pro68k-ext2-original.hds','ext2-fixture.json']
media=[root/'artifacts'/n for n in outputs+['pro68k-scsi0.hds']]
before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in media}
results=[]
marker=b'EXISTING OUTPUT MUST STAY UNCHANGED\n'
for output in outputs:
 for kind in ['file','symlink','dangling']:
  with tempfile.TemporaryDirectory(prefix='pro68k-fixture-guard-') as d:
   temp=pathlib.Path(d).resolve();(temp/'scripts').mkdir();(temp/'artifacts').mkdir();(temp/'build').mkdir()
   script=temp/'scripts/make-ext2-fixture.py';shutil.copyfile(root/'scripts/make-ext2-fixture.py',script)
   target=temp/'artifacts'/output;external=temp/'outside'
   if kind=='file':target.write_bytes(marker)
   else:
    if kind=='symlink':external.write_bytes(marker)
    target.symlink_to(external)
   try:
    with contextlib.redirect_stdout(io.StringIO()):runpy.run_path(str(script),run_name='__main__')
   except SystemExit as e:assert 'Refusing to replace' in str(e)
   else:raise AssertionError((output,kind,'did not reject'))
   assert not (temp/'build/ext2-seed').exists(),'refusal must precede any generation'
   if kind=='file':assert target.read_bytes()==marker
   else:
    assert target.is_symlink()
    if kind=='symlink':assert external.read_bytes()==marker
    else:assert not external.exists()
   results.append({'output':output,'preexisting':kind,'refused':True,'unchanged':True})
for output in outputs:
 with tempfile.TemporaryDirectory(prefix='pro68k-fixture-race-') as d:
  temp=pathlib.Path(d).resolve();(temp/'scripts').mkdir();(temp/'artifacts').mkdir();(temp/'build').mkdir()
  script=temp/'scripts/make-ext2-fixture.py';shutil.copyfile(root/'scripts/make-ext2-fixture.py',script)
  target=temp/'artifacts'/output;real_open=pathlib.Path.open;appeared=False
  def racing_open(self,mode='r',*args,**kwargs):
   global appeared
   if self==target and mode in ('x','xb') and not appeared:
    appeared=True
    with real_open(self,'wb') as f:f.write(marker)
   return real_open(self,mode,*args,**kwargs)
  def fake_run(cmd,**kwargs):
   if cmd[0]=='mke2fs':
    with real_open(pathlib.Path(cmd[-1]),'r+b') as f:f.seek(1080);f.write(b'\x53\xef')
   return subprocess.CompletedProcess(cmd,0,stdout=b'',stderr=b'')
  try:
   with patch.object(pathlib.Path,'open',racing_open),patch('subprocess.run',fake_run),patch('subprocess.check_output',return_value='e2fsprogs mocked'),contextlib.redirect_stdout(io.StringIO()):
    runpy.run_path(str(script),run_name='__main__')
  except FileExistsError:pass
  else:raise AssertionError((output,'race did not reject'))
  assert appeared and target.read_bytes()==marker
  results.append({'output':output,'appeared_after_precheck':True,'exclusive_create_refused':True,'unchanged':True})
after={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in media};assert before==after
record={'scope':'temporary copies; external tools mocked in race cases; output protection only, not mkfs/fsck or emulator integration','cases':results,'actual_validated_media_before':before,'actual_validated_media_after':after,'actual_validated_media_unchanged':True}
print(json.dumps(record,indent=2))
