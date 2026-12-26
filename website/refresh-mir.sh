#!/usr/bin/env bash
# Run after the Rattle environment is sourced, from website/.
set -euo pipefail
cd "$(dirname "$0")/.."
lib=${RATTLE_HOME:-$HOME/.rattle}/lib
options=()
for c in core os access heap global alloc std; do
  options+=(--interface "$lib/$c.rti" --codegen-interface "$lib/$c.rtc")
done
bash tools/mirdump/build.sh
rattle mir --library-crates core,os,access,heap,global,alloc,std --crate-name double --output out/site-double.rtm "${options[@]}" kernels/double/src/main.rt
out/mirdump out/site-double.rtm double | sed -n '2,10p' > out/site-double.txt
diff -u website/fixtures/double.mir.txt out/site-double.txt
