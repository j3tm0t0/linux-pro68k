#!/usr/bin/env python3
"""Build local Human68k boot media from a user's existing system floppy."""
import argparse,pathlib,subprocess,shutil,re,hashlib,json
p=argparse.ArgumentParser();p.add_argument('--human',type=pathlib.Path,required=True);p.add_argument('--rb-cli',required=True);p.add_argument('--hdd-template',type=pathlib.Path);p.add_argument('--hdd-only',action='store_true');a=p.parse_args()
root=pathlib.Path(__file__).resolve().parents[1];out=root/'artifacts';work=root/'build/media';work.mkdir(parents=True,exist_ok=True)
def rb(*args):
 r=subprocess.run([a.rb_cli,*map(str,args)],text=True,capture_output=True)
 if r.returncode:raise RuntimeError(' '.join(map(str,args))+'\n'+r.stderr)
 return r.stdout
def put(img,src,dst):rb('put',img,src,dst)
def fix_extended_names(img):
 # Human68k's extension-name field is NUL-filled, rather than space-filled.
 b=bytearray(img.read_bytes())
 # rb-cli locates root entries itself. Only patch directory entries whose
 # complete 8.3 names belong to our generated files, never file contents.
 for name in [b'AUTOEXECBAT',b'CONFIG  SYS',b'LOADLINUX  ',b'LINUX   001',b'LINUX   002',b'LINUX   BIN']:
  for i in range(0,len(b)-32,32):
   if b[i:i+11]==name and b[i+12:i+22]==b' '*10:b[i+12:i+22]=b'\0'*10
 img.write_bytes(b)
base=work/'minimal.xdf';shutil.copyfile(a.human,base)
for line in rb('ls',base,'/').splitlines():
 m=re.match(r'^(DIR|FILE)\s+\d+\s+(.+?)\s*$',line)
 if m and m[2].upper() not in ('HUMAN.SYS','COMMAND.X'):rb('rm','-r',base,'/'+m[2])
# No resident drivers: console and disk I/O use the ROM/OS until handover.
(work/'CONFIG.SYS').write_bytes(b'FILES=10\r\nBUFFERS=4\r\nSHELL=COMMAND.X /P\r\n\x1a')
put(base,work/'CONFIG.SYS','/CONFIG.SYS')
image=(out/'linux.bin').read_bytes()
media=[]
if not a.hdd_only:
 fd0=out/'pro68k-boot.xdf';fd1=out/'pro68k-data.xdf'
 # FD 0 holds Human68k, the loader, AUTOEXEC.BAT and the first part; a
 # 1,155,000-byte part was the largest that fit in a test. FD 1 is only read
 # by the loader, so it carries no system files and takes up to 1,250,000.
 # Check the size before any output image is written.
 split=1_140_000
 if len(image)<=split:raise RuntimeError('Adjust split: expected a two-part image')
 if len(image)-split>1_250_000:raise RuntimeError(f'linux.bin is {len(image)} bytes; two 1.2 MB floppies hold about {split+1_250_000}. Build the FD kernel with PRO68K_STORAGE_PROFILE=baseline (no ext2/vi), or pass --hdd-only')
 shutil.copyfile(base,fd0);shutil.copyfile(base,fd1)
 for f in ('HUMAN.SYS','COMMAND.X','CONFIG.SYS'):rb('rm',fd1,'/'+f)
 parts=[work/'LINUX.001',work/'LINUX.002'];parts[0].write_bytes(image[:split]);parts[1].write_bytes(image[split:])
 put(fd0,out/'LOADLINU.X','/LOADLINU.X');put(fd0,parts[0],'/LINUX.001');put(fd1,parts[1],'/LINUX.002')
 (work/'AUTOEXEC.BAT').write_bytes(b'ECHO OFF\r\nLOADLINU A:LINUX.001 B:LINUX.002\r\n\x1a');put(fd0,work/'AUTOEXEC.BAT','/AUTOEXEC.BAT')
 for img in (fd0,fd1):fix_extended_names(img);rb('fsck',img)
 media += [fd0,fd1]
hd=out/'pro68k-scsi0.hds'
if a.hdd_template:
 shutil.copyfile(a.hdd_template,hd)
 # XEiJ's formatter creates a bootable 512-byte-sector disk with Human68k.
 # Retain its boot sector, use the user's config and command interpreter.
 for name in ('HUMAN.SYS','COMMAND.X'):
  src=work/name;rb('get','--force',base,'/'+name,src);rb('rm',hd,'/'+name);put(hd,src,'/'+name)
 put(hd,work/'CONFIG.SYS','/CONFIG.SYS')
else:
 raise SystemExit('FD images complete. For SCSI, provide --hdd-template with a bootable 512-byte-sector XEiJ HDS.')
put(hd,out/'LOADLINU.X','/LOADLINU.X');put(hd,out/'linux.bin','/LINUX.BIN')
(work/'AUTOEXEC.BAT').write_bytes(b'ECHO OFF\r\nLOADLINU LINUX.BIN\r\n\x1a');put(hd,work/'AUTOEXEC.BAT','/AUTOEXEC.BAT');fix_extended_names(hd);rb('fsck',hd)
manifest={img.name:{'bytes':img.stat().st_size,'sha256':hashlib.sha256(img.read_bytes()).hexdigest()} for img in media+[hd]}
manifest['linux.bin']={'bytes':len(image),'sha256':hashlib.sha256(image).hexdigest()}
(out/'media-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest,indent=2))
