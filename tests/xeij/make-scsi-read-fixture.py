#!/usr/bin/env python3
"""Create a new deterministic XEiJ-recognized SCSI disk; never format an input."""
import pathlib,struct,hashlib,json
root=pathlib.Path(__file__).resolve().parents[2]
out=root/'artifacts/scsi-read-fixture.hds'
if out.exists():raise SystemExit(f'refusing to replace {out}')
sectors=16384
with out.open('xb') as f:
 for lba in range(sectors):
  data=bytearray(((lba*17+(lba>>8)*29+i*13+(i>>3))&255) for i in range(512))
  data[:8]=struct.pack('>II',lba,lba^0xffffffff)
  if lba==0:data[:16]=b'X68SCSI1'+struct.pack('>HI',512,sectors)+bytes([1,0])
  f.write(data)
b=out.read_bytes()
manifest={'file':out.name,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'sector_size':512,'sectors':sectors,'checks':[]}
for lba in [0,1,17,1023,8191,16383]:
 data=b[lba*512:(lba+1)*512]
 manifest['checks'].append({'lba':lba,'sha256':hashlib.sha256(data).hexdigest(),'first_32_hex':data[:32].hex()})
(root/'artifacts/scsi-read-fixture.json').write_text(json.dumps(manifest,indent=2)+'\n')
print(json.dumps(manifest,indent=2))
