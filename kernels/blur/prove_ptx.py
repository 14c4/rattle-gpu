#!/usr/bin/env python3
"""Proves that the PTX of `rows` and `columns` does what their MIR says: the functions, the `.entry` around them and the whole file.

usage: prove_ptx.py PROVED_DIR OUT_DIR        (three minutes on 4 cores)

PROVED_DIR is out/blur/proved, which check.py leaves. These are the checks of tests/refinement/run.py, by its own code, which is trusted for how the files get into AnTT and isn't changed: AnTT
accepts the proofs that rattle-ptx wrote with no axioms, and refuses them for changed code, for changed MIR, and for a file with something else in it. Then tests/refinement/whose.py asks whether each proof is about its kernel. Here is only what the
tests need to know of these two kernels.
Needs scripts/setup.sh's environment.
"""
import os
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
import run
import whose

PROOFS = [(name, "blur/blur", name) for name in ("rows", "columns")]

# Changed bytes of MIR that the checker accepts, in run.py's form: the kernel, the function's number in the proof, the byte's place from the end, and what is added to it.
# docs/EVIDENCE.md, E181, has what each of them does. tests/refinement/Alike.antt doesn't know these two kinds.
SAME_MEANING = {
    # The element's type in its address and in its load: the function's first term, which is `u8`, for `u8`
    *(("rows", 0, at, 3) for at in (479, 464, 364, 349, 249, 234, 134, 119)),
    # A 0 of type `usize`, written as a constant of up to 128 bits: the first `near(height, y, 0)`, and the 0 that `near` gives
    ("columns", 0, 728, 1),
    ("rows", 1, 94, 1),
    ("columns", 1, 94, 1),
}
# In `rows` run.py takes the last 531 bytes for the function's statements, since four bytes before them happen to say so. There are 766. `earlier` changes the others, in which
# these are left right: the same two kinds, in the first of the five calls and reads.
LISTED, STATEMENTS = 531, 766
EARLIER = {(594, 3), (579, 3), (661, 1)}
size = [1, 1]
entries_of_any = run.changed_entries


def changed_entries(ptx):
    """Those of run.py, and for a struct with a single number two more. run.py has such for structs with several numbers, and counts on them for each struct."""
    yield from entries_of_any(ptx)
    entry = run.entry_in(ptx)
    move = "    ld.param.u8 %r6, [r];\n    st.u8 [%rd4], %r6;\n"
    if move in entry:
        yield "that stores nothing", ptx.replace(entry, entry.replace(move, ""))
        yield "that stores a byte too far", ptx.replace(entry, entry.replace("st.u8 [%rd4]", "st.u8 [%rd4+1]"))


def random_memory(proof, rng):
    """A picture: where its elements are, how many there are, its width and its height, and then the elements. Other bytes come after them, so that reading past the end shows."""
    size[:] = [rng.choice([1, 2, 3, 4, 5, 7]), rng.choice([1, 2, 3, 4, 5, 7])]
    count = size[0] * size[1]
    if proof.name == "rows":
        elements = rng.randbytes(count)
    else:
        elements = b"".join(rng.randrange(4081).to_bytes(4, "little") for _ in range(count))
    return ((run.AT + 24).to_bytes(8, "little") + count.to_bytes(8, "little") + size[0].to_bytes(4, "little") + size[1].to_bytes(4, "little") + elements).ljust(24 + 4 * 64, b"\xa5")


def random_arguments(proof, rng):
    """The picture's place, and an index in it."""
    return [run.AT.to_bytes(8, "little"), rng.randrange(size[0] * size[1]).to_bytes(4, "little")]


def earlier(out, part, parts):
    """AnTT on the changed bytes of `rows` that run.py leaves out, or every so many of them: it has to accept the code for just those that leave it right. Gives a line to print, and if it is as it should be."""
    with open(f"{out}/rows/refused/src/Lib.antt") as file:
        text = file.read()
    body = [int(byte) for byte in re.search(r"^mir_0 = \(\d+, \[ (.*) \]\)$", text, re.M)[1].split(", ")]
    # The places are only right if both counts are where they are said to be.
    assert all(bytes(body[-size - 4:-size]) == size.to_bytes(4, "little") for size in (LISTED, STATEMENTS))
    changes = [(back, more) for back in range(LISTED + 6, STATEMENTS + 6) for more in (1, 3, 255)][part::parts]
    listed = [f"(0, [ {', '.join(map(str, body[:-back] + [(body[-back] + more) % 256] + body[len(body) - back + 1:]))} ], {'some true' if (back, more) in EARLIER else 'none'})" for back, more in changes]
    head = text[:text.index("-- The function that is changed, and all of them.")] + text[text.index("-- MIR with one byte changed:"):text.index("\nbodies_0 : ")]
    claim = re.search(r"^refuses_mir_0 : .*?\nrefuses_mir_0 = refl\n", text, re.M | re.S)[0]
    folder = f"{out}/rows_earlier_{part}"
    os.makedirs(f"{folder}/src")
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write(head + "\nbodies_0 : List Change\nbodies_0 = [\n    " + ",\n    ".join(listed) + "\n  ]\n\n" + claim)
    shutil.copy(f"{out}/rows/refused/src/Alike.antt", f"{folder}/src")
    shutil.copy(f"{out}/rows/refused/antt-project.json", folder)
    code, report = run.antt(f"{folder}/src", f"{out}/cache")
    fine = run.accepted(code, report, "Refused")
    return f"  rows: the checker's answers to {len(changes)} changed bytes of MIR that come before those, of which it has to refuse all but the ones that leave the code right" + ("" if fine else f": WRONG\n{report[:3000]}"), fine


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    names = {name for name, *_ in PROOFS}
    if names & {name for name, *_ in run.PROOFS} or {one[0] for one in SAME_MEANING} - names:
        sys.exit("these two kernels are here, and no others")
    run.PROOFS, run.SAME_MEANING = PROOFS, SAME_MEANING
    run.random_memory, run.random_arguments, run.changed_entries = random_memory, random_arguments, changed_entries
    status = 0
    try:
        run.main()
    except SystemExit as end:
        if not isinstance(end.code, int):
            raise
        status = end.code
    with ThreadPoolExecutor(3) as pool:
        for said, fine in pool.map(lambda part: earlier(os.path.abspath(sys.argv[2]), part, 3), range(3)):
            print(said)
            status = status or not fine
    proved, out = (os.path.abspath(path) for path in sys.argv[1:])
    status = status or whose.tell(proved, out, [(name, mir, f"blur::{name}", entry) for name, mir, entry in PROOFS])
    print("the blur's PTX: " + ("WRONG" if status else "all as expected"))
    sys.exit(status)


if __name__ == "__main__":
    main()
