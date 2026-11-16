#!/usr/bin/env python3
"""Exclusive SHA-pinned copy into this task's artifacts; no source writes."""
from pathlib import Path
import argparse,hashlib,json,shutil
r=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--sha256',required=True);a=p.parse_args()
def sha(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
src=a.source;dst=a.output;receipt=dst.with_suffix('.source.json')
if src.is_symlink() or not src.is_file():p.error('source must be a regular file')
if dst.parent.resolve()!=(r/'artifacts').resolve():p.error('output must be directly inside owned artifacts')
for path in [dst,receipt]:
 if path.exists() or path.is_symlink():p.error('output already exists: '+str(path))
 if str(path.resolve()).casefold()==str(src.resolve()).casefold():p.error('case-folded source alias')
before=src.stat()
if sha(src)!=a.sha256:p.error('source SHA mismatch')
with src.open('rb') as inp,dst.open('xb') as out:shutil.copyfileobj(inp,out,1024*1024)
if sha(dst)!=a.sha256 or sha(src)!=a.sha256:raise RuntimeError('source/copy changed; preserve failed copy')
after=src.stat()
if (before.st_size,before.st_mtime_ns,before.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):raise RuntimeError('source metadata changed during copy')
with receipt.open('x') as f:json.dump({'source':str(src.resolve()),'source_sha256':a.sha256,'output':str(dst.resolve()),'bytes':dst.stat().st_size,'copy_sha256':sha(dst),'source_unchanged':True},f,indent=2);f.write('\n')
print('SHA-verified exclusive copy:',dst)
