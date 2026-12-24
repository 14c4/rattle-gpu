#!/usr/bin/env python3
"""Checks launch/thread: what one thread of a launch of `double` stores (M6, step 2), with its proof, and a thread that meets all that it assumes.

usage: check.py REFINEMENT_DIR OUT_DIR        (REFINEMENT_DIR is out/refinement, which scripts/check.sh leaves; about 20 seconds)

The whole proof has to be accepted, with no axioms. Changed versions have to be refused, each at the changed place or where the proof needs it.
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

MODULES = ["Code", "Statement", "Example", "Following", "Memory", "Main", "Double", "Start", "Quiet", "Ending", "Theorem"]
FILES = {module: f"{root}/launch/double/proofs/Code.antt" if module == "Code" else f"{here}/{module}.antt" for module in MODULES}
# What is wrong, the file, the text in it, what takes its place, and what an error has to be about.
WRONG = [
    ("it stores 43", "Example", "(stored globals launch ended ≡ 42)", "(stored globals launch ended ≡ 43)", "in `stores_42`"),
    ("it has another index", "Example", "(index_of globals ≡ 21)", "(index_of globals ≡ 22)", "in `stores_42`"),
    ("the context is on its stack", "Example", "stack = range 65536 4096;", "stack = range 4096 65536;", "in `is_launched`"),
    ("it stops after 30 instructions", "Example", "ended = after 31 start", "ended = after 30 start", "in `runs`"),
    ("the claim is another product", "Statement", "≡ c * index_of globals\n\n", "≡ c * index_of globals + 1\n\n", "in `follows`"),
    ("PTX that multiplies something else", "Statement", "binary (arithmetic mul_lo u64) 11 3 4", "binary (arithmetic mul_lo u64) 11 3 3", "in `accepted`"),
    ("PTX that stores before the product is there", "Statement", "    mov b64 2 11,\n    st_param (integer u64) 2 retval whole,\n",
     "    st_param (integer u64) 2 retval whole,\n    mov b64 2 11,\n", "in `accepted`"),
    ("MIR that multiplies something else", "Code", "(copy 3) (copy 4)", "(copy 3) (copy 3)", "in `accepted`"),
    ("nothing says that the context is aligned", "Statement", "it.context % 4 ≡ 0", "it.context % 4 ≡ it.context % 4", "in `callers`"),
    ("nothing says that the stack is apart", "Statement", "in_range globals.stack (it.context + at) ≡ false", "in_range globals.stack (it.context + at) ≡ in_range globals.stack (it.context + at)", "in `is_free`"),
    ("an axiom", "Theorem", """pub is_a_run_of : (c : ℕ) (globals : Globals) (it : Launch) (start ended : Cpu Registers) → IsARun c globals it start ended
is_a_run_of c globals it start ended proved it_did = is_a_run c globals it start ended proved it_did""",
     "axiom is_a_run_of : (c : ℕ) (globals : Globals) (it : Launch) (start ended : Cpu Registers) → IsARun c globals it start ended", "AxiomNotAccepted: this check does not accept the axiom `LaunchThread.Theorem.is_a_run_of`"),
]


def check(out, name, changed="", old="", new=""):
    folder = f"{out}/{name}"
    os.makedirs(f"{folder}/src")
    with open(f"{sys.argv[1]}/double/antt-project.json") as file:
        refinement.project(folder, "LaunchThread", json.load(file)["mounts"])
    for module, path in FILES.items():
        with open(path) as file:
            text = file.read()
        if module == changed:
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
    print("  a thread of `double` stores the context times its index, and one that meets the assumptions: " + ("ok" if fine else f"WRONG\n{report[:3000]}"))
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        for (what, _, _, _, about), (code, report) in zip(WRONG, pool.map(lambda k: check(out, f"wrong_{k}", *WRONG[k][1:4]), range(len(WRONG)))):
            right = code == 1 and about in report and "not in scope" not in report
            fine = fine and right
            print(f"  refused, {what}: " + ("ok" if right else f"WRONG\n{report[:3000]}"))
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
