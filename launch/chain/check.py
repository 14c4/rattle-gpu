#!/usr/bin/env python3
"""Checks launch/chain: that launches of any kernels can be put together, if each leaves what the next one asks for (M13).

usage: check.py REFINEMENT_DIR OUT_DIR        (REFINEMENT_DIR is out/refinement, which scripts/check.sh leaves; about half a minute)

The whole proof has to be accepted, with no axioms. Changed versions have to be refused, each where the proof needs what was changed.
"""
import concurrent.futures
import json
import os
import re
import shutil
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [f"{root}/launch/thread", f"{root}/tests/refinement", f"{root}/tools"]
import check as thread
import run as refinement

MODULES = ["Chain", "Composes", "Bytes", "NoMore", "One", "Elements", "Twice", "TwoKernels"]
# What is wrong, the file, the text in it, what takes its place, and what an error has to be about.
WRONG = [
    # What `Chain` assumes. Without any of it the theorem has to fail.
    ("nothing has to stay in memory between two launches", "Chain", "owned address ≡ true → after address ≡ before address", "owned address ≡ true → after address ≡ after address", "in `about_a_context`"),
    ("a launch may begin before the one before it has ended", "Chain", "        → AllHaveEnded s.file s.grid last\n", "        → ((who : ℕ) → who < threads_in s.grid → who ≡ who)\n", "in `composes`"),
    ("a launch finds what the one before it found, and not what that one left", "Chain", "        → Chain rest last.shared after\n", "        → Chain rest first.shared after\n", "in `composes`"),
    ("the host needn't find what the last launch left", "Chain", "is_done : {before after : Shared} → IsKept before after", "is_done : {before after : Shared} → IsKept before before", "in `composes`"),
    ("a stack may lie on the program's memory", "Chain", "owned address ≡ true → in_range (s.grid.globals who).stack address ≡ false", "owned address ≡ true → in_range (s.grid.globals who).stack address ≡ in_range (s.grid.globals who).stack address", "in `is_a_launch`"),
    ("memory may hold numbers that are no bytes", "Chain", "(seen_by s.file s.grid first who).bytes address < 256", "(seen_by s.file s.grid first who).bytes address ≡ (seen_by s.file s.grid first who).bytes address", "in `is_a_launch`"),
    ("`Chain` asks for more than M6 does, fewer threads", "Chain", "pub are_few : threads_in s.grid ≤ 2 ^ 32", "pub are_few : threads_in s.grid ≤ 2 ^ 31", "in `is_started`"),
    # The theorem
    ("a claim about any memory lasts until the next launch", "Composes", "IsKept owned before after → Holds before → Holds after", "IsKept owned before after → Holds before → Holds before", "in `composes`"),
    ("a launch is proved from what a later one leaves", "Composes", "Does s (Holds n) (Holds (suc n)))", "Does s (Holds (suc n)) (Holds (suc n)))", "in `composes`"),
    ("an axiom in place of the proof", "Composes", """  pub composes {ℓ} : (Holds : (ended : ℕ) → Shared → Type ℓ) (stages : List Stage)
      → ((n : ℕ) → IsAboutOwned (Holds n))
      → ((n : ℕ) (s : Stage) → get_elem? stages n ≡ some s → Does s (Holds n) (Holds (suc n)))
      → {before after : Shared} → Chain owned stages before after
      → Holds 0 before → Holds (length stages) after
  composes Holds [] about _ (is_done kept) holds = about 0 _ _ kept holds
  composes Holds (s ∷ rest) about each (runs kept started apart run ended more) holds =
      composes (λ n. Holds (suc n)) rest (λ n. about (suc n)) (λ n t found. each (suc n) t found) more
        (each 0 s refl _ _ started apart (about 0 _ _ kept holds) run ended)
""", """  axiom pub composes {ℓ} : (Holds : (ended : ℕ) → Shared → Type ℓ) (stages : List Stage)
      → ((n : ℕ) → IsAboutOwned (Holds n))
      → ((n : ℕ) (s : Stage) → get_elem? stages n ≡ some s → Does s (Holds n) (Holds (suc n)))
      → {before after : Shared} → Chain owned stages before after
      → Holds 0 before → Holds (length stages) after
""",
     "AxiomNotAccepted: this check does not accept the axiom `LaunchChain.Composes.composes`"),
    # What a launch asks of memory
    ("the array may lie on the input", "One", "→ in_range block.addresses address ≡ true → in_range (array k q placement statics grid it) address ≡ false",
     "→ in_range block.addresses address ≡ true → in_range (array k q placement statics grid it) address ≡ in_range (array k q placement statics grid it) address", "in `is_a_launch`"),
    ("the input's bytes needn't be there", "One", "pub has_bytes : Agree (λ _. Unit {0}) statics shared", "pub has_bytes : Agree (λ _. Unit {0}) statics λ _. 0", "in `is_a_launch`"),
    ("the input may lie in memory that isn't the program's", "One", "→ in_range block.addresses address ≡ true → owned address ≡ true", "→ in_range block.addresses address ≡ true → owned address ≡ owned address", "in `is_a_launch`"),
    ("a table may be elsewhere", "One", "→ generic_address (grid.globals who) table.name ≡ placement.of_static table.id", "→ generic_address (grid.globals who) table.name ≡ generic_address (grid.globals who) table.name", "in `is_a_launch`"),
    ("an array's elements lie one byte further on each time", "Elements", "(place + start + k * layout.size)", "(place + start + k * suc layout.size)", "in `are_there`"),
    # `double`, launched twice
    ("the second launch reads another buffer", "Twice", "(reads_it : second.context ≡ first.results + j * 8)", "(reads_it : second.context ≡ second.results + j * 8)", "in `each`"),
    ("the second launch reads the next element", "Twice", "(reads_it : second.context ≡ first.results + j * 8)", "(reads_it : second.context ≡ first.results + suc j * 8)", "in `each`"),
    ("the element is past those that the first launch left", "Twice", "(is_result : j < first.count)", "(is_result : j ≤ first.count)", "in `each`"),
    ("the launches are in the other order", "Twice", "stages = [ stage one first, stage two second ]", "stages = [ stage two second, stage one first ]", "in `each`"),
    # The two kernels, with their runs
    ("`double` starts from what was there before `outer` ran", "TwoKernels",
     # With the proof that this is made of bytes, so that only the step between the two launches is wrong
     [("Outer.last.shared", "Outer.first.shared"), ("Outer.grid Outer.last\n", "Outer.grid Outer.first\n"), ("Outer.grid Outer.runs λ who", "Outer.grid {first = Outer.first} is_there λ who")], None, "in `both_ran`"),
    ("`double` stops before its end", "TwoKernels", "last = after (rounds 13 [ 0, 1, 2 ]) called", "last = after (rounds 12 [ 0, 1, 2 ]) called", "in `all_have_ended`"),
    ("`outer`'s array isn't the program's own", "TwoKernels", " || in_range (range 20480 24) address", "", "in `outer_leads`"),
    ("the claim is about another element of `outer`", "TwoKernels", "(answer : ℕ) × Allowed 0 answer × (number_at 4 memory 20480 ≡ answer % 2 ^ 32)", "(answer : ℕ) × Allowed 1 answer × (number_at 4 memory 20480 ≡ answer % 2 ^ 32)", "in `outer_leads`"),
]


def lay_out(folder, name, files, mounts, changed="", old="", new=""):
    os.makedirs(f"{folder}/src")
    refinement.project(folder, name, mounts)
    for module, path in files.items():
        with open(path) as file:
            text = file.read()
        if module == changed:
            for one, other in [(old, new)] if isinstance(old, str) else old:
                assert one in text and (not isinstance(old, str) or text.count(one) == 1), one
                text = text.replace(one, other)
        with open(f"{folder}/src/{module}.antt", "w") as file:
            file.write(text)
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write(f"mod {name} where\n\n" + "".join(f"pub mod {module}\n" for module in files))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    given, out = (os.path.abspath(path) for path in sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    with open(f"{given}/double/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    lay_out(f"{out}/thread", "LaunchThread", thread.FILES, mounts)
    mounts["LaunchThread"] = f"{out}/thread"
    files = {module: f"{here}/{module}.antt" for module in MODULES}

    def check(name, *change):
        lay_out(f"{out}/{name}", "LaunchChain", files, mounts, *change)
        return refinement.antt(f"{out}/{name}/src", f"{out}/cache")

    code, report = check("right")
    fine = refinement.accepted(code, report, "LaunchChain")
    print("  what each launch of a chain leaves is what the next one finds, for any kernels: " + ("ok" if fine else f"WRONG\n{report[:6000]}"), flush=True)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for (what, *_, about), (code, report) in zip(WRONG, pool.map(lambda k: check(f"wrong_{k}", *WRONG[k][1:4]), range(len(WRONG)))):
            errors = [line for line in report.splitlines() if re.match(r"\S+\.antt:\d+:\d+: (?!warning|note|DependsOnUnadmitted)", line)]
            right = code == 1 and any(about in line for line in errors + re.findall("AxiomNotAccepted: .*", report)) and not any(": Scope: " in line or ": Parse: " in line for line in errors)
            fine = fine and right
            print(f"  refused, {what}: " + ("ok" if right else f"WRONG\n" + "\n".join(line[:400] for line in errors)), flush=True)
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
