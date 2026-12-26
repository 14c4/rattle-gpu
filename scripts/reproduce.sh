#!/usr/bin/env bash
# Makes this project's results again from nothing, in a folder of its own, and writes down what came out.
#
#   scripts/reproduce.sh WORK_DIR [PART]...        (default: setup check cpu link)
#
#   setup       scripts/setup.sh: the toolchain. 25 minutes, 2 GB of downloads
#   check       scripts/check.sh --full: the PTX, the proofs from MIR to PTX, the simulator. An hour on 4 cores, 21 GB of disk
#   cpu         tests/scene_dump/check.py: the CPU's results that others are compared with. A minute
#   link        scripts/weekly.sh link: the library's proofs from source, and the launch's proof by antt-core. Half an hour, 25 GB of disk
#   launch, renderers, trees, programs, optimizer        the other parts of scripts/weekly.sh, which says what each is
#   all         all of these
#
# It clones this repository's last commit into WORK_DIR, and gives everything a HOME in there and an environment with nothing of yours but the proxy, so nothing that
# is installed for you or built here is used. What the machine has for everyone, as in /usr, is. setup.sh installs Ubuntu's packages with sudo (SKIP_APT=1 skips that).
# Give it 52 GB of disk: 5 for the toolchain, 21 for what check.sh leaves, and link wants 25 to begin. In a container it needs an init, as `docker run --init` gives.
#
# A part that has passed for this commit isn't run again, so after a failure the same command goes on. Each part has to leave the clone as it was committed. One that
# needs what hasn't passed isn't run. WORK_DIR/report.md has the result of each, with its time, the least memory and disk that were free, and what was used.
# It exits 0 only if every part that was asked for has passed. To start over, give another folder.
#
# **What a pass doesn't say:** the Rattle compiler is the one that setup.sh downloads, by its SHA-256. No GPU is used. And it's a reproduction by someone else only
# if someone else runs it. docs/CLAIMS.md has what is still trusted.
set -uo pipefail

here=$(cd "$(dirname "$0")/.." && pwd)
usage() { sed -n '2,/^set /{/^#/p}' "$0" >&2; exit 2; }
die() { echo "reproduce: $*" >&2; exit 2; }
PARTS=(setup check cpu link launch renderers trees programs optimizer)
[ $# -ge 1 ] || usage
case $1 in -*) usage ;; esac
mkdir -p "$1" || exit 2
work=$(cd "$1" && pwd)
shift
wanted=" $* "
[ $# != 0 ] || wanted=" setup check cpu link "
for part in $wanted; do case " ${PARTS[*]} all " in *" $part "*) ;; *) usage ;; esac; done
[[ $wanted != *" all "* ]] || wanted=" ${PARTS[*]} "

commit=$(git -C "$here" rev-parse HEAD) || die "this isn't a clone of the repository"
[ -z "$(git -C "$here" status --porcelain)" ] || echo "reproduce: there are changes here that aren't committed. They are left out: this is about $commit"
if [ -e "$work/commit" ]; then
  [ "$(cat "$work/commit")" = "$commit" ] || die "$work is about commit $(cat "$work/commit"); give another folder for $commit"
else
  [ -z "$(ls -A "$work")" ] || die "$work has other files in it; give a new folder"
  mkdir "$work/home" "$work/logs"
  git clone -q "$here" "$work/rattle-gpu" && git -C "$work/rattle-gpu" checkout -q --detach "$commit" || die "can't clone the repository"
  : > "$work/results.tsv"
  echo "$commit" > "$work/commit"
fi
exec 9> "$work/lock"
flock -n 9 || die "another run is using $work"

# Bazel's server stays as a zombie if nothing takes note of its end, as in a container whose first process isn't an init. Then its `shutdown` in weekly.sh fails.
orphan=$(bash -c 'sleep 0.1 > /dev/null 2>&1 9>&- & echo $!')
for ((tries = 0; tries < 60; tries++)); do [ -e "/proc/$orphan" ] || break; sleep 0.25; done
[ ! -e "/proc/$orphan" ] || die "processes that have ended stay here as zombies, and with them the part link fails. In Docker, start the container with --init"

# Only what a download needs to get out of this network, and nothing else that is set here.
clean=("HOME=$work/home" "PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" "LANG=C.UTF-8" "USER=$(id -un)")
for name in HTTPS_PROXY https_proxy NO_PROXY no_proxy SSL_CERT_FILE CURL_CA_BUNDLE GIT_SSL_CAINFO CARGO_HTTP_CAINFO PIP_CERT REQUESTS_CA_BUNDLE JAVA_TOOL_OPTIONS SKIP_APT RATTLE_MIRROR; do
  [ -z "${!name:-}" ] || clean+=("$name=${!name}")
done
inside() { (cd "$work/rattle-gpu" && env -i "${clean[@]}" bash -c "umask 022; [ ! -e ~/rattle-gpu-env/env.sh ] || . ~/rattle-gpu-env/env.sh; $1") 9>&-; }

# What came of a part the last time: ok, FAIL, or nothing
state() { awk -F '\t' -v part="$1" '$1 == part { found = $2 } END { print found }' "$work/results.tsv"; }

# The least memory and disk that were free, in GB, while it runs
watch() {
  local memory=999999 disk=999999 now
  while :; do
    now=$(awk '/^MemAvailable/ { print int($2 / 1024) }' /proc/meminfo); [ "$now" -ge "$memory" ] || memory=$now
    now=$(df --output=avail -BM "$work" | tail -1 | tr -dc 0-9); [ "$now" -ge "$disk" ] || disk=$now
    echo "$memory $disk" > "$1.new" && mv "$1.new" "$1"
    sleep 2
  done
}

# part NAME NEEDS GB COMMAND: runs it if it was asked for, hasn't passed yet, and all that it needs has
part() {
  local name=$1 needs=$2 room=$3 began=$SECONDS status=FAIL note= memory= disk= need watcher
  [[ $wanted == *" $name "* ]] || return 0
  if [ "$(state "$name")" = ok ]; then echo "== $name has passed already"; return 0; fi
  for need in $needs; do
    [ "$(state "$need")" = ok ] || { echo "== $name isn't run: it needs $need"; printf '%s\t%s\t0\t\t\t%s\n' "$name" "not run" "needs $need" >> "$work/results.tsv"; return 0; }
  done
  echo "== $name, since $(date -u +%H:%M) UTC. The log is $work/logs/$name.log"
  if [ "$(df --output=avail -BG "$work" | tail -1 | tr -dc 0-9)" -lt "$room" ]; then
    note="it needs $room GB of disk"
  else
    rm -f "$work/free"
    watch "$work/free" 9>&- &
    watcher=$!
    if inside "$4" > "$work/logs/$name.log" 2>&1 < /dev/null; then
      status=ok
      # A check that writes what it compares with would pass by that.
      [ -z "$(git -C "$work/rattle-gpu" status --porcelain)" ] || { status=FAIL; note="it changed committed files: $(git -C "$work/rattle-gpu" status --porcelain | head -3 | tr '\n' ' ')"; }
      [ "$(git -C "$work/rattle-gpu" rev-parse HEAD)" = "$commit" ] || { status=FAIL; note="it moved the clone to another commit"; }
    else
      note="see logs/$name.log"
    fi
    kill $watcher; wait $watcher 2> /dev/null
    read -r memory disk < "$work/free" 2> /dev/null || true
  fi
  printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$name" "$status" $((SECONDS - began)) "$memory" "$disk" "$note" >> "$work/results.tsv"
  echo "   $status after $(((SECONDS - began + 30) / 60)) min${note:+: $note}"
}

part setup "" 15 'bash scripts/setup.sh'
part check setup 20 'scripts/check.sh --full'
part cpu setup 1 'python3.13 tests/scene_dump/check.py'
part link setup 25 'rm -rf ~/rattle-gpu-weekly/link; scripts/weekly.sh link'
for one in launch renderers trees programs; do part $one setup 5 "scripts/weekly.sh $one"; done
part optimizer setup 25 'scripts/weekly.sh optimizer'

# The report has the last result of each part that was ever asked for here.
hash() { [ ! -e "$1" ] || echo "| \`${1#"$work/home/"}\` | \`$(sha256sum "$1" | cut -d ' ' -f 1)\` |"; }
good=1
{
  echo "# rattle-gpu, made again"
  echo
  echo "Written by scripts/reproduce.sh on $(date -u +'%Y-%m-%d %H:%M') UTC, for commit \`$commit\`. The logs are beside it."
  echo
  echo "| Part | Result | Minutes | Least memory free, MB | Least disk free, MB | |"
  echo "|---|---|---|---|---|---|"
  for name in "${PARTS[@]}"; do
    awk -F '\t' -v part="$name" '$1 == part { line = $0 } END { if (line != "") { split(line, it, "\t"); printf "| %s | %s | %d | %s | %s | %s |\n", it[1], it[2], it[3] / 60 + 0.5, it[4], it[5], it[6] } }' "$work/results.tsv"
  done
  echo
  echo "| Machine | |"
  echo "|---|---|"
  echo "| System | $(. /etc/os-release && echo "$PRETTY_NAME"), $(uname -srm) |"
  echo "| Processor | $(nproc) × $(sed -n 's/^model name[^:]*: //p' /proc/cpuinfo | head -1) |"
  echo "| Memory | $(awk '/^MemTotal/ { mem = $2 } /^SwapTotal/ { swap = $2 } END { printf "%.1f GB, and %.1f GB of swap", mem / 1048576, swap / 1048576 }' /proc/meminfo) |"
  echo
  echo "| Program | SHA-256 |"
  echo "|---|---|"
  for program in .rattle/bin/rattle .antt/bin/antt rattle-gpu-env/bin/ptxas rattle-gpu-env/bin/nvdisasm rattle-gpu-env/bin/python3.13; do hash "$work/home/$program"; done
  [ ! -d "$work/home/rattle-gpu-env/rattle" ] || { echo; echo "Upstream's source is at \`$(git -C "$work/home/rattle-gpu-env/rattle" rev-parse HEAD)\`."; }
} > "$work/report.md"
for name in $wanted; do [ "$(state "$name")" = ok ] || good=0; done
echo
cat "$work/report.md"
echo
if [ $good = 1 ]; then echo "ALL PASSED:$wanted"; else echo "NOT ALL PASSED"; fi
[ $good = 1 ]
