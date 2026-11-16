#!/usr/bin/env python3
from package_state import validate_states
p=[{'Package':'one','Architecture':'m68k','Version':'1:2'},{'Package':'two','Architecture':'all','Version':'3'}]
good=b'DISK_STATE\tone\tm68k\t1:2\tii \r\nDISK_STATE\ttwo\tall\t3\tii \r\n'
assert len(validate_states(good,p))==2
bad={'duplicate':good+good.splitlines()[0]+b'\n','extra_nonii':good+b'DISK_STATE\textra\tall\t1\tiU \n','wrong_arch':good.replace(b'one\tm68k',b'one\tall'),'alternate_arch_extra':good+b'DISK_STATE\tone\tall\t1:2\tii \n','wrong_version':good.replace(b'1:2',b'1:3'),'unconfigured':good.replace(b'3\tii ',b'3\tiU '),'reinstreq':good.replace(b'ii ',b'iiiR'),'missing':good.splitlines()[0]+b'\n','malformed':good.replace(b'\ttwo\t',b' two\t')}
for name,data in bad.items():
 try:validate_states(data,p)
 except (ValueError,UnicodeError):print('PASS rejected '+name)
 else:raise AssertionError(name)
print('PASS valid full identity/version/exact ii status')
