#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build
[ ! -f build/env.sh ] || . ./build/env.sh
instance=$(printf '%s' "$PWD" | shasum -a 256 | cut -c1-8)
PRO68K_CONTAINER=${PRO68K_CONTAINER:-pro68k-$(basename "$PWD")-$instance}
PRO68K_VOLUME=${PRO68K_VOLUME:-$PRO68K_CONTAINER}
printf 'PRO68K_CONTAINER=%s\nPRO68K_VOLUME=%s\n' "$PRO68K_CONTAINER" "$PRO68K_VOLUME" > build/env.sh
docker build -t pro68k-build-env .
if ! docker container inspect "$PRO68K_CONTAINER" >/dev/null 2>&1; then
 docker run -d --name "$PRO68K_CONTAINER" -v "$PRO68K_VOLUME:/work" -v "$PWD:/project" pro68k-build-env sleep infinity
else
 docker start "$PRO68K_CONTAINER" >/dev/null
fi
docker exec "$PRO68K_CONTAINER" bash -eu -c '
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
verify_args=(--linux-tree /work/linux-7.3.4)
if [ -f /work/linux-7.3.4.tar.xz ]; then
 verify_args+=(--linux-archive /work/linux-7.3.4.tar.xz)
fi
python3 /project/scripts/verify-source-pins.py /work/buildroot "${verify_args[@]}"
'
