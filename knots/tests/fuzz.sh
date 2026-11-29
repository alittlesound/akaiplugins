#!/usr/bin/env bash
# Builds the sanitizer host test, then runs tests/fuzz.c against the same objects.  tests/fuzz.sh [seeds] [blocks]
set -euo pipefail
KNOTS="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$KNOTS/build/asan"
rm -rf "$OUT"; "$KNOTS/tests/host_test.sh" >/dev/null
SAN="-fsanitize=address,undefined,float-cast-overflow -fno-sanitize-recover=all"
gcc $SAN -g -O1 -I"$KNOTS/build" -c "$KNOTS/tests/fuzz.c" -o "$OUT/fuzz.o"
g++ $SAN "$OUT/fuzz.o" $(ls "$OUT"/*.o | grep -v -e host_test -e host_extra -e fuzz.o) -lm -ldl -lpthread -o "$OUT/fuzz"
fail=0
"$OUT/fuzz" corners > "$OUT/corners.log" 2>&1 || fail=1
grep -m6 -E '^corners|ERROR|runtime error|^    #[0-5] ' "$OUT/corners.log" | cut -c1-200
for s in $(seq 1 "${1:-4}"); do
  "$OUT/fuzz" "$s" "${2:-20000}" > "$OUT/fuzz$s.log" 2>&1 || fail=1
  grep -m3 -E '^seed|ERROR|runtime error|^    #[0-5] ' "$OUT/fuzz$s.log" | cut -c1-200
done
exit $fail
