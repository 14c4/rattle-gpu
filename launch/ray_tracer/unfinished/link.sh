#!/usr/bin/env bash
# Has antt-core check the link and all that rests on it, up to `Final.launch_pixels`, for the files that are here, and records them if it accepts (accepted.py).
#
#   link.sh WORK_DIR [REFINEMENT_DIR] [PROVED_DIR]       (default: out/refinement and out/proved, which scripts/check.sh leaves; about 5 minutes)
#
# WORK_DIR has the library proved from source and antt-core, by the steps 1 and 2 of README.md. Run nothing else beside this: it takes up to 12 GB.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../../.." && pwd)
work=$(cd "$1" && pwd)
refined=$(cd "${2:-$root/out/refinement}" && pwd)
proved=$(cd "${3:-$root/out/proved}" && pwd)
source ~/rattle-gpu-env/env.sh
out=$root/out/link
log=$out/log
mkdir -p "$out"
cd "$root"

echo "== the proofs about a thread and a launch"
python3 launch/thread/check.py "$refined" "$out/launch_thread" | grep -v "refused.*: ok$"
python3 launch/ray_tracer/statics.py "$proved/pixel" "$out/launch_statics" | tail -1
python3 launch/ray_tracer/thread/check.py "$refined" "$out/launch_statics" "$out/launch_thread" "$out/pixel_thread" | grep -v "refused.*: ok$"

# The launcher loads only the file that this proof is about.
python3 gpu/ptx_hash.py "$out/pixel_thread/kernel/files"

echo "== the crates, from source"
crates=$work/source/rattle/gpu
rm -rf "$crates/ask" "$crates/one_call" "$crates/gpu"
cp -r launch/ray_tracer/ask launch/ray_tracer/one_call "$crates"
mkdir "$crates/gpu"
cp -r gpu/src gpu/specs gpu/proofs "$crates/gpu"
cp -r "$here"/bazel/* "$crates"
# The kernel is at the end of upstream's `plain`.
rm -rf "$crates/plain_gpu/src" && cp -rL "$crates/../examples/ray_tracer/plain/src" "$crates/plain_gpu/src"
cat kernels/plain_gpu/pixel_kernel.rt >> "$crates/plain_gpu/src/lib.rt"
grep -rl "Rattle\.plain\." "$crates/plain_gpu" | xargs -r sed -i 's/\bRattle\.plain\./Rattle.plain_gpu./g'
(cd "$crates/.." && "$work/bazel" --output_user_root="$work/root" build --jobs=1 --lockfile_mode=off --color=no --curses=no \
  --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc \
  //gpu/gpu //gpu/one_call > "$out/bazel.log" 2>&1) || { tail -30 "$out/bazel.log"; exit 1; }
tail -1 "$out/bazel.log"

echo "== antt-core"
bin=$work/source/rattle/bazel-bin
term=$out/trimmed.core.antt
python3 "$here/trim.py" "$bin/gpu/one_call/one_call.verdict.cache" > "$term"
python3 "$here/join.py" >> "$term"
rm -rf "$out/thread_cache" "$out/need"
for part in launch_thread pixel_thread; do ANTT_CACHE_DIR=$out/thread_cache antt check "$out/$part/right/src" 2> /dev/null | tail -1; done
python3 "$here/closure.py" "$bin" "$out/need" "$term" "$out/thread_cache"
shown=(statics alone example checks threads example_thread pictures example_picture launch_pixels example_given example_given_launch)
options=(-j 4 --step-limit 400000000000 --memory-limit 10GiB --arena-nodes 2000000000 --allow-native-ext nat,char,string
  --allow-axioms Prim.Axiom.lem,Prim.Axiom.ac --hashes)
for name in "${shown[@]}"; do options+=(--show "Final.$name"); done
"$work/source/antt/target/release/antt-core" --kernel new "${options[@]}" "$bin/bazel/checked_linux_logic" "$out/need" "$term" > "$log" 2>&1 || true
# For each shown name, its axioms: none, but for the promise, which rests on excluded middle as `Launched` does.
python3 - "$log" "${shown[@]}" << 'P'
import re, sys
text, names = open(sys.argv[1]).read(), sys.argv[2:]
found = dict(re.findall(r'statement of "Final\.(\w+)".*\n-- it rests on .*; axioms: (.*)\n', text))
wrong = [name for name in names if found.get(name) != ('"Prim.Axiom.lem"' if name == "launch_pixels" else "none")]
for name in names:
    print(f"  Final.{name}: axioms: {found.get(name, 'NOT SHOWN')}")
if wrong or not text.endswith("passed\n"):
    print("\n".join(line[:500] for line in text.splitlines() if "refuses" in line or "antt-core:" in line)[:3000])
    sys.exit("FAILED: nothing is recorded")
P
python3 "$here/accepted.py" "$proved" --write
echo "ACCEPTED, and recorded in accepted.txt"
