#!/usr/bin/env python3
"""Create an unused whole-disk ext2 image inside the assigned build container.

No host mount/partition edits. Refuse existing output and keep a pristine copy.
X68SCSI1 is visible LBA0 data in ext2's unused first 1024-byte boot area.
"""
import hashlib,json,pathlib,struct,subprocess
root=pathlib.Path(__file__).resolve().parents[1]
out=root/'artifacts/pro68k-ext2-id1.hds'
original=root/'artifacts/pro68k-ext2-original.hds'
manifest_path=root/'artifacts/ext2-fixture.json'
seed=root/'build/ext2-seed'
if any(p.exists() or p.is_symlink() for p in (out,original,manifest_path)):
 raise SystemExit('Refusing to replace a fixture output')
seed.mkdir(parents=True,exist_ok=True)
payload=bytes(((i*29)^(i>>7)^(i>>13)^0x68)&255 for i in range(65536))
(seed/'seed.bin').write_bytes(payload)
text=b'Host seed on a new whole-disk ext2 SCSI ID1.\n'
(seed/'seed.txt').write_bytes(text)
size=8*1024*1024
with out.open('xb') as f:f.truncate(size)
cmd=['mke2fs','-F','-t','ext2','-b','1024','-I','256','-m','0','-O','none,filetype,sparse_super,large_file','-E','lazy_itable_init=0','-U','68000000-0000-4000-8000-000000000029','-L','pro68k-data','-d',str(seed),str(out)]
r=subprocess.run(cmd,capture_output=True,check=True)
(root/'build/ext2-mke2fs.log').write_bytes(r.stdout+r.stderr)
before=out.read_bytes();header=b'X68SCSI1'+struct.pack('>HI',512,size//512)+bytes([1,0])
assert len(header)==16
with out.open('r+b') as f:f.write(header)
after=out.read_bytes();assert after[16:]==before[16:]
assert after[1024+56:1024+58]==b'\x53\xef'
with original.open('xb') as f:f.write(after)
for command,name in [(['e2fsck','-fn',str(out)],'fsck-before'),(['dumpe2fs','-h',str(out)],'super-before')]:
 r=subprocess.run(command,capture_output=True,check=True)
 (root/'build'/f'ext2-{name}.log').write_bytes(r.stdout+r.stderr)
expected={name:{'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()} for name,value in [('seed.bin',payload),('seed.txt',text),('linux-copy.bin',payload),('mission.txt',b'Linux wrote this after mounting ext2 on MC68000.\n')]}
manifest={'image':out.name,'bytes':size,'sha256':hashlib.sha256(after).hexdigest(),'sector_size':512,'sectors':size//512,'header_hex':header.hex(),'superblock_offset':1024,'superblock_unchanged_by_header':True,'mkfs_command':cmd,'files':expected,'features':['filetype','sparse_super','large_file'],'block_size':1024,'inode_size':256,'journal':False,'e2fsprogs':subprocess.check_output(['dpkg-query','-W','e2fsprogs'],text=True).strip()}
with manifest_path.open('x') as f:f.write(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
