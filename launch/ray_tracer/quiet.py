#!/usr/bin/env python3
"""Checks that no function of the program that calls the ray tracer's kernel asks for an atomic access, a fence or an exposed pointer (E75).

usage: quiet.py REFINEMENT_DIR STATICS_DIR THREAD_DIR OUT_DIR

  - REFINEMENT_DIR is out/refinement, which scripts/check.sh leaves
  - STATICS_DIR is what statics.py left
  - THREAD_DIR is what launch/thread/check.py left

AnTT decodes the MIR of each function that the verdict links, and runs `is_quiet` of launch/thread/Calling.antt on it. As a control, the program with
the default heap has to fail, since that heap has atomics. This takes a few seconds and ends with ALL PASS.
"""
import concurrent.futures
import json
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
import run as refinement


def loud(path, given, thread, folder, cache):
    """The names of a program's functions, and of those that aren't quiet."""
    functions = list(refinement.Mir(path).functions.items())
    os.makedirs(f"{folder}/src")
    with open(f"{given}/double/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    refinement.project(folder, "Quiet", {**mounts, "LaunchThread": f"{thread}/right"})
    # The definitions that decoding a function opens, and where they are, from a proof that rattle-ptx wrote
    with open(f"{given}/double/src/Lib.antt") as file:
        text = file.read()
    start = text.index("unfolding", text.index("pub theorem"))
    opened = text[start:text.index("theorem =", start)].rstrip().replace("unfolding", "unfolding quiet_bytes", 1)
    modules = re.findall(r"^use Rattle\.mir\.specs\..+\n", text, re.M)
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("".join(modules) + """from LaunchThread.Calling use is_quiet
from Prim.Native.Nat use ℕ
from RattlePtx.Statement use decode
from std.Bool use Bool, false, true
from std.List use List, [], ◌∷◌
from std.Option use none, some
from std.Path use refl, ◌≡◌

quiet_bytes : List ℕ → Bool
quiet_bytes bytes = elim (decode bytes) [ some f ↦ is_quiet f.body | none ↦ false ]
""")
        for number, (_, (_, data)) in enumerate(functions):
            file.write(f"\nquiet_{number} : quiet_bytes [ {', '.join(map(str, data))} ] ≡ true\n{opened}\nquiet_{number} = refl\n")
    code, report = refinement.antt(f"{folder}/src", cache)
    wrong = {int(number) for number in re.findall(r"in `quiet_(\d+)`", report)}
    if (code == 0) != (not wrong) or code == 0 and not refinement.accepted(code, report, "Quiet"):
        sys.exit(report[:3000])
    return [name for name, _ in functions], [functions[number][0] for number in sorted(wrong)]


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    given, statics, thread, out = (os.path.abspath(path) for path in sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        (names, bad), (others, atomics) = pool.map(
            lambda label: loud(f"{statics}/{label}/one_call.mir", given, thread, f"{out}/{label}", f"{thread}/cache"), ["lent", "default"])
    fine = not bad and "plain_gpu::pixel_kernel" in names
    print(f"  the program that calls the kernel: {len(names)} functions, not quiet: {', '.join(bad) or 'none'}")
    fine = fine and bool(atomics) and all(name.startswith(("heap::", "core::sync::atomic::")) for name in atomics)
    print(f"  with the default heap: {len(others)} functions, not quiet: {len(atomics)}, of the heap and of core::sync::atomic")
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
