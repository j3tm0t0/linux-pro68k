#!/bin/sh
# libgcc and its startup objects must use the same PIC ABI as userland.
# GOTPIC bFLT cannot repair absolute references left inside their text.
set -eu
gcc=/work/buildroot-out/host/bin/m68k-linux-gcc
version=$($gcc -dumpfullversion)
crt_build=/work/buildroot-out/build/host-gcc-final-$version/build/m68k-buildroot-uclinux-uclibc/libgcc
stamp=$crt_build/.pro68k-sepdata-libgcc-v2
if [ ! -f "$stamp" ]; then
 (
  cd "$crt_build"
  make clean
  make -j8 CFLAGS='-g0 -Os -msep-data -fno-store-merging' CRTSTUFF_T_CFLAGS='-msep-data -fno-store-merging'
  cp libgcc.a "$($gcc -print-libgcc-file-name)"
  cp crtbegin.o "$($gcc -print-file-name=crtbegin.o)"
  cp crtend.o "$($gcc -print-file-name=crtend.o)"
  touch "$stamp"
 )
 # Invalidate any executable linked against the previous startup objects.
 make -C /work/buildroot O=/work/buildroot-out busybox-dirclean
fi
