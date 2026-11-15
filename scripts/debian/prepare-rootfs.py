#!/usr/bin/env python3
"""Prepare authenticated Debian Ports m68k package payloads; never execute them."""
import argparse
import datetime
import email.utils
import hashlib
import json
import lzma
import os
import pathlib
import re
import shutil
import subprocess
import sys
from debian.deb822 import Deb822, PkgRelation
from debian.debian_support import Version

ARCHIVE = 'https://deb.debian.org/debian-ports'
ARCH = 'm68k'
KEYRING = pathlib.Path('/usr/share/keyrings/debian-ports-archive-keyring.gpg')
KEEP = ('Package', 'Version', 'Architecture', 'Depends', 'Pre-Depends', 'Provides',
        'Filename', 'Size', 'SHA256', 'Installed-Size', 'Essential', 'Priority', 'Source')


def sha256(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def run(args, **kwargs):
    return subprocess.run(list(map(str, args)), check=True, **kwargs)


def fetch(url, destination, expected=None, size=None):
    if not url.startswith('https://'):
        raise ValueError('HTTPS is required')
    destination.parent.mkdir(parents=True, exist_ok=True)
    if expected and destination.exists() and sha256(destination) == expected:
        if size is None or destination.stat().st_size == size:
            return
    temporary = destination.with_suffix(destination.suffix + '.download')
    run(['curl', '--fail', '--location', '--silent', '--show-error', '--retry', '3',
         '--proto', '=https', '--proto-redir', '=https', url, '-o', temporary])
    if size is not None and temporary.stat().st_size != size:
        raise ValueError(f'size mismatch: {url}')
    if expected and sha256(temporary) != expected:
        raise ValueError(f'SHA256 mismatch: {url}')
    temporary.replace(destination)


def authenticated_indexes(work, reuse):
    metadata = work / 'metadata'
    metadata.mkdir(parents=True, exist_ok=True)
    inrelease = metadata / 'InRelease'
    if not reuse:
        fetch(ARCHIVE + '/dists/unstable/InRelease', inrelease)
    home = work / 'gpgv-home'
    home.mkdir(mode=0o700, exist_ok=True)
    release_path = metadata / 'Release'
    release_path.unlink(missing_ok=True)
    verified = run(['gpgv', '--homedir', home, '--status-fd', '1', '--keyring', KEYRING,
                    '--output', release_path, inrelease], text=True, capture_output=True)
    (metadata / 'gpgv.log').write_text(verified.stdout + verified.stderr)
    signatures = re.findall(r'^\[GNUPG:\] VALIDSIG ([0-9A-F]+) ', verified.stdout, re.M)
    if not signatures:
        raise ValueError('gpgv returned no validated signature')
    release = Deb822(release_path.open())
    if (release['Origin'], release['Suite'], release['Codename']) != ('Debian Ports', 'unstable', 'sid'):
        raise ValueError('unexpected archive identity')
    if ARCH not in release['Architectures'].split():
        raise ValueError('m68k not published in authenticated Release')
    now = datetime.datetime.now(datetime.timezone.utc)
    released = email.utils.parsedate_to_datetime(release['Date'])
    expiry = email.utils.parsedate_to_datetime(release['Valid-Until'])
    if released > now + datetime.timedelta(days=1) or expiry <= now:
        raise ValueError('Release is not currently valid; do not disable expiry checks')
    rows = {fields[2]: (fields[0], int(fields[1]))
            for line in release['SHA256'].splitlines() if (fields := line.split())}
    indexes = []
    for arch in (ARCH, 'all'):
        name = f'main/binary-{arch}/Packages.xz'
        digest, size = rows[name]
        url = f'{ARCHIVE}/dists/unstable/main/binary-{arch}/by-hash/SHA256/{digest}'
        path = metadata / f'Packages-{arch}.xz'
        fetch(url, path, digest, size)
        indexes.append({'architecture': arch, 'release_path': name, 'url': url,
                        'sha256': digest, 'bytes': size, 'local_path': path.name})
    keyring_version = subprocess.check_output(
        ['dpkg-query', '-W', '-f=${Version}', 'debian-ports-archive-keyring'], text=True)
    evidence = {'archive': ARCHIVE, 'suite': release['Suite'], 'codename': release['Codename'],
                'date': release['Date'], 'valid_until': release['Valid-Until'],
                'inrelease_sha256': sha256(inrelease), 'release_sha256': sha256(release_path),
                'validated_signing_fingerprints': signatures, 'keyring_sha256': sha256(KEYRING),
                'keyring_package_version': keyring_version, 'indexes': indexes}
    (metadata / 'authentication.json').write_text(json.dumps(evidence, indent=2) + '\n')
    return metadata, evidence


def package_index(metadata):
    packages = {}
    for arch in (ARCH, 'all'):
        with lzma.open(metadata / f'Packages-{arch}.xz', 'rt') as source:
            for paragraph in Deb822.iter_paragraphs(source):
                if paragraph.get('Architecture') not in (ARCH, 'all'):
                    continue
                p = {key: paragraph[key] for key in KEEP if key in paragraph}
                old = packages.get(p['Package'])
                if old is None or Version(p['Version']) > Version(old['Version']):
                    packages[p['Package']] = p
    return packages


def satisfies(actual, constraint):
    if not constraint:
        return True
    if actual is None:
        return False
    operator, expected = constraint
    a, b = Version(actual), Version(expected)
    return {'=': a == b, '>=': a >= b, '<=': a <= b, '>>': a > b, '<<': a < b}[operator]


def relations(text):
    return PkgRelation.parse_relations(text) if text.strip() else []


def resolve(packages, roots):
    providers = {}
    for name, p in packages.items():
        for group in relations(p.get('Provides', '')):
            for relation in group:
                version = relation.get('version')
                providers.setdefault(relation['name'], []).append((name, version[1] if version else None))
    selected = {}
    preferred = {'awk': 'mawk', 'debconf-2.0': 'debconf'}

    def choose(relation):
        if relation.get('arch') or relation.get('restrictions'):
            raise ValueError(f'unsupported runtime dependency restriction: {relation}')
        name, constraint = relation['name'], relation.get('version')
        if name in packages and satisfies(packages[name]['Version'], constraint):
            return name
        candidates = sorted(providers.get(name, []), key=lambda x: (x[0] != preferred.get(name), x[0]))
        return next((p for p, version in candidates if satisfies(version, constraint)), None)

    def add(name):
        if name in selected:
            return
        if name not in packages:
            raise ValueError(f'package absent from authenticated indexes: {name}')
        p = packages[name]
        selected[name] = p
        for key in ('Pre-Depends', 'Depends'):
            for alternatives in relations(p.get(key, '')):
                candidate = next((c for r in alternatives if (c := choose(r)) in selected), None)
                if candidate is None:
                    candidate = next((c for r in alternatives if (c := choose(r)) is not None), None)
                if candidate is None:
                    raise ValueError(f'unsatisfied dependency for {name}: {alternatives}')
                add(candidate)

    for name in roots:
        add(name)
    return selected


def extract_payloads(work, selected, root):
    if root.exists():
        raise ValueError(f'refusing to overwrite rootfs: {root}; choose a new output')
    root.mkdir(parents=True)
    # Current Debian packages use merged-/usr paths. Record these bootstrapping
    # links explicitly; maintainer scripts are not executed on the host.
    (root / 'usr/bin').mkdir(parents=True)
    (root / 'usr/sbin').mkdir(parents=True)
    (root / 'usr/lib').mkdir(parents=True)
    for name, target in [('bin', 'usr/bin'), ('sbin', 'usr/sbin'), ('lib', 'usr/lib')]:
        (root / name).symlink_to(target)
    manifest = []
    for name in sorted(selected):
        p = selected[name]
        relative = pathlib.PurePosixPath(p['Filename'])
        if relative.is_absolute() or '..' in relative.parts or not relative.parts[0] in ('pool', 'pool-m68k'):
            raise ValueError(f'unsafe package filename: {relative}')
        archive = work / 'packages' / relative.name
        fetch(ARCHIVE + '/' + str(relative), archive, p['SHA256'], int(p['Size']))
        control = subprocess.check_output(['dpkg-deb', '-f', archive, 'Package', 'Version', 'Architecture'], text=True)
        fields = Deb822(control)
        if any(fields[k] != p[k] for k in ('Package', 'Version', 'Architecture')):
            raise ValueError(f'package control does not match authenticated index: {name}')
        run(['dpkg-deb', '--extract', archive, root])
        control_dir = work / 'controls' / name
        control_dir.parent.mkdir(parents=True, exist_ok=True)
        run(['dpkg-deb', '--control', archive, control_dir])
        manifest.append({k: p[k] for k in KEEP if k in p})
    return manifest


def stage1_init(root):
    dash = root / 'usr/bin/dash'
    if not dash.is_file():
        raise ValueError('expected Debian /usr/bin/dash payload is absent')
    sh = root / 'usr/bin/sh'
    if sh.is_symlink() or sh.exists():
        sh.unlink()
    sh.symlink_to('dash')
    for directory in ('dev', 'proc', 'sys', 'tmp', 'run', 'root'):
        (root / directory).mkdir(exist_ok=True)
    os.chmod(root / 'tmp', 0o1777)
    os.mknod(root / 'dev/console', 0o20600, os.makedev(5, 1))
    os.mknod(root / 'dev/null', 0o20666, os.makedev(1, 3))
    init = root / 'init'
    init.write_text('''#!/bin/sh
printf 'DEBIAN_STAGE1_DASH_START pid=%s\\n' "$$"
/lib/ld.so.1 --version
/lib/ld.so.1 --list /bin/dash
printf 'DEBIAN_STAGE1_LOADER_EXIT=%s\\n' "$?"
/bin/dash -c 'echo DEBIAN_DASH_EXEC_OK; (echo DEBIAN_DASH_CHILD_OK) & child=$!; wait "$child"; echo DEBIAN_DASH_WAIT_OK'
printf 'DEBIAN_STAGE1_EXEC_EXIT=%s\\n' "$?"
echo 'DEBIAN_STAGE1_INTERACTIVE'
exec /bin/sh -i
''')
    init.chmod(0o755)
    return ['merged-/usr bin/sbin/lib symlinks', '/bin/sh -> dash',
            '/dev/console and /dev/null', '/init validation script', '/tmp mode 1777']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=pathlib.Path, default=pathlib.Path('/work'))
    parser.add_argument('--output', type=pathlib.Path, required=True)
    parser.add_argument('--reuse-metadata', action='store_true', help='still reverify signature and Valid-Until')
    args = parser.parse_args()
    metadata, authentication = authenticated_indexes(args.work, args.reuse_metadata)
    packages = package_index(metadata)
    roots = ['dash', 'base-files']
    selected = resolve(packages, roots)
    print('Selected packages: ' + ', '.join(sorted(selected)), flush=True)
    records = extract_payloads(args.work, selected, args.output)
    overrides = stage1_init(args.output)
    result = {'architecture': ARCH, 'variant': 'stage1', 'authentication': authentication,
              'roots': roots, 'packages': records, 'local_bootstrap_overrides': overrides,
              'package_state': 'authenticated payloads extracted; maintainer scripts not executed; dpkg not configured',
              'boot_status': 'not yet executed on target'}
    manifest = args.output.parent / (args.output.name + '-manifest.json')
    manifest.write_text(json.dumps(result, indent=2) + '\n')
    print(manifest, flush=True)


if __name__ == '__main__':
    try:
        main()
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as error:
        print(f'Debian rootfs preparation failed: {error}', file=sys.stderr)
        sys.exit(1)
