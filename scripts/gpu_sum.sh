#!/usr/bin/env bash
# Sums slices of bytes on this machine's NVIDIA GPU, over several launches, and compares each sum with the CPU's (M13).
#
#   scripts/gpu_sum.sh            80 slices of up to 20 million bytes. Prints a line for each, and writes out/gpu_sum/report.txt
#   scripts/gpu_sum.sh --large    one more, of 2^32 + 1 bytes, for five launches. It needs 4.2 GB of the GPU's memory, and 8.4 GB of this machine's
#
# Needs what scripts/gpu_test.sh needs: Linux or WSL2, a C compiler, a GPU of the Turing generation or newer and a driver for CUDA 12.5 or newer. Exits 1 if a sum is wrong.
set -uo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
out=${GPU_SUM_OUT:-out/gpu_sum}
mkdir -p build "$out"
# Where WSL2 keeps the driver.
export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/usr/lib/wsl/lib"
command -v cc > /dev/null || { echo "gpu_sum: no C compiler; on Ubuntu: sudo apt install build-essential" >&2; exit 2; }
cc -O2 -Wall -Wextra -o build/sum_run launcher/sum_run.c launcher/sum_launch.c -ldl -lpthread || exit 2
{
  echo "rattle-gpu, the sum over several launches"
  echo "date    $(date -u +%Y-%m-%dT%H:%MZ)"
  if commit=$(git rev-parse --short HEAD 2> /dev/null); then
    echo "commit  $commit$(git diff --quiet HEAD || echo ', with changes')"
  else
    echo "commit  not a checkout of git"
  fi
  echo "launcher's SHA-256  $(sha256sum launcher/sum_launch.c | cut -d' ' -f1)"
  smi=$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)
  echo "gpu     $("$smi" --query-gpu=name,driver_version,memory.total --format=csv,noheader 2> /dev/null || echo 'nvidia-smi not found')"
  echo
} > "$out/report.txt"
build/sum_run "$@" >> "$out/report.txt" 2> "$out/launches.txt"
code=$?
cat "$out/report.txt"
[ $code = 0 ] || tail -5 "$out/launches.txt" >&2
echo "wrote $out/report.txt"
exit $code
