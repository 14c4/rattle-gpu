#!/usr/bin/env bash
# Checks upstream's proofs about its MIR optimizer, at the pinned commit, with upstream's own Bazel rules.
#
#   experiments/mir_optimizer/check_proofs.sh WORK_DIR theory|contracts|all        (after scripts/setup.sh; WORK_DIR takes about 30 GB)
#
#   theory      the theorems about MIR programs, in AnTT: `optimizing_composes` (RattleMirOptimizer) and `folding_composes` (RattleStaticReads)
#   contracts   Rattle's proofs of the crates that tools/mir_optimize calls, with what they depend on taken by its contracts, and tool/lemmas/Steps.antt
#   all         those, and the proofs of every crate of the compiler below them
#
# The proof results of the standard library and of its logic are taken from the release that scripts/setup.sh uses (`checked=take`), and not checked again.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
[ $# = 2 ] || { sed -n '2,10p' "$0"; exit 2; }
mkdir -p "$1"
work=$(cd "$1" && pwd)
optimizer=//compiler/backend/passes/optimize
statics=//compiler/backend/passes/statics
crates=("$optimizer:mir_optimizer_test" "$optimizer/apply:apply_test" "$optimizer/rewrite:rewrite_test" "$statics/pass:static_loads_test" //compiler/backend/build/theory:rewrite_theory_test //gpu/tool:optimizer_steps_test)
case $2 in
  theory) targets=(//compiler/backend/passes/common/theory //compiler/backend/passes/statics/theory) ;;
  contracts) targets=(--norun_validations "${crates[@]}") ;;
  all) targets=("${crates[@]}") ;;
  *) echo "theory, contracts or all?" >&2; exit 2 ;;
esac

mirror=${RATTLE_MIRROR:-https://github.com/suryarajendhran/rattle-builds/releases/download/rattle-3237c1496}
fetch() {
  [ -e "$3" ] || curl -fsSL --retry 3 -o "$3" "$1"
  echo "$2  $3" | sha256sum --check --status || { echo "$3 doesn't have the sha256 $2" >&2; exit 1; }
}
fetch https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64 7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c "$work/bazel"
fetch "$mirror/checked.tar.gz" 5e7eba556b6e8ea40790132df99c77328b25a58ea0beb02f2bbf1f9613d0f785 "$work/checked.tar.gz"
chmod +x "$work/bazel"
if [ ! -d "$work/source/rattle/build/checked" ]; then
  [ -d "$work/source" ] || git clone -q "${RATTLE_SRC:-$HOME/rattle-gpu-env/rattle/rattle}/.." "$work/source"
  mkdir -p "$work/source/rattle/build"
  cp "${RATTLE_HOME:-$HOME/.rattle}/bin/rattle" "$work/source/rattle/build/rattle"
  tar -xzf "$work/checked.tar.gz" --no-same-owner -C "$work/source/rattle/build"
fi
rm -rf "$work/source/rattle/gpu"
mkdir "$work/source/rattle/gpu"
cp -r "$here/tool" "$work/source/rattle/gpu/tool"

cd "$work/source/rattle"
"$work/bazel" --output_user_root="$work/root" build --define checked=take --lockfile_mode=off --color=no --curses=no --show_timestamps \
  --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc "${targets[@]}"
