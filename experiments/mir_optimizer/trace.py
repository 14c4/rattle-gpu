#!/usr/bin/env python3
"""Prints every step of tools/mir_optimize on a program's MIR: each pass of upstream's optimizer that ran, with the body that it left, and what was folded after it.

usage: trace.py IN.mir OUT_DIR        (IN.mir is a verdict's, by scripts/prove.py)

Builds tools/mir_optimize again with two changes, which only print: another `hooks` crate, which upstream has for this, and the name of each pass. Then:
  OUT_DIR/trace.txt       the steps in order, after the MIR that went in
  OUT_DIR/applied.mir     the program between the optimizer and the folding of loads
  OUT_DIR/out.mir         the program at the end, which has to be byte for byte what build/mir-optimize gives (or MIR_OPTIMIZE)
Needs scripts/setup.sh's environment and build/mir-optimize. Takes about a minute.
"""
import os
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


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    given, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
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


if __name__ == "__main__":
    main()
