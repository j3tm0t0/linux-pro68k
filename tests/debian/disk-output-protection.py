#!/usr/bin/env python3
"""Isolated copy: all fixture outputs refuse existing files and symlinks."""
from pathlib import Path
import json,subprocess,tempfile
r=Path(__file__).resolve().parents[2];source=(r/'scripts/debian/make-disk-fixture.py').read_text();rows=[]
names=['root','debian-disk-id0.hds','debian-disk-id1-original.hds','debian-disk-id1.hds','debian-disks-initial.json']
with tempfile.TemporaryDirectory(prefix='debian-disk-output-guard-') as directory:
 base=Path(directory)
 for name in names:
  for kind in ['file','link','dangling']:
   case=base/(name+'-'+kind);case.mkdir();(case/'artifacts').mkdir();root=case/'root'
   script=case/'builder.py';script.write_text(source.replace("r=Path('/project')",'r=Path('+repr(str(case))+')').replace("root=Path('/work/debian-disk-root')",'root=Path('+repr(str(root))+')'))
   target=root if name=='root' else case/'artifacts'/name;victim=case/'victim'
   if kind=='file':target.write_bytes(b'protected sentinel')
   elif kind=='link':victim.write_bytes(b'protected sentinel');target.symlink_to(victim)
   else:target.symlink_to(victim)
   result=subprocess.run(['python3',str(script)],capture_output=True,text=True)
   assert result.returncode and 'refusing existing output '+str(target) in result.stderr,(name,kind,result)
   if kind in ['file','link']:assert target.read_bytes()==b'protected sentinel'
   if kind!='file':assert target.is_symlink()
   if kind=='dangling':assert not victim.exists()
   # No other fixture can be created before preflight has checked every path.
   assert not any((case/'artifacts'/n).exists() for n in names[1:] if n!=name)
   rows.append({'output':name,'existing_kind':kind,'refused_before_creation':True,'preserved':True})
print(json.dumps({'cases':rows,'count':len(rows),'formatting':'never reached in these negative cases; real ext2 is covered by fsck/VM'},indent=2))
