#!/usr/bin/env bash
# Compiles main.rs's `shifts` kernel to OUT_DIR/shifts.ptx.
#   make_ptx.sh [OUT_DIR]      (default: out/regen, after scripts/make_kernel.sh, whose library MIR it uses)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
R=${RATTLE_HOME:-$HOME/.rattle}
out=${1:-$root/out/regen}
std=()
for c in core os access heap global alloc std; do
  std+=(--interface "$R/lib/$c.rti" --codegen-interface "$R/lib/$c.rtc")
done
"$R/bin/rattle" mir --library-crates core,os,access,heap,global,alloc,std --crate-name shifts \
  --output "$out/mir/shifts.rtm" "${std[@]}" "$here/main.rs"
"${RATTLE_PTX:-$root/build/rattle-ptx}" --kernel shifts::shifts --entry shifts --output "$out/shifts.ptx" \
  "$out"/mir/{shifts,core,os,access,heap,global,alloc,std}.rtm
