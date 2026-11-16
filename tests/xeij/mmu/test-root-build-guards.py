#!/usr/bin/env python3
"""Run real builder preflights in isolated temporary projects, without a VM."""
from pathlib import Path
import tempfile,shutil,subprocess,sys,json
r=Path(__file__).resolve().parents[3];results=[]
with tempfile.TemporaryDirectory(prefix='root-builder-',dir=r/'build') as tmp:
 base=Path(tmp);(base/'scripts/mmu').mkdir(parents=True);(base/'tests/xeij/mmu').mkdir(parents=True)
 for name in ['build-root-media.py','make-root-disk.py','stage2_layout.py']:shutil.copyfile(r/'scripts/mmu'/name,base/'scripts/mmu'/name)
 shutil.copyfile(r/'tests/xeij/mmu/disk-root-init',base/'tests/xeij/mmu/disk-root-init')
 count=0
 def setup():
  global count
  count+=1;d=base/str(count);d.mkdir();(d/'seed/usr/sbin').mkdir(parents=True);(d/'kernel').write_bytes(bytes(64));(d/'map').write_text('00002000 B _end\n');return d
 def reject(d,tool,args,why):
  p=subprocess.run([sys.executable,str(base/'scripts/mmu'/tool),*args],capture_output=True,text=True)
  assert p.returncode!=0 and why in p.stderr,(tool,args,p.stderr)
  results.append({'tool':tool,'case':label,'exit':p.returncode,'rejected':True})
 def media(d,extra=[]):return ['--kernel',str(d/'kernel'),'--system-map',str(d/'map'),'--output',str(d/'new.hds'),*extra]
 for tool,suffixes in [('build-root-media.py',['.hds','.json','.root.json','.h','.elf','.bin']),('make-root-disk.py',['.hds','.json'])]:
  for suffix in suffixes:
   for kind in ['file','link','dangling']:
    label='existing '+suffix+' '+kind;d=setup();sentinel=d/'sentinel';sentinel.write_bytes(b'unchanged');target=d/('new'+suffix)
    if kind=='file':target.write_bytes(b'unchanged')
    else:target.symlink_to(sentinel if kind=='link' else d/'missing')
    args=media(d) if tool=='build-root-media.py' else ['--source',str(d/'seed'),'--output',str(d/'new.hds')]
    reject(d,tool,args,'output');assert sentinel.read_bytes()==b'unchanged'
    if kind=='file':assert target.read_bytes()==b'unchanged'
    else:assert target.is_symlink()
    assert len([x for x in d.iterdir() if x.name.startswith('new')])==1
 for label,value in [('empty',b''),('NUL',b'a\0b'),('LF',b'a\nb'),('CR',b'a\rb'),('nonASCII',b'\xff'),('256ASCII',b'a'*256)]:
  d=setup();(d/'cmd').write_bytes(value);reject(d,'build-root-media.py',media(d,['--command-line',str(d/'cmd')]),'ASCII' if label!='nonASCII' else 'UnicodeDecodeError')
  assert not list(d.glob('new*'))
 for label,end in [('unaligned_end','00002001'),('end_at_bootstrap','00300000')]:
  d=setup();(d/'map').write_text(end+' B _end\n');reject(d,'build-root-media.py',media(d),'kernel/BSS/bootinfo');assert not list(d.glob('new*'))
 label='empty explicit initrd';d=setup();(d/'initrd').write_bytes(b'');reject(d,'build-root-media.py',media(d,['--initrd',str(d/'initrd')]),'initrd must be nonempty');assert not list(d.glob('new*'))
 label='large initrd overlaps relocation';d=setup()
 with (d/'initrd').open('xb') as f:f.truncate(0xa00000)
 reject(d,'build-root-media.py',media(d,['--initrd',str(d/'initrd')]),'combined payload');assert not list(d.glob('new*'))
 label='usr/sbin escapes seed';d=setup();(d/'outside').mkdir();(d/'outside/keep').write_bytes(b'unchanged');(d/'seed/usr/sbin').rmdir();(d/'seed/usr/sbin').symlink_to(d/'outside')
 reject(d,'make-root-disk.py',['--source',str(d/'seed'),'--output',str(d/'new.hds')],'inside the owned root seed');assert (d/'outside/keep').read_bytes()==b'unchanged' and not list(d.glob('new*'))
 label='init destination is symlink';d=setup();(d/'seed/usr/sbin/pro68k-init').symlink_to(d/'outside')
 reject(d,'make-root-disk.py',['--source',str(d/'seed'),'--output',str(d/'new.hds')],'symlink at init destination');assert not list(d.glob('new*'))
out=r/'docs/disk-root/build-guards.json';out.write_text(json.dumps({'tests':results,'count':len(results),'method':'real builder preflights on temporary project copies; no compiler, mke2fs, Docker or VM invoked by rejected cases'},indent=2)+'\n')
print('PASS',len(results),'temporary existing/link/command-line/layout/source-path guards')
