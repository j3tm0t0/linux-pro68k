FROM debian:trixie
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends ca-certificates curl gnupg gpgv debian-ports-archive-keyring python3 python3-debian debootstrap dpkg-dev binutils-m68k-linux-gnu cpio xz-utils gzip zstd file && rm -rf /var/lib/apt/lists/*
WORKDIR /work
