"""Copies of the repository in which scripts/check.sh runs with stand-ins for the compiler, AnTT, ptxas and all tests, for run.py. Each does nothing but pass, or
fail if it is told to. So this shows what check.sh makes of its steps' answers, and nothing about the steps."""
import contextlib
import gzip
import os
import queue
import shutil
import signal
import subprocess
import sys
import tempfile
import time

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
GROUPS = ["backend", "refinement-1", "refinement-2", "model", "f32"]
# How a step is known by what it runs.
STEPS = {"sin-cos": "tests/trig/", "small-kernels": "tests/kernels/", "uniform": "tools/uniform.py", "launcher": "cc ", "fake-driver": "tests/launcher/", "gpu-model": "tests/gpu_model/",
         "proved": "tests/proved/", "refinement": "tests/refinement/run.py", "refinement-1": "tests/refinement/run.py", "refinement-2": "tests/refinement/run.py", "survey": "tests/refinement/survey.py", "whose-1": "tests/refinement/whose.py out/proved out/refinement 1", "whose-2": "tests/refinement/whose.py out/proved out/refinement 2", "sums": "kernels/sums/check.py", "sums-ptx": "kernels/sums/prove_ptx.py", "launch-contract": "gpu/launch.py", "ptx-hash": "gpu/ptx_hash.py", "launch-chain": "launch/chain/check.py", "sums-launch": "launch/sums/check.py", "sums-accepted": "launch/sums/accepted.py", "sum-launcher": "tests/sum_launch/run.py",
         "blur": "kernels/blur/check.py", "blur-ptx": "kernels/blur/prove_ptx.py", "blur-mir": "kernels/blur/changed_mir.py", "model": "tests/refinement/model.py", "pixels": "golden/stairs_64x48.dump 2285", "a late pixel": "golden/stairs_64x48.dump 1945", "mir-optimize": "tools/mir_optimize/",
         "f32-kernel": "kernels/f32_pixel/check.py", "f32-ptx": "kernels/f32_pixel/prove_ptx.py", "f32-files": "kernels/f32_pixel/make_gpu_files.py", "f32-pixels": "tests/f32_pixels/run.py f32_pixel", "tree-pixels": "tests/f32_pixels/run.py bvh_pixel", "render-gpu": "gpu/test.py", "m10-join": "launch/optimized/check.py", "m10-derived": "launch/optimized/derive/check.py",
         "tree-kernel": "kernels/bvh_pixel/check.py", "tree-files": "kernels/bvh_pixel/make_gpu_files.py",
         "tree-ptx": "kernels/bvh_pixel/prove_ptx.py"}
TOOL = r"""#!/usr/bin/env bash
said="$(basename "$0") $*"
echo "$said" >> ran
case "$said" in
  *scripts/ci/proofs.py* | *scripts/same_files.py*) exec python3 "$@" ;;
  *tests/refinement/run.py*)
    [ "$BROKEN" != "a proof is left out" ] || set -- "${@:1:$(($# - 1))}"
    [ $# -gt 3 ] || set -- "$@" $(python3 scripts/ci/proofs.py part 1) $(python3 scripts/ci/proofs.py part 2)
    printf '  %s: the PTX does what its MIR says, by the proof that rattle-ptx wrote\n' "${@:4}"
    echo "refinement: $(($# - 3)) proofs, all as expected" ;;
  *tests/refinement/model.py*) [ -z "${SLOW:-}" ] || sleep "$SLOW" ;;
  *f32_pixel/make_gpu_files.py*)
    python3 -c 'import gzip; open("kernels/f32_pixel/gpu/64x48.gz", "wb").write(gzip.compress(b"a world\n", 1))'
    [ "$BROKEN" != f32-golden ] || echo changed >> kernels/f32_pixel/gpu/pixel_f32.ptx ;;
  *bvh_pixel/make_gpu_files.py*) [ "$BROKEN" != tree-golden ] || echo changed >> kernels/bvh_pixel/gpu/tree_proved.ptx ;;
esac
for step in "${STEPS[@]}"; do [ -z "$step" ] || case "$said" in *"$step"*) exit 3 ;; esac; done
exit 0
"""
MAKE = """#!/usr/bin/env bash
case " $BROKEN " in *" pixel-kernel "*) exit 1 ;; esac
mkdir -p out/regen/kernels build
cp golden/pixel.ptx golden/ptxas.log out/regen/
cp golden/ptxas.log out/regen/ptxas.sm_75.log
touch out/regen/pixel.cubin out/regen/pixel.sm_75.cubin out/regen/kernels/{double,refused}.ptx
case " $BROKEN " in *" golden-pixel "*) echo changed >> out/regen/pixel.ptx ;; esac
case " $BROKEN " in *" ptxas "*) echo 'ptxas warning : a stack size' >> out/regen/ptxas.log ;; esac
printf '#!/bin/sh\\n' > build/gpu_run
chmod +x build/gpu_run
"""
BUILD = """#!/usr/bin/env bash
case " $BROKEN " in *" build "*) exit 1 ;; esac
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as file:
        file.write(text)
    os.chmod(path, 0o755)


class Copy:
    def __init__(self, place):
        self.place = place
        for name in ("scripts/check.sh", "scripts/ci/checks.tsv", "scripts/ci/gate.py", "scripts/ci/proofs.py", "scripts/same_files.py", "tests/refinement/run.py"):
            os.makedirs(os.path.dirname(f"{place}/{name}"), exist_ok=True)
            shutil.copy(f"{root}/{name}", f"{place}/{name}")
        for name, text in {"golden/pixel.ptx": "a kernel\n", "golden/ptxas.log": "ptxas info : Used 1 registers\n", "golden/proved/double.ptx": "", "golden/pixel_proofs.txt": "88 of 88\n",
                           "kernels/bvh_pixel/gpu/tree_proved.ptx": "a tree\n", "kernels/f32_pixel/gpu/pixel_f32.ptx": "a loop\n", ".gitignore": "out/\nbuild/\nbin/\nhome/\nran\n"}.items():
            write(f"{place}/{name}", text)
        with open(f"{place}/kernels/f32_pixel/gpu/64x48.gz", "wb") as file:
            file.write(gzip.compress(b"a world\n", 9, mtime=0))
        write(f"{place}/scripts/build_rattle_ptx.sh", BUILD)
        write(f"{place}/scripts/make_kernel.sh", MAKE)
        for tool in ("bin/python3.13", "bin/ptxas", "bin/antt", "bin/cc", "home/bin/rattle"):
            write(f"{place}/{tool}", "")
        os.makedirs(f"{place}/home/compiler")
        for words in (["init", "-q"], ["add", "."], ["-c", "user.name=a", "-c", "user.email=a@example.com", "commit", "-q", "-m", "all"]):
            subprocess.run(["git", *words], cwd=place, check=True, capture_output=True)

    def start(self, words, broken, **more):
        """Starts check.sh, with the steps in `broken` failing."""
        steps = [STEPS[name] for name in ([broken] if broken in STEPS else broken.split()) if name in STEPS]
        array = "STEPS=(" + " ".join(f"'{step}'" for step in steps) + ")\n"
        for tool in ("python3.13", "ptxas", "antt", "cc"):
            write(f"{self.place}/bin/{tool}", TOOL.replace("said=", array + "said=", 1))
        env = {name: value for name, value in os.environ.items() if name not in ("GITHUB_ACTIONS", "RATTLE_PTX", "PTXAS")}
        env.update(PATH=f"{self.place}/bin:{env['PATH']}", RATTLE_HOME=f"{self.place}/home", RATTLE_SRC=f"{self.place}/home", BROKEN=broken, **more)
        return subprocess.Popen(["bash", "scripts/check.sh", *words], cwd=self.place, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)

    def check(self, words, broken, **more):
        running = self.start(words, broken, **more)
        said = running.communicate(timeout=60)[0]
        return running.returncode, said

    def stopped(self):
        """Stops check.sh halfway, after a whole run, and gives whether no results are there."""
        os.remove(f"{self.place}/ran")
        running = self.start((), "", SLOW="30")
        until = time.monotonic() + 20
        while "model.py" not in self.ran() and time.monotonic() < until:
            time.sleep(0.05)
        os.killpg(running.pid, signal.SIGKILL)
        running.communicate()
        return not os.listdir(f"{self.place}/out/results")

    def ran(self):
        path = f"{self.place}/ran"
        return open(path).read() if os.path.exists(path) else ""

    def states(self):
        """What the one file of results says of each check."""
        names = os.listdir(f"{self.place}/out/results")
        assert len(names) == 1, names
        with open(f"{self.place}/out/results/{names[0]}") as file:
            return {row[1]: row[2] for row in (line.split("\t") for line in file) if row[0] == "check"}

    def gate(self, groups, mode="quick"):
        commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.place, check=True, capture_output=True, text=True).stdout.strip()
        return subprocess.run([sys.executable, "scripts/ci/gate.py", "out/results", commit, mode, *(groups or ["all"])], cwd=self.place, capture_output=True).returncode == 0

    def has_new_golden(self):
        with open(f"{self.place}/golden/pixel.ptx") as file:
            return file.read() == "a kernel\nchanged\n"

    def clean(self):
        subprocess.run(["git", "checkout", "-q", "--", "."], cwd=self.place, check=True)
        for name in ("out", "build"):
            shutil.rmtree(f"{self.place}/{name}", ignore_errors=True)
        if os.path.exists(f"{self.place}/ran"):
            os.remove(f"{self.place}/ran")


class Copies:
    """As many copies as there are processors, each used by one run at a time and cleaned after it."""

    def __enter__(self):
        self.folder = tempfile.TemporaryDirectory()
        self.free = queue.Queue()
        for number in range(os.cpu_count()):
            self.free.put(Copy(f"{self.folder.name}/{number}"))
        return self

    def __exit__(self, *_):
        self.folder.cleanup()

    @contextlib.contextmanager
    def one(self):
        copy = self.free.get()
        try:
            yield copy
        finally:
            copy.clean()
            self.free.put(copy)
