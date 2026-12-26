#!/usr/bin/env python3
"""The proofs of tests/refinement/run.py in two parts, for two machines, and which of them its log says passed.

usage: proofs.py part 1|2                the names of a part, for run.py's arguments
       proofs.py passed LOG 1|2|all      the names that passed, on one line. Exits 1 unless they are all of that part, or of both

The names come from `PROOFS` in run.py, whose text is read and not changed. Each is in one part, also a new one that nothing here knows of. Where it goes only
decides how long the parts take: run.py checks those of its `HEAVY` one after another, so both parts get about as much of these, and then of the rest.
"""
import ast
import os
import re
import sys

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SOURCE = "tests/refinement/run.py"
PARTS = (1, 2)
# Whose files other checks read: `ptx-hash`, which scripts/ci/checks.tsv has in the first part, and M10's, in the second.
PLACES = {"pixel_kernel": 1, "double": 2}
# About how many minutes each takes on a slow processor. Those that aren't here take less than one.
MINUTES = {"radiance": 7.5, "sample": 4.5, "pixel": 3.5, "joined": 3.5, "first_hit": 3.5, "pixel_kernel": 3, "filled": 2.5, "chord": 2.5, "dice_shifted": 1.5, "loaded": 1.3, "sliced": 1, "sunlight": 1,
           "reduce": 4, "given": 3.5, "added": 3, "nested": 3, "turns_of": 2.7, "clamped": 2.6, "shifted": 2.4, "copied": 2.2, "kept": 2.2, "ignored": 2.2, "ordered": 2.1, "narrow": 2.1, "limited": 2,
           "enclosed": 1.9, "rounds": 1.8, "asked": 1.7, "drawn": 1.7}


def lists(text):
    """`PROOFS`' names in order, and `HEAVY`, from run.py's text. Only these assignments are evaluated, and they can call nothing."""
    found = {}
    for node in ast.parse(text).body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id in ("CHANGES_TRIED", "HEAVY", "PROOFS"):
            found[node.targets[0].id] = eval(compile(ast.Expression(node.value), SOURCE, "eval"), {"__builtins__": {}, **found})
    names = [proof[0] for proof in found["PROOFS"]]
    if not names or len(set(names)) != len(names) or not all(re.fullmatch(r"\w+", name) for name in names):
        raise ValueError(f"PROOFS in {SOURCE} isn't as expected")
    return names, set(found["HEAVY"])


def parts(names, heavy):
    """The names of each part, in run.py's order."""
    where, queue, load = {}, dict.fromkeys(PARTS, 0), dict.fromkeys(PARTS, 0)
    for name in sorted(names, key=lambda name: (name not in PLACES, name not in heavy, -MINUTES.get(name, 0.5), name)):
        part = PLACES.get(name) or min(PARTS, key=lambda part: ((queue if name in heavy else load)[part], part))
        where[name] = part
        load[part] += MINUTES.get(name, 0.5)
        if name in heavy:
            queue[part] += MINUTES.get(name, 0.5)
    return {part: [name for name in names if where[name] == part] for part in PARTS}


def current():
    with open(f"{root}/{SOURCE}") as file:
        return parts(*lists(file.read()))


def passed(log):
    """The names whose proof AnTT accepted and of which nothing is wrong, if the log ends as it does when all is as expected."""
    good = re.findall(r"^  (\w+): the PTX does what its MIR says\b(?!.*WRONG)", log, re.M)
    wrong = set(re.findall(r"^  (\w+): .*: WRONG$", log, re.M))
    ends = re.findall(r"^refinement: (\d+) proofs, all as expected$", log, re.M)
    return [name for name in good if name not in wrong] if ends == [str(len(good))] else []


def main():
    words = sys.argv[1:]
    if len(words) == 2 and words[0] == "part" and words[1] in ("1", "2"):
        print("\n".join(current()[int(words[1])]))
    elif len(words) == 3 and words[0] == "passed" and words[2] in ("1", "2", "all"):
        with open(words[1]) as file:
            found = passed(file.read())
        wanted = [name for part, names in current().items() for name in names if words[2] in ("all", str(part))]
        print(" ".join(found))
        if sorted(found) != sorted(wanted):
            print(f"proofs.py: {len(found)} proofs passed, and part {words[2]} has {len(wanted)}: "
                  + ", ".join(sorted({*found} ^ {*wanted}) or ["one is there twice"]), file=sys.stderr)
            sys.exit(1)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
