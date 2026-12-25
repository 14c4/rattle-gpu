#!/usr/bin/env python3
"""Builds mir-optimize, with upstream's MIR optimizer, from upstream's source.

usage: build.py [OUT]        (default: build/mir-optimize)

Needs scripts/setup.sh's environment (RATTLE_HOME, RATTLE_SRC and antt). Takes a few seconds.
"""
import os
import re
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
source = os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle"))
home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
library = ["core", "os", "access", "heap", "global", "alloc", "std"]
# What main.rs names. The rest are what those depend on, by upstream's Bazel rules.
WANTED = ["passes/optimize:mir_optimizer", "passes/optimize/apply", "passes/statics/pass:static_loads"]
USES = "base,codegen,limits,mir,mir_library,mir_optimizer,object,pool,apply,static_loads,encoding,rewrite"

names, crates = {}, []


def visit(label, listings):
    """Adds the crate of a Bazel label after those below it, and gives its name."""
    if label in names:
        return names[label]
    package, _, name = label[2:].partition(":")
    name = name or package.split("/")[-1]
    if package.startswith("library/"):
        return names.setdefault(label, name)
    with open(f"{source}/{package}/BUILD.bazel") as file:
        rules = re.findall(r"^\w+\((.*?)^\)", file.read(), re.S | re.M)
    rule = next(rule for rule in rules if re.search(rf'name = "{re.escape(name)}"', rule))
    found = re.search(r"(?<!\w)deps = \[(.*?)\]", rule, re.S)
    below = [visit(dep if dep.startswith("//") else f"//{package}{dep}", listings) for dep in re.findall(r'"([^"]+)"', found.group(1) if found else "")]
    path = listings if name == "table_listings" else f"{source}/{package}/src/lib.rt"
    crates.append(f"{name}={path}," + ",".join(dict.fromkeys(["core", *below])))
    return names.setdefault(label, name)


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else f"{root}/build/mir-optimize")
    work = f"{root}/out/mir_optimize"
    os.makedirs(f"{work}/table_listings", exist_ok=True)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    # Upstream's build prints this crate from AnTT (compiler/backend/abi/tables/listings/defs.bzl). It is for executables, and unused here.
    tables = f"{source}/compiler/backend/abi/tables"
    text = subprocess.run(["antt", "nf", "--whole", "--no-cache", f"{tables}/assembly/src/Print.antt", "text"], check=True, capture_output=True, text=True).stdout
    listings = f"{work}/table_listings/lib.rt"
    with open(f"{tables}/listings/line.rt") as header, open(listings, "w") as file:
        file.write(header.read() + text.replace('"', ""))
    for label in WANTED:
        visit(f"//compiler/backend/{label}", listings)
    subprocess.run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "mir_optimize", "--output", out, "--library-crates", ",".join(library),
                    "--threads", str(os.cpu_count()), *(f"{name}={home}/lib/{name}.rti" for name in library), *crates,
                    f"mir_optimize={os.path.dirname(os.path.abspath(__file__))}/main.rs,core,std,{USES}"], check=True)
    print(f"built {out}")


if __name__ == "__main__":
    main()
