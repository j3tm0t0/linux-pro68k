#!/usr/bin/env python3
"""Convert an xwd dump (ZPixmap, 16 or 32 bits per pixel, TrueColor) to PNG."""
import struct,sys,zlib
d=open(sys.argv[1],'rb').read()
(hsize,ver,fmt,depth,w,h,xoff,byte_order,unit,bitorder,pad,bpp,bpl,vclass,
 rm,gm,bm,bpr,cmap,ncolors)=struct.unpack('>20I',d[:80])
px=d[hsize+ncolors*12:]
order='>' if byte_order==1 else '<'
code=order+('H' if bpp==16 else 'I')
def comp(v,m):
    s=(m&-m).bit_length()-1; n=bin(m).count('1'); return ((v&m)>>s)*255//((1<<n)-1)
rows=[]
for y in range(h):
    line=px[y*bpl:(y+1)*bpl]; r=bytearray(b'\0')
    for x in range(w):
        v=struct.unpack_from(code,line,x*bpp//8)[0]
        r+=bytes((comp(v,rm),comp(v,gm),comp(v,bm)))
    rows.append(bytes(r))
def ch(t,b): return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b)&0xffffffff)
open(sys.argv[2],'xb').write(b'\x89PNG\r\n\x1a\n'+ch(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+ch(b'IDAT',zlib.compress(b''.join(rows),9))+ch(b'IEND',b''))
print(w,h,'depth',depth,'bpp',bpp,'masks %x %x %x'%(rm,gm,bm),'byte order',byte_order)
