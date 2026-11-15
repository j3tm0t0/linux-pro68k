#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
docker build -t pro68k-build-env .
if ! docker container inspect pro68k-build >/dev/null 2>&1; then
 docker run -d --name pro68k-build -v pro68k-build:/work -v "$PWD:/project" pro68k-build-env sleep infinity
else
 docker start pro68k-build >/dev/null
fi
docker exec pro68k-build bash -eu -c '
cd /work
if [ ! -d linux-7.3.4 ]; then
 curl -fL --retry 3 https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.4.tar.xz -o linux-7.3.4.tar.xz
 echo "b11b6df8295e8e991ff040b71aaa4994a8b55caa23b6b092907f195b5840fd1f  linux-7.3.4.tar.xz" | sha256sum -c -
 tar -xf linux-7.3.4.tar.xz
fi
if [ ! -d buildroot ]; then
 git clone https://github.com/buildroot/buildroot.git buildroot
 git -C buildroot checkout e6f2bd40ef8acfd22d8e3840eb21341857a5bede
fi
'
