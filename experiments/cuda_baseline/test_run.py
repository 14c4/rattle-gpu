#!/usr/bin/env python3
"""Tests bench.c and run.py without a GPU, on fake_cuda.c in place of NVIDIA's driver: that they find the ratios of times that were put there, choose
the fastest design, and refuse a wrong picture, launches that disagree, a kernel that fails, PTX that the driver doesn't take, and files that changed.

usage: test_run.py        about a minute. The pictures come from the CPU: the proved kernel's, and one by cuda_best's source
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
place = f"{root}/out/cuda_baseline/test"
shutil.rmtree(place, ignore_errors=True)
os.makedirs(f"{place}/results")
os.environ.update(CUDA_BASELINE_OUT=place, LD_LIBRARY_PATH=place, FAKE_CUDA_RESULTS=f"{place}/results")
sys.path.insert(0, here)
import check_cpu  # noqa: E402
import run  # noqa: E402

subprocess.run(["gcc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", f"{place}/libcuda.so.1", f"{here}/fake_cuda.c"], check=True)
os.makedirs(check_cpu.work, exist_ok=True)
SIZE = "64x48"
bad = []


def check(what, right, said=""):
    print(f"  {what}: {'ok' if right else 'WRONG' + chr(10) + said}", flush=True)
    if not right:
        bad.append(what)


# The fake driver knows no scene, so there is one, and the pictures have one size.
run.SCENES = ["stairs"]
want = check_cpu.kept_picture("stairs", SIZE)
run.PICTURES[f"stairs {SIZE}"] = hashlib.sha256(want).hexdigest()
near = bytes([want[0] ^ 1]) + want[1:]
far = bytes(255 - it for it in want)
SECONDS = {"tree_proved": 0.6, "tree_4": 0.5, "cuda_same": 0.4, "cuda_unchecked": 0.3, "cuda_best": 0.2}


def picture(name, bytes_):
    with open(f"{place}/results/{name}.3072", "wb") as file:
        file.write(bytes_)


for name, seconds in SECONDS.items():
    picture(name, near if name == "cuda_best" else want)
    with open(f"{place}/results/{name}.seconds", "w") as file:
        file.write(str(seconds))
kernels = {name: said for name, said in run.CONFIG["kernels"].items() if not name.startswith("cuda_best")}
tuned = {"ptx": "experiments/cuda_baseline/gpu/tune/wide4.fast.ptx", "entry": "cuda_best", "tree": "wide4", "exact": False}
run.CONFIG.update(frozen=True, headline=SIZE, continuity=SIZE, rounds=4, kernels={**kernels, "cuda_cubql": tuned, "cuda_best_strict": tuned, "cuda_best": tuned})
run.CONFIG["tune"].update(cubql=["cubql2", "cubql2early"], rounds=2, rounds_again=3)
run.CONFIG["scale"].update(sizes=[SIZE])
run.LIMITS = {"differ": 0.02, "mae": 0.03, "rmse": 0.2, "max": 32, "mean": 0.02}
clean = {"status": ""}
run.git = lambda *words: clean["status"] if words[0] == "status" else "0" * 40


def step(function):
    """What it gave and what it said. A step that stops gives its reason."""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        try:
            code = function()
        except SystemExit as stop:
            code = str(stop)
    return code, said.getvalue()


code, said = step(run.final)
check("the benchmark passes", code is False, said)
check("it finds the ratio that was put there", "tree_proved / cuda_best              3.000   (3.000 to 3.000)" in said, said)
check("and its parts", all(it in said for it in ("tree_proved / cuda_same              1.500", "cuda_same / cuda_unchecked           1.333")), said)
with open(f"{place}/final.jsonl") as file:
    kept = [json.loads(line) for line in file]
check("it keeps each process", sum(it["kind"] == "process" for it in kept) == 2 * 4 * 7 and all(len(it["said"]["gpu"]) == 4 for it in kept if it["kind"] == "process"))
clean["status"] = " M bench.c"
code, said = step(run.final)
check("it refuses files that changed", "isn't as it was committed" in str(code), said)
clean["status"] = ""
run.CONFIG["frozen"] = False
check("it refuses a benchmark that isn't frozen", "isn't frozen" in str(step(run.final)[0]))
run.CONFIG["frozen"] = True
code, said = step(run.tune)
check("tune chooses two", code is False and "CHOSEN: cuda_cubql is cubql2" in said, said)
run.LIMITS, kept_limits = {**run.LIMITS, "differ": 0}, run.LIMITS
code, said = step(run.tune)
check("tune chooses none whose picture is wrong", "no candidate gave a right picture" in str(code), said)
run.LIMITS = kept_limits
code, said = step(run.scale)
check("scale gives the time of a pixel", code is False and f"{0.6 * 1.01 * 1e9 / 3072:.1f}"[:5] in said, said)
picture("cuda_best", far)
code, said = step(run.quick)
check("a wrong picture of cuda_best", code is True and "WRONG  cuda_best" in said, said)
picture("cuda_best", near)
picture("tree_proved", near)
code, said = step(run.quick)
check("one wrong byte of the proved kernel", code is True and "WRONG  tree_proved stairs 64x48: not the proved kernel's bytes" in said, said)
picture("tree_proved", want)
os.environ["FAKE_CUDA_DRIFT"] = "1"
code, said = step(run.quick)
check("launches that disagree", code is True and "not every launch gave the same picture" in said, said)
del os.environ["FAKE_CUDA_DRIFT"]
os.remove(f"{place}/results/cuda_same.3072")
code, said = step(run.quick)
check("a kernel that fails", code is True and "WRONG  cuda_same" in said and "failed" in said, said)
picture("cuda_same", want)
with open(f"{place}/not.ptx", "w") as file:
    file.write("no PTX")
run.CONFIG["kernels"]["cuda_same"] = {"ptx": os.path.relpath(f"{place}/not.ptx", root), "entry": "cuda_same", "exact": True}
code, said = step(run.quick)
check("PTX that the driver refuses", "doesn't take the PTX of cuda_same" in str(code), said)
print("ALL PASS" if not bad else f"FAILED: {bad}")
sys.exit(bool(bad))
