#!/usr/bin/env python3
"""Validate the recorded RAM-only failure; this does not assert minbase success."""
from pathlib import Path
import hashlib,json,re
r=Path(__file__).resolve().parents[3]
pkg=json.loads((r/'docs/debian/minbase-packages.json').read_text())
assert pkg['package_count']==len(pkg['packages'])==80
assert not pkg['configured']
assert len({x['Package'] for x in pkg['packages']})==80
root=r/'logs/debian/minbase'
trial2=(root/'attempt2.log').read_bytes();trial4=(root/'attempt4.log').read_bytes()
assert b'PERL_RETRY_EXIT=0' in trial2 and b'PERL_REAL_OK' in trial2
for data,pid in [(trial2,761),(trial4,2422)]:
 assert b'MemTotal:         139908 kB' in data
 assert f'Out of memory: Killed process {pid} (dpkg-deb)'.encode() in data
 assert b'DEBIAN_MINBASE_SECOND_STAGE_EXIT=0' not in data
 assert b'DEBIAN_MINBASE_AUDIT_EXIT=0' not in data
 assert b'perl-base_5.44.0-3_m68k.deb' in data
assert b'I: Unpacking perl-base...' in trial4
assert b'DEBIAN_MINBASE_START pid=1' in trial4
assert b'rootfstype=ramfs' in trial4
assert b'Initramfs unpacking failed' not in trial4
assert b'Kernel panic' not in trial4
for n in [1,2,3,4]:
 data=(root/f'attempt{n}-emulator.log').read_bytes()
 assert b'prgTini: call' in data and b'54374' in data
assert b'MMU command line exceeds 255 ASCII characters plus NUL' in (root/'options-guard-install.log').read_bytes()
assert b'I: Unpacking' in (root/'options-guard-install-serial.log').read_bytes()
result={'configured_minbase':False,'outcome':'original Debian debs hit RAM-only OOM during Perl unpack/re-unpack','target':{'CPU':'MC68060','MHz':75,'base_RAM_MiB':12,'local_RAM_MiB':128,'MMU_evidence':'kernel CONFIG_MMU=y and boot MMU-enabled line; user virtual PCs; raw TCR in trial2'},'package_count':80,'source_authentication':'prepare-minbase-ram.py independently checks signature/release/full index and every original archive','trial2':{'phase':'core Perl install','oom_pid':761,'decompress_anon_RSS_kB':19152,'after_removing_old_payload':'same Perl deb installed exit0 and printed PERL_REAL_OK'},'trial4':{'phase':'required packages Perl re-unpack after successful core stage','oom_pid':2422,'decompress_anon_RSS_kB':19540,'initial_MemFree_kB':59424,'initial_MemAvailable_kB':58236,'oom_free_kB':4512,'oom_unevictable_kB':109008,'second_stage_exit':None,'run_ended':'official emulator quit after OOM and retry began'},'positive_acceptance_checker':{'command':'debian-minbase-test.py --boot','exit':1,'reason':'correctly detected actual OOM; no configured success claimed'},'lifecycle':{'all_four_owned_XEiJ_and_serial_capture_exit_codes':0,'shutdown':'official prgTini and capture close; process waits observed','screenshots':'not acquired for these failed RAM trials; no reconstructed terminal image'},'next':'Issue59: original archives and untouched foreign tree on a real SCSI/ext2 disk root','artifacts':{n:{'bytes':(r/'artifacts'/n).stat().st_size,'sha256':hashlib.sha256((r/'artifacts'/n).read_bytes()).hexdigest()} for n in ['linux-mmu-minbase.bin','vmlinux-mmu-minbase','mmu-minbase.config','System-mmu-minbase.map','linux-stub.bin','debian-minbase-lean-perl-modules.cpio.gz']},'raw_logs_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(root.glob('attempt*.log'))}}
(r/'docs/debian/minbase-ram-validation.json').write_text(json.dumps(result,indent=2)+'\n')
print('PASS recorded RAM failure, genuine Perl control, guards and lifecycle evidence; configured_minbase=false')
