#!/usr/bin/env python3
"""Run in the owned Debian container: existing outputs/symlinks stay untouched."""
from pathlib import Path
import subprocess,tempfile
r=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='minbase-output-guard-',dir='/work') as d:
 base=Path(d)
 for kind in ['directory','file','dangling-output','manifest-file','manifest-live-link','manifest-dangling-link']:
  area=base/kind;area.mkdir();out=area/'root';manifest=area/'root-manifest.json';victim=area/'victim'
  if kind=='directory':out.mkdir()
  elif kind=='file':out.write_bytes(b'root sentinel')
  elif kind=='dangling-output':out.symlink_to(victim)
  elif kind=='manifest-file':manifest.write_bytes(b'manifest sentinel')
  elif kind=='manifest-live-link':victim.write_bytes(b'victim sentinel');manifest.symlink_to(victim)
  else:manifest.symlink_to(victim)
  before={p:(p.read_bytes() if p.is_file() else None) for p in [out,manifest,victim]}
  result=subprocess.run(['python3',str(r/'scripts/debian/prepare-minbase-ram.py'),'--output',str(out)],capture_output=True,text=True)
  assert result.returncode and 'refusing to overwrite' in result.stderr,(kind,result)
  for p,value in before.items():
   if value is not None:assert p.read_bytes()==value,(kind,p)
  if 'link' in kind or kind=='dangling-output':
   link=out if kind=='dangling-output' else manifest
   assert link.is_symlink()
  if kind!='manifest-live-link':assert not victim.exists()
  print('PASS prepare refusal without overwrite: '+kind)
 for kind in ['directory','file','dangling-link']:
  out=base/('foreign-'+kind);victim=base/('foreign-victim-'+kind)
  if kind=='directory':out.mkdir()
  elif kind=='file':out.write_bytes(b'foreign sentinel')
  else:out.symlink_to(victim)
  result=subprocess.run([str(r/'scripts/debian/foreign-minbase.sh'),str(out)],capture_output=True,text=True)
  assert result.returncode==2 and 'Refusing to overwrite' in result.stderr,(kind,result)
  if kind=='file':assert out.read_bytes()==b'foreign sentinel'
  if kind=='dangling-link':assert out.is_symlink() and not victim.exists()
  print('PASS foreign refusal without overwrite: '+kind)
