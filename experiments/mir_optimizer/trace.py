#!/usr/bin/env python3
"""Prints every step of tools/mir_optimize on a program's MIR: each pass of upstream's optimizer that ran, with the body that it left, and what was folded after it.

usage: trace.py IN.mir OUT_DIR KERNEL [--show]        (IN.mir is a verdict's, by scripts/prove.py; KERNEL is a path such as calls::walk)

Builds tools/mir_optimize again with two changes, which only print: another `hooks` crate, which upstream has for this, and the name of each pass. Then:
  OUT_DIR/trace.txt       the steps in order, after the MIR that went in
  OUT_DIR/applied.mir     the program between the optimizer and the folding of loads
  OUT_DIR/out.mir         the program at the end, which has to be byte for byte what build/mir-optimize gives (or MIR_OPTIMIZE)
Then it says which passes changed something in KERNEL and in the functions that it calls, directly or not, in the MIR that went in, how often each, and what
`fold_loads` changed in what KERNEL still calls. With --show it prints KERNEL's own steps.
Needs scripts/setup.sh's environment and build/mir-optimize. Takes a few seconds.
"""
import collections
import os
import re
import shutil
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.dont_write_bytecode = True
sys.path.insert(0, f"{root}/tools/mir_optimize")
import build

PASSES = ["Separate", "Propagate", "Sweep", "Pick(_)", "Promote", "Split", "Thread", "Tidy", "Devirtualize"]


def edited(path, changes):
    with open(path) as file:
        text = file.read()
    for old, new in changes:
        if text.count(old) != 1:
            sys.exit(f"{path} has another text than expected at {old!r}")
        text = text.replace(old, new)
    with open(path, "w") as file:
        file.write(text)


def functions_in(text):
    """What `show_all` printed: each function's id, with its name and text."""
    found = {}
    for part in text.split("@id ItemId { hash: ")[1:]:
        id, _, rest = part.partition(" }\n")
        found[id] = (rest.split("\n", 1)[0], rest.split("\n== crate")[0].rstrip())
    return found


def reached(texts, first):
    """The functions that `first` leads to, itself among them. `texts` has the text of each function by its id."""
    seen, left = [], [first]
    while left:
        id = left.pop()
        if id in seen or id not in texts:
            continue
        seen.append(id)
        left += re.findall(r"ItemId \{ hash: (\d+) \}", texts[id])
    return seen


def report(path, kernel, shows):
    with open(path) as file:
        text = file.read()
    given, rest = text.split("\n== a try\n", 1)
    passes, _, after = rest.partition("==== after `apply`")
    applied, _, folded = after.partition("==== after `fold_loads`")
    given, applied, folded = functions_in(given), functions_in(applied), functions_in(folded)
    kernels = [id for id, (name, _) in given.items() if name == kernel]
    if len(kernels) != 1:
        sys.exit(f"{len(kernels)} functions are called {kernel}")
    # The last try of a function that was kept is what came out.
    steps, others = {}, 0
    for one in passes.split("\n== a try\n"):
        at = re.search(r"^-- finish\n@id ItemId \{ hash: (\d+) \}", one, re.M)
        if at is None:
            others += 1
            continue
        steps.setdefault(at[1], []).append(one)
    # Specializing names the instances of generic functions, which have ids of their own.
    started = {id: tries[0].split("\n-- ")[0] for id, tries in steps.items()}
    before = reached({id: text for id, (_, text) in given.items()} | started, kernels[0])
    now = reached({id: text for id, (_, text) in applied.items()}, kernels[0])
    changed = collections.Counter()
    for id in before:
        for one in steps.get(id, []):
            for step in re.findall(r"^-- (.+)$", one, re.M):
                changed[step] += 1
    print(f"{kernel} leads to {len(before) - 1} functions before and {len(now) - 1} after, instances of generic ones each by itself. {sum(id not in steps for id in before)} of them have no steps")
    print("steps of all these functions that changed something: " + ", ".join(f"{step} {count}" for step, count in changed.items() if ":" not in step))
    print("steps that changed nothing: " + ", ".join(f"{step.split(':')[0]} {count}" for step, count in changed.items() if ":" in step))
    different = [id for id in now if applied[id][1] != folded[id][1]]
    print(f"`fold_loads` changed {len(different)} of the kernel's {len(now)} functions, and {sum(applied[id][1] != folded[id][1] for id in applied)} of the program's {len(applied)}")
    print(f"tries that were dropped, in the whole program: {others}")
    if shows:
        print("\n".join([given[kernels[0]][1], *steps.get(kernels[0], ["(as it was written)"])]))
        for id in different:
            print(f"== after `fold_loads`: {folded[id][1]}")


def main():
    words = [word for word in sys.argv[1:] if word != "--show"]
    if len(words) != 3:
        sys.exit(__doc__)
    given, out = os.path.abspath(words[0]), os.path.abspath(words[1])
    shutil.rmtree(f"{out}/source", ignore_errors=True)
    os.makedirs(f"{out}/source")
    source = f"{build.source}/compiler/backend/passes/optimize/src"
    shutil.copytree(source, f"{out}/source/optimize", copy_function=shutil.copyfile)
    names = "".join(f'Pass::{name} => "{name.split("(")[0].lower()}", ' for name in PASSES)
    edited(f"{out}/source/optimize/worker.rt", [
        ("        self.body = body;\n", '        self.body = body;\n        hooks::shown("specialize", &self.body);\n'),
        ("        match pass {\n            Pass::Separate => self.separate(),", f"        hooks::pass(match pass {{ {names}}});\n        match pass {{\n            Pass::Separate => self.separate(),"),
        ("        self.body = direct;\n", '        self.body = direct;\n        hooks::shown("devirtualize", &self.body);\n'),
    ])

    os.makedirs(f"{out}/source/hooks")
    shutil.copyfile(f"{here}/hooks/lib.rs", f"{out}/source/hooks/lib.rs")
    shutil.copyfile(f"{root}/tools/mirdump/show.rs", f"{out}/source/hooks/show.rs")
    with open(f"{out}/source/hooks/show.rs", "a") as file:
        file.write("\npub fn whole(statements: &Body<'_>) -> String {\n    let mut out = String::new();\n    body(statements, 1, &mut out);\n    out\n}\n")

    os.makedirs(f"{out}/source/main")
    shutil.copyfile(f"{root}/tools/mir_optimize/main.rs", f"{out}/source/main/main.rs")
    edited(f"{out}/source/main/main.rs", [
        ("    let (mut functions, mut declarations) = (Vec::new(), Vec::new());\n",
         "    show_all(\"the MIR that went in\", crates.as_slice());\n    let (mut functions, mut declarations) = (Vec::new(), Vec::new());\n"),
        ("    let folded = static_loads::fold_loads(&applied, &pool);\n",
         "    let folded = static_loads::fold_loads(&applied, &pool);\n    show_all(\"after `apply`\", &applied);\n    show_all(\"after `fold_loads`\", &folded);\n"
         "    let before: MirFile = ((limits, main), (IdVec::from_vec(applied), Rope::from_vec(Vec::new())));\n"
         "    if std::fs::write(format!(\"{}.applied\", words[2]).as_str(), encoding::to_bytes(&before)).is_err() {\n        return Err(\"can't write\");\n    }\n"),
    ])
    with open(f"{out}/source/main/main.rs", "a") as file:
        file.write("""
fn show_all(what: &str, crates: &[Unit]) {
    println!("==== {}", what);
    for (number, unit) in crates.iter().enumerate() {
        println!("== crate {}: {} functions, {} declarations", number, unit.functions().len(), unit.declarations().len());
        for named in unit.functions() {
            println!("@id {:?}\\n{}", named.id(), hooks::show::function(named.name().as_str(), &named.item().get()));
        }
    }
}
""")

    # The crates that tools/mir_optimize names, with three of them from here.
    work = f"{root}/out/mir_optimize"
    listings = f"{work}/table_listings/lib.rt"
    if not os.path.exists(listings):
        sys.exit("run tools/mir_optimize/build.py first")
    for label in build.WANTED:
        build.visit(f"//compiler/backend/{label}", listings)
    crates = []
    for crate in build.crates:
        name, _, rest = crate.partition("=")
        if name == "hooks":
            continue
        if name == "mir_optimizer":
            crates.append(f"hooks={out}/source/hooks/lib.rs,core,std,base,mir")
            crate = f"{name}={out}/source/optimize/lib.rt," + rest.split(",", 1)[1]
        elif "hooks" in rest.split(",")[1:]:
            sys.exit(f"{name} uses hooks too")
        crates.append(crate)
    subprocess.run([f"{build.home}/bin/rattle", "build", "--unproved", "--crate-name", "mir_optimize", "--output", f"{out}/traced", "--library-crates",
                    ",".join(build.library), "--threads", str(os.cpu_count()), *(f"{name}={build.home}/lib/{name}.rti" for name in build.library), *crates,
                    f"mir_optimize={out}/source/main/main.rs,core,std,hooks,{build.USES}"], check=True)
    with open(f"{out}/trace.txt", "w") as file:
        subprocess.run([f"{out}/traced", given, f"{out}/out.mir"], check=True, stdout=file)
    os.replace(f"{out}/out.mir.applied", f"{out}/applied.mir")
    subprocess.run([os.environ.get("MIR_OPTIMIZE", f"{root}/build/mir-optimize"), given, f"{out}/usual.mir"], check=True)
    with open(f"{out}/out.mir", "rb") as one, open(f"{out}/usual.mir", "rb") as other:
        if one.read() != other.read():
            sys.exit("the traced tool gave another program than build/mir-optimize")
    print(f"wrote {out}/trace.txt; the same program as build/mir-optimize")
    report(f"{out}/trace.txt", words[2], "--show" in sys.argv)


if __name__ == "__main__":
    main()
