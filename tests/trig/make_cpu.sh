#!/usr/bin/env bash
# Regenerates tests/trig/cpu.txt: the CPU's f64::sin_cos bits for the angles in main.rs.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
R=${RATTLE_HOME:-$HOME/.rattle}
mkdir -p "$here/../../out"
library=()
for c in core os access heap global alloc std; do library+=("$c=$R/lib/$c.rti"); done
"$R/bin/rattle" build --unproved --crate-name trig --output "$here/../../out/trig" \
  --library-crates core,os,access,heap,global,alloc,std "${library[@]}" trig=$here/main.rs,core,std >&2
"$here/../../out/trig" > "$here/cpu.txt"
echo "wrote $here/cpu.txt"
