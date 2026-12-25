#!/usr/bin/env bash
# A speed test of kernels with a tree (BVH), on this machine's NVIDIA GPU. `loop` is the proved f32 kernel after upstream's optimizer
# (kernels/f32_pixel/gpu/optimized_f32.ptx), and `tree_proved` the proved one with a tree (kernels/bvh_pixel). The other tree_ kernels are UNPROVEN.
#
#   experiments/bvh_speed/run.sh          prints a report, and writes it to out/bvh_speed_gpu/report.txt
#
# Needs what scripts/gpu_test.sh needs: Linux or WSL2, a C compiler and NVIDIA's driver. README.md says what is compared.
# NAMES says which kernels, and the first is what the others are compared with: by default tree_4 and its variants, and "loop tree_2 tree_4 tree_8"
# gives E114's. NAMES="loop tree_4 tree_proved" times the proved kernel with a tree. SCENES (default "stairs town") says which scenes. ROUNDS (default 5) and RUNS (default 4) say how often: each round starts each kernel once, and runs it RUNS times.
# Exits 1 if a picture isn't the CPU's.
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
cd "$root"
out=${BVH_SPEED_OUT:-out/bvh_speed_gpu}
rounds=${ROUNDS:-5}
runs=${RUNS:-4}
[ "$runs" -ge 2 ] && [ "$rounds" -ge 1 ] || { echo "RUNS has to be 2 or more, and ROUNDS 1 or more" >&2; exit 2; }
report=$out/report.txt
mkdir -p build "$out"
# Where WSL2 keeps the driver.
export LD_LIBRARY_PATH="${LD_LIBRARY_PATH:+$LD_LIBRARY_PATH:}/usr/lib/wsl/lib"
command -v cc > /dev/null || { echo "no C compiler; on Ubuntu: sudo apt install build-essential" >&2; exit 2; }
cc -O2 -o build/gpu_run launcher/gpu_run.c -ldl || exit 2

say() { printf "$@" | tee -a "$report"; }
: > "$report"
say 'rattle-gpu, tree speed test: all tree_ kernels but tree_proved are UNPROVEN (see README.md)\n'
say 'date    %s\n' "$(date -u +%Y-%m-%dT%H:%MZ)"
say 'commit  %s\n' "$(git rev-parse --short HEAD 2> /dev/null || echo unknown)$(git diff --quiet HEAD 2> /dev/null || echo ', with changes')"
say 'kernel  %s\n' "$(uname -sr)"
smi=$(command -v nvidia-smi || echo /usr/lib/wsl/lib/nvidia-smi)
say 'gpu     %s\n' "$("$smi" --query-gpu=name,driver_version,memory.total --format=csv,noheader 2> /dev/null || echo 'nvidia-smi not found')"

log=$(mktemp)
details=$(mktemp)
trap 'rm -f "$log" "$details"' EXIT
bad=0

# median FILE
median() { sort -n "$1" | awk '{ t[NR] = $1 } END { if (NR) print NR % 2 ? t[(NR + 1) / 2] : (t[NR / 2] + t[NR / 2 + 1]) / 2 }'; }

names=${NAMES:-tree_4 tree_4_stack32 tree_4_small tree_4_both}
# tree_proved reads what tree_4 reads, and has the same pictures (kernels/bvh_pixel/make_gpu_files.py).
files_of() { [ "$1" = tree_proved ] && echo tree_4 || echo "$1"; }
first=${names%% *}
for scene in ${SCENES:-stairs town}; do
  for size in 64x48 320x240; do
    for name in $names; do
      # The noise is golden's, and its 2 MB are only there.
      files=$here/gpu/$(files_of "$name").$scene
      { gzip -dc "$files.$size.world.gz" "$files.memory.gz"; sed -n 8p golden/stairs_64x48.dump
        gzip -dc "$files.$size.pixels.gz"; } > "$out/$name.dump" || exit 2
      : > "$out/$name.times"
    done
    for ((round = 1; round <= rounds; round++)); do
      for name in $names; do
        ptx=experiments/bvh_speed/gpu/$name.ptx
        entry=$name
        [ $name != loop ] || { ptx=kernels/f32_pixel/gpu/optimized_f32.ptx; entry=pixel_f32; }
        [ $name != tree_proved ] || ptx=kernels/bvh_pixel/gpu/tree_proved.ptx
        timeout 900 build/gpu_run "$ptx" "$entry" "$out/$name.dump" --runs "$runs" --out "$out/$name.$scene.$size.ppm" > "$log" 2>&1
        code=$?
        if grep -q "can't open libcuda" "$log"; then
          tee -a "$report" < "$log" >&2
          exit 2
        fi
        if [ $code != 0 ]; then
          bad=1
          said="error $code"
          grep -q '^FAIL: [0-9]* of ' "$log" && said=WRONG
          say '%s %s %s, round %d: %s\n' $name $scene $size $round "$said"
          { echo; echo "== $name $scene $size: $said"; cat "$log"; } >> "$details"
          continue
        fi
        # The first run of each start also moves the scene to the GPU, so it doesn't count.
        sed -n 's/^run \([0-9]*\): .*, \([0-9.]*\) s$/\1 \2/p' "$log" | awk '$1 > 1 { print $2 }' >> "$out/$name.times"
        [ -t 2 ] && printf '\r%s %s, round %d of %d: %s done   ' $scene $size $round "$rounds" $name >&2
      done
    done
    [ -t 2 ] && printf '\r%60s\r' '' >&2
    say '\n%-6s %-8s    median s      least       most   times as fast as %s\n' $scene $size $first
    old=$(median "$out/$first.times")
    for name in $names; do
      middle=$(median "$out/$name.times")
      if [ -z "$middle" ]; then
        say '  %-15s no run gave the right picture\n' $name
        continue
      fi
      say '  %-15s %9.5f %10.5f %10.5f   %s\n' $name "$middle" "$(sort -n "$out/$name.times" | head -1)" \
        "$(sort -n "$out/$name.times" | tail -1)" "$(awk -v a="${old:-0}" -v b="$middle" 'BEGIN { if (a > 0 && b > 0) printf "%.2f", a / b; else printf "-" }')"
    done
  done
done
for name in $names; do rm -f "$out/$name.dump" "$out/$name.times"; done

if [ $bad = 0 ]; then
  say "\nEvery picture is the CPU's, byte for byte.\n"
else
  say '\nSOMETHING FAILED: see above, and the end of the report.\n'
fi
[ ! -s "$details" ] || { printf '\nThe output of each launch that went wrong:\n'; cat "$details"; } >> "$report"
echo "wrote $report"
exit $bad
