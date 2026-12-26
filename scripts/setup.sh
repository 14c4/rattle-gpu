#!/usr/bin/env bash
# Installs what rattle-gpu needs on Ubuntu 24.04 x86-64 (native, WSL2 or CI). No NVIDIA GPU needed.
#
#   bash scripts/setup.sh          then: . ~/rattle-gpu-env/env.sh && scripts/check.sh
#
# Skips whatever is already installed:
#   1. apt: a C compiler, git, curl, zstd, python3, rustup       (asks for your password once)
#   2. uv, and Python 3.13 through it                            (pinned, sha256-checked. tools/ptxsim.py needs math.fma)
#   3. upstream Rattle's source at 3237c1496 in ~/rattle-gpu-env/rattle
#   4. the Rattle compiler and the standard library's proof results, in ~/.rattle    (unofficial, sha256-checked)
#   5. AnTT, built from upstream's source, in ~/.antt
#   6. NVIDIA's ptxas and nvdisasm from NVIDIA's PyPI wheels     (pinned, sha256-checked)
#   7. ~/rattle-gpu-env/env.sh, sourced from ~/.bashrc (or appended to $GITHUB_ENV/$GITHUB_PATH in CI)
#
# Step 4 downloads a compiler that someone else bootstrapped from upstream's source, and no installer. The bootstrap is
# reproducible, so its sha256 says whether it is the right one, whoever serves it: five people who ran the bootstrap
# themselves report this one in https://github.com/anthropics/rattle/issues/13. RATTLE_MIRROR names another place that has
# the same two files. Upstream's own Bazel rules then lay out what a proof reads (tools/make_toolchain.py).
#
# About 2 GB of downloads. It needs 16 GB of memory and 15 GB of disk while it runs, and AnTT takes a while to build.
# SKIP_APT=1 skips step 1.
set -euo pipefail

here=$(cd "$(dirname "$0")/.." && pwd)
env_dir=$HOME/rattle-gpu-env
commit=3237c1496bb7566637d2bacf51c67d8c984d4e56
mkdir -p "$env_dir/bin"
export PATH="$env_dir/bin:$HOME/.local/bin:$HOME/.rattle/bin:$HOME/.antt/bin:$PATH"

step() { printf '\n== %s\n' "$*"; }
die() { printf 'setup: %s\n' "$*" >&2; exit 1; }
# fetch URL SHA256 FILE
fetch() {
  curl -fsSL --retry 3 -o "$3" "$1" || die "can't download $1"
  echo "$2  $3" | sha256sum --check --status || die "$1 doesn't have the sha256 $2"
}
# downloading LOG COMMAND...: runs a command that downloads, with what it says on stderr in LOG. If that says that a server didn't answer, it is run again, up to
# twice. Any other failure is one at once.
downloading() {
  local log=$1 left
  shift
  for left in 2 1 0; do
    "$@" 2> "$log" && return
    [ "$left" != 0 ] && grep -qE 'GET returned (429|5[0-9][0-9])|[Tt]imed out|Connection (reset|refused)|UnknownHost' "$log" || return 1
    echo "a server didn't answer, so this is tried again in ${PAUSE:-30} s: $(grep -oE 'GET returned .*' "$log" | tail -1)"
    sleep "${PAUSE:-30}"
  done
}
# from_wheel TARGET SHA256 WHEEL SHA256_OF_WHEEL MEMBER: a program out of a wheel of PyPI's, unless that very file is there already. Both numbers are written
# here, so neither PyPI nor a cache is taken at its word.
from_wheel() {
  if [ -x "$1" ] && echo "$2  $1" | sha256sum --check --status; then
    echo "$(basename "$1") is already installed"
    return
  fi
  [ ! -e "$1" ] || echo "$1 is another file than it should be, so it is replaced"
  mkdir -p "$(dirname "$1")"
  fetch "https://files.pythonhosted.org/packages/$3" "$4" "$1.whl"
  python3 -I -c 'import sys, zipfile; sys.stdout.buffer.write(zipfile.ZipFile(sys.argv[1]).read(sys.argv[2]))' "$1.whl" "$5" > "$1.part"
  echo "$2  $1.part" | sha256sum --check --status || die "$5 of $(basename "$3") doesn't have the sha256 $2"
  rm "$1.whl"
  chmod +x "$1.part"
  mv "$1.part" "$1"
  echo "$(basename "$1") from $(basename "$3"), sha256 checked"
}

[ "$(uname -m)" = x86_64 ] || die "this needs an x86-64 machine"
grep -qw avx2 /proc/cpuinfo || die "the Rattle compiler needs a processor with AVX2"

step "1/7 system packages"
if [ "${SKIP_APT:-0}" = 1 ]; then
  echo "skipped (SKIP_APT=1)"
else
  sudo=""
  [ "$(id -u)" = 0 ] || sudo=sudo
  $sudo apt-get update -qq
  $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq build-essential git curl zstd ca-certificates python3 > /dev/null
  # GitHub's runners and many machines have rustup already, and then the package would be in its way.
  command -v rustup > /dev/null || $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq rustup > /dev/null
  echo "installed: build-essential git curl zstd python3 rustup"
fi

step "2/7 uv and Python 3.13"
# Not on PATH, so that it is in nobody's way. It knows the sha256 of each Python that it installs.
uv=$env_dir/uv/uv
from_wheel "$uv" e930174cfb1365088be3adfe0c11fc34bf7416696210a38d696fc028c9b0d001 \
  82/2e/71128f4d8235d7d82560f0c9ab305f26880a2122e4402f464dff7aae14f1/uv-0.14.0-py3-none-manylinux2014_x86_64.manylinux_2_17_x86_64.whl \
  db600d1278ae358b79cad74f956e1e147a9d234303dbf67c2749bb9f0446bb66 uv-0.14.0.data/scripts/uv
python=3.13.18
export UV_PYTHON_INSTALL_DIR=$env_dir/python UV_MANAGED_PYTHON=1
"$uv" python install --no-bin "$python" > /dev/null 2>&1 || "$uv" python install --no-bin "$python"
ln -sf "$("$uv" python find "$python")" "$env_dir/bin/python3.13"
python3.13 -c 'import math; math.fma(1.0, 2.0, 3.0)' || die "this Python 3.13 has no math.fma"
python3.13 --version

step "3/7 upstream Rattle's source at $commit"
[ -d "$env_dir/rattle/.git" ] || git clone -q --depth 1 https://github.com/anthropics/rattle "$env_dir/rattle"
if [ "$(git -C "$env_dir/rattle" rev-parse HEAD)" != "$commit" ]; then
  git -C "$env_dir/rattle" fetch -q --depth 1 origin "$commit"
  git -C "$env_dir/rattle" checkout -q "$commit"
fi
echo "at $(git -C "$env_dir/rattle" rev-parse --short HEAD)"

step "4/7 the Rattle compiler ($commit)"
compiler=f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0
if [ -x "$HOME/.rattle/bin/rattle" ] && grep -q "${commit:0:9}" "$HOME/.rattle/UPSTREAM_COMMIT" 2> /dev/null; then
  # The same number as for a new one, below. ~/.rattle may come out of a cache, or be damaged.
  echo "$compiler  $HOME/.rattle/bin/rattle" | sha256sum --check --status ||
    die "~/.rattle/bin/rattle isn't the compiler that upstream's bootstrap gives; move ~/.rattle away, or delete the cache that it came from"
  echo "already installed in ~/.rattle"
else
  [ ! -e "$HOME/.rattle" ] || die "~/.rattle has another Rattle, or part of one; move it away first"
  mirror=${RATTLE_MIRROR:-https://github.com/suryarajendhran/rattle-builds/releases/download/rattle-3237c1496}
  registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc
  work=$env_dir/toolchain-build
  # Bazel's folders are read-only.
  clean() { [ ! -e "$work" ] || { chmod -R u+w "$work"; rm -rf "$work"; }; }
  clean
  mkdir -p "$work"
  fetch "$mirror/rattle-x86_64-unknown-linux-musl.tar.gz" 509ed75e6e466a3a7220822d75ddd119bac5bd3feea1ca69dd84c620b00d9859 "$work/rattle.tar.gz"
  fetch "$mirror/checked.tar.gz" 5e7eba556b6e8ea40790132df99c77328b25a58ea0beb02f2bbf1f9613d0f785 "$work/checked.tar.gz"
  fetch https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64 \
    7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c "$work/bazel-9.3.1"
  chmod +x "$work/bazel-9.3.1"
  printf '#!/bin/sh\nexec "%s" --output_user_root="%s" "$@"\n' "$work/bazel-9.3.1" "$work/bazel" > "$work/run-bazel"
  chmod +x "$work/run-bazel"

  # In a copy, so that the source that rattle-gpu builds against stays as upstream has it.
  git clone -q "$env_dir/rattle" "$work/source"
  mkdir "$work/source/rattle/build"
  tar -xzOf "$work/rattle.tar.gz" rattle-x86_64-unknown-linux-musl/rattle > "$work/source/rattle/build/rattle"
  echo "$compiler  $work/source/rattle/build/rattle" | sha256sum --check --status ||
    die "the archive's compiler isn't the one that upstream's bootstrap gives"
  chmod +x "$work/source/rattle/build/rattle"
  tar -xzf "$work/checked.tar.gz" --no-same-owner -C "$work/source/rattle/build"
  downloading "$env_dir/toolchain-build.log" python3.13 "$here/tools/make_toolchain.py" "$work/run-bazel" "$work/source/rattle" "$work/made" \
    --lockfile_mode=off --registry="$registry" --color=no --curses=no ||
    { tail -20 "$env_dir/toolchain-build.log" >&2; die "can't lay out the toolchain; see $env_dir/toolchain-build.log"; }
  (cd "$work/source/rattle" && "$work/run-bazel" shutdown > /dev/null 2>&1) || true
  tar -xzf "$work/rattle.tar.gz" --no-same-owner --strip-components=1 -C "$work/made" rattle-x86_64-unknown-linux-musl/notices
  echo "$commit" > "$work/made/UPSTREAM_COMMIT"
  mv "$work/made" "$HOME/.rattle"
  clean
fi
rattle --help > /dev/null && echo "rattle runs; upstream commit $(cat "$HOME/.rattle/UPSTREAM_COMMIT")"

step "5/7 AnTT (from upstream's source)"
if [ -x "$HOME/.antt/bin/antt" ]; then
  echo "already installed in ~/.antt"
else
  command -v cargo > /dev/null || die "building AnTT needs rustup; install it, or run without SKIP_APT=1"
  # Its rust-toolchain.toml names the Rust that rustup gets.
  (cd "$env_dir/rattle/antt" && CARGO_TARGET_DIR="$env_dir/antt-build" cargo build --locked --release --package antt) \
    > "$env_dir/antt-build.log" 2>&1 || { tail -20 "$env_dir/antt-build.log" >&2; die "can't build AnTT; see $env_dir/antt-build.log"; }
  install -D "$env_dir/antt-build/release/antt" "$HOME/.antt/bin/antt"
  rm -rf "$env_dir/antt-build"
fi
antt --version

step "6/7 NVIDIA's ptxas and nvdisasm"
from_wheel "$env_dir/bin/ptxas" 983b0e9283855979f42cebfd80d43f9b6e786eb84f03f7570bf941c4d3a3c461 \
  25/48/b54a06168a2190572a312bfe4ce443687773eb61367ced31e064953dd2f7/nvidia_cuda_nvcc_cu12-12.9.86-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl \
  5d6a0d32fdc7ea39917c20065614ae93add6f577d840233237ff08e9a38f58f0 nvidia/cuda_nvcc/bin/ptxas
from_wheel "$env_dir/bin/nvdisasm" cc66fad7dfa5de97b76d0b571714fbd6c3ef45f6eed73b92fa023dc571194f50 \
  4d/c9/be4e507b707d9d8f6895d000fd807de5718d683916e178139e5a84f55522/nvidia_cuda_nvdisasm-13.5.76-py3-none-manylinux2010_x86_64.manylinux_2_12_x86_64.whl \
  f6e22737afa228b6db22cb91d3208c16b9abaf24c1b099d28ef49110722a65e8 nvidia/cu13/bin/nvdisasm
ptxas --version | tail -1

step "7/7 environment"
cat > "$env_dir/env.sh" <<ENV
# rattle-gpu: tools on PATH, and where the Rattle compiler and its source are.
export PATH="$env_dir/bin:\$HOME/.local/bin:\$HOME/.rattle/bin:\$HOME/.antt/bin:\$PATH"
export RATTLE_HOME="\$HOME/.rattle"
export RATTLE_SRC="$env_dir/rattle/rattle"
ENV
if [ -n "${GITHUB_ENV:-}" ]; then
  { echo "RATTLE_HOME=$HOME/.rattle"; echo "RATTLE_SRC=$env_dir/rattle/rattle"; } >> "$GITHUB_ENV"
  { echo "$env_dir/bin"; echo "$HOME/.local/bin"; echo "$HOME/.rattle/bin"; echo "$HOME/.antt/bin"; } >> "$GITHUB_PATH"
  echo "exported to the CI environment"
elif ! grep -q "rattle-gpu-env/env.sh" "$HOME/.bashrc" 2> /dev/null; then
  echo ". \"$env_dir/env.sh\"" >> "$HOME/.bashrc"
  echo "added a line to ~/.bashrc that sources $env_dir/env.sh"
else
  echo "~/.bashrc already sources $env_dir/env.sh"
fi
echo
echo "Done. Next: . $env_dir/env.sh && scripts/check.sh"
