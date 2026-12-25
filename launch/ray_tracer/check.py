#!/usr/bin/env python3
"""Checks launch/ray_tracer: the program for one call of the ray tracer's kernel, with any scene in read-only memory (E68, E69).

usage: check.py PROVED_DIR OUT_DIR        (PROVED_DIR is out/proved/pixel, which scripts/check.sh leaves; about half a minute)

The compiler proves `ask`, which calls the kernel, and then checks one_call/proofs/ in the step that proves that program. It refuses holes and
axioms. With something wrong in one_call/proofs/ it refuses it, at the place named here.
This doesn't link the program: unfinished/README.md has the commands for that.
"""
import concurrent.futures
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{os.path.dirname(os.path.dirname(here))}/scripts")
from prove import antt_files, home, template, without

BELOW = ["optics", "lemmas", "plain_gpu"]
# How the scene's static lists the types of its two `Vec`s, and those after them.
LISTED = """  named_term alloc_types.vec-Vec-head.id [ 1, 2, 3 ],
  named_term alloc_types.vec-Header-head.id [ 1 ],
  named_term alloc_types.vec-Vec-head.id [ 5, 2, 3 ],
  named_term alloc_types.vec-Header-head.id [ 5 ],
  named_term 6654135008823099067 [],
  named_term 14024677664106194320 [],
  named_term 12556134195359427864 [],
  named_term 16407168405699525347 [],"""
# What is wrong, the file, the text and what takes its place, and what the first error has to have: the file, and some words.
WRONG = [
    ("the header has another count of things", "Numbers", "thing_count = length s.things", "thing_count = suc (length s.things)", "Lending", "suc (length s.things)"),
    ("the scene has the two lists exchanged", "Numbers", "things = 201;\n          noise = 202;", "things = 202;\n          noise = 201;", "Lending", "things = (things_static s.things).id"),
    ("the claim is about another pixel", "Launch", "∈ pixel ε its_scene lines.throws at;", "∈ pixel ε its_scene lines.throws 0;", "Launch", "main-contract"),
    ("`main` says yes without asking", "Launch", "call 5 (function ask.ask-contract.id []) [ copy 0, copy 1, copy 2, copy 3, copy 4 ]",
     "assign 5 (operand (constant (Ty.int u8) 1))", "Launch", "assign 5 (operand (constant (int u8) 1))"),
    ("a `Vec` is listed before the type of its things", "Numbers", LISTED, LISTED.replace("[ 1, 2, 3 ]", "[ 14, 2, 3 ]").replace("[ 1 ]", "[ 14 ]")
     + "\n  named_term 7144981579464547345 [],", "Loads", "(scene_static s)"),
    ("the eye's bits stand where the corner's should", "Given", "eye = point_bits s.camera.eye;", "eye = point_bits s.camera.corner;", "Given", "scene_bits example"),
    ("Rattle reads another scene back", "Given", "right = record { x = pos 16384;", "right = record { x = negsuc 16383;", "Given", "example"),
    ("nothing says that a coordinate fits its type", "Given", "PointIsSmall p = (fits i16 p.x ≡ true)", "PointIsSmall p = (fits i16 p.x ≡ fits i16 p.x)", "Given", "short_so"),
    ("an axiom", "Launch", "fits_8 : (n : ℕ) → n < 2 ^ 8 → fits u8 (pos n) ≡ true\nfits_8 n small = (fits_iff u8 (pos n)).1 (omega, omega small)",
     "axiom fits_8 : (n : ℕ) → n < 2 ^ 8 → fits u8 (pos n) ≡ true", "Launch", "this rests on the axiom"),
]


def run(step, name, words):
    done = subprocess.run([f"{home}/bin/rattle", step, *words], cwd=f"{home}/toolchain/root", capture_output=True, text=True)
    print(f"  {name}: {step}: " + ("ok" if done.returncode == 0 else "FAILED"), flush=True)
    if done.returncode:
        sys.exit((done.stdout + done.stderr)[:4000])


def crate(out, name, below, is_library):
    folder, stem = f"{here}/{name}", f"{out}/{name}"
    source = f"{folder}/src/{'lib' if is_library else 'main'}.rt"
    uses, layouts, promises = ([w for d in below for w in (option, f"{out}/{d}.{end}")] for option, end in (
        ("--interface", "rti"), ("--codegen-interface", "rtc"), ("--contracts", "contracts")))
    bodies, theorem = template("bodies", name, stem)[:-1], template("theorem", name, stem)[:-3]
    proofs = antt_files("--antt", folder, "proofs")
    run("bodies", name, [*bodies, *uses, *layouts, source])
    if not is_library:
        return run("theorem", name, [*theorem, *uses, *promises, *proofs, *antt_files("--spec", folder, "specs"), "--untracked", source])
    plain, shared = without(bodies, ("--export-output", "--output")), without(theorem, ("--output",))
    run("interface", name, [*plain, "--output", f"{stem}.rti", "--codegen-output", f"{stem}.rtc", *uses, *layouts, source])
    run("contracts", name, [*shared, "--output", f"{stem}.contracts", *uses, *promises, "--untracked", source])
    run("theorem", name, [*shared, "--output", f"{stem}.untyped", *uses, *promises, "--contracts", f"{stem}.contracts", *proofs, "--untracked", source])
    run("typing", name, [*without(shared, ("--interface",)), "--output", f"{stem}.theorem", *promises, f"{stem}.untyped"])


def broken(out, number):
    """What the compiler says of one_call with a change that is wrong."""
    what, file, old, new, place, about = WRONG[number]
    folder, stem = f"{out}/wrong_{number}", f"{out}/wrong_{number}/one_call"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(f"{here}/one_call", folder)
    path = f"{folder}/proofs/{file}.antt"
    with open(path) as source:
        text = source.read()
    assert text.count(old) == 1, (what, text.count(old))
    with open(path, "w") as target:
        target.write(text.replace(old, new))
    uses, promises = ([w for d in [*BELOW, "ask"] for w in (option, f"{out}/{d}.{end}")] for option, end in (("--interface", "rti"), ("--contracts", "contracts")))
    done = subprocess.run([f"{home}/bin/rattle", "theorem", *template("theorem", "one_call", stem)[:-3], *uses, *promises, *antt_files("--antt", folder, "proofs"),
                           *antt_files("--spec", folder, "specs"), "--untracked", f"{folder}/src/main.rt"], cwd=f"{home}/toolchain/root", capture_output=True, text=True)
    said = done.stdout + done.stderr
    first = said.split("\nerror")[0]
    return what, done.returncode != 0 and f"/{place}.antt:" in first and about in first and "not in scope" not in first, said


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    proved, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    os.makedirs(out, exist_ok=True)
    for name in os.listdir(proved):
        if name.split(".")[0] in BELOW and os.path.isfile(f"{proved}/{name}") and not os.path.lexists(f"{out}/{name}"):
            os.symlink(f"{proved}/{name}", f"{out}/{name}")
    crate(out, "ask", BELOW, True)
    crate(out, "one_call", [*BELOW, "ask"], False)
    fine = True
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for what, passed, said in pool.map(lambda number: broken(out, number), range(len(WRONG))):
            fine = fine and passed
            print(f"  refused, {what}: " + ("ok" if passed else f"WRONG\n{said[:3000]}"), flush=True)
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
