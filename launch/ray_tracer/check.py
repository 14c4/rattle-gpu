#!/usr/bin/env python3
"""Checks launch/ray_tracer: the program for one call of the ray tracer's kernel, with any scene in read-only memory (E68).

usage: check.py PROVED_DIR OUT_DIR        (PROVED_DIR is out/proved/pixel, which scripts/check.sh leaves; about 20 seconds)

The compiler proves `ask`, which calls the kernel, and then checks one_call/proofs/ in the step that proves that program. It refuses holes and
axioms. This doesn't link the program: launch/README.md says what is left.
"""
import os
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, f"{os.path.dirname(os.path.dirname(here))}/scripts")
from prove import antt_files, home, template, without

BELOW = ["optics", "lemmas", "plain_gpu"]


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
    print("ALL PASS")


if __name__ == "__main__":
    main()
