#!/usr/bin/env bash
# The toolkit's VST2 host test (tools/test_port.sh does the same for ports that list their sources in vst.json),
# built with AddressSanitizer and UndefinedBehaviorSanitizer.
set -euo pipefail
HALO="$(cd "$(dirname "$0")/.." && pwd)"
MV="${MV:-$(cd "$(dirname "$0")/../../.." && pwd)/mpc-vst-plugins}"
OUT="$HALO/build/asan"
mkdir -p "$OUT"
python3 "$MV/tools/gen_vst.py" "$HALO/vst.json" --params-h >/dev/null
SAN="-fsanitize=address,undefined -fno-sanitize-recover=all -fno-omit-frame-pointer -g -O1"
INC="-I$HALO/build -I$MV/wrapper -I$HALO/src -I$HALO/third_party"
OBJS=()
for f in "$HALO"/src/*.cc $(find "$HALO/third_party" -name '*.cc' | sort); do
  o="$OUT/$(echo "${f#$HALO/}" | tr / _).o"
  g++ $SAN -std=gnu++14 -fno-exceptions -fno-rtti -DTEST $INC -c "$f" -o "$o"
  OBJS+=("$o")
done
for f in "$MV/tools/host_test.c" "$MV/wrapper/vst2_wrap.c"; do
  o="$OUT/$(basename "$f").o"
  gcc $SAN -std=gnu11 $INC -c "$f" -o "$o"
  OBJS+=("$o")
done
g++ $SAN "${OBJS[@]}" -lm -ldl -lpthread -o "$OUT/host_test"
"$OUT/host_test"
