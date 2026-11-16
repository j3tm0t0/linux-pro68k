#!/usr/bin/env python3
"""Owned container: exclusive new whole-disk ext2; preserve original image."""
from pathlib import Path
import hashlib,json,os,shutil,struct,subprocess
r=Path('/project');out=r/'artifacts';out.mkdir(exist_ok=True)
paths={x:out/x for x in ['debian-disk-id0.hds','debian-disk-id1-original.hds','debian-disk-id1.hds','debian-disks-initial.json']}
root=Path('/work/debian-disk-root')
for p in [root,*paths.values()]:
 if p.exists() or p.is_symlink():raise SystemExit('refusing existing output '+str(p))
root.mkdir();subprocess.run(['cp','-a','/source/minbase/.',str(root)+'/'],check=True)
for name in ['proc','sys','dev']:
 p=root/name
 if p.is_symlink():p.unlink()
 p.mkdir(exist_ok=True)
console=root/'dev/console'
if not console.exists():os.mknod(console,0o20600,os.makedev(5,1))
# Do not follow /sbin or other absolute usrmerge links on the host.
(root/'usr/sbin').mkdir(parents=True,exist_ok=True)
def digest(p):
 h=hashlib.sha256()
 with p.open('rb') as f:
  for block in iter(lambda:f.read(1024*1024),b''):h.update(block)
 return h.hexdigest()
for name,size in [('debian-disk-id0.hds',1024*1024),('debian-disk-id1-original.hds',512*1024*1024)]:
 p=paths[name]
 with p.open('xb') as f:f.truncate(size)
 if 'id1' in name:subprocess.run(['mke2fs','-q','-t','ext2','-F','-b','1024','-d',str(root),str(p)],check=True)
 with p.open('r+b') as f:f.write(b'X68SCSI1'+struct.pack('>HI',512,size//512)+bytes([1,0]))
with paths['debian-disk-id1-original.hds'].open('rb') as src,paths['debian-disk-id1.hds'].open('xb') as dst:shutil.copyfileobj(src,dst,1024*1024)
result={'format':'XEiJ512-byte header in ext2 reserved boot area, whole disk, no partitions','source':'unfiltered /source/minbase, original 80 authenticated debs unchanged','outputs':{n:{'bytes':p.stat().st_size,'sha256':digest(p)} for n,p in paths.items() if n.endswith('.hds')}}
with paths['debian-disks-initial.json'].open('x') as f:json.dump(result,f,indent=2);f.write('\n')
print(json.dumps(result,indent=2))
