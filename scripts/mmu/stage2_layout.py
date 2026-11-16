"""Inspect the actual linked stage2 bytes, including embedded input and bootinfo."""
import struct,subprocess

def verify(elf,binary,kernel,initrd,command_line):
 symbols={}
 for line in subprocess.check_output(['m68k-linux-gnu-nm','-n',str(elf)],text=True).splitlines():
  values=line.split()
  if len(values)==3:symbols[values[2]]=int(values[0],16)
 data=binary.read_bytes();base=symbols['_start']
 def region(first,last):return data[symbols[first]-base:symbols[last]-base]
 if region('kernel_data','kernel_end')!=kernel:raise ValueError('linked stage2 does not contain the complete matching kernel input')
 if region('initrd_data','initrd_end')!=initrd:raise ValueError('linked stage2 does not contain the complete matching initrd input')
 if not 0<symbols['relocated_end']-base<0x10000:raise ValueError('invalid relocation code length')
 records=[];raw=region('bootinfo','bootinfo_end');pos=0
 while pos<len(raw):
  tag,length=struct.unpack_from('>HH',raw,pos)
  if length<4 or length%4 or pos+length>len(raw):raise ValueError('invalid bootinfo record')
  records.append((tag,raw[pos+4:pos+length]));pos+=length
 if not records or records[-1]!=(0,b'') or pos!=len(raw):raise ValueError('missing final bootinfo record')
 ramdisks=[v for t,v in records if t==6]
 if initrd:
  if ramdisks!=[struct.pack('>II',0x14000000,len(initrd))]:raise ValueError('wrong BI_RAMDISK')
 elif ramdisks:raise ValueError('BI_RAMDISK must be absent without initrd')
 commands=[v.split(b'\0',1)[0] for t,v in records if t==7]
 if commands!=[command_line.encode('ascii')]:raise ValueError('bootinfo command line differs')
 return {'linked_kernel_bytes':len(kernel),'linked_initrd_bytes':len(initrd),'bootinfo_tags':[t for t,v in records],'BI_RAMDISK':bool(ramdisks),'relocation_code_bytes':symbols['relocated_end']-base}
