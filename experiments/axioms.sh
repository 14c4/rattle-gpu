#!/usr/bin/env bash
# Builds each crate below through Rattle's proved steps, linked with a C function that stands in for the
# GPU, and checks how it ends (docs/EVIDENCE.md, E4). Takes a few seconds.
#
#   experiments/axioms.sh [OUT_DIR]      (default: out/axioms)
#
# Needs scripts/setup.sh's environment. The steps are rattle-run --proved's, plus an image and an axiom.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "${1:-$here/../out/axioms}"
out=$(cd "${1:-$here/../out/axioms}" && pwd)
home=${RATTLE_HOME:-$HOME/.rattle}
rattle=$home/bin/rattle
libs=core,os,access,heap,global,alloc,std

# prove CRATE_DIR WORK_DIR AXIOM: stops at the first step that fails, and says which one it was.
prove() (
  crate=$1 work=$2 stem=$2/app
  rm -rf "$work"
  mkdir -p "$work"
  step() {
    local step=$1 line words=()
    shift
    while IFS= read -r line; do
      if [ "$line" = @EXTRA@ ]; then
        words+=(--antt "Lib.antt=$crate/proofs/Lib.antt" --spec "Lib.antt=$crate/specs/Lib.antt")
        continue
      fi
      line=${line//@NAME@/app}
      line=${line//@OUT@/$stem}
      words+=("${line//@ROOT@/$crate/src/main.rt}")
      if [ ${#words[@]} = 1 ]; then words+=("$@"); fi
    done < "$home/toolchain/steps/$step.args"
    (cd "$home/toolchain/root" && "$rattle" "${words[@]}")
  }
  exports=()
  for c in ${libs//,/ }; do exports+=("$home/lib/$c.rtg"); done
  step bodies || { echo "FAILED: bodies"; exit; }
  step theorem || { echo "FAILED: theorem"; exit; }
  "$rattle" object --crate-name app --library-crates "$libs" --output "$stem.rto" "$stem.rtb" "${exports[@]}" \
    && "$rattle" imports --crate-name app --output "$stem.imports.o" "$stem.rto" \
    && cc -O2 "$stem.imports.o" "$crate/launch.c" -o "$work/image" || { echo "FAILED: image"; exit; }
  step verdict --image "$work/image" --axiom "$3" || { echo "FAILED: verdict"; exit; }
  "$stem.verdict"
  echo "EXIT: $?"
)

bad=0
# expect NAME WORK TEXT...: the log has to have every TEXT.
expect() {
  local name=$1 log=$out/$2.log text
  shift 2
  for text in "$@"; do
    if ! grep -qF -- "$text" "$log"; then
      echo "  WRONG  $name: no '$text' in $log"
      bad=1
      return
    fi
  done
  echo "  ok     $name"
}

# Two crates that differ from scene_by_reference in one place.
rm -rf "$out/crates"
mkdir -p "$out/crates"
cp -r "$here/scene_by_reference" "$out/crates/false_clause"
cp -r "$here/scene_by_reference" "$out/crates/repr_c"
# The first of the two is the import's.
sed -i '0,/things + 3/s//things + 4/' "$out/crates/false_clause/src/main.rt"
sed -i 's/^pub struct Scene/#[repr(C)]\n&/' "$out/crates/repr_c/src/main.rt"

prove "$here/axiom_test" "$out/launch" app::launch_double > "$out/launch.log" 2>&1 &
prove "$here/scene_by_slices" "$out/slices" app::launch_scene > "$out/slices.log" 2>&1 &
prove "$here/scene_by_reference" "$out/reference" app::launch_scene > "$out/reference.log" 2>&1 &
prove "$out/crates/false_clause" "$out/false_clause" app::launch_scene > "$out/false_clause.log" 2>&1 &
prove "$out/crates/repr_c" "$out/repr_c" app::launch_scene > "$out/repr_c.log" 2>&1 &
wait

expect "slices of numbers: a verdict with one axiom, and it runs" launch "EXIT: 42"
if ! cmp -s "$out/launch/app.verdict.axioms" "$here/axiom_test/app.verdict.axioms"; then
  echo "  WRONG  its axiom isn't the one in axiom_test/app.verdict.axioms"
  bad=1
fi
if [ "$(od -An -tu2 -j16 -N2 "$out/launch/app.verdict" | tr -d ' ')" != 3 ] || ! grep -qa 'ld-linux' "$out/launch/app.verdict"; then
  echo "  WRONG  the executable isn't a dynamically linked PIE"
  bad=1
fi
expect "a scene as a number and a slice: a verdict, and it runs" slices "EXIT: 42"
expect "&Scene: the theorem holds, and the verdict refuses it" reference \
  "FAILED: verdict" "its header reaches a tuple or a type with no \`repr\`"
expect "&Scene with repr(C): the verdict still refuses it" repr_c \
  "FAILED: verdict" "a type in its header has an invariant, a \`Model\`, an \`Owns\`"
expect "&Scene with a false clause: the theorem fails" false_clause \
  "FAILED: theorem" "length scene.now.things + 4"
exit $bad
