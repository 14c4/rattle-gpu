#!/usr/bin/env python3
"""Proves that gpu/optimized_f32.ptx does what the optimized MIR of the `f32` pixel kernel says: its functions and the `.entry` around them.

usage: prove_ptx.py [WORK_DIR]        (after check.py, whose folder WORK_DIR is; default: out/f32_pixel. About two minutes on 4 cores)

As tests/refinement/run.py for the other kernels: AnTT checks refinement/ from nothing, and then the file that rattle-ptx writes, which has to need no axioms.
The function that the entry calls has to have the id that the MIR's file gives to `single::pixel_kernel` (tests/refinement/whose.py).
Then the checker has to refuse the code with one thing wrong, for each kind of instruction on floats in it: another operation, a wrong operand or a wrong
constant or offset. And with something else in the .ptx file than what is proved, as a function in a comment or one that no proof covers, it has no `entry_theorem`
(tests/refinement/wrong_files.py).
The MIR is what tools/mir_optimize made of the verdict's. That the two do the same is upstream's theorem about its optimizer, and isn't proved here.
Needs scripts/setup.sh's environment, build/rattle-ptx (or RATTLE_PTX).
"""
import concurrent.futures
import os
import random
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
import run
import whose
from terms import INSTRUCTIONS, joined, split

FLOATS = re.compile(r"f32|f64|\breal")


def wrong_versions(functions, rng):
    """For each kind of instruction on floats, one of them with one thing wrong: what, which function, and its instructions."""
    where = {}
    for function in functions:
        for at, term in enumerate(function.terms[:function.end()]):
            name, values = split(term)
            if FLOATS.search(name) and not name.startswith(("declare", "call")):
                where.setdefault(name, []).append((function, at, values))
    for name, places in sorted(where.items()):
        function, at, values = rng.choice(places)
        kinds = INSTRUCTIONS[name][1].split()
        alike = [other for other, (_, others) in INSTRUCTIONS.items() if other != name and others.split() == kinds and FLOATS.search(other)
                 and other.split()[0] == name.split()[0]]
        news = [joined(rng.choice(alike), values)] if alike else []
        for k, kind in enumerate(kinds):
            if kind[0] in "co":  # a constant, or an offset
                news.append(joined(name, values[:k] + [values[k] + 4] + values[k + 1:]))
            elif kind in "wvrd":  # a register that it reads
                news.append(joined(name, values[:k] + [values[k] + 1 if values[k] == 0 else values[k] - 1] + values[k + 1:]))
        for new in news:
            yield f"`{new}` for `{function.terms[at]}`", function, function.terms[:at] + [new] + function.terms[at + 1:]


def prove(work, kept, entry):
    """Proves the PTX that rattle-ptx makes of WORK/optimized.mir, which has to be the file `kept`, and breaks it. Gives whether each broken one is refused,
    and each file with something else in it than what is proved."""
    out, name = f"{work}/ptx", os.path.basename(kept)[:-4]
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(f"{out}/mir")
    run.MOUNTS.update(run.libraries(f"{out}/libraries"))
    shutil.copytree(f"{root}/refinement/src", f"{out}/theorem/src")
    run.project(f"{out}/theorem", "RattlePtx", dict(run.MOUNTS))
    code, report = run.antt(f"{out}/theorem/src", f"{out}/cache")
    if not run.accepted(code, report, "RattlePtx"):
        sys.exit(f"the theorem behind the proofs: WRONG\n{report}")
    run.MOUNTS["RattlePtx"] = f"{out}/theorem"

    shutil.copy(f"{work}/optimized.mir", f"{out}/mir/f32.mir")
    subprocess.run([os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx"), "--verdict", f"{work}/optimized.mir", "--kernel", "single::pixel_kernel",
                    "--entry", entry, "--output", f"{out}/{name}.ptx", "--proof", f"{out}/proof.antt"], check=True)
    with open(f"{out}/{name}.ptx") as made, open(kept) as file:
        if made.read() != file.read():
            sys.exit(f"gpu/{name}.ptx is another file: run make_gpu_files.py")
    proof = run.Proof(out, "proof", "mir/f32", name)
    code, report = run.antt(f"{proof.lay_out(f'{out}/right')}/src", f"{out}/cache")
    if not run.accepted(code, report, "Proof") or "entry_theorem" not in proof.text:
        sys.exit(f"the proof: WRONG\n{report[:4000]}")
    print(f"  proved, with no axioms: {len(proof.functions)} functions, {sum(len(function.terms) for function in proof.functions)} instructions, and the entry", flush=True)
    said = whose.problem(f"{out}/right", f"{work}/optimized.mir", "single::pixel_kernel", entry, f"{out}/cache")
    if said:
        sys.exit(f"the proof isn't about single::pixel_kernel: WRONG\n{said[:4000]}")
    print(f"  its entry, {entry}, calls single::pixel_kernel of that MIR", flush=True)

    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        count, problems = run.check_whole(proof, f"{out}/file", f"{out}/cache", pool)
    print(f"  all of the file is proved text, its header, prototypes and comments. {count} files with something else in them: "
          + ("each refused for that reason" if not problems else "\n".join(["WRONG", *problems])), flush=True)

    broken = list(wrong_versions(proof.functions, random.Random(6)))

    def is_refused(number):
        what, function, terms = broken[number]
        old = "body = [\n      " + ",\n      ".join(function.terms) + "\n    ];"
        text = run.edited(proof.text, old, "body = [\n      " + ",\n      ".join(terms) + "\n    ];")
        folder = f"{out}/wrong_{number}"
        code, report = run.antt(f"{proof.lay_out(folder, text=run.refusal(text))}/src", f"{out}/cache")
        shutil.rmtree(folder)
        # `refused` says that the checker's answer is no.
        return run.accepted(code, report, "Proof")

    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        answers = list(pool.map(is_refused, range(len(broken))))
    taken = [what for (what, _, _), refused in zip(broken, answers) if not refused]
    print(f"  {len(broken) - len(taken)} of {len(broken)} wrong versions refused" + "".join(f"\n  NOT refused: {what}" for what in taken))
    return not taken and not problems


if __name__ == "__main__":
    place = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else f"{root}/out/f32_pixel")
    sys.exit(0 if prove(place, f"{here}/gpu/optimized_f32.ptx", "pixel_f32") else 1)
