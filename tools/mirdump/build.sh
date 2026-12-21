#!/usr/bin/env bash
# Builds mirdump, which prints a .rtm file's MIR as text:  out/mirdump FILE.rtm [NAME-FILTER]
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
R=${RATTLE_HOME:-$HOME/.rattle}
S=${RATTLE_SRC:-$HOME/rattle-gpu-env/rattle/rattle}
C=$S/compiler
mkdir -p "$root/out"
library=()
for c in core os access heap global alloc std; do library+=("$c=$R/lib/$c.rti"); done
cd "$S"
"$R/bin/rattle" build --unproved --crate-name mirdump --output "$root/out/mirdump" \
  --library-crates core,os,access,heap,global,alloc,std "${library[@]}" \
  std_lemmas=$C/lemmas/std/src/lib.rt,core,std goal_lemmas=$C/lemmas/goals/src/lib.rt,core,std,std_lemmas \
  limits=$C/limits/src/lib.rt,core,std,goal_lemmas stack=$C/base/stack/src/lib.rt,core,std,goal_lemmas,limits \
  base=$C/base/src/lib.rt,core,std,goal_lemmas,std_lemmas,limits \
  encoding=$C/encoding/src/lib.rt,core,std,base,goal_lemmas,std_lemmas,limits \
  mir=$C/mir/src/lib.rt,core,std,base,stack,encoding,goal_lemmas,std_lemmas,limits \
  file_header=$C/cli/header/src/lib.rt,core,std,goal_lemmas \
  mirdump=$root/tools/mirdump/main.rs,core,std,base,encoding,mir,limits,file_header
echo "built $root/out/mirdump"
