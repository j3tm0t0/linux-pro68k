#!/usr/bin/env python3
"""Create new owned ID0 and whole-disk ext2 ID1 fixtures; exclusive outputs."""
from pathlib import Path
import struct,subprocess,hashlib,json
r=Path(__file__).resolve().parents[2];out=r/'artifacts';out.mkdir(exist_ok=True);disks=[]
outputs=[out/name for name in ['storage-id0.hds','storage-id1.hds','storage-disks-initial.json']]
for path in outputs:
 if path.exists() or path.is_symlink():raise SystemExit(f'refusing existing output {path}')
for name,size in [('storage-id0.hds',1024*1024),('storage-id1.hds',32*1024*1024)]:
 p=out/name
 with p.open('xb') as f:f.truncate(size)
 if 'id1' in name:subprocess.run([str(r/'scripts/docker-exec.sh'),'mke2fs','-q','-t','ext2','-F','-b','1024','/project/artifacts/'+name],check=True)
 with p.open('r+b') as f:f.write(b'X68SCSI1'+struct.pack('>HI',512,size//512)+bytes([1,0]))
 disks.append({'name':name,'bytes':size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
with (out/'storage-disks-initial.json').open('x') as f:f.write(json.dumps(disks,indent=2)+'\n')
