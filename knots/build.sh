#!/usr/bin/env bash
# Builds Knots.   ./build.sh [aarch64|x86|armv7] [extra compiler flags]
#   aarch64  the plugin for Gen2 MPC (default)      -> build/aarch64/knots.so
#   x86      the same plugin for tests on this PC    -> build/x86/knots.so
# MPCVST: a checkout of the mpc-vst-plugins toolkit. ZIG: the Zig compiler.
set -euo pipefail
cd "$(dirname "$0")"
MPCVST=${MPCVST:-"$PWD/../../mpc-vst-plugins"}
ZIG=${ZIG:-python3 -m ziglang}
ARCH=${1:-aarch64}; shift || true
# Each project keeps its own compiler cache: with a shared one, the wrapper compiled for one plugin (same
# command line, different params.h) was handed to another.
export ZIG_GLOBAL_CACHE_DIR="$PWD/.zig-cache" ZIG_LOCAL_CACHE_DIR="$PWD/.zig-cache"

case $ARCH in
  aarch64) TARGET="-target aarch64-linux-gnu.2.31" ;;
  armv7)   TARGET="-target arm-linux-gnueabihf.2.31 -mcpu=cortex_a17" ;;
  x86)     TARGET="-target x86_64-linux-gnu.2.31 -mcpu=x86_64_v2" ;;
  *) echo "unknown target $ARCH" >&2; exit 1 ;;
esac

[ -f build/params.h ] || { python3 tools/gen_params.py; python3 "$MPCVST/tools/gen_vst.py" vst.json --params-h; }

OUT=build/$ARCH; rm -rf "$OUT"; mkdir -p "$OUT"
# -fwrapv: the module's fixed-point code expects whole-number overflow to wrap, as it does on its processor.
# -ffp-contract=off: no fused multiply-add, so the tables computed at start-up match the module's exactly.
FLAGS="$TARGET -O2 -fPIC -fvisibility=hidden -fwrapv -fno-sanitize=undefined -ffp-contract=off -ffunction-sections -fdata-sections -DNDEBUG"
CXXFLAGS="$FLAGS -std=gnu++14 -fno-exceptions -fno-rtti -fno-threadsafe-statics -fno-strict-aliasing -DTEST -Ithird_party -Isrc -I$MPCVST/wrapper -Wall -Wno-unused-local-typedef -Wno-unused-parameter -Wno-unused-function -Wno-unused-private-field -Wno-unused-variable -Wno-unused-const-variable"

OBJS=()
B=third_party/braids
for f in $B/analog_oscillator.cc $B/digital_oscillator.cc $B/macro_oscillator.cc $B/quantizer.cc $B/resources.cc \
         third_party/stmlib/utils/random.cc src/knots_engine.cc; do
  o="$OUT/$(basename "${f%.cc}").o"
  $ZIG c++ $CXXFLAGS "$@" -c "$f" -o "$o"
  OBJS+=("$o")
done
$ZIG cc $FLAGS -std=gnu11 -Wall -Wno-unused-parameter -Wno-unused-function "$@" -I"$PWD/build" -I"$MPCVST/wrapper" \
  -c "$MPCVST/wrapper/vst2_wrap.c" -o "$OUT/vst2_wrap.o"
OBJS+=("$OUT/vst2_wrap.o")

printf '{\n  global: VSTPluginMain;\n  local: *;\n};\n' > "$OUT/exports.map"
$ZIG c++ $TARGET -shared -fPIC -Wl,--no-undefined -Wl,--version-script="$OUT/exports.map" -Wl,--gc-sections -Wl,-s \
  "${OBJS[@]}" -lm -ldl -lpthread -o "$OUT/knots.so"
echo "-> $PWD/$OUT/knots.so"
