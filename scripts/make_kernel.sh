#!/usr/bin/env bash
# Rebuilds the pixel kernel from upstream's source: the MIR of the standard library, optics and
# plain_gpu (upstream's plain crate plus one kernel function), then rattle-ptx, then ptxas if found.
#   make_kernel.sh [OUT_DIR]      (default: out/regen)
# Uses RATTLE_HOME and RATTLE_SRC as build_rattle_ptx.sh does, and build/rattle-ptx (or RATTLE_PTX).
# PTXAS names ptxas if it isn't on PATH.
set -euo pipefail
here=$(cd "$(dirname "$0")/.." && pwd)
R=${RATTLE_HOME:-$HOME/.rattle}
S=${RATTLE_SRC:-$HOME/rattle-gpu-env/rattle/rattle}
L=$R/lib
out=$(mkdir -p "${1:-$here/out/regen}" && cd "${1:-$here/out/regen}" && pwd)
libs=core,os,access,heap,global,alloc,std
rattle="$R/bin/rattle"
mkdir -p "$out/mir" "$out/crates"

# The library's MIR, each crate against the interfaces of those below it.
declare -A below=([core]="" [os]="core" [access]="core os" [heap]="core os access" [global]="core"
                  [alloc]="core global" [std]="core os access heap global alloc")
for c in core os access heap global alloc std; do
  options=()
  for d in ${below[$c]}; do options+=(--interface "$L/$d.rti" --codegen-interface "$L/$d.rtc"); done
  "$rattle" mir --library-crates "$libs" --crate-name "$c" --output "$out/mir/$c.rtm" ${options[@]+"${options[@]}"} "$S/library/$c/src/lib.rt"
done

# optics and plain_gpu, copied with upstream's symlinks into third_party resolved.
rm -rf "$out/crates/optics" "$out/crates/plain_gpu"
cp -rL "$S/examples/ray_tracer/optics" "$out/crates/optics"
cp -rL "$S/examples/ray_tracer/plain" "$out/crates/plain_gpu"
cat "$here/kernels/plain_gpu/pixel_kernel.rt" >> "$out/crates/plain_gpu/src/lib.rt"
std=()
for c in core os access heap global alloc std; do std+=(--interface "$L/$c.rti" --codegen-interface "$L/$c.rtc"); done
for step in interface codegen-interface; do
  "$rattle" $step --library-crates "$libs" --crate-name optics --output "$out/mir/optics.$step" "${std[@]}" "$out/crates/optics/src/lib.rt"
done
"$rattle" mir --library-crates "$libs" --crate-name optics --output "$out/mir/optics.rtm" "${std[@]}" "$out/crates/optics/src/lib.rt"
"$rattle" mir --library-crates "$libs" --crate-name plain_gpu --output "$out/mir/plain_gpu.rtm" "${std[@]}" \
  --interface "$out/mir/optics.interface" --codegen-interface "$out/mir/optics.codegen-interface" \
  "$out/crates/plain_gpu/src/lib.rt"

"${RATTLE_PTX:-$here/build/rattle-ptx}" --kernel plain_gpu::pixel_kernel --entry pixel --output "$out/pixel.ptx" \
  "$out"/mir/{plain_gpu,optics,core,os,access,heap,global,alloc,std}.rtm

ptxas=${PTXAS:-$(command -v ptxas || true)}
if [ -n "$ptxas" ]; then
  "$ptxas" -arch=sm_89 -v -o "$out/pixel.cubin" "$out/pixel.ptx" > "$out/ptxas.log" 2>&1
  # The PTX's own target, the oldest GPU it promises to run on.
  "$ptxas" -arch=sm_75 -v -o "$out/pixel.sm_75.cubin" "$out/pixel.ptx" > "$out/ptxas.sm_75.log" 2>&1
  echo "ptxas accepted it: $out/pixel.cubin ($(grep -c 'Function properties' "$out/ptxas.log") functions)"
else
  echo "no ptxas found; skipped assembling"
fi
echo "wrote $out/pixel.ptx"
