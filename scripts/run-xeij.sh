#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
XEIJ_HOME=${XEIJ_HOME:?Set XEIJ_HOME to the directory containing XEiJ.jar and HUMAN302.XDF}
JAVA_HOME=${JAVA_HOME:-/opt/homebrew/opt/openjdk}
mkdir -p build/agent build/xeij
"$JAVA_HOME/bin/javac" -d build/agent tests/xeij/BootAgent.java
printf 'Premain-Class: BootAgent\n' > build/agent/manifest.mf
"$JAVA_HOME/bin/jar" cfm build/bootagent.jar build/agent/manifest.mf -C build/agent BootAgent.class
# Separate default config, run directory and writable floppy copy.
[ -f build/xeij/human.xdf ] || cp "$XEIJ_HOME/HUMAN302.XDF" build/xeij/human.xdf
exec "$JAVA_HOME/bin/java" -javaagent:"$PWD/build/bootagent.jar=$PWD/build/xeij/agent.cmd" \
 -Djava.io.tmpdir="$PWD/build/xeij" -jar "$XEIJ_HOME/XEiJ.jar" \
 -ini="$PWD/build/xeij/XEiJ.ini" -saveonexit=off -config=default -model=Compact -memory=12 -mpu=0 -clock=24 \
 -boot=fd0 -fd0="$PWD/build/xeij/human.xdf" -hf0="$PWD/artifacts" \
 -pastepipe=on -pipeencoding=utf8 -flrinformed=on -usecanvas=off \
 -tcpiphost=127.0.0.1 -tcpipport=${PRO68K_SERIAL_PORT:-54369} -tcpiputf8=off \
 -rs232cconnection='TCP%2FIP+%E2%87%94+AUX' "$@"
