#!/usr/bin/env python3
"""Tests run.sh without a GPU, on tests/launcher/fake_cuda.c in place of NVIDIA's driver: it passes on what the programs expect, and fails on one wrong bit,
on a NaN's place taken by a number, on a trap, and when even the control passes.

usage: test.py OUT_DIR        (half a minute; needs a C compiler)
"""
import os
import re
import shutil
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
work = os.path.abspath(sys.argv[1])
shutil.rmtree(work, ignore_errors=True)
os.makedirs(f"{work}/results")
subprocess.run(["cc", "-shared", "-fPIC", "-o", f"{work}/libcuda.so.1", f"{here}/../launcher/fake_cuda.c"], check=True)
env = dict(os.environ, LD_LIBRARY_PATH=work, FAKE_CUDA_RESULTS=f"{work}/results", GPU_MODEL_OUT=f"{work}/out")
subprocess.run(["tar", "-xzf", f"{here}/programs.tar.gz", "-C", work], check=True)

answers = {}
for name in [line.split()[0] for line in open(f"{work}/programs.txt")]:
    with open(f"{work}/{name}.dump") as file:
        text = file.read()
    count = re.match(r"kernel \w+ (\d+)", text)[1]
    answers[f"{name}_{count}"] = bytes.fromhex(re.search(r"results (\w+)", text)[1])
    with open(f"{work}/results/{name}_{count}", "wb") as file:
        file.write(answers[f"{name}_{count}"])
first, second = list(answers)[:2]
bad = 0


def case(what, code, said, changes):
    """Runs the script with some of the driver's answers changed."""
    global bad
    for name, data in changes.items():
        with open(f"{work}/results/{name}", "wb") as file:
            file.write(data)
    done = subprocess.run([f"{here}/run.sh"], env=env, capture_output=True, text=True)
    with open(f"{work}/out/report.txt") as file:
        report = file.read()
    ok = done.returncode == code and re.search(said, report) is not None
    bad += not ok
    print(f"  {what}: " + ("as expected" if ok else f"WRONG (exit {done.returncode})\n{report[-2000:]}{done.stderr}"))
    for name in changes:
        with open(f"{work}/results/{name}", "wb") as file:
            file.write(answers[name])


def with_bit(data, at):
    return data[:at] + bytes([data[at] ^ 1]) + data[at + 1:]


# A record with a NaN: its third number, at 16 bytes of 32.
name, at = next((name, at) for name, data in answers.items() for at in range(16, len(data), 32) if data[at + 7] & 0x7F == 0x7F and data[at + 6] > 0xF0)
other_nan = answers[name][:at] + (0xFFF8 << 48).to_bytes(8, "little") + answers[name][at + 8:]
number = answers[name][:at] + (0x3FF0 << 48).to_bytes(8, "little") + answers[name][at + 8:]
case("the right answers", 0, rf"ALL {len(answers)} PASS", {})
case("another NaN", 0, rf"ALL {len(answers)} PASS", {name: other_nan})
case("a number for a NaN", 1, rf"{len(answers) - 1} programs PASS, 1 FAIL", {name: number})
case("one wrong bit", 1, rf"(?s){second.rsplit('_', 1)[0]} FAIL.*index 1, scalar 1.*, 1 FAIL", {second: with_bit(answers[second], 32 + 8)})
case("a trap", 1, r"(?s)FAIL \(exit 1\).*a fake error.*, 1 FAIL", {second: b""})
control = with_bit(answers[first], 15)
case("a control that passes", 2, r"the control didn't fail", {first: control})
print("run.sh: " + (f"{bad} problems" if bad else "all as expected"))
sys.exit(1 if bad else 0)
