#!/usr/bin/env python3
"""Create a NEW XEiJ whole-disk ext2 root, populated from an owned seed copy."""
from pathlib import Path
import argparse,hashlib,json,subprocess,struct,os
r=Path(__file__).resolve().parents[2];os.chdir(r)
p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--size-mib',type=int,default=128);p.add_argument('--payload-state',default='unconfigured authenticated Debian GNUtools seed');a=p.parse_args()
for target in [a.output,a.output.with_suffix('.json')]:
 if target.exists() or target.is_symlink():p.error('output exists: '+str(target))
if not a.source.is_dir() or not 64<=a.size_mib<=512:p.error('source directory and size64..512MiB required')
root=a.source.resolve();dest=(root/'usr/sbin').resolve()
if not dest.is_relative_to(root) or not dest.is_dir():p.error('usr/sbin must resolve inside the owned root seed')
init=dest/'pro68k-init'
if init.is_symlink():p.error('refusing a symlink at init destination')
init.write_bytes((r/'tests/xeij/mmu/disk-root-init').read_bytes());init.chmod(0o755)
size=a.size_mib*1024*1024;a.output.parent.mkdir(parents=True,exist_ok=True)
with a.output.open('xb') as f:f.truncate(size)
subprocess.run(['mke2fs','-q','-t','ext2','-F','-b','1024','-d',str(root),str(a.output)],check=True)
with a.output.open('r+b') as f:f.write(b'X68SCSI1'+struct.pack('>HI',512,size//512)+bytes([1,0]))
result={'payload_state':a.payload_state,'bytes':size,'filesystem':'whole-disk ext2, no partitions','init':'/sbin/pro68k-init','init_sha256':hashlib.sha256(init.read_bytes()).hexdigest(),'sha256':hashlib.sha256(a.output.read_bytes()).hexdigest()}
with a.output.with_suffix('.json').open('x') as f:f.write(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
