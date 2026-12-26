#!/usr/bin/env python3
"""Tests launcher/gpu_run and scripts/gpu_test.sh without a GPU, on fake_cuda.c in place of NVIDIA's driver:
that they read every dump, pass equal results, take any NaN for any other, find a wrong value, and tell
a launch that has to fail from one that mustn't.

usage: run.py GPU_RUN WORK_DIR        (needs golden/)
"""
import os
import struct
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(root, "tools"))
import ptxsim

gpu_run, work = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
os.makedirs(work, exist_ok=True)
subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", f"{work}/libcuda.so.1",
                os.path.join(root, "tests", "launcher", "fake_cuda.c")], check=True)
bad = 0


def check(what, ptx, entry, dump, results, code, text, hmm=False, error=None):
    global bad
    with open(f"{work}/results", "wb") as file:
        file.write(results)
    env = dict(os.environ, LD_LIBRARY_PATH=work, FAKE_CUDA_RESULTS=f"{work}/results")
    if hmm:
        env["FAKE_CUDA_HMM"] = "1"
    if error:
        env["FAKE_CUDA_ERROR"] = error
    done = subprocess.run([gpu_run, f"{root}/golden/{ptx}", entry, f"{root}/golden/{dump}"],
                          capture_output=True, text=True, env=env)
    ok = done.returncode == code and text in done.stdout + done.stderr
    bad += not ok
    print(f"  {what}: " + ("ok" if ok else f"WRONG, exit {done.returncode}\n{done.stdout}{done.stderr}"))


scene = ptxsim.read_dump(open(f"{root}/golden/stairs_64x48.dump").read()).results
check("a scene", "pixel.ptx", "pixel", "stairs_64x48.dump", scene, 0, "PASS: all 9216 bytes")
check("a scene, through HMM", "pixel.ptx", "pixel", "stairs_64x48.dump", scene, 0, "PASS", hmm=True)
wrong = bytearray(scene)
wrong[3 * 667 + 1] ^= 1
check("a wrong pixel", "pixel.ptx", "pixel", "stairs_64x48.dump", wrong, 1, "index 667, scalar 1 (u8)")

zeros = ptxsim.read_dump(open(f"{root}/golden/kernels/float_comparisons.dump").read()).results
last = len(zeros) - 1
assert zeros[last] == 0
check("a zero that nobody wrote", "kernels/float_comparisons.ptx", "float_comparisons", "kernels/float_comparisons.dump",
      zeros[:last], 1, "FAIL: 1 of 112 values")
name = "float_arithmetic"
floats = ptxsim.read_dump(open(f"{root}/golden/kernels/{name}.dump").read()).results
values = [struct.unpack_from("<d", floats, at)[0] for at in range(0, len(floats), 8)]
assert any(x != x for x in values)
other = b"".join(struct.pack("<Q", 0x7FF8000000000001) if x != x else struct.pack("<d", x) for x in values)
check("other NaNs", f"kernels/{name}.ptx", name, f"kernels/{name}.dump", other, 0, "PASS")
number = next(i for i, x in enumerate(values) if x == x)
lost = floats[:8 * number] + struct.pack("<d", float("nan")) + floats[8 * number + 8:]
check("a NaN for a number", f"kernels/{name}.ptx", name, f"kernels/{name}.dump", lost, 1, "FAIL: 1 of 96 values")
check("no such entry", f"kernels/{name}.ptx", "missing", f"kernels/{name}.dump", floats, 1, "cuModuleGetFunction")
name = "index_out_of_bounds"
check("a panic", f"panics/{name}.ptx", name, f"panics/{name}.dump", b"", 0, "PASS: the kernel has to trap")
check("a timeout where a panic has to be", f"panics/{name}.ptx", name, f"panics/{name}.dump", b"", 1, "FAIL: the kernel has to trap", error="702")
check("no panic where one has to be", f"panics/{name}.ptx", name, f"panics/{name}.dump", bytes(32), 1, "FAIL: the kernel has to trap")
name = "filter"
# Its Vec's capacity equals the address that the dump gives the buffer, and isn't a pointer.
full = ptxsim.read_dump(open(f"{root}/golden/filter/filter_320x240.dump").read())
assert full.regions[0][1][:8] == full.regions[0][1][8:16]
check("a number like a pointer", "filter/filter.ptx", name, "filter/filter_320x240.dump", full.results, 0, "rewritten: 1\n")
check("a panic where none has to be", "filter/filter.ptx", name, "filter/filter_64x48.dump", b"", 1, "it may have panicked")

# The whole script, on a folder with every kernel's results, and then with one of them wrong.
answers = f"{work}/answers"
os.makedirs(answers, exist_ok=True)
for folder in ("golden", "golden/kernels", "golden/filter", "golden/proved", "golden/blur"):
    for file in os.listdir(f"{root}/{folder}"):
        if file.endswith(".dump"):
            dump = ptxsim.read_dump(open(f"{root}/{folder}/{file}").read())
            entry = "pixel" if folder == "golden" else "filter" if folder == "golden/filter" else file[:-5]
            with open(f"{answers}/{entry}_{dump.count}", "wb") as out:
                out.write(dump.results)
env = dict(os.environ, LD_LIBRARY_PATH=work, FAKE_CUDA_RESULTS=answers, GPU_TEST_OUT=f"{work}/gpu")
for wrong, code, text in ((False, 0, "PASS\nwrote"), (True, 1, "1 FAILED:\n  edges\n")):
    if wrong:
        with open(f"{answers}/edges_1", "r+b") as out:
            out.write(b"\xff")
    done = subprocess.run([f"{root}/scripts/gpu_test.sh"], capture_output=True, text=True, env=env)
    ok = done.returncode == code and text in done.stdout and (not wrong or "== edges (exit 1)" in open(f"{work}/gpu/report.txt").read())
    bad += not ok
    print(f"  gpu_test.sh, {'one wrong' if wrong else 'all right'}: " + ("ok" if ok else f"WRONG, exit {done.returncode}\n{done.stdout}{done.stderr}"))
print("launcher: " + (f"{bad} problems" if bad else "all as expected"))
sys.exit(1 if bad else 0)
