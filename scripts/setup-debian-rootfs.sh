#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p build artifacts
[ ! -f build/debian-env.sh ] || . build/debian-env.sh
instance=$(printf '%s' "$PWD" | shasum -a 256 | cut -c1-8)
PRO68K_DEBIAN_CONTAINER=${PRO68K_DEBIAN_CONTAINER:-pro68k-debian-$instance}
PRO68K_DEBIAN_VOLUME=${PRO68K_DEBIAN_VOLUME:-$PRO68K_DEBIAN_CONTAINER}
printf 'PRO68K_DEBIAN_CONTAINER=%s\nPRO68K_DEBIAN_VOLUME=%s\n' "$PRO68K_DEBIAN_CONTAINER" "$PRO68K_DEBIAN_VOLUME" > build/debian-env.sh
docker build -t "$PRO68K_DEBIAN_CONTAINER-env" -f docker/debian-rootfs.Dockerfile .
if ! docker container inspect "$PRO68K_DEBIAN_CONTAINER" >/dev/null 2>&1; then
 docker run -d --name "$PRO68K_DEBIAN_CONTAINER" -v "$PRO68K_DEBIAN_VOLUME:/work" -v "$PWD:/project" "$PRO68K_DEBIAN_CONTAINER-env" sleep infinity
else
 docker start "$PRO68K_DEBIAN_CONTAINER" >/dev/null
fi
printf 'Debian preparation container: %s\n' "$PRO68K_DEBIAN_CONTAINER"
