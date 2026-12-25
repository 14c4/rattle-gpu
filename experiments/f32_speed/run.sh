#!/usr/bin/env bash
# A speed test of f32 against f64 on this machine's NVIDIA GPU, and checks for two faults of NVIDIA's compiler. UNPROVEN, but for the kernels
# old_f64 and proved_f32, whose MIR has a proof, and what upstream's optimizer makes of those two (optimized_).
#
#   experiments/f32_speed/run.sh          prints a report, and writes it to out/f32_speed/report.txt
#
# Needs what scripts/gpu_test.sh needs: Linux or WSL2, a C compiler and NVIDIA's driver. README.md says what is compared.
# ROUNDS (default 3) and RUNS (default 2) say how often: each round starts each kernel once, and runs it RUNS times.
# Exits 1 if a picture isn't the CPU's, or if rattle-ptx's own form of a fault check goes wrong.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
cd "$root"
out=${F32_SPEED_OUT:-out/f32_speed}
rounds=${ROUNDS:-3}
runs=${RUNS:-2}
[ "$runs" -ge 2 ] && [ "$rounds" -ge 1 ] || { echo "RUNS has to be 2 or more, and ROUNDS 1 or more" >&2; exit 2; }
report=$out/report.txt
mkdir -p build "$out"
# Where WSL2 keeps the driver.
export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/usr/lib/wsl/lib"
command -v cc > /dev/null || { echo "no C compiler; on Ubuntu: sudo apt install build-essential" >&2; exit 2; }
cc -O2 -o build/gpu_run launcher/gpu_run.c -ldl || exit 2

say() { printf "$@" | tee -a "$report"; }
: > "$report"
say 'rattle-gpu, f32 speed test: UNPROVEN, but for old_f64 and proved_f32 (see README.md)\n'
say 'date    %s\n' "$(date -u +%Y-%m-%dT%H:%MZ)"
say 'commit  %s\n' "$(git rev-parse --short HEAD 2> /dev/null || echo unknown)$(git diff --quiet HEAD 2> /dev/null || echo ', with changes')"
say 'kernel  %s\n' "$(uname -sr)"
smi=$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)
say 'gpu     %s\n' "$("$smi" --query-gpu=name,driver_version,memory.total --format=csv,noheader 2> /dev/null || echo 'nvidia-smi not found')"

log=$(mktemp)
details=$(mktemp)
trap 'rm -f "$log" "$details"' EXIT
bad=0

# launch PTX ENTRY DUMP [OPTION...]: sets `said` to right, WRONG or an error, and leaves the output in $log.
launch() {
  timeout 900 build/gpu_run "$@" > "$log" 2>&1
  local code=$?
  if grep -q "can't open libcuda" "$log"; then
    tee -a "$report" < "$log" >&2
    exit 2
  fi
  if [ $code = 0 ]; then
    said=right
  elif [ $code = 1 ] && grep -q '^FAIL: [0-9]* of ' "$log"; then
    said=WRONG
  else
    said="error $code"
  fi
  [ "$said" = right ] || { echo; echo "== $*: $said"; cat "$log"; } >> "$details"
}

# median FILE
median() { sort -n "$1" | awk '{ t[NR] = $1 } END { if (NR) print NR % 2 ? t[(NR + 1) / 2] : (t[NR / 2] + t[NR / 2 + 1]) / 2 }'; }

say '\nFaults of the compiler in the driver  %-11s %s\n' 'optimizer' 'without it'
for name in nan_compare odd_square bare_nan_compare bare_nan_compare_bits bare_odd_square; do
  check=experiments/f32_speed/faults/$name
  launch "$check.ptx" "$name" "$check.dump"
  first=$said
  launch "$check.ptx" "$name" "$check.dump" --no-optimizer
  # A hand-written one that goes wrong says that the driver has the fault. rattle-ptx's own have to be right.
  case "$name" in
    bare_*) ;;
    *) [ "$first$said" = rightright ] || bad=1 ;;
  esac
  say '  %-35s %-11s %s\n' "$name" "$first" "$said"
done

names="old_f64 optimized_f64 new_f64 new_f32 proved_f32 optimized_f32"
proved=kernels/f32_pixel/gpu
for size in 64x48 320x240; do
  for real in f64 f32; do
    { grep -v '^pixels ' "golden/stairs_$size.dump"; gzip -dc "$here/new_$real.$size.pixels.gz"; } > "$out/new_$real.$size.dump"
  done
  # The proved kernel's context is a World, which points to golden's things and noise.
  { gzip -dc "$proved/$size.gz" | grep -v '^pixels '; sed -n '5,8p' "golden/stairs_$size.dump"; gzip -dc "$proved/$size.gz" | grep '^pixels '; } > "$out/proved_f32.$size.dump"
  for name in $names; do : > "$out/$name.$size.times"; done
  for ((round = 1; round <= rounds; round++)); do
    for name in $names; do
      if [ $name = old_f64 ]; then
        launch golden/pixel.ptx pixel "golden/stairs_$size.dump" --runs "$runs"
      elif [ $name = optimized_f64 ]; then
        launch experiments/f32_speed/optimized_f64.ptx pixel "golden/stairs_$size.dump" --runs "$runs"
      elif [ $name = optimized_f32 ]; then
        launch "$proved/optimized_f32.ptx" pixel_f32 "$out/proved_f32.$size.dump" --runs "$runs" --out "$out/$name.$size.ppm"
      elif [ $name = proved_f32 ]; then
        launch "$proved/pixel_f32.ptx" pixel_f32 "$out/$name.$size.dump" --runs "$runs" --out "$out/$name.$size.ppm"
      else
        launch "experiments/f32_speed/$name.ptx" $name "$out/$name.$size.dump" --runs "$runs" --out "$out/$name.$size.ppm"
      fi
      if [ "$said" != right ]; then
        bad=1
        say '%s %s, round %d: %s\n' $name $size $round "$said"
        continue
      fi
      # The first run of each start also moves the scene to the GPU, so it doesn't count.
      sed -n 's/^run \([0-9]*\): .*, \([0-9.]*\) s$/\1 \2/p' "$log" | awk '$1 > 1 { print $2 }' >> "$out/$name.$size.times"
      [ -t 2 ] && printf '\r%s, round %d of %d: %s done   ' $size $round "$rounds" $name >&2
    done
  done
  [ -t 2 ] && printf '\r%50s\r' '' >&2
  say '\nstairs %-9s median s      least       most   times as fast as old_f64\n' $size
  old=$(median "$out/old_f64.$size.times")
  for name in $names; do
    middle=$(median "$out/$name.$size.times")
    if [ -z "$middle" ]; then
      say '  %-14s no run gave the right picture\n' $name
      continue
    fi
    say '  %-14s %8.4f %10.4f %10.4f   %s\n' $name "$middle" "$(sort -n "$out/$name.$size.times" | head -1)" \
      "$(sort -n "$out/$name.$size.times" | tail -1)" "$(awk -v a="${old:-0}" -v b="$middle" 'BEGIN { if (a > 0 && b > 0) printf "%.2f", a / b; else printf "-" }')"
  done
  for name in $names; do say '  all of %-13s %s\n' $name "$(tr '\n' ' ' < "$out/$name.$size.times")"; done
done

if [ $bad = 0 ]; then
  say "\nEvery picture is the CPU's, byte for byte.\n"
else
  say '\nSOMETHING FAILED: see above, and the end of the report.\n'
fi
[ ! -s "$details" ] || { printf '\nThe output of each launch that went wrong:\n'; cat "$details"; } >> "$report"
echo "wrote $report"
exit $bad
