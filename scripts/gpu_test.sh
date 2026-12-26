#!/usr/bin/env bash
# Runs everything in golden/ on this machine's NVIDIA GPU, and checks every byte against the CPU's.
#
#   scripts/gpu_test.sh          prints a line for each test, and writes out/gpu/report.txt
#
# Needs Linux or WSL2, a C compiler, a GPU of the Turing generation or newer (GTX 16, RTX 20) and a driver
# for CUDA 12.5 or newer. It needs no CUDA toolkit, no Rattle, and nothing from scripts/setup.sh.
# Goes from the smallest kernels to the ray tracer, and carries on after a failure. Exits 1 if any failed.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
out=${GPU_TEST_OUT:-out/gpu}
report=$out/report.txt
mkdir -p build "$out"
# Where WSL2 keeps the driver.
export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/usr/lib/wsl/lib"

command -v cc > /dev/null || { echo "gpu_test: no C compiler; on Ubuntu: sudo apt install build-essential" >&2; exit 2; }
cc -O2 -o build/gpu_run launcher/gpu_run.c -ldl || exit 2

{
  echo "rattle-gpu, GPU tests"
  echo "date    $(date -u +%Y-%m-%dT%H:%MZ)"
  echo "commit  $(git rev-parse --short HEAD 2> /dev/null || echo unknown)$(git diff --quiet HEAD 2> /dev/null || echo ', with changes')"
  echo "kernel  $(uname -sr)"
  smi=$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)
  echo "gpu     $("$smi" --query-gpu=name,driver_version,memory.total --format=csv,noheader 2> /dev/null || echo 'nvidia-smi not found')"
} > "$report"
cat "$report"
echo | tee -a "$report"

passed=0
failed=()
log=$(mktemp)
details=$(mktemp)
trap 'rm -f "$log" "$details"' EXIT

# one NAME PTX ENTRY DUMP [OPTION...]
one() {
  local name=$1 said time
  shift
  timeout 300 build/gpu_run "$@" > "$log" 2>&1
  local code=$?
  if [ $code = 2 ] && grep -q "can't open libcuda" "$log"; then
    cat "$log" | tee -a "$report" >&2
    exit 2
  fi
  time=$(sed -n 's/^run 2: .*, \([0-9.]* s\)$/\1/p' "$log")
  if [ $code = 0 ]; then
    passed=$((passed + 1))
    said="PASS${time:+  $time}"
  else
    failed+=("$name")
    said="FAIL"
    [ $code = 124 ] && said="FAIL  still running after 300 s"
  fi
  printf '  %-28s %s\n' "$name" "$said" | tee -a "$report"
  # The report keeps the whole output of the failures, and of the tests that say something new.
  if [ $code != 0 ] || [ "${keep:-0}" = 1 ]; then
    { echo; echo "== $name (exit $code)"; cat "$log"; } >> "$details"
  fi
}

for ptx in golden/kernels/*.ptx; do
  name=$(basename "$ptx" .ptx)
  one "$name" "$ptx" "$name" "golden/kernels/$name.dump"
done
keep=1
# Functions with a proof from MIR to PTX (refinement/), which assumes that a GPU does what its model says.
for ptx in golden/proved/*.ptx; do
  name=$(basename "$ptx" .ptx)
  one "$name, proved" "$ptx" "$name" "golden/proved/$name.dump"
done
# The two passes of the blur (kernels/blur), each on what the CPU has for it. So the picture in between is compared too.
for name in rows columns; do
  one "blur, $name, proved" "golden/blur/$name.ptx" "$name" "golden/blur/$name.dump"
done
one "a kernel that panics" golden/panics/index_out_of_bounds.ptx index_out_of_bounds golden/panics/index_out_of_bounds.dump
one "a write to the context" golden/panics/write_cell.ptx write_cell golden/panics/write_cell.dump
one "a copy to the context" golden/panics/write_copied.ptx write_copied golden/panics/write_copied.dump
one "filter 64x48" golden/filter/filter.ptx filter golden/filter/filter_64x48.dump
one "filter 320x240" golden/filter/filter.ptx filter golden/filter/filter_320x240.dump --out "$out/filter.ppm"
one "ray tracer 64x48" golden/pixel.ptx pixel golden/stairs_64x48.dump
one "ray tracer 320x240" golden/pixel.ptx pixel golden/stairs_320x240.dump --out "$out/ray_tracer.ppm"
one "ray tracer 64x48, managed" golden/pixel.ptx pixel golden/stairs_64x48.dump --managed

cat "$details" >> "$report"
echo
if [ ${#failed[@]} = 0 ]; then
  echo "ALL $passed PASS" | tee -a "$report"
else
  { echo "$passed passed, ${#failed[@]} FAILED:"; printf '  %s\n' "${failed[@]}"; } | tee -a "$report"
fi
echo "wrote $report"
[ ${#failed[@]} = 0 ]
