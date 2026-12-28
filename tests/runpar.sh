#!/bin/bash
# Like runall.sh, with up to 4 suites (JOBS=n) at once, each in its own network so they don't fight over port 8765. Needs Linux and root (the cloud);
# elsewhere it runs them one after the other. A name can carry parts: "t_journal:part1,part2" runs those parts only.
cd "$(dirname "$0")" && mkdir -p out out/finder out/mob
TESTS=("$@"); [ ${#TESTS[@]} -eq 0 ] && TESTS=($(ls t_*.py | sed 's/\.py$//'))
if ! unshare -n python3 lo.py true 2>/dev/null; then exec bash runall.sh "${TESTS[@]%%:*}"; fi
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT
one() {
  local t=${1%%:*} p=""; [[ $1 == *:* ]] && p=${1#*:}
  local out; out=$(cd out && timeout 1300 unshare -n python3 ../lo.py python3 ../$t.py ${p//,/ } 2>&1 | grep -v "Failed to load resource\|TargetClosed\|^future:\|Future exception was never retrieved")
  { echo "===== $1"; echo "$out" | tail -${TAIL:-25}; if echo "$out" | grep -qE "Traceback|errors: \[|^[A-Za-z_.]*Error:"; then echo "!!!!! $1 FAILED"; touch "$2/fail"; fi; } > "$2/$$.$RANDOM.log.tmp"
  cat "$2"/$$.*.log.tmp 2>/dev/null; rm -f "$2"/$$.*.log.tmp
}
export -f one
printf '%s\n' "${TESTS[@]}" | xargs -P "${JOBS:-4}" -I{} bash -c 'one "$1" "$2"' _ {} "$D"
[ ! -e "$D/fail" ]
