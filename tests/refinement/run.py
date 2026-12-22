#!/usr/bin/env python3
"""Checks in AnTT that the PTX of kernels/double does what its proved MIR says, and that the check notices changes.

refinement/ has the theorem, and its README.md says what it means. This script only copies the two files into AnTT
as literals, in a module of their own. AnTT itself decodes the MIR and compares the PTX's text. Then:
  - the proof has to hold for the given files
  - with one thing wrong in either file, or in the proof's own copy of the PTX, it has to fail

usage: run.py DOUBLE.ptx DOUBLE.mir OUT_DIR        (after tests/proved/run.py; half a minute)

DOUBLE.mir is the file of the verdict. Needs scripts/setup.sh's environment.
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
upstream = os.path.abspath(os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle")))
extensions = ["nat", "char", "string"]

# Upstream's crates whose specs say how a file of MIR is decoded, each after those that it uses.
crates = [("core", "library/core"), ("std", "library/std"), ("std_lemmas", "compiler/lemmas/std"), ("base", "compiler/base"),
          ("limits", "compiler/limits"), ("encoding", "compiler/encoding"), ("mir", "compiler/mir")]


def project(folder, name, mounts):
    with open(f"{folder}/antt-project.json", "w") as file:
        json.dump({"name": name, "mounts": mounts, "native-extensions": extensions}, file, indent=1)


def libraries(out):
    """Lays out upstream's libraries, as its bootstrap/recheck/claim.sh does, and returns their mounts."""
    logic = {}
    for top in ("logic", "compiler", "antt/lib"):
        for place, folders, names in os.walk(f"{upstream}/{top}", followlinks=True):
            if "tests" in folders:
                folders.remove("tests")
            if "antt-project.json" in names:
                with open(f"{place}/antt-project.json") as file:
                    logic[json.load(file)["name"]] = place
    mounts = {name: place for name, place in logic.items() if re.fullmatch(r"Rattle[A-Z]\w*|std|native", name)}

    def add(crate, part):
        place = f"{out}/{crate}-{part}"
        key = f"Rattle.{crate}.{part.replace('-', '.')}"
        project(place, f"Rattle-{crate}-{part}", {**mounts, key: "."})
        mounts[key] = place

    def written(crate, part):
        """Types that the compiler makes from a crate's source, which upstream keeps a copy of."""
        path = f"{upstream}/bootstrap/recheck/types/{crate}-{part}.antt"
        if os.path.exists(path):
            os.makedirs(f"{out}/{crate}-{part}/src")
            shutil.copy(path, f"{out}/{crate}-{part}/src/Lib.antt")
            add(crate, part)

    for crate, folder in crates:
        written(crate, "types")
        shutil.copytree(f"{upstream}/{folder}/specs", f"{out}/{crate}-specs/src")
        if os.path.isdir(f"{upstream}/{folder}/lemmas"):
            shutil.copytree(f"{upstream}/{folder}/lemmas", f"{out}/{crate}-specs/src/Lemmas", dirs_exist_ok=True)
        add(crate, "specs")
        written(crate, "crate-declarations")
    # Lemmas about its toy processor, some of which hold of any.
    mounts["RattleFunctionTests"] = f"{upstream}/compiler/backend/refinement/function/tests"
    return mounts


def bytes_of(mir, name):
    """A function's bytes in a file of MIR: they come after its id, its name and their count."""
    key = bytes([len(name)]) + name.encode()
    at = mir.index(key) + len(key)
    size = int.from_bytes(mir[at:at + 4], "little")
    return mir[at + 4:at + 4 + size]


def literal(text):
    assert re.fullmatch(r"[ -~\n]*", text), "the PTX isn't plain ASCII"
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n") + '"'


def write_files(folder, ptx, body):
    """The two files, as a module. The PTX comes in three parts, whose middle is the `.func`."""
    found = re.search(r"^\.func [^\n]*\n\{\n.*?^\}\n", ptx, re.M | re.S)
    before, after = ptx[:found.start()], ptx[found.end():]
    os.makedirs(f"{folder}/src")
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write(f"""-- Written by tests/refinement/run.py from a .ptx file and a file of MIR.

from Prim.Native.Nat use ℕ
from Prim.Native.String use String
from std.List use List, [], ◌∷◌

abbrev pub ptx : String
ptx = {literal(ptx)}

-- What comes before and after the function in it.
abbrev pub before : String
before = {literal(before)}

abbrev pub after : String
after = {literal(after)}

abbrev pub mir : List ℕ
mir = [ {', '.join(map(str, body))} ]
""")


def edited(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def check(out, name, mounts, ptx, body, edits=()):
    """Checks the theorem of this PTX and these bytes. `edits` change refinement/src/Double.antt, which has both as terms."""
    folder = f"{out}/{re.sub('[^a-z0-9]+', '_', name.lower())}"
    write_files(f"{folder}/files", ptx, body)
    project(f"{folder}/files", "RattlePtxFiles", {name: mounts[name] for name in ("std", "native")})
    shutil.copytree(f"{root}/refinement/src", f"{folder}/src")
    for old, new in edits:
        with open(f"{folder}/src/Double.antt") as file:
            text = edited(file.read(), old, new)
        with open(f"{folder}/src/Double.antt", "w") as file:
            file.write(text)
    project(folder, "RattlePtx", {**mounts, "RattlePtxFiles": f"{folder}/files"})
    # With no cache, so that the answer rests on this run alone.
    done = subprocess.run(["antt", "check", "--no-cache", f"{folder}/src"], capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    out = os.path.abspath(sys.argv[3])
    with open(sys.argv[1]) as file:
        ptx = file.read()
    with open(sys.argv[2], "rb") as file:
        body = bytes_of(file.read(), "double::double")
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    mounts = libraries(f"{out}/libraries")

    # The multiplication in the MIR's bytes: local 2 becomes a binary operation, `mul strict`, of two `u64`s.
    multiply = bytes([2, 2, 2, 0, 6, 3, 0, 3, 0, 4])
    at = body.index(multiply) + 2
    adds = body[:at] + bytes([0]) + body[at + 1:]
    square = "cvt.u64.u32 %rd4, %r0;", "cvt.u64.u32 %rd4, %r1;"

    # A name, whether the theorem holds, where AnTT has to object if not, the two files and the proof's edits.
    cases = [
        ("the files as they are", True, "", ptx, body, []),
        # A changed file, and the proof as it is: they no longer fit together.
        ("the PTX file reads another register", False, "theorem", edited(ptx, *square), body, []),
        ("the PTX file adds", False, "theorem", edited(ptx, "mul.lo.u64 ", "add.u64 "), body, []),
        ("the MIR file adds", False, "has_mir", ptx, adds, []),
        # The proof's copy says the same as the changed file, so only the meaning can be wrong.
        ("PTX that squares the context", False, "code_runs", edited(ptx, *square), body,
         [("cvt_u64_u32 4 0", "cvt_u64_u32 4 1")]),
        ("PTX that reads a parameter at the wrong width", False, "code_runs",
         edited(ptx, "ld.param.b32 %r0, [p1];", "ld.param.b32 %r0, [p0];"), body, [("ld_param b32 0 1", "ld_param b32 0 0")]),
        ("PTX that never writes its result", False, "code_runs", edited(ptx, "    st.param.b64 [retval], %rd2;\n", ""), body,
         [("st_param_b64 2, ", "")]),
        ("MIR that adds", False, "multiplies", ptx, adds, [("binary (mul strict)", "binary (Syntax.add strict)")]),
        # The proof is about what the code does, so it doesn't mind which register holds the product.
        ("PTX with the product in another register", True, "", edited(edited(ptx, "%rd11, %rd3", "%rd10, %rd3"), "%rd2, %rd11", "%rd2, %rd10"),
         body, [("mul_lo_u64 11 3 4", "mul_lo_u64 10 3 4"), ("mov_b64 2 11", "mov_b64 2 10")]),
    ]
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(check, out, name, mounts, *files, edits) for name, _, _, *files, edits in cases]
    for (name, holds, where, *_), job in zip(cases, jobs):
        code, report = job.result()
        summary = re.search(r"library `RattlePtx`: .*?(\d+) declaration\(s\) admitted, (\d+) not", report)
        if holds:
            ok = code == 0 and summary is not None and summary[2] == "0" and "axiom" not in report
        else:
            ok = code == 1 and f"in `{where}`" in report
        bad += not ok
        verdict = "the theorem holds" if holds else f"no theorem, `{where}` fails"
        print(f"  {name}: " + (verdict if ok else f"WRONG, expected: {verdict}\n{report}"), flush=True)
    print("refinement: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
