#!/usr/bin/env python3
"""Checks launch/thread: the claim about one thread of a launch of `double` (M6, step 2), and a thread that meets all that it assumes.

usage: check.py REFINEMENT_DIR OUT_DIR        (REFINEMENT_DIR is out/refinement, which scripts/check.sh leaves; about 20 seconds)

The claim has no proof yet. Changed examples have to be refused.
"""
import concurrent.futures
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
import run as refinement

FILES = {"Code": f"{root}/launch/double/proofs/Code.antt", "Statement": f"{here}/Statement.antt", "Example": f"{here}/Example.antt"}
# What is wrong, the text in Example.antt, what takes its place, and what the first error has to be about.
WRONG = [
    ("it stores 43", "(stored globals launch ended ≡ 42)", "(stored globals launch ended ≡ 43)", "in `stores_42`"),
    ("it has another index", "(index_of globals ≡ 21)", "(index_of globals ≡ 22)", "in `stores_42`"),
    ("the context is on its stack", "stack = range 65536 4096;", "stack = range 4096 65536;", "in `is_launched`"),
    ("it stops after 30 instructions", "ended = after 31 start", "ended = after 30 start", "in `runs`"),
]


def check(out, name, old="", new=""):
    folder = f"{out}/{name}"
    os.makedirs(f"{folder}/src")
    with open(f"{sys.argv[1]}/double/antt-project.json") as file:
        refinement.project(folder, "LaunchThread", json.load(file)["mounts"])
    for module, path in FILES.items():
        with open(path) as file:
            text = file.read()
        if old and module == "Example":
            assert text.count(old) == 1, (old, text.count(old))
            text = text.replace(old, new)
        with open(f"{folder}/src/{module}.antt", "w") as file:
            file.write(text)
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("mod LaunchThread where\n\n" + "".join(f"pub mod {module}\n" for module in FILES))
    return refinement.antt(f"{folder}/src", f"{out}/cache")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = os.path.abspath(sys.argv[2])
    shutil.rmtree(out, ignore_errors=True)
    code, report = check(out, "right")
    fine = refinement.accepted(code, report, "LaunchThread")
    print("  a thread that meets the claim's assumptions, and its run: " + ("ok" if fine else f"WRONG\n{report[:3000]}"))
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        for (what, _, _, about), (code, report) in zip(WRONG, pool.map(lambda k: check(out, f"wrong_{k}", *WRONG[k][1:3]), range(len(WRONG)))):
            right = code == 1 and about in report and "not in scope" not in report
            fine = fine and right
            print(f"  refused, {what}: " + ("ok" if right else f"WRONG\n{report[:3000]}"))
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
