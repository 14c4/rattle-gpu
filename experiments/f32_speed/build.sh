#!/usr/bin/env bash
# Rebuilds what run.sh needs, from the kernel in kernel/ and upstream's scenes: new_f32.ptx, new_f64.ptx, and the CPU's
# pixels for both. UNPROVEN, all of it. Needs scripts/setup.sh and build/rattle-ptx (scripts/build_rattle_ptx.sh).
#   experiments/f32_speed/build.sh [OUT_DIR]      (default: this folder)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
out=$(mkdir -p "${1:-$here}" && cd "${1:-$here}" && pwd)
R=${RATTLE_HOME:-$HOME/.rattle}
S=${RATTLE_SRC:-$HOME/rattle-gpu-env/rattle/rattle}
L=$R/lib
libs=core,os,access,heap,global,alloc,std
work=$root/out/f32_speed_build
rm -rf "$work" && mkdir -p "$work/mir"

# rattle-ptx wants the MIR of the library too, each crate against the interfaces of those below it.
declare -A below=([core]="" [os]="core" [access]="core os" [heap]="core os access" [global]="core"
                  [alloc]="core global" [std]="core os access heap global alloc")
rtm=()
for c in core os access heap global alloc std; do
  options=()
  for d in ${below[$c]}; do options+=(--interface "$L/$d.rti" --codegen-interface "$L/$d.rtc"); done
  "$R/bin/rattle" mir --library-crates "$libs" --crate-name "$c" --output "$work/mir/$c.rtm" ${options[@]+"${options[@]}"} "$S/library/$c/src/lib.rt"
  rtm+=("$work/mir/$c.rtm")
done
std=()
library=()
for c in core os access heap global alloc std; do
  std+=(--interface "$L/$c.rti" --codegen-interface "$L/$c.rtc")
  library+=("$c=$L/$c.rti")
done
for c in optics scenes; do cp -rL "$S/examples/ray_tracer/$c" "$work/$c"; done
for step in interface codegen-interface; do
  "$R/bin/rattle" $step --library-crates "$libs" --crate-name optics --output "$work/mir/optics.$step" "${std[@]}" "$work/optics/src/lib.rt"
done
"$R/bin/rattle" mir --library-crates "$libs" --crate-name optics --output "$work/mir/optics.rtm" "${std[@]}" "$work/optics/src/lib.rt"

for real in f32 f64; do
  crate=$work/$real
  cp -r "$here/kernel" "$crate"
  # The kernel's number type, and the cosine and sine of each of the 289 angles that a die can show.
  python3.13 - "$real" "$crate" <<'PY'
import math, sys
real, crate = sys.argv[1:]
open(f"{crate}/real.rs", "w").write(f"pub type Real = {real};\npub const TAU: Real = {math.tau!r};\n")
rows = [(227 * n / 65536, math.cos(math.tau * 227 * n / 65536), math.sin(math.tau * 227 * n / 65536)) for n in range(289)]
with open(f"{crate}/table.rs", "w") as file:
    file.write("use crate::real::Real;\n/// A part of a turn, its cosine and its sine.\npub static TURNS: [[Real; 3]; 289] = [\n")
    file.writelines(f"    [{a!r}, {b!r}, {c!r}],\n" for a, b, c in rows)
    file.write("];\n")
PY
  # In its folder, since the PTX has the names of the files in it.
  (cd "$crate" && "$R/bin/rattle" mir --library-crates "$libs" --crate-name speed --output "$work/mir/speed_$real.rtm" "${std[@]}" \
    --interface "$work/mir/optics.interface" --codegen-interface "$work/mir/optics.codegen-interface" lib.rs)
  "${RATTLE_PTX:-$root/build/rattle-ptx}" --kernel speed::pixel --entry "new_$real" --output "$out/new_$real.ptx" \
    "$work/mir/speed_$real.rtm" "$work/mir/optics.rtm" "${rtm[@]}"
  "$R/bin/rattle" build --unproved --crate-name pixels --output "$work/pixels_$real" --library-crates "$libs" "${library[@]}" \
    optics="$work/optics/src/lib.rt",core,std scenes="$work/scenes/src/lib.rt",core,std,optics \
    speed="$crate/lib.rs",core,std,optics pixels="$here/pixels.rs",core,std,optics,scenes,speed
done
# The CPU's pictures, all four at once.
pids=()
for real in f32 f64; do
  for size in 64x48 320x240; do
    (set -o pipefail; "$work/pixels_$real" stairs ${size/x/ } | gzip -9n > "$out/new_$real.$size.pixels.gz") & pids+=($!)
  done
done
for pid in "${pids[@]}"; do wait "$pid"; done
# The checks for faults of NVIDIA's compiler. The bare_ ones are written by hand.
mkdir -p "$out/faults"
(cd "$here/faults" && "$R/bin/rattle" mir --library-crates "$libs" --crate-name faults --output "$work/mir/faults.rtm" "${std[@]}" kernels.rs)
for name in nan_compare odd_square; do
  "${RATTLE_PTX:-$root/build/rattle-ptx}" --kernel faults::$name --entry $name --output "$out/faults/$name.ptx" "$work/mir/faults.rtm" "${rtm[@]}"
done
python3.13 "$here/faults/make_dumps.py" "$out/faults"
echo "wrote $out"
