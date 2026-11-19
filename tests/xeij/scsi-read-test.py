#!/usr/bin/env python3
"""Read known sectors through Linux /dev/sd*, compare bytes, reject a write.

Requires the dedicated emulator and serial terminal already connected. It does
not inject block data into Linux or use Human68k after kernel handover.
"""
import pathlib,subprocess,time,json,re,hashlib,sys
root=pathlib.Path(__file__).resolve().parents[2]
log=root/'build/xeij/console.log'
end=time.monotonic()+240
while '--already-booted' not in sys.argv and time.monotonic()<end:
 data=log.read_bytes();tail=data[data.rfind(b'X68000: MC68000'):]
 if b'pro68k: starting tty1-tty3 and ttyX0 shells' in tail and b'/ # ' in tail:break
 if tail.endswith(b'!'):raise SystemExit('fatal exception during SCSI boot')
 time.sleep(.2)
else:
 if '--already-booted' not in sys.argv:raise SystemExit('SCSI shell boot timeout')
results={'route':'SCSI ID0 / Human68k / LOADLINU.X boot; Linux MB89352 PIO for data; no RAM injection','cpu':'MC68000','MHz':24,'RAM_MiB':12,'serial_baud':78125,'read_only':True,'sectors':[]}
images={dev:root/'artifacts'/name for dev,name in [('sda','pro68k-scsi0.hds'),('sdb','scsi-read-fixture.hds')]}
before={dev:hashlib.sha256(p.read_bytes()).hexdigest() for dev,p in images.items()}
seq=0
def command(s):
 global seq
 r=subprocess.run(['python3',str(root/'tests/xeij/send-command.py'),s],capture_output=True)
 seq+=1;(root/'build'/f'scsi-command-{seq:02}.log').write_bytes(r.stdout+r.stderr)
 if r.returncode:raise RuntimeError(s+'\n'+(r.stdout+r.stderr).decode(errors='replace'))
 return r.stdout
partitions=command('cat /proc/partitions')
assert re.search(rb'8\s+0\s+8224\s+sda',partitions),partitions
assert re.search(rb'8\s+16\s+8192\s+sdb',partitions),partitions
for dev,size in [('sda',16448),('sdb',16384)]:
 data=command(f'cat /sys/class/block/{dev}/size; cat /sys/class/block/{dev}/ro')
 assert re.search(rb'\r?\n'+str(size).encode()+rb'\r?\n1\r?\n',data),data
for dev,lba in [('sda',0)]+[('sdb',n) for n in [0,1,17,1023,8191,16383]]:
 command(f'dd if=/dev/{dev} of=/tmp/scsi-read.bin bs=512 skip={lba} count=1')
 output=command('hexdump -v -e \'1/1 "%02x"\' /tmp/scsi-read.bin; echo')
 match=re.search(rb'(?<![0-9a-f])[0-9a-f]{1024}(?![0-9a-f])',output)
 assert match,output
 actual=bytes.fromhex(match[0].decode())
 with images[dev].open('rb') as f:f.seek(lba*512);expected=f.read(512)
 assert actual==expected,(dev,lba,actual[:32].hex(),expected[:32].hex())
 results['sectors'].append({'device':dev,'lba':lba,'sha256':hashlib.sha256(actual).hexdigest(),'match':True})
 print('PASS read',dev,lba,flush=True)
write=command('dd if=/dev/zero of=/dev/sdb bs=512 count=1; echo WRITE_RC:$?')
assert re.search(rb'WRITE_RC:[1-9][0-9]*',write),write
results['block_write_rejected']=True
results['images_before']=before
results['images_after']={dev:hashlib.sha256(p.read_bytes()).hexdigest() for dev,p in images.items()}
assert results['images_after']==before,'SCSI test changed a backing image'
(root/'build/scsi-read-test.json').write_text(json.dumps(results,indent=2)+'\n')
print('PASS: ID0/ID1 capacity, read-only policy, seven known sectors, write rejection, unchanged images')
