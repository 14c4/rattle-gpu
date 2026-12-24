#!/usr/bin/env bash
# Builds rattle-ptx with a Rattle compiler, against the compiler's own crates from upstream's source.
#   RATTLE_HOME  the compiler (default ~/.rattle, as setup.sh installs it)
#   RATTLE_SRC   upstream's rattle/ folder, at commit 3237c1496 (default ~/rattle-gpu-env/rattle/rattle)
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
R=${RATTLE_HOME:-$HOME/.rattle}
S=${RATTLE_SRC:-$HOME/rattle-gpu-env/rattle/rattle}
L=$R/lib
C=$S/compiler
out=${1:-$here/build/rattle-ptx}
mkdir -p "$(dirname "$out")"
libs=core,os,access,heap,global,alloc,std
library=()
for c in core os access heap global alloc std; do library+=("$c=$L/$c.rti"); done
cd "$S"
"$R/bin/rattle" build --unproved --crate-name rattle_ptx --output "$out" --library-crates "$libs" \
  --threads "${THREADS:-$(nproc)}" "${library[@]}" \
  std_lemmas=$C/lemmas/std/src/lib.rt,core,std \
  goal_lemmas=$C/lemmas/goals/src/lib.rt,core,std,std_lemmas \
  limits=$C/limits/src/lib.rt,core,std,goal_lemmas \
  stack=$C/base/stack/src/lib.rt,core,std,goal_lemmas,limits \
  base=$C/base/src/lib.rt,core,std,goal_lemmas,std_lemmas,limits \
  encoding=$C/encoding/src/lib.rt,core,std,base,goal_lemmas,std_lemmas,limits \
  mir=$C/mir/src/lib.rt,core,std,base,stack,encoding,goal_lemmas,std_lemmas,limits \
  layout=$C/backend/abi/layout/src/lib.rt,core,std,base,stack,goal_lemmas,std_lemmas,limits,mir \
  file_header=$C/cli/header/src/lib.rt,core,std,goal_lemmas \
  rattle_ptx=$here/rattle-ptx/src/main.rs,core,std,base,encoding,mir,layout,limits,file_header
echo "built $out"
