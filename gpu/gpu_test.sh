#!/usr/bin/env bash
# Renders `stairs` with the proved program on this machine's NVIDIA GPU, and compares each picture with the CPU's.
#
#   gpu/gpu_test.sh [OUT_DIR]          (default: out/gpu, where gpu/build.py puts the program)
#
# Prints what it also writes to OUT_DIR/report.txt. Exits 1 if a picture differs.
set -uo pipefail
cd "$(dirname "$0")/.."
out=${1:-out/gpu}
# Where WSL2 keeps the driver.
export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/usr/lib/wsl/lib"
[ -x "$out/render_gpu" ] || { echo "gpu_test: no $out/render_gpu; run gpu/build.py first" >&2; exit 2; }

{ printf 'P6 64 48 255\n'; sed -n 's/^pixels //p' golden/stairs_64x48.dump | python3 -c 'import sys; sys.stdout.buffer.write(bytes.fromhex(sys.stdin.read()))'; } > "$out/cpu_64x48.ppm"
cp golden/stairs_320x240_cpu.ppm "$out/cpu_320x240.ppm"
smi=$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)
{
  echo "render_gpu on a GPU"
  echo "date    $(date -u +%Y-%m-%dT%H:%MZ)"
  echo "commit  $(git rev-parse --short HEAD)$(git diff --quiet HEAD || echo ', with changes')"
  echo "kernel  $(uname -sr)"
  echo "gpu     $("$smi" --query-gpu=name,driver_version --format=csv,noheader 2> /dev/null || echo 'nvidia-smi not found')"
  echo "ptx     $(sha256sum golden/pixel.ptx)"
  bad=0
  for size in 64x48 320x240; do
    echo
    echo "== stairs $size"
    "$out/render_gpu" stairs "${size%x*}" "${size#*x}" 2>&1 > "$out/gpu_$size.ppm"
    code=$?
    if [ $code = 0 ] && cmp "$out/gpu_$size.ppm" "$out/cpu_$size.ppm" 2>&1; then
      echo "PASS: the picture is the CPU's, byte for byte"
    else
      echo "FAIL (render_gpu: exit $code)"
      bad=1
    fi
  done
  echo
  if [ $bad = 0 ]; then echo "ALL PASS"; else echo "FAILED"; fi
} | tee "$out/report.txt"
tail -1 "$out/report.txt" | grep -q "ALL PASS"
