#!/usr/bin/env bash
# Regenerates tests/shifts/cpu.txt: the CPU's wrapping shifts for the inputs in main.rs.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
R=${RATTLE_HOME:-$HOME/.rattle}
mkdir -p "$here/../../out"
library=()
for c in core os access heap global alloc std; do library+=("$c=$R/lib/$c.rti"); done
"$R/bin/rattle" build --unproved --crate-name shifts --output "$here/../../out/shifts" \
  --library-crates core,os,access,heap,global,alloc,std "${library[@]}" shifts=$here/main.rs,core,std >&2
"$here/../../out/shifts" > "$here/cpu.txt"
echo "wrote $here/cpu.txt"
