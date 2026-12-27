#!/usr/bin/env python3
"""Checks that each kernel's proof is about the kernel that was asked for (docs/EVIDENCE.md, E190).

usage: whose.py PROVED_DIR OUT_DIR PART        (after run.py, whose folder OUT_DIR is; PART is 1, 2 or all, as in scripts/ci/proofs.py. Half a minute)

The theorem that rattle-ptx proves of a kernel's file says that the entry calls one of the functions in it, and does what that one's MIR says. rattle-ptx picks which. So a file with
another kernel's code under this one's name has a proof too. Here AnTT also has to accept, for each kernel:

    the entry has the kernel's name, and the function of MIR that it calls has the id that the verdict's file gives to the kernel's path

The path is written here, and the id comes from the verdict's file. Neither is rattle-ptx's word. Then `half` goes in as `add`: run.py has to accept its proof, and this has to refuse it.

`problem` does this for one proof, for the scripts of other kernels. **What it asks AnTT is trusted,** as run.py is: it stands in `ASKED` below. Whose.antt isn't.
Needs scripts/setup.sh's environment, and build/rattle-ptx (or RATTLE_PTX).
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [here, f"{root}/scripts/ci"]
import run

ASKED = """(entry_theorem.has_entry.entry.name ≡ "{entry}") × (callee_of entry_theorem.has_entry.kernel ≡ record {{ id = {id}; generic_args = [] }})"""


def problem(folder, mir, path, entry, cache):
    """What is wrong if the proof in this folder, as run.py lays it out, should be of the kernel with this path in the file `mir`, under this name. None if nothing is."""
    with open(f"{folder}/src/Lib.antt") as file:
        text = file.read()
    with open(f"{folder}/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    functions = run.Mir(mir).functions
    if path not in functions:
        return f"{mir} has no {path}"
    id = functions[path][0]
    # What rattle-ptx says of its entry is only a hint here: with a wrong one AnTT refuses `entry_names`.
    said = re.search(r"^pub entry_names : IsNamed Given\.functions Given\.types tables claims (\"\w+\" \"\w+\" .*) entry_theorem$", text, re.M)
    if not said:
        return "it has no theorem about an entry"
    unfolding = text[text.index("unfolding "):text.index("\naccepted = ")]
    modules = "".join(re.findall(r"^use Rattle\.mir\.specs\..+\n", text, re.M))
    needed = re.search(r"^from RattlePtx\.Entry use .*\n", text, re.M)[0] + "".join(re.findall(r"^from RattlePtx\.Syntax use\n(?:    .*\n)+", text, re.M)) + "".join(
        re.findall(r"^from RattleLanguage\.Syntax use\n(?:    .*\n)+", text, re.M))
    place = f"{folder}/whose"
    shutil.rmtree(place, ignore_errors=True)
    os.makedirs(f"{place}/src")
    shutil.copy(f"{here}/Whose.antt", f"{place}/src")
    with open(f"{place}/src/Lib.antt", "w") as file:
        file.write(f"""-- Written by tests/refinement/whose.py: this proof is about `{path}`.

mod Whose

{modules}{needed}from Asked.Whose use is_of
from Proof use claims, entry_names, entry_theorem, tables
from RattlePtx.Statement use callee_of
use RattlePtxFiles as Given
from std.List use [], ◌∷◌
from std.Path use refl, ◌≡◌

asked : {ASKED.format(entry=entry, id=id)}
{unfolding}
asked = is_of entry_theorem tables claims {said[1]} entry_names {id} refl
""")
    run.project(place, "Asked", {**mounts, "Proof": folder})
    code, report = run.antt(f"{place}/src", cache)
    return None if run.accepted(code, report, "Asked") else report


def kernels(names):
    """The kernels among run.py's proofs: the proof's name, the verdict's file, the kernel's path, and its entry's name."""
    for name, mir, entry in run.PROOFS:
        crate = mir.split("/")[1]
        if name in names and (crate != "pixel_program" or name == "pixel_kernel"):
            yield name, mir, f"{'plain_gpu' if crate == 'pixel_program' else crate}::{name}", entry


def tell(proved, out, asked):
    """Prints of each of these kernels, as `kernels` gives them, whether its proof in OUT is about it, and gives how many aren't. For the scripts of other kernels too."""
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        found = pool.map(lambda one: problem(f"{out}/{one[0]}", f"{proved}/{one[1]}.mir", one[2], one[3], f"{out}/cache"), asked)
        for (name, _, path, entry), said in zip(asked, found):
            bad += said is not None
            print(f"  {name}: its entry, {entry}, calls {path} of the verdict's MIR" + (f": WRONG\n{said[:3000]}" if said else ""), flush=True)
    return bad


def other_kernel(proved, out, cache):
    """`half` in place of `add`, with its names changed, as a rattle-ptx that takes one kernel for another could write it. Gives what is wrong."""
    folder = f"{out}/half_as_add"
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(f"{folder}/integers")
    mir = f"{folder}/integers/integers.mir"
    shutil.copy(f"{proved}/integers/integers.mir", mir)
    subprocess.run([os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx"), "--verdict", mir, "--kernel", "integers::half", "--entry", "add", "--output", f"{folder}/add.ptx",
                    "--proof", f"{folder}/add.antt"], check=True, capture_output=True)
    for name in ("add.ptx", "add.antt"):
        with open(f"{folder}/{name}") as file:
            text = file.read()
        assert "integers__half_" in text and "integers::half" in text
        with open(f"{folder}/{name}", "w") as file:
            file.write(text.replace("integers__half_", "integers__add_").replace("integers::half", "integers::add"))
    place = run.Proof(folder, "add", "integers/integers", "add").lay_out(f"{folder}/add")
    code, report = run.antt(f"{place}/src", cache)
    if not run.accepted(code, report, "Proof"):
        return [f"its proof isn't accepted, so this shows nothing\n{report[:3000]}"]
    found = []
    for path, entry in (("integers::add", "add"), ("integers::half", "half")):
        said = problem(place, mir, path, entry, cache) or ""
        if not re.search(r": TypeMismatch: in `asked`", said):
            found.append(f"as {path}, with the entry {entry}, it isn't refused for that: {said[:2000]}")
    said = problem(place, mir, "integers::half", "add", cache)
    return found + ([f"what it is isn't accepted either: {said[:2000]}"] if said else [])


def main():
    if len(sys.argv) != 4 or sys.argv[3] not in ("1", "2", "all"):
        sys.exit(__doc__)
    import proofs
    proved, out = (os.path.abspath(path) for path in sys.argv[1:3])
    with open(f"{out}/theorem/antt-project.json") as file:
        run.MOUNTS.update(json.load(file)["mounts"], RattlePtx=f"{out}/theorem")
    names = {name for part, some in proofs.current().items() for name in some if sys.argv[3] in ("all", str(part))}
    asked = list(kernels(names))
    bad = tell(proved, out, asked)
    found = other_kernel(proved, out, f"{out}/cache")
    bad += len(found)
    print("  `half` in place of `add`: its proof is accepted, and refused as one of `add`" + "".join(f": WRONG\n{one}" for one in found))
    print("whose: " + (f"{bad} problems" if bad else f"{len(asked)} kernels, all as asked for"))
    sys.exit(1 if bad or not asked else 0)


if __name__ == "__main__":
    main()
