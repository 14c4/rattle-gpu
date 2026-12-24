#!/usr/bin/env bash
# Runs the random programs of tests/refinement/model.py on this machine's NVIDIA GPU, and compares each step with the proofs' model of PTX.
#
#   tests/gpu_model/run.sh          writes out/gpu_model/report.txt
#
# Needs what scripts/gpu_test.sh needs: Linux or WSL2, a C compiler, and NVIDIA's driver. programs.tar.gz is what
# `model.py OUT --gpu tests/gpu_model` writes, and tests/refinement/on_gpu.py says what is in it.
# Exits 1 if any program differs.
set -uo pipefail
cd "$(dirname "$0")/../.."
out=${GPU_MODEL_OUT:-out/gpu_model}
report=$out/report.txt
rm -rf "$out/programs"
mkdir -p build "$out/programs"
# Where WSL2 keeps the driver.
export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/usr/lib/wsl/lib"

command -v cc > /dev/null || { echo "no C compiler; on Ubuntu: sudo apt install build-essential" >&2; exit 2; }
cc -O2 -o build/gpu_run launcher/gpu_run.c -ldl || exit 2
tar -xzf tests/gpu_model/programs.tar.gz -C "$out/programs" || exit 2

{
  echo "rattle-gpu, the model of PTX against a GPU"
  echo "date      $(date -u +%Y-%m-%dT%H:%MZ)"
  echo "commit    $(git rev-parse --short HEAD 2> /dev/null || echo unknown)$(git diff --quiet HEAD 2> /dev/null || echo ', with changes')"
  echo "programs  $(sha256sum < tests/gpu_model/programs.tar.gz | cut -c1-16)"
  echo "kernel    $(uname -sr)"
  smi=$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)
  echo "gpu       $("$smi" --query-gpu=name,driver_version,memory.total --format=csv,noheader 2> /dev/null || echo 'nvidia-smi not found')"
  echo
} | tee "$report"

log=$out/last.log
# run PTX DUMP BLOCK
run() {
  timeout 60 build/gpu_run "$out/programs/$1.ptx" "$1" "$out/programs/$2.dump" --block "$3" > "$log" 2>&1
}

start=$SECONDS
passed=0
failed=0
values=0
first=
while read -r name block; do
  if [ -z "$first" ]; then
    first=$name
    # What this expects has one wrong bit. If it passes, or fails in any other way, the rest would say nothing.
    run "$name" control "$block"
    if ! grep -q '^FAIL: 1 of ' "$log"; then
      { echo "the control didn't fail as it has to:"; cat "$log"; } | tee -a "$report"
      exit 2
    fi
    { grep -E '^(device|memory|stack)' "$log"; echo "the control fails, as it has to"; } | tee -a "$report"
  fi
  run "$name" "$name" "$block"
  code=$?
  if [ $code = 0 ]; then
    passed=$((passed + 1))
    values=$((values + $(sed -n 's/^kernel: \([0-9]*\) .*/\1/p' "$log")))
  else
    failed=$((failed + 1))
    echo "$name FAIL (exit $code)" | tee -a "$report"
    # Enough to find out why, and short enough to paste.
    [ $failed -gt 25 ] || grep -vE '^(device|memory|stack|kernel|PTX|JIT)' "$log" | head -14 >> "$report"
  fi
  [ -t 1 ] && printf '\r%d programs' $((passed + failed)) >&2
done < "$out/programs/programs.txt"
[ -t 1 ] && echo >&2

{
  echo "$passed programs PASS, $failed FAIL, $values results, $((SECONDS - start)) s"
  [ $failed != 0 ] || echo "ALL $passed PASS"
} | tee -a "$report"
echo "wrote $report"
[ $failed = 0 ]
