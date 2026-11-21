#!/usr/bin/env python3
import pathlib,struct,sys
b=pathlib.Path(sys.argv[1]).read_bytes(); sp=struct.unpack_from('>I',b,0x800)[0]
print(f'saved SP={sp:#x}; raw 68000 exception frame={b[sp:sp+24].hex(" ")}')
print('D0-D7/A0-A6:',*[hex(x) for x in struct.unpack_from('>15I',b,0x804)])
print('6-byte frame PC:',hex(struct.unpack_from('>I',b,sp+2)[0]))
print('14-byte bus/address frame PC:',hex(struct.unpack_from('>I',b,sp+10)[0]))
print('USP:',hex(struct.unpack_from('>I',b,0x840)[0]))
