#!/usr/bin/env python3
"""The files that `antt-core` accepted `Final.sum` and `Final.launch_sum` for, by their SHA-256, in accepted.txt beside this.

usage: accepted.py PROVED_DIR                   says which have changed, for scripts/check.sh
       accepted.py PROVED_DIR --same PTX_DIR    says whether kernels/sums/prove_ptx.py left PTX_DIR for the proofs in PROVED_DIR and the PTX in golden/proved
       accepted.py PROVED_DIR --write           records them. Only link.sh does this, after both of AnTT's kernels have accepted.

They are all that the two theorems are made from in this repository: the kernels and their PTX, the proofs that rattle-ptx wrote of them (PROVED_DIR), the models and the proofs, and the
scripts that put them together. Upstream is pinned, and isn't in the list. launcher/sum_launch.c isn't either: no theorem is about it.
"""
import glob
import hashlib
import os
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
KERNELS = ("sum_bytes", "sum_words")
FILES = ["kernels/sums/src/*", "kernels/sums/specs/*", "kernels/sums/proofs/*", *(f"golden/proved/{name}.ptx" for name in KERNELS), "refinement/src/*.antt", "launch/check.py",
         "launch/double/proofs/Code.antt", "launch/thread/*.antt", "launch/thread/check.py", "launch/chain/*.antt", "launch/chain/check.py", "launch/sums/*.antt", "launch/sums/proofs/*",
         "launch/sums/bazel/*", "launch/sums/*.py", "launch/sums/link.sh"]


def now(proved):
    found = {}
    for pattern in FILES:
        paths = [path for path in glob.glob(f"{root}/{pattern}") if os.path.isfile(path)]
        assert paths, f"no file is {pattern}"
        found.update({os.path.relpath(path, root): path for path in paths})
    found.update({f"rattle-ptx's proof of {name}": f"{proved}/{name}.antt" for name in KERNELS})
    for name, path in found.items():
        with open(path, "rb") as file:
            found[name] = hashlib.sha256(file.read()).hexdigest()
    return dict(sorted(found.items()))


def changed(proved):
    with open(f"{here}/accepted.txt") as file:
        before = dict(reversed(line.rstrip("\n").split("  ", 1)) for line in file if not line.startswith("#"))
    after = now(proved)
    return sorted(name for name in {*before, *after} if before.get(name) != after.get(name))


def others(proved, ptx):
    """What prove_ptx.py had that isn't what is here now."""
    sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
    import run

    def read(path):
        with open(path) as file:
            return file.read()

    return [name for name in KERNELS if read(f"{ptx}/{name}/src/Lib.antt") != read(f"{proved}/{name}.antt")
            or f"\nptx = {run.literal(read(f'{root}/golden/proved/{name}.ptx'))}\n" not in read(f"{ptx}/{name}/files/src/Lib.antt")]


def main():
    words = sys.argv[1:]
    if len(words) == 3 and words[1] == "--same":
        wrong = others(words[0], words[2])
        print(f"{words[2]} is of another proof or another file: {', '.join(wrong)}" if wrong else "the proofs of the PTX are those of golden/proved")
        sys.exit(bool(wrong))
    if len(words) == 2 and words[1] == "--write":
        with open(f"{here}/accepted.txt", "w") as file:
            file.write("# Written by link.sh: what antt-core accepted Final.sum and Final.launch_sum for, with both of its kernels (accepted.py)\n")
            file.writelines(f"{digest}  {name}\n" for name, digest in now(words[0]).items())
        return
    if len(words) != 1:
        sys.exit(__doc__)
    wrong = changed(words[0])
    print("  changed since antt-core accepted the sum's theorems: " + ", ".join(wrong) + "\n  Run launch/sums/link.sh, which checks them again and records it."
          if wrong else "  nothing has changed since antt-core accepted the sum's theorems")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
