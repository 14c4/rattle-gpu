#!/usr/bin/env python3
"""Proves that the PTX of `sum_bytes` and `sum_words` does what their MIR says: the functions, the `.entry` around them and the whole file.

usage: prove_ptx.py PROVED_DIR OUT_DIR        (PROVED_DIR is out/proved, which tests/proved/run.py leaves; about a minute)

These are the checks of tests/refinement/run.py, by its own code, which is trusted for how the files get into AnTT and isn't changed: AnTT accepts the proofs that rattle-ptx wrote
with no axioms, and refuses them for changed code, for changed MIR, and for a file with something else in it. Then tests/refinement/whose.py asks whether each proof is about its kernel. Here is only what the tests need to know of these two kernels.
Needs scripts/setup.sh's environment.
"""
import os
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
import run
import whose

PROOFS = [(name, "sums/sums", name) for name in ("sum_bytes", "sum_words")]
STEPS = 12000  # A whole chunk takes about 7,900 instructions.

# Changed bytes of MIR that the checker accepts, in run.py's form: the kernel, the function's number in the proof, the byte's place from the end, and what is added to it.
# docs/EVIDENCE.md, E160, has each by itself, and changed_mir.py asks upstream's interpreter about them. All are in the loop, which tests/refinement/Alike.antt doesn't look into. The
# body of the source's `while` is a block in a block, and that is all that the loop has.
SAME_MEANING = {
    # The outer of the two made into a loop. The way that went on at its end, and from there at the head of the loop around it, now goes on at its own head, which is the same place.
    ("sum_bytes", 0, 177, 1),
    ("sum_words", 0, 168, 1),
    # The two ways out of the `while`: straight to the end of the block around the loop, and not by way of the inner block's end, where an exit goes there.
    *(("sum_bytes", 0, at, 3) for at in (146, 126)),
    *(("sum_words", 0, at, 3) for at in (137, 117)),
    # What is left of the slice after this element, which nothing reads: two subtractions that may wrap, and don't.
    *(("sum_bytes", 0, at, 1) for at in (97, 87)),
    *(("sum_words", 0, at, 1) for at in (88, 78)),
    # The element's type in its address and in its load: the function's first term, which is `u8`, for `u8`.
    *(("sum_bytes", 0, at, 3) for at in (68, 53)),
    # The cast from `u8` to `u64` that keeps the low bits, where it keeps them all.
    ("sum_bytes", 0, 48, 1),
    # The sum and the counter that may wrap, and don't.
    *(("sum_bytes", 0, at, 1) for at in (37, 26)),
    *(("sum_words", 0, at, 1) for at in (37, 26)),
    # The way to the next round: straight to the loop's head, and not by way of the outer block's end, after which the loop goes there.
    ("sum_bytes", 0, 11, 1),
    ("sum_words", 0, 11, 1),
}


def random_memory(proof, rng):
    """A slice, as its place and its length, and then its elements, up to a chunk's end and past it. Other bytes come after them, so that reading one too many shows. The numbers are
    below 2 ** 48, so that their sum fits in 64 bits, as `sum_words` asks."""
    size, counts = (1, [0, 1, 3, 9, 255, 256, 257, 260]) if proof.name == "sum_bytes" else (8, [0, 1, 2, 5, 9, 256, 258])
    count = rng.choice(counts)
    elements = b"".join(rng.getrandbits(min(8 * size, 48)).to_bytes(size, "little") for _ in range(count))
    return ((run.AT + 16).to_bytes(8, "little") + count.to_bytes(8, "little") + elements).ljust(16 + size * (max(counts) + 1), b"\xa5")


def random_arguments(proof, rng):
    """The slice's place, and an index: most of the time the first chunk's."""
    return [run.AT.to_bytes(8, "little"), rng.choice([0, 0, 0, 1]).to_bytes(4, "little")]


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    names = {name for name, *_ in PROOFS}
    if names & {name for name, *_ in run.PROOFS} or {one[0] for one in SAME_MEANING} - names:
        sys.exit("these two kernels are here, and no others")
    run.PROOFS, run.SAME_MEANING = PROOFS, SAME_MEANING
    run.MORE_STEPS.update(dict.fromkeys(names, STEPS))
    run.random_memory, run.random_arguments = random_memory, random_arguments
    try:
        run.main()
    except SystemExit as end:
        if end.code:
            raise
    proved, out = (os.path.abspath(path) for path in sys.argv[1:])
    sys.exit(1 if whose.tell(proved, out, [(name, mir, f"sums::{name}", entry) for name, mir, entry in PROOFS]) else 0)


if __name__ == "__main__":
    main()
