#!/usr/bin/env python3
"""Checks that the contracts of the blur's two kernels hold of the runs of their MIR (M12), from what the Rattle compiler proves of them. README.md says how.

usage: check.py OUT_DIR        (20 seconds on 4 cores)

  - the compiler proves kernels/blur, and in the same step launch/blur/proofs/: what a kernel's contract says holds of each run of a program that calls it once, on any picture
  - with something wrong in them, it refuses them, in the file and for the reason named here

It says nothing of the PTX, or of a launch. Needs scripts/setup.sh's environment.
"""
import concurrent.futures
import os
import shutil
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, f"{root}/launch")
import check as launch

# `Slice` is M13's: an array of numbers as a static.
FILES = {"Slice": f"{root}/launch/sums/Slice.antt", "Statics": f"{here}/Statics.antt", **{name: f"{here}/proofs/{name}.antt" for name in ("Host", "Rows", "Columns")}}
# What is wrong, the module, the text in it and what takes its place, and what an error has to say.
WRONG = [
    ("rows, the claim is about the next pixel", "Rows", "status ≡ 1 → v ≡ across_at xs width i;", "status ≡ 1 → v ≡ across_at xs width (suc i);", "expected type `v ≡ across_at xs width (suc i)`"),
    ("rows, the claim is about 0, not 1", "Rows", "status ≡ 1 → v ≡ across_at xs width i;", "status ≡ 0 → v ≡ across_at xs width i;", "absurd (grind only never)"),
    ("rows, the picture may have fewer pixels than its size says", "Rows", "  pub is_whole : length xs ≡ width * height\n", "  pub is_whole : length xs ≤ width * height\n", "≤ width * height"),
    ("rows, the index may be the one after the last", "Rows", "  pub is_inside : i < width * height\n", "  pub is_inside : i ≤ width * height\n", "i ≤ width * height"),
    ("rows, a pixel may be 256", "Rows", "  pub small : Each (λ n. n < 2 ^ 8) xs\n", "  pub small : Each (λ n. n < 2 ^ 9) xs\n", "expected type `Each (λ n. n < 2 ^ 8) xs`"),
    ("columns, width and height changed places in the claim", "Columns", "status ≡ 1 → v ≡ down_at xs width height i;", "status ≡ 1 → v ≡ down_at xs height width i;", "expected type `v ≡ down_at xs height width i`"),
    ("columns, nothing is asked of the sums", "Columns", "  pub sums_are_small : are_small xs\n", "  pub sums_are_small : Unit {0}\n", "expected type `are_small xs`"),
    ("rows, the program says yes without comparing", "Statics", "(return (constant (Ty.int u8) 0) ⨟ skip)\n      ⨟ skip;\n}\n\n-- fn main", "(return (constant (Ty.int u8) 1) ⨟ skip)\n      ⨟ skip;\n}\n\n-- fn main", "by_value (Value.int u8 (Value.from_bits u8 1))` (expected)"),
    ("the picture's width and height changed places in memory", "Statics", "(next_constant (scalar_constant (Ty.int u32) width) (next_constant (scalar_constant (Ty.int u32) height) no_constants))", "(next_constant (scalar_constant (Ty.int u32) height) (next_constant (scalar_constant (Ty.int u32) width) no_constants))", "whole = ap length"),
    ("the slice in memory is one longer than the array", "Statics", "(next_constant (scalar_constant Ty.usize count) no_constants)", "(next_constant (scalar_constant Ty.usize (count + 1)) no_constants)", "(picture_at xs).accepts"),
    ("an axiom", "Host", "pub equal : (a b : ℕ) → eqb_ℤ (pos b) (pos a) ≡ true → a ≡ b\nequal a b same = grind only same\n", "axiom pub equal : (a b : ℕ) → eqb_ℤ (pos b) (pos a) ≡ true → a ≡ b\n", "rests on the axiom"),
]


def crate(folder, changed=None, old="", new=""):
    """kernels/blur with these proofs beside its own. Gives what the compiler's theorem step says."""
    for part in ("src", "specs", "proofs"):
        shutil.copytree(f"{root}/kernels/blur/{part}", f"{folder}/{part}")
    for name, path in FILES.items():
        with open(path) as file:
            text = file.read()
        if name == changed:
            assert text.count(old) == 1, (old, text.count(old))
            text = text.replace(old, new)
        with open(f"{folder}/proofs/{name}.antt", "w") as file:
            file.write(text)
    with open(f"{folder}/proofs/Lib.antt") as file:
        text = file.read()
    first = "pub mod Sums\n"
    assert text.count(first) == 1
    with open(f"{folder}/proofs/Lib.antt", "w") as file:
        file.write(text.replace(first, first + "".join(f"pub mod {name}\n" for name in FILES)))
    return launch.theorem(folder, "blur")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = os.path.abspath(sys.argv[1])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    fine = True

    def tell(what, passed, said):
        nonlocal fine
        fine = fine and passed
        print(f"  {what}: " + ("ok" if passed else f"WRONG\n{said[:3000]}"), flush=True)

    # Threads alone: each waits for a program of its own.
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        right = pool.submit(crate, f"{out}/right")
        others = [pool.submit(crate, f"{out}/wrong_{number}", *change[1:4]) for number, change in enumerate(WRONG)]
        said = right.result()
        tell("the contracts of `rows` and `columns` hold of each run of a program that calls one of them once, on any picture", not said, said)
        for (what, *_, about), other in zip(WRONG, others):
            said = other.result()
            # A text that can't be read, or a name that isn't there, would be refused for no good reason.
            tell(f"refused, {what}", said.startswith("error") and about in said and not any(no in line for line in said.split("\n") if line.startswith("error") for no in ("is not in scope", "has no `", "not found")), said)
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
