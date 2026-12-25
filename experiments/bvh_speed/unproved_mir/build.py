#!/usr/bin/env python3
"""Builds out/bvh_speed/unproved-mir from upstream's compiler, for experiments/bvh_speed/build.py. Takes about a minute.

Needs scripts/setup.sh's environment, and tools/mir_optimize/build.py to have run.
"""
import os
import re
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
sys.path.insert(0, f"{root}/tools/mir_optimize")
sys.dont_write_bytecode = True
import build as optimizer  # noqa: E402

WANTED = ["backend/bodies:mir_library", "backend/build:backend", "backend/codegen", "backend/object", "base", "cli", "driver", "driver/files",
          "encoding", "engine", "limits", "pool", "resolve"]


def main():
    work = f"{root}/out/bvh_speed/unproved_mir"
    os.makedirs(work, exist_ok=True)
    source = f"{optimizer.source}/compiler/cli/verified/src"
    for name in ("main", "front", "options"):
        with open(f"{here if name == 'main' else source}/{name}.rt") as file:
            text = file.read()
        if name == "options":
            # Its contract is about upstream's proof of `verified`, which isn't here.
            text = re.sub(r"\n\s+ensures \{[^\n]*\}", "", re.sub(r"ghost \{[^\n]*\};\n", "", text))
        with open(f"{work}/{name}.rt", "w") as file:
            file.write(text)
    # Upstream's build writes this crate. The hash only marks files that this program doesn't write.
    with open(f"{work}/compiler_source.rt", "w") as file:
        file.write('#![dialect(Rust)]\npub const HASH: &[u8] = b"unproved";\n')
    for label in ("//compiler/cli/source-hash:compiler_source",):
        optimizer.crates.append(f"compiler_source={work}/compiler_source.rt,core")
        optimizer.names[label] = "compiler_source"
    listings = f"{root}/out/mir_optimize/table_listings/lib.rt"
    uses = [optimizer.visit(f"//compiler/{label}", listings) for label in WANTED]
    home, library = optimizer.home, optimizer.library
    subprocess.run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "unproved_mir", "--output", f"{root}/out/bvh_speed/unproved-mir",
                    "--library-crates", ",".join(library), "--threads", str(os.cpu_count()), *(f"{name}={home}/lib/{name}.rti" for name in library),
                    *optimizer.crates, f"unproved_mir={work}/main.rt,core,std," + ",".join(uses)], check=True)


if __name__ == "__main__":
    main()
