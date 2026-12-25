#!/usr/bin/env bash
# The project's gate: green means a change is done.
#
#   scripts/check.sh                   quick: two simulated pixels (about 35 minutes on 4 cores)
#   scripts/check.sh --full            all nine pixels of docs/EVIDENCE.md, E6
#   scripts/check.sh --update-golden   accept a changed golden/pixel.ptx once every other check passes, and
#                                      changed small kernels and filter once those do
#
# Steps:
#   1. rattle-ptx builds, and compiles the pixel kernel from upstream's source. ptxas accepts the PTX with no
#      warnings, and it equals golden/pixel.ptx
#   2. the launcher compiles and dry-runs
#   3. in the simulator, these equal the CPU's bytes: sin_cos at large angles (tests/trig), the small kernels and
#      the filter (tests/kernels), and pixels of the ray tracer
#   4. ptxas keeps no counter of a loop with a call in a uniform register (tools/uniform.py)
#   5. the launcher behaves on a fake driver (tests/launcher), and so does the script that compares the model of PTX
#      with a GPU (tests/gpu_model)
#   6. the MIR of a proved build gives the same PTX, and broken kernels get no verdict (tests/proved)
#   7. AnTT accepts the proofs that rattle-ptx writes for the small kernels there and for functions of the pixel
#      kernel, and refuses changed ones (tests/refinement/run.py). A kernel's proof covers its whole .ptx file. The
#      pixel kernel's functions with a proof are those of golden/pixel_proofs.txt (survey.py)
#   8. the proofs' model of PTX agrees with the simulator (tests/refinement/model.py)
#   9. the contract of gpu/'s launch is the kernel's own, as rattle-ptx writes it, and antt-core has accepted its
#      proof for these files (gpu/launch.py). The .ptx file in the pixel kernel's proof has the SHA-256 that the launcher
#      asks for (gpu/ptx_hash.py)
#  10. the f32 pixel kernel has a verdict with no axioms, and AnTT accepts the proof of its optimized PTX, and refuses
#      changed ones (kernels/f32_pixel/check.py and prove_ptx.py)
#  11. the same of that kernel with a tree, whose broken versions get no verdict (kernels/bvh_pixel)
# Needs scripts/setup.sh's environment: RATTLE_HOME, RATTLE_SRC, ptxas and python3.13 on PATH.
set -uo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
full=0
update=0
for arg in "$@"; do
  case $arg in
    --full) full=1 ;;
    --update-golden) update=1 ;;
    *) echo "usage: scripts/check.sh [--full] [--update-golden]" >&2; exit 2 ;;
  esac
done

results=()
failed=0
pass() { results+=("  ok    $1"); }
fail() { results+=("  FAIL  $1"); failed=1; }
finish() {
  echo
  echo "== times"
  awk -F '\t' '{ printf "  %6.0f s, %6.0f s of processor time  %s\n", $3 - $2, $4, $1 }' "$times"
  echo
  echo "== check"
  printf '%s\n' "${results[@]}"
  if [ $failed = 0 ]; then echo "GREEN"; else echo "RED"; fi
  exit $failed
}

# timed NAME COMMAND...: runs the command and gives its exit status. Adds a line to out/timing/stages.tsv: when it began and ended, its processor time with
# that of all it started, and the status. Steps that run side by side share the processors, so their times don't add up to the whole.
mkdir -p out/timing
times=out/timing/stages.tsv
: > "$times"
timed() {
  local name=$1 began=$EPOCHREALTIME status used TIMEFORMAT='%U %S'
  shift
  { used=$({ time "$@" >&3 2>&4 3>&- 4>&-; } 2>&1); } 3>&1 4>&2
  status=$?
  printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$began" "$EPOCHREALTIME" "$(awk '{ print $1 + $2 }' <<< "$used")" "$status" >> "$times"
  return "$status"
}

for tool in ptxas python3.13 cc antt; do
  command -v "$tool" > /dev/null || { echo "check: $tool isn't on PATH; run scripts/setup.sh, then . ~/rattle-gpu-env/env.sh" >&2; exit 2; }
done
[ -x "${RATTLE_HOME:-$HOME/.rattle}/bin/rattle" ] || { echo "check: no Rattle compiler; run scripts/setup.sh" >&2; exit 2; }
[ -d "${RATTLE_SRC:-$HOME/rattle-gpu-env/rattle/rattle}/compiler" ] || { echo "check: no upstream source; run scripts/setup.sh" >&2; exit 2; }

echo "== build rattle-ptx"
if timed 'build rattle-ptx' scripts/build_rattle_ptx.sh; then pass "rattle-ptx builds"; else fail "rattle-ptx builds"; finish; fi

echo "== rebuild the pixel kernel"
rm -rf out/regen
if timed 'make the pixel kernel' scripts/make_kernel.sh out/regen; then
  pass "rattle-ptx compiles the pixel kernel with nothing refused"
else
  fail "rattle-ptx compiles the pixel kernel with nothing refused"
  finish
fi
if [ -f out/regen/pixel.cubin ] && [ -f out/regen/pixel.sm_75.cubin ] \
   && ! grep -qi 'warning\|error' out/regen/ptxas.log out/regen/ptxas.sm_75.log; then
  pass "ptxas accepts it for sm_75 and sm_89 with no warnings"
else
  fail "ptxas accepts it for sm_75 and sm_89 with no warnings (see out/regen/ptxas*.log)"
fi
echo "   $(grep -m1 -E 'Used [0-9]+ registers' out/regen/ptxas.log | sed 's/ptxas info *: //')"
echo "   radiance: $(grep -A1 'Tracer__radiance' out/regen/ptxas.log | tail -1 | sed 's/^ *//')"

golden_changed=0
if cmp -s out/regen/pixel.ptx golden/pixel.ptx; then
  pass "pixel.ptx equals golden/pixel.ptx"
else
  golden_changed=1
  if [ $update = 1 ]; then
    pass "pixel.ptx differs from golden/pixel.ptx (accepted with --update-golden if all else passes)"
  else
    fail "pixel.ptx differs from golden/pixel.ptx: if intended, rerun with --update-golden"
  fi
fi

echo "== launcher"
if cc -O2 -Wall -Wextra -Werror -o build/gpu_run launcher/gpu_run.c -ldl \
   && build/gpu_run out/regen/pixel.ptx pixel golden/stairs_64x48.dump --dry-run; then
  pass "gpu_run builds and dry-runs"
else
  fail "gpu_run builds and dry-runs"
fi

echo "== simulation"
if timed 'sin_cos' python3.13 tests/trig/sim_trig.py out/regen/pixel.ptx; then
  pass "sin_cos at 8 angles equals the CPU, 128-bit paths included"
else
  fail "sin_cos at 8 angles equals the CPU, 128-bit paths included"
fi
options=()
[ $update = 1 ] && options+=(--update-golden)
[ $full = 1 ] && options+=(--full)
if timed 'small kernels' python3.13 tests/kernels/run.py out/regen ${options[@]+"${options[@]}"}; then
  pass "the small kernels and the filter: CPU, interpreter and simulator agree, and golden/ is current"
else
  fail "the small kernels and the filter: CPU, interpreter and simulator agree, and golden/ is current"
fi
# What refused.rs gives is never run.
if timed 'uniform registers' python3.13 tools/uniform.py out/regen/pixel.ptx out/regen/filter/filter.ptx $(ls out/regen/kernels/*.ptx | grep -v refused); then
  pass "no loop with a call keeps its counter in a register that a GPU's threads share"
else
  fail "no loop with a call keeps its counter in a register that a GPU's threads share"
fi
if timed 'launcher on a fake driver' python3.13 tests/launcher/run.py build/gpu_run out/launcher; then
  pass "gpu_run reads, runs and compares as expected, on a fake driver"
else
  fail "gpu_run reads, runs and compares as expected, on a fake driver"
fi
if timed 'GPU model script on a fake driver' python3.13 tests/gpu_model/test.py out/gpu_model_test; then
  pass "the random programs for a GPU pass and fail as expected, on a fake driver"
else
  fail "the random programs for a GPU pass and fail as expected, on a fake driver"
fi
if [ $full = 1 ]; then pixels=(0 667 975 1290 1720 1945 2285 2395 2920); else pixels=(0 2285); fi
mkdir -p out/sim
# Beside the pixels, since each takes a minute or so.
rm -f out/refinement.log
(
  golden=()
  [ $update = 1 ] && golden+=(--update-golden)
  timed proved python3.13 tests/proved/run.py out/regen/pixel.ptx out/proved ${golden[@]+"${golden[@]}"} > out/proved.log 2>&1 || exit 1
  timed refinement python3.13 tests/refinement/run.py out/proved out/refinement > out/refinement.log 2>&1 || exit 2
  timed survey python3.13 tests/refinement/survey.py out/proved out/refinement ${golden[@]+"${golden[@]}"} >> out/refinement.log 2>&1 || exit 2
) &
proved=$!
timed 'PTX model' python3.13 tests/refinement/model.py out/model > out/model.log 2>&1 &
model=$!
pids=()
for p in "${pixels[@]}"; do
  timed "pixel $p" python3.13 tools/ptxsim.py out/regen/pixel.ptx pixel golden/stairs_64x48.dump "$p" > "out/sim/$p.log" 2>&1 &
  pids+=($!)
done
sim_ok=1
for i in "${!pids[@]}"; do
  if wait "${pids[$i]}"; then
    cat "out/sim/${pixels[$i]}.log"
  else
    sim_ok=0
    echo "pixel ${pixels[$i]}: failed"
    tail -5 "out/sim/${pixels[$i]}.log"
  fi
done
if [ $sim_ok = 1 ]; then
  pass "${#pixels[@]} simulated pixels equal the CPU's bytes"
else
  fail "simulated pixels equal the CPU's bytes (see out/sim/)"
fi
wait "$proved"
proved_status=$?
if [ $proved_status = 0 ] || [ $proved_status = 2 ]; then
  pass "the pixel kernel is proved, and the verdict's MIR gives the same PTX"
else
  fail "the pixel kernel is proved, and the verdict's MIR gives the same PTX"
fi
proofs=$(sed -n '1s/ .*//p' golden/pixel_proofs.txt)
small=$(ls golden/proved/*.ptx | wc -l)
if [ $proved_status = 0 ]; then
  pass "the PTX of $small small kernels and of $proofs of the pixel kernel's functions does what its MIR says, by the proofs that rattle-ptx wrote, and changed ones have none"
else
  fail "the PTX of $small small kernels and of $proofs of the pixel kernel's functions does what its MIR says, by the proofs that rattle-ptx wrote, and changed ones have none"
fi
if [ $proved_status = 0 ] || [ $proved_status = 2 ]; then
  if timed 'launch contract' python3.13 gpu/launch.py out/proved out/gpu_launch; then
    pass "the contract of launch_pixels is the kernel's own, as rattle-ptx writes it, and antt-core has accepted its proof"
  else
    fail "the contract of launch_pixels is the kernel's own, as rattle-ptx writes it, and antt-core has accepted its proof"
  fi
fi
if [ $proved_status = 0 ]; then
  if timed 'hash of the PTX' python3.13 gpu/ptx_hash.py out/refinement/pixel_kernel/files; then
    pass "the pixel kernel's PTX has one SHA-256 in its proof, in golden/ and in the launcher"
  else
    fail "the pixel kernel's PTX has one SHA-256 in its proof, in golden/ and in the launcher"
  fi
fi
if wait "$model"; then
  pass "the proof's model of PTX and the simulator agree on random functions, and broken models don't"
else
  fail "the proof's model of PTX and the simulator agree on random functions, and broken models don't"
fi
# After the others, since AnTT takes several gigabytes here too.
if timed 'build mir-optimize' python3.13 tools/mir_optimize/build.py && timed 'f32 kernel' python3.13 kernels/f32_pixel/check.py &&
  timed 'f32 PTX proof' python3.13 kernels/f32_pixel/prove_ptx.py; then
  pass "the f32 pixel kernel is proved, and its optimized PTX does what its optimized MIR says"
else
  fail "the f32 pixel kernel is proved, and its optimized PTX does what its optimized MIR says"
fi
if timed 'tree kernel' python3.13 kernels/bvh_pixel/check.py --broken && timed 'tree GPU files' python3.13 kernels/bvh_pixel/make_gpu_files.py &&
  timed 'tree PTX proof' python3.13 kernels/bvh_pixel/prove_ptx.py &&
  git diff --quiet HEAD -- kernels/bvh_pixel/gpu; then
  pass "the f32 pixel kernel with a tree is proved, and its optimized PTX does what its optimized MIR says"
else
  fail "the f32 pixel kernel with a tree is proved, and its optimized PTX does what its optimized MIR says"
fi
cat out/proved.log out/model.log
[ ! -f out/refinement.log ] || cat out/refinement.log

if [ $update = 1 ] && [ $golden_changed = 1 ] && [ $failed = 0 ]; then
  cp out/regen/pixel.ptx golden/pixel.ptx
  cp out/regen/ptxas.log golden/ptxas.log
  pass "golden/pixel.ptx and golden/ptxas.log updated"
fi
finish
