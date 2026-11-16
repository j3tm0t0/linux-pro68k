#!/usr/bin/env python3
"""Prepare an authenticated foreign minbase for an actual RAM-only second stage."""
import argparse, datetime, hashlib, importlib.util, json, pathlib, shutil, subprocess, os
from debian.deb822 import Deb822

base=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('stage1',base/'prepare-rootfs.py')
stage1=importlib.util.module_from_spec(spec);spec.loader.exec_module(stage1)

def main():
 p=argparse.ArgumentParser();p.add_argument('--source',type=pathlib.Path,default=pathlib.Path('/work/minbase'));p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--work',type=pathlib.Path,default=pathlib.Path('/work/minbase-audit'));a=p.parse_args()
 manifest=a.output.parent/(a.output.name+'-manifest.json')
 for path in [a.output,manifest]:
  if path.exists() or path.is_symlink():raise ValueError('refusing to overwrite '+str(path))
 lists=a.source/'var/lib/apt/lists';inrelease=next(lists.glob('*_InRelease'));packages_file=next(lists.glob('*binary-m68k_Packages'))
 (a.work/'metadata').mkdir(parents=True,exist_ok=True);shutil.copyfile(inrelease,a.work/'metadata/InRelease')
 metadata,auth=stage1.authenticated_indexes(a.work,True)
 release=Deb822((metadata/'Release').open());rows={s[2]:(s[0],int(s[1])) for line in release['SHA256'].splitlines() if (s:=line.split())}
 expected,size=rows['main/binary-m68k/Packages']
 if packages_file.stat().st_size!=size or stage1.sha256(packages_file)!=expected:raise ValueError('debootstrap Packages differs from signed Release')
 selected={};debpaths={}
 for line in (a.source/'debootstrap/debpaths').read_text().splitlines():
  name,path=line.split(maxsplit=1);debpaths[name]=path
 controls={}
 for name,relative in debpaths.items():
  archive=a.source/relative.lstrip('/')
  control=Deb822(subprocess.check_output(['dpkg-deb','-f',archive,'Package','Version','Architecture'],text=True))
  if control['Package']!=name:raise ValueError('unexpected package control '+name)
  controls[name]=control
 raw=packages_file.read_bytes();paragraphs=[]
 for paragraph in raw.split(b'\n\n'):
  d=Deb822(paragraph.decode('utf-8'))
  if d.get('Package') in debpaths and d.get('Version')==controls[d['Package']]['Version'] and d.get('Architecture')==controls[d['Package']]['Architecture'] and d['Package'] not in selected:
   name=d['Package'];archive=a.source/debpaths[name].lstrip('/')
   if stage1.sha256(archive)!=d['SHA256'] or archive.stat().st_size!=int(d['Size']):raise ValueError('bad package '+name)
   selected[name]={k:d[k] for k in stage1.KEEP if k in d};paragraphs.append(paragraph)
 if set(selected)!=set(debpaths):raise ValueError('selection does not close over downloaded packages')
 a.output.mkdir(parents=True);subprocess.run(['cp','-a',str(a.source)+'/.',str(a.output)+'/'],check=True)
 # Keep authenticated originals outside guest. The derived index is only for
 # debootstrap's already-fixed package set; remove it after configuration.
 guest_index=a.output/'var/lib/apt/lists'/packages_file.name
 guest_index.write_bytes(b'\n\n'.join(paragraphs)+b'\n\n')
 cfg=a.output/'etc/dpkg/dpkg.cfg.d/01ram-minbase';cfg.parent.mkdir(parents=True,exist_ok=True)
 cfg.write_text('path-exclude=/usr/lib/m68k-linux-gnu/gconv/*\npath-exclude=/usr/share/locale/*\npath-exclude=/usr/share/man/*\npath-exclude=/usr/share/doc/*\npath-include=/usr/share/doc/*/copyright\n')
 removed=[]
 for relative in ['usr/share/locale','usr/share/man']:
  path=a.output/relative
  if path.exists():shutil.rmtree(path);path.mkdir();removed.append(relative)
 doc=a.output/'usr/share/doc'
 for path in list(doc.rglob('*')):
  if path.is_file() or path.is_symlink():
   if path.name!='copyright':path.unlink()
 for path in sorted(doc.rglob('*'),key=lambda x:len(x.parts),reverse=True):
  if path.is_dir() and not path.is_symlink():
   try:path.rmdir()
   except OSError:pass
 for relative in ['proc','sys']:
  path=a.output/relative
  if path.is_symlink():path.unlink();path.mkdir()
 for directory in ['dev','proc','sys','tmp','run','root','dev/pts','dev/shm']:(a.output/directory).mkdir(parents=True,exist_ok=True)
 console=a.output/'dev/console'
 if not console.exists():os.mknod(console,0o20600,os.makedev(5,1))
 # Keep GNU tools plus the Perl interpreter/core modules needed by
 # debootstrap and debconf. Defer Unicode data and unused apt libraries.
 for path in (a.output/'usr/bin').iterdir():
  if path.name in ['bash','bashbug'] and (path.is_file() or path.is_symlink()):path.unlink()
 for pattern in ['libstdc++.so*','libapt-*.so*']:
  for path in (a.output/'usr/lib/m68k-linux-gnu').glob(pattern):path.unlink()
 for relative in ['usr/lib/m68k-linux-gnu/perl-base/unicore','usr/lib/m68k-linux-gnu/gconv','usr/lib/locale']:
  path=a.output/relative
  if path.exists():shutil.rmtree(path)
 init=a.output/'init';init.write_text('''#!/bin/sh
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
export LC_ALL=C DEBIAN_FRONTEND=noninteractive DEBCONF_NONINTERACTIVE_SEEN=true
export DPKG_DEB_THREADS_MAX=1
mount -t devtmpfs devtmpfs /dev
mkdir -p /dev/pts /dev/shm
mount -t proc proc /proc
mount -t sysfs sysfs /sys
mount -t devpts devpts /dev/pts
mount -t tmpfs tmpfs /dev/shm
printf 'DEBIAN_MINBASE_START pid=%s\\n' "$$"
uname -a
getconf GNU_LIBC_VERSION
dpkg --version
head -n 5 /proc/meminfo
# A flag lets the diagnostic child exit normally without signals.
rm -f /run/minbase-finished
(
 elapsed=0
 while [ ! -e /run/minbase-finished ]; do
  sleep 1
  elapsed=$((elapsed+1))
  if [ "$((elapsed%60))" -ne 0 ] || [ -e /run/minbase-finished ]; then continue; fi
  printf 'DEBIAN_MINBASE_PROGRESS seconds=%s\\n' "$elapsed"
  head -n 5 /proc/meminfo
  tail -n 4 /debootstrap/debootstrap.log
  for proc in /proc/[0-9]*; do
   printf 'DEBIAN_PROCESS %s ' "$proc"
   cat "$proc/comm" "$proc/wchan" "$proc/syscall" 2>/dev/null
  done
 done
) &
monitor=$!
/debootstrap/debootstrap --second-stage
result=$?
touch /run/minbase-finished
wait "$monitor"
mount -t proc proc /proc 2>/dev/null
head -n 5 /proc/meminfo
printf 'DEBIAN_MINBASE_SECOND_STAGE_EXIT=%s\\n' "$result"
if [ "$result" -eq 0 ]; then
 rm -f /var/lib/apt/lists/*_Packages
 dpkg --audit
 printf 'DEBIAN_MINBASE_AUDIT_EXIT=%s\\n' "$?"
 dpkg-query -W -f='DEBIAN_PACKAGE ${db:Status-Abbrev} ${binary:Package} ${Version}\\n'
fi
echo DEBIAN_MINBASE_INTERACTIVE
exec /bin/sh -i
''');init.chmod(0o755)
 result={'date':datetime.datetime.now(datetime.timezone.utc).isoformat(),'variant':'debootstrap foreign minbase; RAM profile before second stage','authentication':auth,'full_packages_sha256':expected,'derived_selected_index_sha256':stage1.sha256(guest_index),'packages':[selected[n] for n in sorted(selected)],'package_count':len(selected),'debootstrap_version':subprocess.check_output(['debootstrap','--version'],text=True).strip(),'guest_changes':['APT index reduced to byte-identical paragraphs for the already selected package set; remove after second stage','dpkg path-exclude gconv/locale/man/doc with copyright retained; LC_ALL=C RAM profile','GNUtools and Perl interpreter and core modules retained for debootstrap/debconf; Unicode data/gconv/bash/apt libraries deferred to normal dpkg to reduce RAM peak','init runs real target debootstrap second stage'],'configured':False}
 with manifest.open('x',encoding='utf-8') as f:f.write(json.dumps(result,indent=2)+'\n')
 print('Prepared',len(selected),'authenticated packages for target second stage')

if __name__=='__main__':main()
