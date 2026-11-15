#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
[ ! -f build/env.sh ] || . ./build/env.sh
PRO68K_CONTAINER=${PRO68K_CONTAINER:-pro68k-$(basename "$PWD")}
exec docker exec "$PRO68K_CONTAINER" "$@"
