#!/usr/bin/env bash
# Has AnTT's other kernel check what link.sh had `antt-core` check: the proved one, which is slower. link.sh uses the main one, as `antt check` does.
#
#   proved_kernel.sh WORK_DIR             the right version (two minutes, 5 GB of memory)
#   proved_kernel.sh WORK_DIR --wrong     the seven wrong versions of README.md, each of which has to be refused at the name given there (20 minutes)
#
# After link.sh with the same WORK_DIR, whose files in out/link it takes. Each theorem has to have the statement that link.sh accepted, by its hash, and the same
# axioms. It records nothing: accepted.txt is link.sh's.
#
# What the authors of AnTT have proved of this kernel is that what it accepts without axioms has a model (antt/docs/kernel/proved.md, upstream). So it says that for
# `Final.pictures`, and not for `Final.launch_pixels`, which rests on excluded middle.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
[ $# = 1 ] || [ "$#${2:-}" = 2--wrong ] || { sed -n '2,12p' "$0" >&2; exit 2; }
work=$(cd "$1" && pwd)
bin=$work/source/rattle/bazel-bin
from=$root/out/link
out=$root/out/proved_kernel
[ -s "$from/log" ] && [ "$(tail -1 "$from/log")" = passed ] || { echo "run link.sh first" >&2; exit 2; }
mkdir -p "$out"
cd "$root"
theorems=(statics alone example checks threads example_thread pictures example_picture launch_pixels example_given example_given_launch)
options=(--kernel proved -j 4 --step-limit 400000000000 --memory-limit 10GiB --arena-nodes 2000000000 --allow-native-ext nat,char,string
  --allow-axioms Prim.Axiom.lem,Prim.Axiom.ac)

# core NEED TERM LOG [OPTION]...: antt-core's exit status
core() {
  local need=$1 term=$2 log=$3 status=0
  shift 3
  "$work/source/antt/target/release/antt-core" "${options[@]}" "$@" "$bin/bazel/checked_linux_logic" "$need" "$term" > "$log" 2>&1 || status=$?
  echo $status
}

if [ $# = 1 ]; then
  shown=(--hashes)
  for name in "${theorems[@]}"; do shown+=(--show "Final.$name"); done
  status=$(core "$from/need" "$from/trimmed.core.antt" "$out/log" "${shown[@]}")
  python3 - "$from/log" "$out/log" "$status" "${theorems[@]}" << 'P'
import re, sys
one, other, status, names = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
def found(path):
    return {name: (digest, axioms) for name, digest, axioms in re.findall(r'content hash of the statement of "Final\.(\w+)": (\w+);.*\n-- it rests on .*; axioms: (.*)\n', open(path).read())}
main, proved = found(one), found(other)
bad = [name for name in names if name not in main or proved.get(name) != main[name] or main[name][1] != ('"Prim.Axiom.lem"' if name == "launch_pixels" else "none")]
for name in names:
    print(f"  Final.{name}: " + ("NOT AS IN link.sh" if name in bad else f"accepted, axioms: {proved[name][1]}, statement {proved[name][0]}"))
if bad or status != "0" or not open(other).read().endswith("passed\n"):
    sys.exit(f"FAILED: antt-core ended with {status}. See {other}")
P
  echo "ACCEPTED by AnTT's proved kernel"
  exit
fi

bad=0
# wrong SCRIPT VERSION NAME: this wrong version of trim.py or join.py has to be refused at this name
wrong() {
  local folder=$out/$2 trim=() join=() status
  if [ "$1" = trim ]; then trim=(--wrong "$2"); else join=(--wrong "$2"); fi
  mkdir -p "$folder"
  python3 "$here/trim.py" "$bin/gpu/one_call/one_call.verdict.cache" "${trim[@]}" > "$folder/wrong.core.antt"
  python3 "$here/join.py" "${join[@]}" >> "$folder/wrong.core.antt"
  if cmp -s "$folder/wrong.core.antt" "$from/trimmed.core.antt"; then
    echo "  $1.py --wrong $2: NOTHING IS WRONG IN IT"; bad=1; return
  fi
  rm -rf "$folder/need"
  python3 "$here/closure.py" "$bin" "$folder/need" "$folder/wrong.core.antt" "$from/thread_cache" > "$folder/closure.log"
  status=$(core "$folder/need" "$folder/wrong.core.antt" "$folder/log")
  # Status 1 is a refusal. Others are a limit, a wrong call or a fault.
  if [ "$status" = 1 ] && grep -v '^--' "$folder/log" | grep -qF "\"$3\""; then
    echo "  $1.py --wrong $2: refused, at $3"
  else
    echo "  $1.py --wrong $2: NOT REFUSED AT $3. antt-core ended with $status, see $folder/log"; bad=1
  fi
}
wrong trim ledger Final.statics
wrong trim missing Final.finds_alloc
wrong join pixel Final.runs
wrong join ask Final.is_ask
wrong join order Final.scene_statics
wrong join picture Final.pictures
wrong join eye Final.launch_pixels
[ $bad = 0 ] || { echo "SOME WRONG"; exit 1; }
echo "ALL SEVEN REFUSED by AnTT's proved kernel"
