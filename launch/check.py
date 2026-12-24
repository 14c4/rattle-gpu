#!/usr/bin/env python3
"""Checks that `double`'s contract holds of the runs of its MIR (M6), from what the Rattle compiler proves of it. launch/README.md says how.

usage: check.py OUT_DIR

  - the compiler proves kernels/double and checks launch/double/proofs/ in the same step, with no axioms
  - with something wrong in either, it refuses it, and at the place named here
  - a `Vec` can be shared from memory that is only read, which the ray tracer's scene needs (launch/scene)
  - the program for one call does run, and ends with 1 for the right result and with 0 for another (launch/runs/Runs.antt)

Needs scripts/setup.sh's environment, and takes under a minute. It isn't part of scripts/check.sh.
"""
import concurrent.futures
import json
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(here)
sys.path[:0] = [f"{root}/scripts", f"{root}/tests/refinement", f"{root}/tools"]
import prove
import run as refinement

LAUNCH, SOURCE = "proofs/Launch.antt", "src/main.rt"
# What is wrong, the file, the text and what takes its place, and what the first error has to be about.
WRONG = [
    ("the claim is another product", LAUNCH, "status ≡ 1 → v ≡ c * i;", "status ≡ 1 → v ≡ c * c;", "λ _. equal v (c * i) same"),
    ("the claim is about 0, not 1", LAUNCH, "status ≡ 1 → v ≡ c * i;", "status ≡ 0 → v ≡ c * i;", "never. absurd (grind only never)"),
    ("`main` says yes without comparing", "proofs/Code.antt", "constant (Ty.int u8) 0", "constant (Ty.int u8) 1", "Value.int u8 (pos 0)"),
    ("`main` passes `v` as the index", "proofs/Code.antt", "operand (constant (Ty.int u32) i)", "operand (constant (Ty.int u32) v)", "Launch.antt"),
    ("other MIR than the compiler's", "proofs/Code.antt", "(copy 3) (copy 4)", "(copy 4) (copy 3)", "same_code"),
    ("another body in the program", LAUNCH, "(the_kernel.id, src.double)", "(the_kernel.id, src.main)", "none) proved ]) refl"),
    ("an axiom", LAUNCH, "same_id : the_kernel.id ≡ double_id\nsame_id = refl", "axiom same_id : the_kernel.id ≡ double_id", "this rests on the axiom"),
    ("a contract that says nothing", SOURCE, "result ≡ specs.scaled context.now index", "result ≡ result", "facts.1.lower"),
]


def crate_at(folder):
    """`double` as kernels/ has it, with the proofs of launch/double."""
    os.makedirs(folder)
    for part, source in (("src", "kernels/double"), ("specs", "kernels/double"), ("proofs", "launch/double")):
        shutil.copytree(f"{root}/{source}/{part}", f"{folder}/{part}")
    return folder


def theorem(folder, name="double"):
    """The compiler's step that proves a crate. Gives what it says, or nothing if it proves all of it."""
    main, stem = f"{folder}/src/main.rt", f"{folder}/{name}"
    steps = [["bodies", *prove.template("bodies", name, stem)[:-1], main],
             ["theorem", *prove.template("theorem", name, stem)[:-3], *prove.antt_files("--antt", folder, "proofs"),
              *prove.antt_files("--spec", folder, "specs"), "--untracked", main]]
    for step in steps:
        done = subprocess.run([f"{prove.home}/bin/rattle", *step], cwd=f"{prove.home}/toolchain/root", capture_output=True, text=True)
        if done.returncode or done.stdout or done.stderr:
            return done.stdout + done.stderr or f"exit {done.returncode}"
    return ""


def shares(out, old="", new=""):
    """The same step for launch/scene, with some text of its proof changed."""
    folder = f"{out}/scene{'_wrong' if old else ''}"
    shutil.copytree(f"{root}/launch/scene", folder)
    if old:
        with open(f"{folder}/{LAUNCH}") as source:
            text = source.read()
        assert text.count(old) == 1, old
        with open(f"{folder}/{LAUNCH}", "w") as target:
            target.write(text.replace(old, new))
    return theorem(folder, "scene")


def broken(out, number):
    what, file, old, new, about = WRONG[number]
    folder = crate_at(f"{out}/wrong_{number}")
    with open(f"{folder}/{file}") as source:
        text = source.read()
    assert text.count(old) == 1, (what, text.count(old))
    with open(f"{folder}/{file}", "w") as target:
        target.write(text.replace(old, new))
    said = theorem(folder)
    return what, "error" in said and about in said and "is not in scope" not in said.split("\n")[0], said


def runs(out):
    """Two runs of the program for one call, in AnTT, on its own model of MIR."""
    folder, logic = f"{out}/runs", f"{refinement.upstream}/logic/contracts/tests"
    os.makedirs(f"{folder}/src")
    with open(f"{logic}/antt-project.json") as file:
        mounts = {name: os.path.normpath(f"{logic}/{place}") for name, place in json.load(file)["mounts"].items()}
    refinement.project(folder, "LaunchRuns", {**mounts, "RattleContractsTests": logic})
    shutil.copy(f"{root}/launch/double/proofs/Code.antt", f"{folder}/src/Code.antt")
    shutil.copy(f"{root}/launch/runs/Runs.antt", f"{folder}/src/Runs.antt")
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("mod LaunchRuns where\n\npub mod Code\npub mod Runs\n")
    code, report = refinement.antt(folder, f"{out}/cache")
    return refinement.accepted(code, report, "LaunchRuns"), report[-3000:]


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

    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        right = pool.submit(theorem, crate_at(f"{out}/double"))
        ran = pool.submit(runs, out)
        scene = pool.submit(shares, out)
        short = pool.submit(shares, out, "buffer (length (unlisted m)) (length (unlisted m)))", "buffer (length (unlisted m)) 0)")
        others = [pool.submit(broken, out, number) for number in range(len(WRONG))]
        said = right.result()
        tell("the contract of `double` holds of the runs of its MIR, from what the compiler proves", not said, said)
        tell("the program for one call ends with 1 for the right result and with 0 for another", *ran.result())
        said = scene.result()
        tell("a `Vec` can be shared from memory that is only read", not said, said)
        said = short.result()
        tell("refused, a `Vec` whose header has another length", "types" in said.split("\n")[0], said)
        for other in others:
            what, passed, said = other.result()
            tell(f"refused, {what}", passed, said)
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
