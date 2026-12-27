#!/usr/bin/env bash
# The project's gate: green means a change is done.
#
#   scripts/check.sh                   quick: two simulated pixels (about an hour on 4 cores)
#   scripts/check.sh --full            all nine pixels of docs/EVIDENCE.md, E6
#   scripts/check.sh --update-golden   accept a changed golden/pixel.ptx once every other check passes, and
#                                      changed small kernels and filter once those do
#   scripts/check.sh --group NAME      only the checks of a group, and what they need: backend, refinement, model or f32. May be given again.
#                                      refinement-1 and refinement-2 are the halves of refinement, for two machines
#
# scripts/ci/checks.tsv lists the checks, their groups and what each needs. One whose need failed is reported as not run, and that is RED too. The results
# are in out/results/ as well, for scripts/ci/gate.py.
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
#      pixel kernel's functions with a proof are those of golden/pixel_proofs.txt (survey.py). Each kernel's proof is about the kernel that was asked for (whose.py)
#   8. the proofs' model of PTX agrees with the simulator (tests/refinement/model.py)
#   9. the contract of gpu/'s launch is the kernel's own, as rattle-ptx writes it, and antt-core has accepted its
#      proof for these files (gpu/launch.py). The .ptx file in the pixel kernel's proof has the SHA-256 that the launcher
#      asks for (gpu/ptx_hash.py)
#  10. the f32 pixel kernel has a verdict with no axioms, its broken versions have none, and AnTT accepts the proof of its
#      optimized PTX, and refuses changed ones (kernels/f32_pixel). The files for a GPU come out as committed. In the simulator that PTX
#      gives the CPU's bytes for a few pixels (tests/f32_pixels)
#  11. the same of that kernel with a tree, whose broken versions get no verdict (kernels/bvh_pixel)
#  12. render_gpu is proved but for its axiom, and its launcher behaves on a fake driver (gpu/test.py)
#  13. what the optimizer wrote for `walk` of kernels/calls is derived from the verdict's MIR, and a launch's proof carries over
#      to it (launch/optimized, for M10). That is about `walk` alone
#  14. the two kernels of a sum over several launches have no proof with a mistake in them, and in the simulator launches
#      of them add up to the CPU's sum (kernels/sums/check.py). AnTT accepts the proofs of their PTX, and refuses
#      changed ones (kernels/sums/prove_ptx.py)
#  15. AnTT accepts the theorem that puts several launches together, and refuses changed versions (launch/chain/check.py)
#  16. the blur's two kernels, and that both passes together are the blur, have a verdict with no axioms, their broken versions have none, and
#      in the simulator they give a reference's bytes (kernels/blur/check.py). AnTT accepts the proofs of their PTX, and refuses changed
#      ones (kernels/blur/prove_ptx.py)
#  17. one launch of each kernel of the sum leaves what its contract says, and several leave the sum. AnTT accepts that, and refuses
#      changed versions (launch/sums/check.py). antt-core has accepted both halves of that proof as one, for these files (launch/sums/accepted.py). Their launcher does as it promises on a fake driver, and changed ones are found
#      (tests/sum_launch/run.py)
# Needs scripts/setup.sh's environment: RATTLE_HOME, RATTLE_SRC, ptxas and python3.13 on PATH.
set -uo pipefail

root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
usage() { echo "usage: scripts/check.sh [--full] [--update-golden] [--group backend|refinement|refinement-1|refinement-2|model|f32]..." >&2; exit 2; }
full=0
update=0
groups=()
while [ $# != 0 ]; do
  case $1 in
    --full) full=1 ;;
    --update-golden) update=1 ;;
    --group) shift; case ${1:-} in backend | refinement | refinement-1 | refinement-2 | model | f32) groups+=("$1") ;; *) usage ;; esac ;;
    *) usage ;;
  esac
  shift
done
if [ $update = 1 ]; then
  [ ${#groups[@]} = 0 ] || { echo "check: --update-golden needs every check, so it can't go with --group" >&2; exit 2; }
  [ "${GITHUB_ACTIONS:-}" != true ] || { echo "check: the CI never accepts new golden files" >&2; exit 2; }
fi

# The checks: `order` has their names, `wanted` those to run, and `state` what came of each: ok, FAIL or not run, with `why`.
declare -A group needs title wanted state why
order=()
while IFS=$'\t' read -r id in below what; do
  case $id in '' | '#'*) continue ;; esac
  order+=("$id")
  group[$id]=$in
  needs[$id]=${below/#-/}
  title[$id]=$what
done < scripts/ci/checks.tsv
want() {
  local id
  wanted[$1]=1
  for id in ${needs[$1]//,/ }; do want "$id"; done
}
name=all
[ ${#groups[@]} = 0 ] || name=$(IFS=+; echo "${groups[*]}")
[ ${#groups[@]} != 0 ] || groups=(backend refinement model f32)
# Each once, and `refinement` as its halves.
read -ra groups <<< "$(printf '%s\n' "${groups[@]}" | sed 's/^refinement$/refinement-1\nrefinement-2/' | awk '!seen[$0]++' | tr '\n' ' ')"
for id in "${order[@]}"; do
  for one in "${groups[@]}"; do [ "${group[$id]}" != "$one" ] || want "$id"; done
done

# A run that is stopped leaves no results.
mkdir -p out/results out/timing
results=out/results/$name.tsv
rm -f "$results"
simulated=0
proved_names=
codes=$(mktemp -d)
trap 'rm -rf "$codes"' EXIT

# can NAME: whether to run this check. If something that it needs hasn't passed, it is noted as not run.
can() {
  local id
  [ -n "${wanted[$1]:-}" ] || return 1
  for id in ${needs[$1]//,/ }; do
    [ "${state[$id]:-}" = ok ] || { state[$1]='not run'; why[$1]="needs $id"; return 1; }
  done
}
# result NAME STATUS: what came of it.
result() { if [ "$2" = 0 ]; then state[$1]=ok; else state[$1]=FAIL; fi; }
# check NAME STEP COMMAND...: runs a check that is one command.
check() {
  local id=$1
  shift
  can "$id" || return 1
  timed "$@"
  result "$id" $?
  [ "${state[$id]}" = ok ]
}
# passed: whether all that is wanted has passed.
passed() {
  local id
  for id in "${!wanted[@]}"; do [ "${state[$id]:-}" = ok ] || return 1; done
}
finish() {
  local id end=RED
  echo
  echo "== times"
  awk -F '\t' '{ printf "  %6.0f s, %6.0f s of processor time  %s\n", $3 - $2, $4, $1 }' "$times"
  echo
  echo "== check"
  for id in "${order[@]}"; do
    [ -n "${wanted[$id]:-}" ] || continue
    [ -n "${state[$id]:-}" ] || can "$id" || true
    [ -n "${state[$id]:-}" ] || { state[$id]='not run'; why[$id]="check.sh stopped before it"; }
    case ${state[$id]} in
      ok) why[$id]=; echo "  ok    ${title[$id]}" ;;
      FAIL) echo "  FAIL  ${title[$id]}${why[$id]:+ (${why[$id]})}" ;;
      *) echo "  ----  ${title[$id]} (not run: ${why[$id]})" ;;
    esac
  done
  [ -z "${1:-}" ] || echo "  ok    $1"
  ! passed || end=GREEN
  {
    printf 'commit\t%s\nfull\t%s\npixels\t%s\nproofs\t%s\ngroups\t%s\n' "$(git rev-parse HEAD)" "$full" "$simulated" "$proved_names" "${groups[*]}"
    for id in "${order[@]}"; do
      [ -z "${wanted[$id]:-}" ] || printf 'check\t%s\t%s\t%s\n' "$id" "${state[$id]}" "${why[$id]:-}"
    done
    printf 'end\t%s\n' "$end"
  } > "$results.part" && mv "$results.part" "$results"
  echo "$end"
  [ $end = GREEN ]
  exit $?
}

# timed NAME COMMAND...: runs the command and gives its exit status. Adds a line to out/timing/stages.tsv: when it began and ended, its processor time with
# that of all it started, and the status. Steps that run side by side share the processors, so their times don't add up to the whole.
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

rm -f out/proved.log out/refinement.log out/model.log

if [ -n "${wanted[build]:-}" ]; then
  echo "== build rattle-ptx"
  check build 'build rattle-ptx' scripts/build_rattle_ptx.sh || finish
fi

golden_changed=0
if [ -n "${wanted[pixel-kernel]:-}" ]; then
  echo "== rebuild the pixel kernel"
  rm -rf out/regen
  check pixel-kernel 'make the pixel kernel' scripts/make_kernel.sh out/regen || finish
fi
if can ptxas; then
  [ -f out/regen/pixel.cubin ] && [ -f out/regen/pixel.sm_75.cubin ] \
    && ! grep -qi 'warning\|error' out/regen/ptxas.log out/regen/ptxas.sm_75.log
  result ptxas $?
  why[ptxas]="see out/regen/ptxas*.log"
  echo "   $(grep -m1 -E 'Used [0-9]+ registers' out/regen/ptxas.log | sed 's/ptxas info *: //')"
  echo "   radiance: $(grep -A1 'Tracer__radiance' out/regen/ptxas.log | tail -1 | sed 's/^ *//')"
fi
if can golden-pixel; then
  if cmp -s out/regen/pixel.ptx golden/pixel.ptx; then
    result golden-pixel 0
  else
    golden_changed=1
    title[golden-pixel]="pixel.ptx differs from golden/pixel.ptx"
    result golden-pixel $((1 - update))
    if [ $update = 1 ]; then title[golden-pixel]+=" (accepted with --update-golden if all else passes)"; else why[golden-pixel]="if intended, rerun with --update-golden"; fi
  fi
fi

if can launcher; then
  echo "== launcher"
  cc -O2 -Wall -Wextra -Werror -o build/gpu_run launcher/gpu_run.c -ldl \
    && build/gpu_run out/regen/pixel.ptx pixel golden/stairs_64x48.dump --dry-run
  result launcher $?
fi

echo "== simulation and proofs"
options=()
[ $update = 1 ] && options+=(--update-golden)
[ $full = 1 ] && options+=(--full)
check sin-cos 'sin_cos' python3.13 tests/trig/sim_trig.py out/regen/pixel.ptx
check small-kernels 'small kernels' python3.13 tests/kernels/run.py out/regen ${options[@]+"${options[@]}"}
# What refused.rs gives is never run.
check uniform 'uniform registers' python3.13 tools/uniform.py out/regen/pixel.ptx out/regen/filter/filter.ptx $(ls out/regen/kernels/*.ptx 2> /dev/null | grep -v refused)
check fake-driver 'launcher on a fake driver' python3.13 tests/launcher/run.py build/gpu_run out/launcher
check gpu-model 'GPU model script on a fake driver' python3.13 tests/gpu_model/test.py out/gpu_model_test

# Beside the pixels, since each takes a minute or so. A subshell can't set `state`, so each step leaves its status in a file.
proofs() {
  local golden=()
  [ $update = 1 ] && golden+=(--update-golden)
  timed proved python3.13 tests/proved/run.py out/regen/pixel.ptx out/proved ${golden[@]+"${golden[@]}"} > out/proved.log 2>&1
  echo $? > "$codes/proved"
  [ "$(cat "$codes/proved")" = 0 ] || return
  # All of them in one run, or those of one part. Then nothing may be left of an earlier run: with names, run.py keeps AnTT's cache.
  local part=all only=()
  [ -n "${wanted[refinement-1]:-}" ] || part=2
  [ -n "${wanted[refinement-2]:-}" ] || part=1
  if [ $part != all ]; then
    mapfile -t only < <(python3.13 scripts/ci/proofs.py part $part)
    [ ${#only[@]} != 0 ] || { echo "no proofs in part $part" > out/refinement.log; echo 1 > "$codes/refinement"; return; }
    rm -rf out/refinement
  fi
  timed "refinement${only[*]+, part $part}" python3.13 tests/refinement/run.py out/proved out/refinement ${only[@]+"${only[@]}"} > out/refinement.log 2>&1 \
    && python3.13 scripts/ci/proofs.py passed out/refinement.log $part > "$codes/names" 2>> out/refinement.log
  echo $? > "$codes/refinement"
  [ -n "${wanted[survey]:-}" ] || return 0
  # It may write golden/pixel_proofs.txt, which mustn't happen after a failure.
  [ $update = 0 ] || [ "$(cat "$codes/refinement")" = 0 ] || return
  timed survey python3.13 tests/refinement/survey.py out/proved out/refinement ${golden[@]+"${golden[@]}"} >> out/refinement.log 2>&1
  echo $? > "$codes/survey"
}
proofs= model= pids=() pixels=()
if can proved; then
  proofs &
  proofs=$!
fi
if can model; then
  timed 'PTX model' python3.13 tests/refinement/model.py out/model > out/model.log 2>&1 &
  model=$!
fi
if can pixels; then
  if [ $full = 1 ]; then pixels=(0 667 975 1290 1720 1945 2285 2395 2920); else pixels=(0 2285); fi
  mkdir -p out/sim
  for p in "${pixels[@]}"; do
    timed "pixel $p" python3.13 tools/ptxsim.py out/regen/pixel.ptx pixel golden/stairs_64x48.dump "$p" > "out/sim/$p.log" 2>&1 &
    pids+=($!)
  done
  sim_status=0
  for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then
      cat "out/sim/${pixels[$i]}.log"
      simulated=$((simulated + 1))
    else
      sim_status=1
      echo "pixel ${pixels[$i]}: failed"
      tail -5 "out/sim/${pixels[$i]}.log"
    fi
  done
  title[pixels]="${#pixels[@]} simulated pixels equal the CPU's bytes"
  why[pixels]="see out/sim/"
  result pixels $sim_status
fi
if [ -n "$proofs" ]; then
  wait "$proofs"
  for id in proved survey; do
    [ ! -s "$codes/$id" ] || result $id "$(cat "$codes/$id")"
  done
  for id in refinement-1 refinement-2; do
    [ -z "${wanted[$id]:-}" ] || [ ! -s "$codes/refinement" ] || result $id "$(cat "$codes/refinement")"
  done
  [ ! -s "$codes/names" ] || proved_names=$(cat "$codes/names")
  if [ -z "${state[survey]:-}" ] && [ "${state[refinement-1]:-}" = FAIL ]; then state[survey]='not run'; why[survey]="needs refinement-1, with --update-golden"; fi
  title[survey]="$(sed -n '1s/ .*//p' golden/pixel_proofs.txt) of the pixel kernel's functions have a proof, as golden/pixel_proofs.txt says"
fi
check whose-1 'whose proofs, part 1' python3.13 tests/refinement/whose.py out/proved out/refinement 1
check whose-2 'whose proofs, part 2' python3.13 tests/refinement/whose.py out/proved out/refinement 2
check sums 'sums' python3.13 kernels/sums/check.py out/proved out/sums
check sums-ptx 'PTX proofs of the sums' python3.13 kernels/sums/prove_ptx.py out/proved out/sums_ptx
check launch-contract 'launch contract' python3.13 gpu/launch.py out/proved out/gpu_launch
check ptx-hash 'hash of the PTX' python3.13 gpu/ptx_hash.py out/refinement/pixel_kernel/files
check launch-chain 'launches in a chain' python3.13 launch/chain/check.py out/refinement out/launch_chain
check sums-launch 'launches of the sum' python3.13 launch/sums/check.py out/refinement out/launch_chain out/sums_ptx out/sums_launch
check sums-accepted 'what antt-core accepted of the sum' python3.13 launch/sums/accepted.py out/proved
if [ -n "$model" ]; then
  wait "$model"
  result model $?
fi
# After the others, since AnTT takes several gigabytes here too.
check render-gpu 'render_gpu without a GPU' python3.13 gpu/test.py out/gpu
check sum-launcher 'the launcher of the sum without a GPU' python3.13 tests/sum_launch/run.py out/sum_launch
check blur 'blur' python3.13 kernels/blur/check.py out/blur
check blur-ptx 'PTX proofs of the blur' python3.13 kernels/blur/prove_ptx.py out/blur/proved out/blur_ptx
check blur-mir 'changed MIR of the blur' python3.13 kernels/blur/changed_mir.py out/blur/proved out/blur_mir
check mir-optimize 'build mir-optimize' python3.13 tools/mir_optimize/build.py
check f32-kernel 'f32 kernel' python3.13 kernels/f32_pixel/check.py --broken
check f32-ptx 'f32 PTX proof' python3.13 kernels/f32_pixel/prove_ptx.py
# After the proof, which compares the PTX with the committed file: this writes that file again.
check f32-files 'f32 GPU files' python3.13 kernels/f32_pixel/make_gpu_files.py
check f32-pixels 'f32 pixels, simulated' python3.13 tests/f32_pixels/run.py f32_pixel
check f32-golden 'f32 files as committed' python3.13 scripts/same_files.py kernels/f32_pixel/gpu
check tree-kernel 'tree kernel' python3.13 kernels/bvh_pixel/check.py --broken
check tree-files 'tree GPU files' python3.13 kernels/bvh_pixel/make_gpu_files.py
check tree-ptx 'tree PTX proof' python3.13 kernels/bvh_pixel/prove_ptx.py
check tree-pixels 'tree pixels, simulated' python3.13 tests/f32_pixels/run.py bvh_pixel
check tree-golden 'tree files as committed' git diff --quiet HEAD -- kernels/bvh_pixel/gpu
check m10-join 'M10, the join' python3.13 launch/optimized/check.py out/refinement out/launch_optimized
check m10-derived 'M10, walk is derived' python3.13 launch/optimized/derive/check.py out/refinement out/proved/calls/calls.mir out/launch_derive
for log in out/proved.log out/model.log out/refinement.log; do [ ! -f $log ] || cat $log; done

if [ $golden_changed = 1 ] && passed; then
  cp out/regen/pixel.ptx golden/pixel.ptx
  cp out/regen/ptxas.log golden/ptxas.log
  finish "golden/pixel.ptx and golden/ptxas.log updated"
fi
finish
