#!/usr/bin/env bash
# The toolkit's VST2 host test (tools/test_port.sh does the same for ports that list their sources in vst.json),
# built with AddressSanitizer and UndefinedBehaviorSanitizer.
set -euo pipefail
KNOTS="$(cd "$(dirname "$0")/.." && pwd)"
MV="${MV:-$(cd "$(dirname "$0")/../../.." && pwd)/mpc-vst-plugins}"
OUT="$KNOTS/build/asan"
mkdir -p "$OUT"
python3 "$MV/tools/gen_vst.py" "$KNOTS/vst.json" --params-h >/dev/null
SAN="-fsanitize=address,undefined,float-cast-overflow -fno-sanitize-recover=all -fno-omit-frame-pointer -fwrapv -fno-strict-aliasing -g -O1"
INC="-I$KNOTS/build -I$MV/wrapper -I$KNOTS/src -I$KNOTS/third_party"
OBJS=()
for f in "$KNOTS"/src/*.cc $(find "$KNOTS/third_party" -name '*.cc' | sort); do
  o="$OUT/$(echo "${f#$KNOTS/}" | tr / _).o"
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
gcc $SAN -std=gnu11 $INC -c "$KNOTS/tests/host_extra.c" -o "$OUT/host_extra.o"
g++ $SAN "$OUT/host_extra.o" $(printf '%s\n' "${OBJS[@]}" | grep -v host_test) -lm -ldl -lpthread -o "$OUT/host_extra"
"$OUT/host_extra"
