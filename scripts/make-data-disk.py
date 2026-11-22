#!/usr/bin/env python3
"""Create a new, empty Linux data disk for /data (#79): a whole-disk ext2 image
with the volume label pro68k-data, for the writable SCSI ID (4 by default).

Run inside the build container (needs e2fsprogs):
  scripts/docker-exec.sh python3 /project/scripts/make-data-disk.py [--mib 8]

Writes artifacts/pro68k-ext2-data.hds and artifacts/pro68k-ext2-data.json and
refuses to replace either (including symlinks). The first 16 bytes get XEiJ's
X68SCSI1 header; ext2 leaves its first 1024 bytes unused, so the filesystem is
unchanged (checked below). No host mount or partition table is involved.
"""
import argparse, hashlib, json, pathlib, struct, subprocess, tempfile
p = argparse.ArgumentParser()
p.add_argument('--mib', type=int, default=8, help='image size in MiB (default 8)')
a = p.parse_args()
root = pathlib.Path(__file__).resolve().parents[1]
out = root / 'artifacts/pro68k-ext2-data.hds'
manifest_path = root / 'artifacts/pro68k-ext2-data.json'
if any(x.exists() or x.is_symlink() for x in (out, manifest_path)):
    raise SystemExit('Refusing to replace an existing data disk or manifest')
seed = pathlib.Path(tempfile.mkdtemp(prefix='data-disk-seed-'))  # new and empty
readme = (b'pro68k Linux data disk (#79). Linux mounts this ext2 filesystem on /data\n'
          b'when its label is pro68k-data. Human68k cannot read it.\n')
with (seed / 'README.txt').open('xb') as f:
    f.write(readme)
size = a.mib * 1024 * 1024
with out.open('xb') as f:
    f.truncate(size)
cmd = ['mke2fs', '-F', '-q', '-t', 'ext2', '-b', '1024', '-I', '256', '-m', '0',
       '-O', 'none,filetype,sparse_super,large_file', '-E', 'lazy_itable_init=0',
       '-L', 'pro68k-data', '-d', str(seed), str(out)]
subprocess.run(cmd, check=True)
before = out.read_bytes()
header = b'X68SCSI1' + struct.pack('>HI', 512, size // 512) + bytes([1, 0])
assert len(header) == 16
with out.open('r+b') as f:
    f.write(header)
after = out.read_bytes()
assert after[16:] == before[16:]
assert after[1080:1082] == b'\x53\xef' and after[1144:1160] == b'pro68k-data'.ljust(16, b'\0')
fsck = subprocess.run(['e2fsck', '-fn', str(out)], capture_output=True, text=True)
assert fsck.returncode == 0, fsck.stdout + fsck.stderr
manifest = {'image': out.name, 'bytes': size, 'sha256': hashlib.sha256(after).hexdigest(),
            'label': 'pro68k-data', 'sector_size': 512, 'header_hex': header.hex(),
            'mkfs_command': cmd, 'e2fsck': fsck.stdout.strip().splitlines(),
            'e2fsprogs': subprocess.check_output(['dpkg-query', '-W', 'e2fsprogs'], text=True).strip()}
with manifest_path.open('x') as f:
    f.write(json.dumps(manifest, indent=1) + '\n')
print(json.dumps(manifest, indent=1))
