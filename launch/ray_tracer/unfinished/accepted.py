#!/usr/bin/env python3
"""The files that `antt-core` accepted `Final.launch_pixels` for, by their SHA-256, in accepted.txt beside this.

usage: accepted.py PROVED_DIR            says which have changed
       accepted.py PROVED_DIR --write    records them. Only link.sh does this, after it has seen the result.

They are all that the theorem is made from in this repository: the axiom and its specs, the kernel and its PTX, the proof that rattle-ptx wrote of it
(PROVED_DIR/pixel_kernel.antt), the models and the proofs. Upstream is pinned, and isn't in the list.
"""
import glob
import hashlib
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
FILES = ["gpu/src/*", "gpu/specs/*", "gpu/proofs/*", "golden/pixel.ptx", "kernels/plain_gpu/pixel_kernel.rt", "refinement/src/*.antt", "launch/double/proofs/Code.antt",
         "launch/thread/*.antt", "launch/thread/check.py", "launch/ray_tracer/ask/*/*", "launch/ray_tracer/one_call/*/*", "launch/ray_tracer/statics.py",
         "launch/ray_tracer/thread/*", "launch/ray_tracer/unfinished/bazel/*/*", "launch/ray_tracer/unfinished/*.py", "launch/ray_tracer/unfinished/link.sh"]
PROOF = "rattle-ptx's proof of pixel_kernel"


def now(proved):
    paths = {os.path.relpath(path, root): path for pattern in FILES for path in glob.glob(f"{root}/{pattern}") if os.path.isfile(path)}
    paths[PROOF] = f"{proved}/pixel_kernel.antt"
    found = {}
    for name in sorted(paths):
        with open(paths[name], "rb") as file:
            found[name] = hashlib.sha256(file.read()).hexdigest()
    return found


def changed(proved):
    with open(f"{here}/accepted.txt") as file:
        before = dict(reversed(line.rstrip("\n").split("  ", 1)) for line in file if not line.startswith("#"))
    after = now(proved)
    return sorted(name for name in {*before, *after} if before.get(name) != after.get(name))


def main():
    words = [word for word in sys.argv[1:] if word != "--write"]
    if len(words) != 1:
        sys.exit(__doc__)
    if "--write" in sys.argv:
        with open(f"{here}/accepted.txt", "w") as file:
            file.write("# Written by link.sh: what antt-core accepted Final.launch_pixels for (accepted.py)\n")
            file.writelines(f"{digest}  {name}\n" for name, digest in now(words[0]).items())
        return
    wrong = changed(words[0])
    print("changed since antt-core accepted Final.launch_pixels: " + ", ".join(wrong) if wrong else "nothing has changed since antt-core accepted Final.launch_pixels")
    sys.exit(bool(wrong))


if __name__ == "__main__":
    main()
