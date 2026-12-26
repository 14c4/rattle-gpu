#!/usr/bin/env python3
"""The gate for `IsPromotion` (docs/EVIDENCE.md, E147): one promotion that the optimizer really made, proved to be one in upstream's sense, by way of upstream's theorem about plans.

usage: check.py CHECKED_DIR WORK_DIR OUT_DIR        (what launch/optimized/derive/check.py and kernels/f32_pixel/check.py leave: out/launch_derive and out/f32_pixel; under a minute)

It isn't a checker, and no step counts as taken for it. It says whether a checker can be built on that theorem, and what such a checker has to decide.
"""
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, f"{root}/launch/optimized/derive")
import check as derive
import cut
import record

FUNCTION = "single::mean::develop"
# What is wrong, the text in Develop.antt, what takes its place, and what an error has to be about.
WRONG = [
    ("the load gives another field", "⨾ assign 65 (operand (copy 63)) ⨾ assign 57 (extract (copy 65) 0 0)", "⨾ assign 65 (operand (copy 63)) ⨾ assign 57 (extract (copy 65) 0 1)", "in `is_replaced`"),
    ("the store goes to a local that isn't the variable's", "before_it (assign 63 (operand (copy 54)) ⨾", "before_it (assign 64 (operand (copy 54)) ⨾", "in `is_replaced`"),
    ("the new code leaves the store out", "before_it (assign 63 (operand (copy 54)) ⨾ assign 65", "before_it (assign 65", "in `is_replaced`"),
    ("the variable's address goes elsewhere", "    ⨾ assign 27 (extract (copy 0) 0 0)\n", "    ⨾ assign 27 (operand (copy 3))\n", "in `old_checks`"),
    ("the scratch local is one of the function's", "scratch = 65 }", "scratch = 62 }", "in `is_ready`"),
    ("fresh storage holds a value of the variable's type", "blank_value its own ≡ none → NeedsBytes", "blank_value its own ≡ blank_value its own → NeedsBytes", "in `need_bytes`"),
    ("the plan has another type for the field", "type = elim [ zero ↦ floats | suc _ ↦ number ];", "type = elim [ zero ↦ floats | suc _ ↦ float binary32 ];", "in `need`"),
]


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    checked, work, out = map(os.path.abspath, sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    program = f"{work}/out/f32_program.mir"
    story = next(story for story in record.stories(program, f"{out}/recorded", "single::pixel_kernel") if story.name == FUNCTION)
    (at,) = [k for k, version in enumerate(story.versions) if version.name == "promote"]
    types = record.lines([f"({id}, {record.numbers(data)})" for id, data in cut.File(program).declarations.values()])
    given = "mod Given where\nfrom Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n\n" + "".join(
        f"abbrev pub {name} : List ℕ\n{name} = {data}\n\n" for name, data in (("header", story.header), ("before", story.versions[at - 1].data), ("after", story.versions[at].data)))
    given += f"abbrev pub types : List (ℕ × List ℕ)\ntypes = {types}\n"
    with open(f"{checked}/right/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    with open(f"{here}/Develop.antt") as file:
        text = file.read()

    def check(name, old="", new=""):
        assert not old or text.count(old) == 1, (old, text.count(old))
        os.makedirs(f"{out}/{name}/src")
        derive.refinement.project(f"{out}/{name}", "Gate", {**mounts, "Derive": f"{checked}/right"})
        for module, its_text in (("Given", given), ("Develop", text.replace(old, new) if old else text), ("Lib", "mod Gate where\n\npub mod Given\npub mod Develop\n")):
            with open(f"{out}/{name}/src/{module}.antt", "w") as file:
                file.write(its_text)
        return derive.refinement.antt(f"{out}/{name}/src", f"{checked}/cache")

    code, report = check("right")
    good = derive.refinement.accepted(code, report, "Gate")
    print(f"  what the optimizer made of `{FUNCTION}` by promoting is `IsPromotion`, by upstream's theorem about plans, with no axioms: " + ("ok" if good else f"WRONG\n{report[:3000]}"), flush=True)
    for number, (what, old, new, about) in enumerate(WRONG):
        code, report = check(f"wrong_{number}", old, new)
        refused = code == 1 and derive.is_about(report, about)
        good &= refused
        print(f"  refused, {what}: " + ("ok" if refused else f"WRONG\n{report[:3000]}"), flush=True)
    print("ALL PASS" if good else "FAILED")
    sys.exit(not good)


if __name__ == "__main__":
    main()
