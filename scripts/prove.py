#!/usr/bin/env python3
"""Proves a Rattle program and writes the MIR that its verdict covers, for `rattle-ptx --verdict`.

usage: prove.py OUT_DIR NAME=CRATE_DIR[,DEPENDENCY...]... [--axiom NAME]...

The crates come in order, each after those it depends on, and the last one is the program. All of them may use
the standard library. Writes OUT_DIR/NAME.mir, or says which step failed and exits 1. A crate has src/lib.rt or
src/main.rt, and may have specs/ and proofs/.

The steps are those of upstream's bazel/proofs.bzl, with the options of the installed toolchain/steps/*.args, which
tools/make_toolchain.py takes from those rules. A crate below the program gets its contracts and types checked in steps of their own.
If the verdict rests on axioms, they are in OUT_DIR/NAME.mir.axioms.
Needs scripts/setup.sh's environment. THREADS says how many threads to use (default: all).
"""
import os
import subprocess
import sys
import time

home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
threads = os.environ.get("THREADS", str(os.cpu_count()))


def template(step, name, stem):
    """A step's options from the installed toolchain, up to those of the crate itself."""
    with open(f"{home}/toolchain/steps/{step}.args") as file:
        words = file.read().splitlines()[1:]
    words[words.index("--threads") + 1] = threads
    return [word.replace("@NAME@", name).replace("@OUT@", stem) for word in words]


def without(words, options):
    """Leaves out these options, each with its value."""
    kept, skip = [], False
    for word in words:
        if skip:
            skip = False
        elif word in options:
            skip = True
        else:
            kept.append(word)
    return kept


def antt_files(option, crate, folder):
    words = []
    for place, _, names in sorted(os.walk(f"{crate}/{folder}", followlinks=True)):
        for name in sorted(names):
            if name.endswith(".antt"):
                path = os.path.join(place, name)
                words += [option, f"{os.path.relpath(path, f'{crate}/{folder}')}={path}"]
    return words


def run(step, name, words):
    began = time.monotonic()
    done = subprocess.run([f"{home}/bin/rattle", step, *words], cwd=f"{home}/toolchain/root", capture_output=True, text=True)
    print(f"  {name}: {step}: " + ("ok" if done.returncode == 0 else "FAILED") + f", {time.monotonic() - began:.0f} s", flush=True)
    if done.returncode:
        sys.exit(done.stdout + done.stderr)
    if done.stdout or done.stderr:
        print(done.stdout + done.stderr, flush=True)


def main():
    words, axioms, given = sys.argv[1:], [], []
    while words:
        word = words.pop(0)
        if word == "--axiom" and words:
            axioms += [word, words.pop(0)]
        else:
            given.append(word)
    if len(given) < 2 or not all("=" in word for word in given[1:]):
        sys.exit(__doc__)
    out = os.path.abspath(given[0])
    os.makedirs(out, exist_ok=True)

    below = {}  # each crate's dependencies, direct or not, in order
    for word in given[1:]:
        name, _, rest = word.partition("=")
        folder, *direct = rest.split(",")
        crate, stem = os.path.abspath(folder), f"{out}/{name}"
        is_program = word == given[-1]
        root = f"{crate}/src/{'main' if is_program else 'lib'}.rt"
        reached = {d for dep in direct for d in below[dep] + [dep]}
        below[name] = [d for d in below if d in reached]

        uses = [w for d in below[name] for w in ("--interface", f"{out}/{d}.rti")]
        layouts = [w for d in below[name] for w in ("--codegen-interface", f"{out}/{d}.rtc")]
        promises = [w for d in below[name] for w in ("--contracts", f"{out}/{d}.contracts")]

        bodies = template("bodies", name, stem)[:-1]
        run("bodies", name, [*bodies, *uses, *layouts, root])
        specs = antt_files("--antt", crate, "specs")
        proofs = antt_files("--antt", crate, "proofs")
        # The template ends in @EXTRA@, --untracked and @ROOT@.
        theorem = template("theorem", name, stem)[:-3]
        if is_program:
            alone = antt_files("--spec", crate, "specs")
            run("theorem", name, [*axioms, *theorem, *uses, *promises, *proofs, *alone, "--untracked", root])
            break

        plain = without(bodies, ("--export-output", "--output"))
        run("interface", name, [*plain, "--output", f"{stem}.rti", "--codegen-output", f"{stem}.rtc", *uses, *layouts, root])
        shared = without(theorem, ("--output",))
        run("contracts", name, [*axioms, *shared, "--output", f"{stem}.contracts", *uses, *promises, *specs, "--untracked", root])
        run("theorem", name, [*axioms, *shared, "--output", f"{stem}.untyped", *uses, *promises, "--contracts", f"{stem}.contracts",
                              *proofs, "--untracked", root])
        # Types are checked against contracts alone.
        typing = without(shared, ("--interface",))
        run("typing", name, [*axioms, *typing, "--output", f"{stem}.theorem", *promises, f"{stem}.untyped"])

    # The program's own files come last, after those of the crates below it.
    verdict = without(template("verdict", name, stem), ("--output",))
    own = verdict.pop()
    hints = [w for d in below[name] for w in ("--bodies", f"{out}/{d}.rtb")]
    theorems = [f"{out}/{d}.theorem" for d in below[name]]
    for old in (f"{stem}.mir", f"{stem}.mir.axioms"):
        if os.path.exists(old):
            os.remove(old)
    run("verdict", name, ["--mir", *axioms, "--output", f"{stem}.mir", *hints, *verdict, *theorems, own])
    print(f"wrote {stem}.mir, " + ("which rests on axioms" if os.path.exists(f"{stem}.mir.axioms") else "with no axioms"))


if __name__ == "__main__":
    main()
