#!/usr/bin/env bash
# The toolkit's VST2 host test (tools/test_port.sh does the same for ports that list their sources in vst.json),
# built with AddressSanitizer and UndefinedBehaviorSanitizer.
set -euo pipefail
DROP="$(cd "$(dirname "$0")/.." && pwd)"
MV="${MV:-$(cd "$(dirname "$0")/../../.." && pwd)/mpc-vst-plugins}"
OUT="$DROP/build/asan"
mkdir -p "$OUT"
python3 "$MV/tools/gen_vst.py" "$DROP/vst.json" --params-h >/dev/null
SAN="-fsanitize=address,undefined,float-cast-overflow -fno-sanitize-recover=all -fno-omit-frame-pointer -g -O1"
INC="-I$DROP/build -I$MV/wrapper -I$DROP/src -I$DROP/third_party"
OBJS=()
for f in "$DROP"/src/*.cc $(find "$DROP/third_party" -name '*.cc' | sort); do
  o="$OUT/$(echo "${f#$DROP/}" | tr / _).o"
  g++ $SAN -std=gnu++14 -fno-exceptions -fno-rtti -fno-strict-aliasing -ffp-contract=off -DTEST $INC -c "$f" -o "$o"
  OBJS+=("$o")
done
for f in "$MV/tools/host_test.c" "$MV/wrapper/vst2_wrap.c"; do
  o="$OUT/$(basename "$f").o"
  gcc $SAN -std=gnu11 $INC -c "$f" -o "$o"
  OBJS+=("$o")
done
g++ $SAN "${OBJS[@]}" -lm -ldl -lpthread -o "$OUT/host_test"
"$OUT/host_test"
gcc $SAN -std=gnu11 $INC -c "$DROP/tests/host_extra.c" -o "$OUT/host_extra.o"
g++ $SAN "$OUT/host_extra.o" $(printf '%s\n' "${OBJS[@]}" | grep -v host_test) -lm -ldl -lpthread -o "$OUT/host_extra"
"$OUT/host_extra"
