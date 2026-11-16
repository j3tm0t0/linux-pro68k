#!/usr/bin/env python3
"""No VM, Docker or existing media: exercise guard against temporary fixtures."""
from pathlib import Path
import os,tempfile
from disk_input import writable_disk,PROTECTED
with tempfile.TemporaryDirectory() as directory:
 root=Path(directory)/'owner';base=root/'artifacts';base.mkdir(parents=True)
 good=base/'debian-disk-id1-repaired.hds';good.write_bytes(b'owned working copy')
 assert writable_disk(root,good.name)==good
 for name in PROTECTED:(base/name).write_bytes(b'protected original')
 other=Path(directory)/'other.hds';other.write_bytes(b'other owner')
 (base/'linked.hds').symlink_to(other);(base/'dangling.hds').symlink_to(base/'missing.hds')
 (base/'directory.hds').mkdir();os.mkfifo(base/'fifo.hds')
 os.link(other,base/'hardlinked.hds')
 cases=[str(other),'../other.hds','nested/file.hds','nested//file.hds','./'+good.name,'linked.hds','dangling.hds','directory.hds','fifo.hds','hardlinked.hds','missing.hds',*sorted(PROTECTED),*[name.upper().replace('.HDS','.hds') for name in sorted(PROTECTED)]]
 for name in cases:
  try:writable_disk(root,name)
  except (ValueError,FileNotFoundError):print('PASS rejected '+name.replace(str(directory),'<temporary>'))
  else:raise AssertionError('accepted '+name)
 assert good.read_bytes()==b'owned working copy' and other.read_bytes()==b'other owner'
 for name in PROTECTED:assert (base/name).read_bytes()==b'protected original'
 linkedroot=Path(directory)/'linkedroot';linkedroot.mkdir();(linkedroot/'artifacts').symlink_to(base)
 try:writable_disk(linkedroot,good.name)
 except ValueError:print('PASS rejected symlink artifacts directory')
 else:raise AssertionError('accepted symlink artifacts directory')
 print('PASS own regular working disk accepted; all fixture contents unchanged; no VM launched')
