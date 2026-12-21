#!/usr/bin/env bash
# Installs what rattle-gpu needs on Ubuntu 24.04 x86-64 (native, WSL2 or CI). No NVIDIA GPU needed.
#
#   bash scripts/setup.sh          then: . ~/rattle-gpu-env/env.sh && scripts/check.sh
#
# Skips whatever is already installed:
#   1. apt: a C compiler, git, curl, zstd, pipx                  (asks for your password once)
#   2. uv, and Python 3.13 through it                            (tools/ptxsim.py needs math.fma)
#   3. the Rattle compiler, rattleup's build of 3237c1496, in ~/.rattle    (unofficial)
#   4. AnTT, rattleup's build, in ~/.antt                                  (unofficial)
#   5. NVIDIA's ptxas and nvdisasm from NVIDIA's PyPI wheels, pinned, sha256-checked
#   6. upstream Rattle's source at 3237c1496 in ~/rattle-gpu-env/rattle
#   7. ~/rattle-gpu-env/env.sh, sourced from ~/.bashrc (or appended to $GITHUB_ENV/$GITHUB_PATH in CI)
#
# About 1.5 GB of downloads and 4 GB of disk. SKIP_APT=1 skips step 1.
set -euo pipefail

env_dir=$HOME/rattle-gpu-env
commit=3237c1496bb7566637d2bacf51c67d8c984d4e56
mkdir -p "$env_dir/bin"
export PATH="$env_dir/bin:$HOME/.local/bin:$HOME/.rattle/bin:$HOME/.antt/bin:$PATH"

step() { printf '\n== %s\n' "$*"; }
die() { printf 'setup: %s\n' "$*" >&2; exit 1; }

[ "$(uname -m)" = x86_64 ] || die "this needs an x86-64 machine"
grep -qw avx2 /proc/cpuinfo || die "the Rattle compiler needs a processor with AVX2"

step "1/7 system packages"
if [ "${SKIP_APT:-0}" = 1 ]; then
  echo "skipped (SKIP_APT=1)"
else
  sudo=""
  [ "$(id -u)" = 0 ] || sudo=sudo
  $sudo apt-get update -qq
  $sudo env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq build-essential git curl zstd ca-certificates pipx > /dev/null
  echo "installed: build-essential git curl zstd pipx"
fi

step "2/7 uv and Python 3.13"
command -v uv > /dev/null || pipx install uv > /dev/null
uv --version
uv python install 3.13 > /dev/null 2>&1 || uv python install 3.13
ln -sf "$(uv python find 3.13)" "$env_dir/bin/python3.13"
python3.13 -c 'import math; math.fma(1.0, 2.0, 3.0)' || die "this Python 3.13 has no math.fma"
python3.13 --version

step "3/7 the Rattle compiler (rattleup's unofficial build of $commit)"
if [ -x "$HOME/.rattle/bin/rattle" ] && grep -q "${commit:0:9}" "$HOME/.rattle/UPSTREAM_COMMIT" 2> /dev/null; then
  echo "already installed in ~/.rattle"
else
  curl -fsSL -o "$env_dir/rattleup-install.sh" https://raw.githubusercontent.com/mikamika06/rattleup/main/install.sh
  RATTLEUP_VERSION=rattle-${commit:0:9} sh "$env_dir/rattleup-install.sh" > "$env_dir/rattleup-install.log"
fi
rattle --help > /dev/null && echo "rattle runs; upstream commit $(cat "$HOME/.rattle/UPSTREAM_COMMIT")"

step "4/7 AnTT (rattleup's unofficial build)"
if [ -x "$HOME/.antt/bin/antt" ]; then
  echo "already installed in ~/.antt"
else
  curl -fsSL -o "$env_dir/antt-install.sh" https://raw.githubusercontent.com/mikamika06/rattleup/main/antt/install.sh
  ANTT_VERSION=${commit:0:9} sh "$env_dir/antt-install.sh" > "$env_dir/antt-install.log"
fi
antt --version

step "5/7 NVIDIA's ptxas and nvdisasm"
if [ -x "$env_dir/bin/ptxas" ] && [ -x "$env_dir/bin/nvdisasm" ]; then
  echo "already installed"
else
  python3.13 - "$env_dir" <<'PY'
import hashlib, json, os, sys, urllib.request, zipfile
env_dir = sys.argv[1]
for package, version, tool in [("nvidia-cuda-nvcc-cu12", "12.9.86", "ptxas"),
                               ("nvidia-cuda-nvdisasm", "13.5.76", "nvdisasm")]:
    with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/{version}/json") as r:
        files = json.load(r)["urls"]
    wheel = next(f for f in files if f["filename"].endswith(".whl") and "x86_64" in f["filename"] and "manylinux" in f["filename"])
    path = os.path.join(env_dir, wheel["filename"])
    urllib.request.urlretrieve(wheel["url"], path)
    if hashlib.sha256(open(path, "rb").read()).hexdigest() != wheel["digests"]["sha256"]:
        sys.exit(f"checksum mismatch for {wheel['filename']}")
    with zipfile.ZipFile(path) as z:
        member = next(n for n in z.namelist() if n.endswith("/bin/" + tool))
        target = os.path.join(env_dir, "bin", tool)
        with z.open(member) as source, open(target, "wb") as out:
            out.write(source.read())
    os.chmod(target, 0o755)
    os.remove(path)
    print(f"{tool} from {package} {version}, sha256 checked")
PY
fi
ptxas --version | tail -1

step "6/7 upstream Rattle's source at $commit"
[ -d "$env_dir/rattle/.git" ] || git clone -q --depth 1 https://github.com/anthropics/rattle "$env_dir/rattle"
if [ "$(git -C "$env_dir/rattle" rev-parse HEAD)" != "$commit" ]; then
  git -C "$env_dir/rattle" fetch -q --depth 1 origin "$commit"
  git -C "$env_dir/rattle" checkout -q "$commit"
fi
echo "at $(git -C "$env_dir/rattle" rev-parse --short HEAD)"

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
