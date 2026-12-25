#!/usr/bin/env bash
# Checks upstream's proofs about its MIR optimizer, at the pinned commit, with upstream's own Bazel rules.
#
#   experiments/mir_optimizer/check_proofs.sh WORK_DIR theory|contracts|all        (after scripts/setup.sh)
#
#   theory      the theorems about MIR programs, in AnTT, from nothing and with no cache: `optimizing_composes` (RattleMirOptimizer) and
#               `folding_composes` (RattleStaticReads). Then copies of both with a premise of one rule taken out, which must not pass. A minute
#   contracts   Rattle's proofs of the crates whose functions tools/mir_optimize calls, and tool/lemmas/Steps.antt. What they depend on is taken by its contracts
#   all         those, and the proofs of every crate of the compiler below them
#
# The last two use upstream's Bazel rules, which build AnTT first (10 minutes). They take the proof results of the standard library and of its logic from
# the release that scripts/setup.sh uses (`checked=take`), and don't check them again.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
[ $# = 2 ] || { sed -n '2,14p' "$0"; exit 2; }
mkdir -p "$1"
work=$(cd "$1" && pwd)
optimizer=//compiler/backend/passes/optimize
statics=//compiler/backend/passes/statics
crates=("$optimizer:mir_optimizer_test" "$optimizer/apply:apply_test" "$optimizer/rewrite:rewrite_test" "$statics/pass:static_loads_test" //compiler/backend/build/theory:rewrite_theory_test //gpu/tool:optimizer_steps_test)
case $2 in
  theory) targets=() ;;
  contracts) targets=("${crates[@]}") ;;
  all) targets=() ;;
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
registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc
if [ $2 = all ]; then
  # Upstream's crates have `proves_on_build = False`, so nothing proves one unless its own test is named.
  mapfile -t targets < <(python3.13 - "${crates[@]}" <<'PY'
import re, sys
tests = {}

def visit(label):
    package, _, name = label[2:].partition(":")
    name = name or package.split("/")[-1]
    if package.startswith("library/") or f"//{package}:{name}" in tests:
        return
    with open(f"{package}/BUILD.bazel") as file:
        rules = re.findall(r"^\w+\((.*?)^\)", file.read(), re.S | re.M)
    rule = next(rule for rule in rules if f'name = "{name}"' in rule)
    proofs = [re.search(r'name = "([^"]+)"', it)[1] for it in rules if f'crate = ":{name}"' in it]
    if not proofs and "proves_on_build" in rule:
        sys.exit(f"nothing proves //{package}:{name}")
    # A crate without a test is proved when it is built.
    tests[f"//{package}:{name}"] = f"//{package}:{(proofs or [name])[0]}"
    below = re.search(r"(?<!\w)deps = \[(.*?)\]", rule, re.S)
    for dep in re.findall(r'"([^"]+)"', below[1] if below else ""):
        visit(dep if dep.startswith("//") else f"//{package}{dep}")

for test in sys.argv[1:]:
    visit(test.removesuffix("_test"))
print("\n".join(tests.values()))
PY
  )
  [ ${#targets[@]} -gt ${#crates[@]} ]
  echo "${#targets[@]} crates"
fi
if [ $2 != theory ]; then
  exec "$work/bazel" --output_user_root="$work/root" build --define checked=take --lockfile_mode=off --color=no --curses=no --show_timestamps --registry=$registry "${targets[@]}"
fi

# A library that upstream's rules make of its table of system calls.
if [ ! -d build/call-table ]; then
  "$work/bazel" --output_user_root="$work/root" fetch --lockfile_mode=off --color=no --curses=no --registry=$registry @call_table//:all > "$work/fetch.log" 2>&1 ||
    { tail "$work/fetch.log" >&2; exit 1; }
  mkdir -p build/call-table
  cp -rL "$("$work/bazel" --output_user_root="$work/root" info --lockfile_mode=off --registry=$registry output_base 2> /dev/null)/external/+call_table+call_table/src" build/call-table/
fi
passes=compiler/backend/passes
for library in common statics; do
  antt check --no-cache "$passes/$library/theory/src" > "$work/$library.log" 2>&1 || { tail "$work/$library.log" >&2; exit 1; }
  # A project file has to allow an axiom by its name, and these allow none.
  if grep -q axiom "$work/$library.log" "$passes/$library/theory/antt-project.json"; then echo "$library: it has an axiom" >&2; exit 1; fi
  tail -1 "$work/$library.log"
done
# Beside the right ones, since they name the libraries below them by paths.
wrong() {
  rm -rf "$passes/$1/wrong"
  cp -r "$passes/$1/theory" "$passes/$1/wrong"
  python3.13 - "$passes/$1/wrong/src/$2" "$3" <<'PY'
import sys
path, premise = sys.argv[1:]
text = open(path).read()
if premise not in text:
    sys.exit(f"{path} has no {premise!r}")
open(path, "w").write(text.replace(premise, "", 1))
PY
  if antt check --no-cache "$passes/$1/wrong/src" > "$work/wrong.log" 2>&1; then echo "accepted without \`$4\`" >&2; exit 1; fi
  grep -q '[1-9][0-9]* not, in' "$work/wrong.log" || { tail "$work/wrong.log" >&2; exit 1; }
  echo "refused without \`$4\`"
  rm -rf "$passes/$1/wrong"
}
wrong common Copying.antt "        → is_pure (old_context (names host g)) e ≡ true
" "is_pure"
wrong statics Folded.antt "  pub read_only : item.writable ≡ false
" "read_only"
