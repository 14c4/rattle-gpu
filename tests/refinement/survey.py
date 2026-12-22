#!/usr/bin/env python3
"""Tries to prove every function of the pixel kernel, each with all that it calls, and says what stops the others.

usage: survey.py PROVED_DIR OUT_DIR [--update-golden]        (after tests/refinement/run.py, whose folder OUT_DIR is; ten seconds)

A function counts as proved if AnTT accepts a file that rattle-ptx wrote for it or for one that calls it. The answer has to be
golden/pixel_proofs.txt. For the others that has the first thing that rattle-ptx or the checker stops at, and more may follow.
Needs scripts/setup.sh's environment, and build/rattle-ptx (or RATTLE_PTX).
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys

import run
from run import Proof, accepted, antt

rattle_ptx = os.environ.get("RATTLE_PTX", os.path.join(run.root, "build", "rattle-ptx"))
golden = os.path.join(run.root, "golden", "pixel_proofs.txt")


def reason(said):
    """What rattle-ptx says that the model of PTX doesn't have, without the numbers of registers."""
    what, _, text = said.strip().splitlines()[-1].split("refinement/ doesn't have ")[1].partition(": ")
    if what == "this instruction":
        return f"the instruction {text.split('%')[0].split(' __')[0].strip()}"
    return what if what == "a function with no result" else f"{what}, as {re.sub(r'%[a-z]+[0-9]+', '%', text)}"


def refusal(proof):
    """The same file, with a theorem that the checker refuses it."""
    head, theorem = proof.split("pub theorem : ")
    unfolding = theorem[theorem.index("unfolding "):theorem.index("\ntheorem = ")]
    return (head + "refused : Proved.accepts_claims Given.functions Given.types tables claims ≡ Bool.false\n" + unfolding + "\nrefused = refl\n").replace(
        "from std.List use", "use RattlePtx.Proved\nuse std.Bool\nfrom std.List use").replace("from std.Path use refl", "from std.Path use refl, ◌≡◌")


def survey(proved, out, cache):
    """For each function of the pixel kernel, by its name in the .ptx file: its path, and None if it is proved, or what stops it."""
    with open(f"{proved}/pixel.ptx") as file:
        paths = {name: path for path, name in re.findall(r"^// (.*)\n\.func (?:\([^)]*\) )?(\w+)\(", file.read(), re.M)}
    folder = f"{out}/survey"
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)

    def attempt(number, path):
        """What stops the proof of the functions with this path, and which functions it is about."""
        name = f"f{number}"
        done = subprocess.run([rattle_ptx, "--kernel", "plain_gpu::pixel_kernel", "--entry", "pixel", "--output", f"{folder}/{name}.ptx",
                               "--proof", f"{folder}/{name}.antt", "--proof-of", path, "--verdict", f"{proved}/pixel/pixel_program.mir"],
                              capture_output=True, text=True)
        if done.returncode:
            return reason(done.stdout + done.stderr), []
        proof = Proof(proved, f"{os.path.relpath(folder, proved)}/{name}", "pixel/pixel_program", "pixel")
        code, report = antt(f"{proof.lay_out(f'{folder}/{name}')}/src", cache)
        if accepted(code, report, "Proof"):
            return None, [function.name for function in proof.functions]
        # Then AnTT has to agree that the checker says no. If it doesn't, the proof's file is at fault: it may not tell AnTT to look
        # into some part of MIR's format.
        with open(f"{folder}/{name}/src/Lib.antt", "w") as file:
            file.write(refusal(proof.text))
        code, _ = antt(f"{folder}/{name}/src", cache)
        return "the checker says no" if code == 0 else f"WRONG: {report}", []

    tried_paths = list(dict.fromkeys(paths.values()))
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        tried = dict(zip(tried_paths, pool.map(attempt, range(len(tried_paths)), tried_paths)))
    has_proof = {name for _, names in tried.values() for name in names}
    return {name: (path, None if name in has_proof else tried[path][0]) for name, path in paths.items()}


def main():
    arguments = [a for a in sys.argv[1:] if a != "--update-golden"]
    if len(arguments) != 2:
        sys.exit(__doc__)
    proved, out = (os.path.abspath(path) for path in arguments)
    with open(f"{out}/theorem/antt-project.json") as file:
        run.MOUNTS.update(json.load(file)["mounts"], RattlePtx=f"{out}/theorem")
    found = survey(proved, out, f"{out}/cache")
    count = sum(why is None for _, why in found.values())
    text = f"{count} of the pixel kernel's {len(found)} functions have a proof (tests/refinement/survey.py).\n\n"
    text += "".join(f"{'proved' if why is None else 'no'}\t{path}" + ("" if why is None else f"\t{why}") + "\n" for path, why in found.values())
    wrong = [f"{path}: {why}" for path, why in found.values() if why and why.startswith("WRONG")]
    if "--update-golden" in sys.argv and not wrong:
        with open(golden, "w") as file:
            file.write(text)
    same = os.path.exists(golden) and open(golden).read() == text
    print(f"  {count} of the pixel kernel's {len(found)} functions have a proof, " +
          ("as golden/pixel_proofs.txt says" if same else "WRONG: golden/pixel_proofs.txt says otherwise; if intended, --update-golden"))
    print("".join(f"  {line}\n" for line in wrong), end="")
    sys.exit(0 if same and not wrong else 1)


if __name__ == "__main__":
    main()
