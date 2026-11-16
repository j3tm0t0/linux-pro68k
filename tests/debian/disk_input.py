"""Validate an owned writable disk before any VM/control/log mutation."""
from pathlib import Path
import re,stat

PROTECTED={'debian-disk-id0.hds','debian-disk-id1-original.hds','debian-disk-id1-first-stop.hds'}

def writable_disk(root,name):
 # A basename only: no normalization may turn another worktree into our input.
 if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*\.hds',name):
  raise ValueError('disk must be a basename within own artifacts')
 if name.lower() in PROTECTED:raise ValueError('protected disk snapshot or ID0')
 base=Path(root)/'artifacts'
 if base.is_symlink() or not base.is_dir():raise ValueError('artifacts must be an owned real directory')
 disk=base/name
 info=disk.lstat()
 if not stat.S_ISREG(info.st_mode) or disk.is_symlink():raise ValueError('disk must be a regular non-symlink file')
 if info.st_nlink!=1:raise ValueError('disk must not alias another file through a hard link')
 if disk.resolve().parent!=base.resolve():raise ValueError('disk escaped own artifacts')
 return disk
