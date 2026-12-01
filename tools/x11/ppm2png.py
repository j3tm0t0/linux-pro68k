#!/usr/bin/env python3
"""Convert a binary PPM (P6, maxval 255) to PNG without third-party modules."""
import struct,sys,zlib
d=open(sys.argv[1],'rb').read()
parts=d.split(maxsplit=4); assert parts[0]==b'P6' and parts[3]==b'255'
w,h=int(parts[1]),int(parts[2]); px=parts[4][-w*h*3:] if len(parts[4])>=w*h*3 else None
px=d[len(d)-w*h*3:]
raw=b''.join(b'\0'+px[y*w*3:(y+1)*w*3] for y in range(h))
def ch(t,b): return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
open(sys.argv[2],'xb').write(b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+ch(b'IDAT',zlib.compress(raw,9))+ch(b'IEND',b''))
