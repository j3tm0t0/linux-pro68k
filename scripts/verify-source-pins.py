#!/usr/bin/env python3
"""Check the adopted Buildroot commit and core source hashes without modifying it."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys


def digest_file(path, algorithm):
    h = hashlib.new(algorithm)
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('buildroot', type=pathlib.Path)
    parser.add_argument('--lock', type=pathlib.Path,
                        default=pathlib.Path(__file__).resolve().parents[1] / 'docs/sources.lock.json')
    parser.add_argument('--downloads', type=pathlib.Path,
                        help='also verify every core archive in this Buildroot download directory')
    parser.add_argument('--linux-tree', type=pathlib.Path,
                        help='also check the kernel Makefile version; permits local BSP changes')
    parser.add_argument('--linux-archive', type=pathlib.Path,
                        help='also verify the separately downloaded boot kernel archive')
    args = parser.parse_args()
    lock = json.loads(args.lock.read_text())
    actual = subprocess.check_output(['git', '-C', str(args.buildroot), 'rev-parse', 'HEAD'],
                                     text=True).strip()
    expected = lock['buildroot']['commit']
    if actual != expected:
        raise ValueError(f'Buildroot HEAD mismatch: expected {expected}, got {actual}; use a separate volume, do not reset an active tree')
    if args.linux_tree:
        makefile = (args.linux_tree / 'Makefile').read_text()
        parts = []
        for key in ('VERSION', 'PATCHLEVEL', 'SUBLEVEL'):
            match = re.search(r'^' + key + r' = (\d+)$', makefile, re.M)
            if match is None:
                raise ValueError(f'kernel Makefile has no supported {key} value')
            parts.append(match.group(1))
        version = '.'.join(parts)
        if version != lock['linux']['version']:
            raise ValueError(f"kernel version mismatch: expected {lock['linux']['version']}, got {version}")
    for component in lock['components']:
        rows = [line.split() for line in (args.buildroot / component['hash_file']).read_text().splitlines()]
        expected_row = [component['algorithm'], component['digest'], component['archive']]
        if expected_row not in rows:
            raise ValueError(f"{component['name']}: pinned archive/hash not found in {component['hash_file']}")
        if args.downloads:
            archive = args.downloads / component['download_subdir'] / component['archive']
            if digest_file(archive, component['algorithm']) != component['digest']:
                raise ValueError(f'archive hash mismatch: {archive}')
    if args.linux_archive:
        if digest_file(args.linux_archive, 'sha256') != lock['linux']['sha256']:
            raise ValueError(f'archive hash mismatch: {args.linux_archive}')
    print(f"Buildroot {actual}: {len(lock['components'])} source hash definitions match the lock")
    if args.linux_tree:
        print('Boot kernel source version verified')
    if args.downloads:
        print('Core downloaded archives verified')
    if args.linux_archive:
        print('Boot kernel archive verified')


if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(f'source verification failed: {error}', file=sys.stderr)
        sys.exit(1)
