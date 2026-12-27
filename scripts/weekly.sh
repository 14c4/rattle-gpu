#!/usr/bin/env bash
# The checks that take too long, or too much disk, for each pull request. .github/workflows/weekly.yml runs each part on a machine of its own.
#
#   scripts/weekly.sh launch       what launch/ checks of M6 without antt-core: a call, a thread, a launch, and that both programs of the ray tracer are as expected
#   scripts/weekly.sh link         the launch's proof made again from source and checked by antt-core with both of its kernels, for the files that accepted.txt names. 25 GB of disk, 15 GB of memory
#   scripts/weekly.sh sums         the same for the proof of a sum over several launches (M13), for the files that launch/sums/accepted.txt names. 20 GB of disk, 15 GB of memory
#   scripts/weekly.sh renderers    how far M10's checkers get with both f32 kernels (P18), with wrong versions
#   scripts/weekly.sh trees        the PTX of the speed test's UNPROVEN kernels with a tree comes out as committed, and has proofs from its MIR
#   scripts/weekly.sh programs     upstream's programs on rattle-ptx: none gives a wrong result, and tests/upstream/results.tsv is current
#   scripts/weekly.sh optimizer    upstream's proofs about its MIR optimizer, and wrong versions of it. 25 GB of disk
#
# Needs scripts/setup.sh's environment. Goes on after a failure if what follows doesn't need it. Ends with a line for each check, and GREEN or RED.
# `link`, `sums` and `optimizer` work in WEEKLY_WORK (default ~/rattle-gpu-weekly).
#
# A pass of `link` says that antt-core accepts `Final.launch_pixels` for the files here once more. It uses the compiler that setup.sh installs, so it isn't the
# reproduction that M11b asks for.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
work=${WEEKLY_WORK:-$HOME/rattle-gpu-weekly}
results=()
failed=0

# run WHAT COMMAND...: a check. need WHAT COMMAND...: one that all after it need.
run() {
  local what=$1 began=$SECONDS
  shift
  echo
  echo "== $what"
  if "$@"; then
    results+=("ok   | $what | $(((SECONDS - began + 30) / 60)) min")
  else
    results+=("FAIL | $what | $(((SECONDS - began + 30) / 60)) min")
    failed=1
    return 1
  fi
}
need() {
  run "$@" && return
  results+=("---- | what comes after it wasn't run | ")
  finish
}
# strictly FUNCTION: runs it in a bash of its own that stops at the first failure. `set -e` in a function does nothing if the function is called in a test, as
# `run` does.
export root work
strictly() { bash -c "set -euo pipefail; $(declare -f "$1"); $1"; }
finish() {
  echo
  echo "== weekly"
  printf '  %s\n' "${results[@]}"
  [ -z "${GITHUB_STEP_SUMMARY:-}" ] || { echo "| | $part | |"; echo "|---|---|---|"; printf '| %s |\n' "${results[@]}"; } >> "$GITHUB_STEP_SUMMARY"
  if [ $failed = 0 ]; then echo GREEN; else echo RED; fi
  exit $failed
}

# What launch/ reads: out/proved, and out/refinement with the proofs of `double` and the pixel kernel.
proofs() {
  need "rattle-ptx builds" scripts/build_rattle_ptx.sh
  need "the pixel kernel compiles" scripts/make_kernel.sh out/regen
  need "the kernels are proved" python3.13 tests/proved/run.py out/regen/pixel.ptx out/proved
  rm -rf out/refinement
  need "the PTX of double and of the pixel kernel does what its MIR says" python3.13 tests/refinement/run.py out/proved out/refinement double pixel_kernel
}

launch() {
  proofs
  run "a call of double" python3.13 launch/check.py out/launch
  run "a call of the ray tracer's kernel" python3.13 launch/ray_tracer/check.py out/proved/pixel out/launch_ray_tracer
  run "the launcher gives the memory of the example" python3.13 launch/ray_tracer/given.py out/launch_given
  need "a thread and a launch of double" python3.13 launch/thread/check.py out/refinement out/launch_thread
  need "the statics of the ray tracer's programs" python3.13 launch/ray_tracer/statics.py out/proved/pixel out/launch_statics
  run "a thread of the ray tracer's kernel" python3.13 launch/ray_tracer/thread/check.py out/refinement out/launch_statics out/launch_thread out/pixel_thread
  run "no function of the program is one that other threads could see" python3.13 launch/ray_tracer/quiet.py out/refinement out/launch_statics out/launch_thread out/launch_quiet
}

# Steps 1 and 2 of launch/ray_tracer/unfinished/README.md, in a folder that isn't there yet.
library() {
  [ ! -e "$work/link" ] || { echo "$work/link is there already; move it away" >&2; exit 1; }
  mkdir -p "$work/link"
  cd "$work/link"
  git clone -q "$HOME/rattle-gpu-env/rattle" source
  mkdir -p source/rattle/build source/rattle/gpu/gpu
  cp "$HOME/.rattle/bin/rattle" source/rattle/build/rattle
  curl -fsSL --retry 3 -o bazel https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64
  echo "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c  bazel" | sha256sum --check
  chmod +x bazel
  cd source/rattle/gpu
  cp -rL ../examples/ray_tracer/plain plain_gpu
  cp -rL ../examples/ray_tracer/optics ../examples/ray_tracer/lemmas .
  cat "$root/kernels/plain_gpu/pixel_kernel.rt" >> plain_gpu/src/lib.rt
  grep -rl "Rattle\.plain\." plain_gpu | xargs sed -i 's/\bRattle\.plain\./Rattle.plain_gpu./g'
  cp -r "$root/launch/ray_tracer/ask" "$root/launch/ray_tracer/one_call" .
  cp -r "$root"/gpu/{src,specs,proofs} gpu/
  cp -r "$root"/launch/ray_tracer/unfinished/bazel/* .
  cd ..
  "$work/link/bazel" --output_user_root="$work/link/root" build --jobs=1 --lockfile_mode=off --color=no --curses=no \
    --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc \
    //gpu/gpu //gpu/one_call
  # antt-core gets all of the memory.
  "$work/link/bazel" --output_user_root="$work/link/root" shutdown
}
antt_core() {
  cd "$work/link/source/antt"
  cargo build --release --locked --package antt-core
}

link() {
  proofs
  need "the library and the crates are proved from source" strictly library
  need "antt-core builds" strictly antt_core
  need "antt-core accepts the launch's proof" launch/ray_tracer/unfinished/link.sh "$work/link"
  run "it is for the files that accepted.txt had" git diff --exit-code HEAD -- launch/ray_tracer/unfinished/accepted.txt
  run "AnTT's proved kernel accepts it too" launch/ray_tracer/unfinished/proved_kernel.sh "$work/link"
  run "and refuses the seven wrong versions" launch/ray_tracer/unfinished/proved_kernel.sh "$work/link" --wrong
}

# As `library` and `antt_core`, in a folder of its own. link.sh builds the crate there, and with it upstream's library from source.
sums_tools() {
  [ ! -e "$work/sums" ] || { echo "$work/sums is there already; move it away" >&2; exit 1; }
  mkdir -p "$work/sums"
  cd "$work/sums"
  git clone -q "$HOME/rattle-gpu-env/rattle" source
  mkdir -p source/rattle/build
  cp "$HOME/.rattle/bin/rattle" source/rattle/build/rattle
  curl -fsSL --retry 3 -o bazel https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64
  echo "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c  bazel" | sha256sum --check
  chmod +x bazel
  cd source/antt
  cargo build --release --locked --package antt-core
}

sums() {
  need "rattle-ptx builds" scripts/build_rattle_ptx.sh
  need "the pixel kernel compiles" scripts/make_kernel.sh out/regen
  need "the kernels are proved" python3.13 tests/proved/run.py out/regen/pixel.ptx out/proved
  rm -rf out/refinement
  need "the PTX of double does what its MIR says" python3.13 tests/refinement/run.py out/proved out/refinement double
  need "the PTX of the sum's kernels does what its MIR says" python3.13 kernels/sums/prove_ptx.py out/proved out/sums_ptx
  need "antt-core builds" strictly sums_tools
  need "both of AnTT's kernels accept the sum's proof, with the library proved from source, and refuse two wrong ones" launch/sums/link.sh "$work/sums"
  run "it is for the files that accepted.txt had" git diff --exit-code HEAD -- launch/sums/accepted.txt
}

renderers() {
  proofs
  need "mir-optimize builds" python3.13 tools/mir_optimize/build.py
  need "what the optimizer wrote for walk is derived" python3.13 launch/optimized/derive/check.py out/refinement out/proved/calls/calls.mir out/launch_derive
  run "the f32 pixel kernel is proved" python3.13 kernels/f32_pixel/check.py &&
    run "its functions that are derived are those that are known" python3.13 launch/optimized/derive/coverage.py f32_pixel out/coverage_f32 --changed --long
  run "the f32 pixel kernel with a tree is proved" python3.13 kernels/bvh_pixel/check.py &&
    run "its functions that are derived are those that are known" python3.13 launch/optimized/derive/coverage.py bvh_pixel out/coverage_bvh --changed
}

trees() {
  need "rattle-ptx builds" scripts/build_rattle_ptx.sh
  need "mir-optimize builds" python3.13 tools/mir_optimize/build.py
  need "the kernels with a tree compile" python3.13 experiments/bvh_speed/build.py --ptx
  run "their PTX is as committed" python3.13 scripts/same_files.py experiments/bvh_speed/gpu
  run "the PTX of five of them does what its MIR says" python3.13 experiments/bvh_speed/prove_ptx.py
}

programs() {
  need "rattle-ptx builds" scripts/build_rattle_ptx.sh
  run "no program gives a wrong result, and results.tsv is current" python3.13 tests/upstream/run.py
}

optimizer() {
  mkdir -p "$work"
  for what in theory all verdict broken; do run "check_proofs.sh $what" experiments/mir_optimizer/check_proofs.sh "$work/optimizer" $what; done
}

part=${1:-}
case $#$part in
  1launch | 1link | 1sums | 1renderers | 1trees | 1programs | 1optimizer) ;;
  *) sed -n '2,19p' "$0" >&2; exit 2 ;;
esac
$part
finish
