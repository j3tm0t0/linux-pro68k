#!/usr/bin/env python3
"""Create a new raw SCSI disk with our IPL and Linux; never patch an existing disk."""
import argparse,hashlib,json,pathlib,struct
p=argparse.ArgumentParser()
p.add_argument('--ipl',type=pathlib.Path,required=True)
p.add_argument('--kernel',type=pathlib.Path,required=True)
p.add_argument('--output',type=pathlib.Path,required=True)
p.add_argument('--size-mib',type=int,default=8)
a=p.parse_args()
if a.output.exists() or a.output.is_symlink() or a.output.with_suffix('.json').exists() or a.output.with_suffix('.json').is_symlink():p.error('output or manifest exists; choose a new path (no in-place install)')
ipl=bytearray(a.ipl.read_bytes());kernel=a.kernel.read_bytes()
if not 64<=len(ipl)<=1024 or ipl[0]!=0x60 or ipl[2:8]!=b'PRO68K':p.error('invalid IPL')
if not 64<=len(kernel)<=0xb00000 or kernel[:2]!=b'\x46\xfc':p.error('expected MC68000 raw kernel linked at 0x100000')
sector=512;lba=64;count=(len(kernel)+sector-1)//sector
size=a.size_mib*1024*1024
if not 65536<=size<=512*1024*1024 or (lba+count)*sector>size:p.error('disk size does not fit image')
padded=kernel.ljust(count*sector,b'\0')
checksum=sum(x[0] for x in struct.iter_unpack('>I',padded))&0xffffffff
struct.pack_into('>IIII',ipl,16,lba,len(kernel),count,checksum)
image=bytearray(size);image[:8]=b'X68SCSI1'
struct.pack_into('>HIBB',image,8,sector,size//sector,1,0)
image[1024:1024+len(ipl)]=ipl
image[lba*sector:(lba+count)*sector]=padded
a.output.parent.mkdir(parents=True,exist_ok=True)
# Exclusive creation protects against a new file appearing since validation.
with a.output.open('xb') as f:f.write(image)
manifest={'format':'pro68k standalone SCSI IPL v1','sector_bytes':sector,'disk_bytes':size,'kernel_lba':lba,'kernel_bytes':len(kernel),'kernel_sectors':count,'kernel_sum32_be':f'{checksum:08x}','load_address':'0x100000','entry_address':'0x100000','sha256':hashlib.sha256(image).hexdigest(),'kernel_sha256':hashlib.sha256(kernel).hexdigest(),'ipl_sha256_unpatched':hashlib.sha256(a.ipl.read_bytes()).hexdigest(),'Human68k':False,'filesystem':None}
with a.output.with_suffix('.json').open('x') as f:f.write(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
