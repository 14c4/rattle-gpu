#!/usr/bin/env bash
# Has antt-core check both halves of the sum's proof as one, `Final.sum` and `Final.launch_sum`, for the files that are here, with each of its two kernels. Records them if both accept
# (accepted.py).
#
#   link.sh WORK_DIR [REFINEMENT_DIR] [PROVED_DIR] [PTX_DIR]     (default: out/refinement, out/proved and out/sums_ptx, which scripts/check.sh leaves; about a quarter of an hour)
#
# WORK_DIR has Bazel, upstream's source and antt-core, by README.md. The first run proves upstream's library from source there, 11 minutes more. 20 GB of disk and 15 GB of memory. Run nothing
# else beside this.
#
# link.py joins the halves and runs the main kernel, which `antt check` uses too. Then the kernel whose rules its authors have proved sound gets the same terms. Each has to accept the
# right one on no axioms, and to refuse the two wrong ones.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
work=$(cd "$1" && pwd)
refined=$(cd "${2:-$root/out/refinement}" && pwd)
proved=$(cd "${3:-$root/out/proved}" && pwd)
ptx=$(cd "${4:-$root/out/sums_ptx}" && pwd)
source ~/rattle-gpu-env/env.sh
out=$root/out/sums_link
mkdir -p "$out"
cd "$root"

echo "== the proofs about launches"
python3.13 "$here/accepted.py" "$proved" --same "$ptx"
python3.13 launch/chain/check.py "$refined" "$out/chain" | grep -v "refused.*: ok$"
python3.13 launch/sums/check.py "$refined" "$out/chain" "$ptx" "$out/sums" | grep -v "refused.*: ok$"

echo "== the compiler's half, from source"
crate=$work/source/rattle/gpu/sums
rm -rf "$crate"
mkdir -p "$crate"
cp -r "$out"/sums/calls/{src,specs,proofs} "$here/bazel/BUILD.bazel" "$crate"
bazel() { (cd "$work/source/rattle" && "$work/bazel" --output_user_root="$work/root" "$@"); }
bazel build --jobs=1 --lockfile_mode=off --color=no --curses=no \
  --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc \
  //gpu/sums > "$out/bazel.log" 2>&1 || { tail -30 "$out/bazel.log"; exit 1; }
# antt-core gets all of the memory.
bazel shutdown
tail -1 "$out/bazel.log"

echo "== antt-core, AnTT's main kernel"
core=$work/source/antt/target/release/antt-core
bin=$work/source/rattle/bazel-bin
python3.13 "$here/link.py" "$bin" "$out/chain" "$core" "$out/joined"

echo "== antt-core, AnTT's proved kernel"
# proved_kernel TERM [OPTION]...: its exit status, with what it says in $out/TERM.proved.log
proved_kernel() {
  local term=$1 status=0
  shift
  "$core" --kernel proved -j 4 --step-limit 400000000000 --memory-limit 10GiB --arena-nodes 2000000000 --allow-native-ext nat,char,string --allow-axioms Prim.Axiom.lem,Prim.Axiom.ac "$@" \
    "$bin/bazel/checked_linux_logic" "$out/joined/need" "$out/joined/$term.core.antt" > "$out/$term.proved.log" 2>&1 || status=$?
  echo $status
}
status=$(proved_kernel right --hashes --show Final.sum --show Final.launch_sum)
python3.13 - "$out/right.proved.log" "$status" << 'P'
import re, sys
text, status = open(sys.argv[1]).read(), sys.argv[2]
found = {name: (digest, axioms) for name, digest, axioms in re.findall(r'content hash of the statement of "Final\.(\w+)": (\w+);.*\n-- it rests on .*; axioms: (.*)\n', text)}
for name in ("sum", "launch_sum"):
    print(f"  Final.{name}: " + (f"axioms: {found[name][1]}, statement {found[name][0]}" if name in found else "NOT SHOWN"))
if status != "0" or not text.endswith("passed\n") or [axioms for _, axioms in found.values()] != ["none", "none"]:
    sys.exit(f"FAILED: antt-core ended with {status}, and nothing is recorded. See {sys.argv[1]}")
P
for term in the_other_kernel one_kernel_only; do
  status=$(proved_kernel $term)
  # Status 1 is a refusal. Others are a limit, a wrong call or a fault.
  if [ "$status" = 1 ] && grep -v '^--' "$out/$term.proved.log" | grep -qF '"Final.'; then
    echo "  refused, ${term//_/ }"
  else
    echo "FAILED: $term isn't refused, and nothing is recorded. antt-core ended with $status, see $out/$term.proved.log" >&2
    exit 1
  fi
done
python3.13 "$here/accepted.py" "$proved" --write
echo "ACCEPTED by both kernels, and recorded in accepted.txt"
