#!/usr/bin/env bash
# Builds the Rattle compiler from upstream's source, and compares it with the one that setup.sh downloads.
#
#   scripts/bootstrap.sh WORK_DIR             the compiler, by upstream's own rattle/bootstrap.sh. No Rattle compiler goes into it
#   scripts/bootstrap.sh WORK_DIR library     after that, the library's proof results by upstream's bootstrap/pack-checked.sh, with that compiler
#
# Both numbers that it compares with are read from setup.sh. It exits 0 only if what came out has them. Everything goes into WORK_DIR, with a HOME of its own and
# nothing of your environment but the proxy, and what setup.sh installed isn't used or changed. WORK_DIR/source/rattle/build/ has the results, and WORK_DIR/logs the logs.
#
# It needs Ubuntu's git, curl, gcc, libc6-dev, make, xz-utils and rustup, an x86-64 processor with AVX2, 30 GB of disk, and 15 GB of memory. Upstream asks for 32 GB
# and says 4 to 6 hours on 12 cores. With 4 cores and 15.7 GB it took five and a half hours, and the library 11 minutes. It can be silent for an hour. JOBS=N sets
# how many steps run at once.
#
# **What equal numbers say:** that the download is what this source compiles to, from upstream's AnTT, the Rust that rustup gives and Ubuntu's C compiler. They
# don't say that the source is right, or that those three are. It's a reproduction by someone else only if someone else runs it.
set -uo pipefail

here=$(cd "$(dirname "$0")/.." && pwd)
usage() { sed -n '2,/^set /{/^#/p}' "$0" >&2; exit 2; }
die() { echo "bootstrap: $*" >&2; exit 2; }
[ $# = 1 ] || [ $# = 2 ] || usage
case $1 in -* | "") usage ;; esac
part=${2:-compiler}
case $part in compiler | library) ;; *) usage ;; esac

# The one place that says each number is setup.sh.
pinned() {
  local found
  found=$(sed -nE "s/$1/\\1/p" "$here/scripts/setup.sh" | sort -u)
  [[ $found =~ ^[0-9a-f]+$ ]] || die "can't find $2 in scripts/setup.sh"
  echo "$found"
}
commit=$(pinned '^commit=([0-9a-f]{40})$' "upstream's commit") || exit 2
compiler=$(pinned '^compiler=([0-9a-f]{64})$' "the compiler's number") || exit 2
library=$(pinned '.*\/checked\.tar\.gz" ([0-9a-f]{64}) .*' "the number of checked.tar.gz") || exit 2
bazel=$(pinned '^ *([0-9a-f]{64}) "\$work\/bazel-9\.3\.1"$' "Bazel's number") || exit 2
registry=$(sed -nE 's/^ *registry=(https:[^ ]+)$/\1/p' "$here/scripts/setup.sh")
[ -n "$registry" ] || die "can't find Bazel's registry in scripts/setup.sh"

mkdir -p "$1" || exit 2
work=$(cd "$1" && pwd)
exec 9> "$work/lock"
flock -n 9 || die "another run is using $work"
source=$work/source
built=$source/rattle/build
mkdir -p "$work/home" "$work/logs"

clean=("HOME=$work/home" "PATH=$work/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin" "LANG=C.UTF-8" "USER=$(id -un)")
for name in HTTPS_PROXY https_proxy NO_PROXY no_proxy SSL_CERT_FILE CURL_CA_BUNDLE GIT_SSL_CAINFO CARGO_HTTP_CAINFO JAVA_TOOL_OPTIONS JOBS; do
  [ -z "${!name:-}" ] || clean+=("$name=${!name}")
done
# inside FOLDER COMMAND...
inside() { (cd "$1" && shift && umask 022 && env -i "${clean[@]}" "$@") 9>&-; }

# compare FILE NUMBER WHAT
compare() {
  local found
  found=$(sha256sum "$1" | cut -d ' ' -f 1)
  echo "$3: $found"
  if [ "$found" = "$2" ]; then echo "EQUAL to what setup.sh has"; else echo "DIFFERENT: setup.sh has $2"; return 1; fi
}

if [ "$part" = compiler ]; then
  [ ! -e "$source" ] || die "$source is there already. A bootstrap starts from a new folder"
  gigabytes=$(awk '/^(MemTotal|SwapTotal)/ { all += $2 } END { print int(all / 1048576) }' /proc/meminfo)
  [ "$gigabytes" -ge "${NEEDS_MEMORY:-15}" ] || die "this machine has $gigabytes GB of memory and swap, and this needs ${NEEDS_MEMORY:-15}"
  for tool in git gcc make rustup; do
    inside / sh -c "command -v $tool" > /dev/null || die "$tool isn't installed for everyone on this machine (Ubuntu's package for it does that)"
  done
  git clone -q "${UPSTREAM:-https://github.com/anthropics/rattle}" "$source" && git -C "$source" checkout -q --detach "$commit" || die "can't get upstream's source at $commit"
  [ -z "$(git -C "$source" status --porcelain --ignored)" ] || die "the clone has more than the commit's files"
  echo "Building from $(git -C "$source" rev-parse HEAD) since $(date -u +'%Y-%m-%d %H:%M') UTC. The log is $work/logs/compiler.log"
  began=$SECONDS
  {
    inside "$source/antt" rustup target add x86_64-unknown-linux-musl &&
      inside "$source/rattle" ./bootstrap.sh
  } > "$work/logs/compiler.log" 2>&1 < /dev/null || { tail -20 "$work/logs/compiler.log" >&2; die "the bootstrap failed after $(((SECONDS - began) / 60)) min"; }
  echo "The bootstrap ended after $(((SECONDS - began) / 60)) min"
  [ -z "$(git -C "$source" status --porcelain)" ] || die "it changed upstream's source"
  compare "$built/rattle" "$compiler" "the compiler"
  exit
fi

[ -x "$built/rattle" ] || die "there is no compiler in $built. Run this without \`library\` first"
# Another compiler could still give the same results, so this only says so.
compare "$built/rattle" "$compiler" "the compiler" || true
if [ ! -e "$work/bin/bazel" ]; then
  mkdir -p "$work/bin"
  curl -fsSL --retry 3 -o "$work/bazel.part" "${BAZEL_URL:-https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64}" || die "can't download Bazel"
  echo "$bazel  $work/bazel.part" | sha256sum --check --status || die "Bazel doesn't have the number that setup.sh has"
  chmod +x "$work/bazel.part"
  mv "$work/bazel.part" "$work/bazel-9.3.1"
  # One step can take 8 GB.
  steps=$(awk '/^MemTotal/ { fit = int($2 / 8e6); print (fit < 1 ? 1 : fit) }' /proc/meminfo)
  printf 'common --lockfile_mode=off --registry=%s --color=no --curses=no\nbuild --jobs=%s\n' "$registry" "${JOBS:-$steps}" > "$work/bazelrc"
  printf '#!/bin/sh\nexec "%s" --bazelrc="%s" --output_user_root="%s" "$@"\n' "$work/bazel-9.3.1" "$work/bazelrc" "$work/bazel" > "$work/bin/bazel"
  chmod +x "$work/bin/bazel"
fi
echo "Checking the library's proofs since $(date -u +'%Y-%m-%d %H:%M') UTC. The log is $work/logs/library.log"
began=$SECONDS
inside "$source/rattle" bootstrap/pack-checked.sh > "$work/logs/library.log" 2>&1 < /dev/null
ended=$?
inside "$source/rattle" bazel shutdown > /dev/null 2>&1
[ $ended = 0 ] || { tail -20 "$work/logs/library.log" >&2; die "it failed after $(((SECONDS - began) / 60)) min"; }
echo "It ended after $(((SECONDS - began) / 60)) min"
compare "$built/checked.tar.gz" "$library" "the library's proof results"
