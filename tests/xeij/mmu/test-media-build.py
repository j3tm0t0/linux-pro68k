#!/usr/bin/env python3
"""Exercise actual builder rejection paths in the owned container; restore inputs."""
from pathlib import Path
import subprocess,hashlib,json
r=Path(__file__).resolve().parents[3]
a=r/'artifacts';mapping=a/'System-mmu-debian.map';rootfs=a/'debian-stage1.cpio.gz';disk=a/'mmu-debian-scsi0.hds'
original_map=mapping.read_bytes();original_rootfs=rootfs.read_bytes();before=hashlib.sha256(disk.read_bytes()).hexdigest();results=[]
def reject(case,token):
 p=subprocess.run([str(r/'scripts/docker-exec.sh'),'/project/scripts/mmu/build-media.sh'],capture_output=True,text=True)
 assert p.returncode!=0 and token in p.stderr,(case,p.returncode,p.stderr)
 assert hashlib.sha256(disk.read_bytes()).hexdigest()==before
 results.append({'case':case,'exit':p.returncode,'stderr':p.stderr,'media_unchanged':True})
try:
 lines=original_map.decode().splitlines()
 mapping.write_text('\n'.join('00300000 '+line.split(maxsplit=1)[1] if line.endswith(' _end') else line for line in lines)+'\n')
 reject('kernel/bootinfo overlaps reserved layout','kernel/bootinfo exceeds supported low-RAM layout')
 mapping.write_bytes(original_map)
 rootfs.write_bytes(b'')
 reject('empty external initrd','AssertionError')
 rootfs.write_bytes(original_rootfs)
 reject('existing output disk cannot be replaced','output or manifest exists')
finally:
 mapping.write_bytes(original_map);rootfs.write_bytes(original_rootfs)
assert hashlib.sha256(disk.read_bytes()).hexdigest()==before
out=r/'docs/mmu-media/build-guards.json';out.write_text(json.dumps({'media_sha256_before_after':before,'inputs_restored':True,'tests':results},indent=2)+'\n')
print('PASS actual builder: overlapping bootinfo, empty initrd, existing output; disk unchanged')
