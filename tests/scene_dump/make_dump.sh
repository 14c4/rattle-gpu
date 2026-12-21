#!/usr/bin/env bash
# Writes a scene dump for launcher/gpu_run and tools/ptxsim.py: a Scene's memory and the CPU's pixels.
#   tests/scene_dump/make_dump.sh SCENE WIDTH HEIGHT > golden/SCENE_WxH.dump
# SCENE is one of upstream's: stairs, town, room, hall, desk. The CPU render takes a while for large sizes.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
R=${RATTLE_HOME:-$HOME/.rattle}
S=${RATTLE_SRC:-$HOME/rattle-gpu-env/rattle/rattle}
work=$root/out/scene_dump
rm -rf "$work" && mkdir -p "$work"
for c in optics scenes plain; do cp -rL "$S/examples/ray_tracer/$c" "$work/$c"; done
library=()
for c in core os access heap global alloc std; do library+=("$c=$R/lib/$c.rti"); done
"$R/bin/rattle" build --unproved --crate-name dump --output "$work/dump" \
  --library-crates core,os,access,heap,global,alloc,std "${library[@]}" \
  optics=$work/optics/src/lib.rt,core,std scenes=$work/scenes/src/lib.rt,core,std,optics \
  plain=$work/plain/src/lib.rt,core,std,optics dump=$root/tests/scene_dump/main.rs,core,std,optics,scenes,plain >&2
"$work/dump" "$@"
