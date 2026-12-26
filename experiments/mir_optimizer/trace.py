#!/usr/bin/env python3
"""Prints every step of tools/mir_optimize on a program's MIR: each pass of upstream's optimizer that ran, with the body that it left, and what was folded after it.

usage: trace.py IN.mir OUT_DIR KERNEL [--show] [--alone]        (IN.mir is a verdict's, by scripts/prove.py; KERNEL is a path such as calls::walk)

Builds tools/mir_optimize again with two changes, which only print: another `hooks` crate, which upstream has for this, and the name of each pass. Then:
  OUT_DIR/trace.txt       the steps in order, after the MIR that went in
  OUT_DIR/applied.mir     the program between the optimizer and the folding of loads
  OUT_DIR/out.mir         the program at the end, which has to be byte for byte what build/mir-optimize gives (or MIR_OPTIMIZE)
Then it says which passes changed something in KERNEL and in the functions that it calls, directly or not, in the MIR that went in, how often each, and what
`fold_loads` changed in what KERNEL still calls. With --show it prints KERNEL's own steps.
With --alone it also optimizes a program that has only the functions that KERNEL leads to, and says whether KERNEL comes out the same.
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


class Trace:
    """What the traced tool printed: the program before, its steps by function, and the program after `apply` and after `fold_loads`."""

    def __init__(self, path, kernel):
        with open(path) as file:
            given, rest = file.read().split("\n== a try\n", 1)
        passes, _, after = rest.partition("==== after `apply`")
        applied, _, folded = after.partition("==== after `fold_loads`")
        self.given, self.applied, self.folded = functions_in(given), functions_in(applied), functions_in(folded)
        kernels = [id for id, (name, _) in self.given.items() if name == kernel]
        if len(kernels) != 1:
            sys.exit(f"{len(kernels)} functions are called {kernel}")
        self.kernel = kernels[0]
        self.steps, self.names, self.dropped = {}, {}, 0
        for one in passes.split("\n== a try\n"):
            at = re.search(r"^-- finish\n@id ItemId \{ hash: (\d+) \}\n(.*)$", one, re.M)
            if at is None:
                self.dropped += 1
                continue
            self.steps.setdefault(at[1], []).append(one)
            self.names[at[1]] = at[2]
        # Specializing names the instances of generic functions, which have ids of their own.
        started = {id: tries[0].split("\n-- ")[0] for id, tries in self.steps.items()}
        self.before = reached({id: text for id, (_, text) in self.given.items()} | started, self.kernel)
        self.now = reached({id: text for id, (_, text) in self.applied.items()}, self.kernel)

    def needed(self):
        """The functions of the program that the kernel leads to, with the generic ones that its instances come from, and all that these name."""
        names = {self.names.get(id) or self.given[id][0] for id in self.before}
        texts = {id: text for id, (_, text) in self.given.items()}
        return sorted({id for first, (name, _) in self.given.items() if name in names for id in reached(texts, first)})


def report(trace, kernel, shows):
    given, applied, folded, steps = trace.given, trace.applied, trace.folded, trace.steps
    ran, idle = collections.Counter(), collections.Counter()
    for id in trace.before:
        for one in steps.get(id, []):
            for step in re.findall(r"^-- (.+)$", one, re.M):
                name, _, nothing = step.partition(":")
                (idle if nothing else ran)[name] += 1
    print(f"{kernel} leads to {len(trace.before) - 1} functions before and {len(trace.now) - 1} after, instances of generic ones each by itself. "
          f"{sum(id not in steps for id in trace.before)} of them have no steps")
    # The tracer doesn't compare what `specialize` and `finish` give with what they got.
    print("steps of all these functions, but for those that changed nothing: " + ", ".join(f"{step} {count}" for step, count in ran.items()) + f"; {sum(ran.values())} in all")
    print("steps that changed nothing: " + ", ".join(f"{step} {count}" for step, count in idle.items()))
    different = [id for id in trace.now if applied[id][1] != folded[id][1]]
    print(f"`fold_loads` changed {len(different)} of the kernel's {len(trace.now)} functions, and {sum(applied[id][1] != folded[id][1] for id in applied)} of the program's {len(applied)}")
    print(f"tries that were dropped, in the whole program: {trace.dropped}")
    if shows:
        print("\n".join([given[trace.kernel][1], *steps.get(trace.kernel, ["(as it was written)"])]))
        for id in different:
            print(f"== after `fold_loads`: {folded[id][1]}")


def build_traced(out):
    """OUT_DIR/traced: the tool, with the hooks here."""
    shutil.rmtree(f"{out}/source", ignore_errors=True)
    os.makedirs(f"{out}/source")
    source = f"{build.source}/compiler/backend/passes/optimize/src"
    shutil.copytree(source, f"{out}/source/optimize", copy_function=shutil.copyfile)
    names = "".join(f'Pass::{name} => "{name.split("(")[0].lower()}", ' for name in PASSES)
    edited(f"{out}/source/optimize/worker.rt", [
        ("        self.body = body;\n", '        self.body = body;\n        hooks::shown("specialize", &self.body);\n        hooks::locals(self.draft.locals.len());\n'
         "        if let Some(environment) = self.draft.terms.instantiate(&function.generics, instance) {\n            hooks::environment(environment.as_slice());\n        }\n"),
        ("        match pass {\n            Pass::Separate => self.separate(),", f"        hooks::pass(match pass {{ {names}}});\n        let said = match pass {{\n            Pass::Separate => self.separate(),"),
        ("        advisor.has_news()\n    }\n", "        hooks::locals(self.draft.locals.len());\n        advisor.has_news()\n    }\n"),
        ("            Pass::Devirtualize => self.devirtualize(),\n        }\n    }\n",
         "            Pass::Devirtualize => self.devirtualize(),\n        };\n        hooks::locals(self.draft.locals.len());\n        said\n    }\n"),
        ("        let wanted = self.spares();\n",
         "        let wanted = self.spares();\n        hooks::header(&self.draft.terms.write_all(), self.draft.locals.as_slice(), self.draft.parameter_count, self.draft.result);\n"),
        ("        self.body = direct;\n", '        self.body = direct;\n        hooks::shown("devirtualize", &self.body);\n'),
    ])

    edited(f"{out}/source/optimize/passes/split.rt", [
        ("    if plan.first_temporary == count {\n        return false;\n    }\n",
         "    if plan.first_temporary == count {\n        return false;\n    }\n    let mut said = String::new();\n    for local in 0..count {\n"
         "        if let Some(part) = plan.part(local) {\n            said.push_str(format!(\"{} {}; \", local, part.described()).as_str());\n        }\n    }\n"
         "    hooks::plan(said.as_str(), plan.first_temporary);\n"),
    ])
    with open(f"{out}/source/optimize/passes/split/part.rt", "a") as file:
        file.write("""
impl Part {
    /// The type, the tag and each variant's fields, to be printed.
    pub fn described(&self) -> String {
        let mut said = format!("{:?} {:?}", self.ty, self.tag);
        for variant in 0..self.variants.len() {
            said.push_str(format!(" {:?}", self.variants.at(variant).as_slice()).as_str());
        }
        said
    }
}
""")

    edited(f"{out}/source/optimize/passes/promote.rt", [
        ("    add_locals(&plan, locals);\n    replace(plan,",
         "    add_locals(&plan, locals);\n    let mut said = String::new();\n    for pointer in 0..plan.roots.len() {\n"
         "        if let Some(id) = plan.root(pointer) {\n            said.push_str(format!(\"{} {:?} {}; \", pointer, plan.part(id).ty, plan.described(id)).as_str());\n        }\n    }\n"
         "    hooks::plan(said.as_str(), locals.len());\n    replace(plan,"),
    ])
    with open(f"{out}/source/optimize/passes/promote/plan.rt", "a") as file:
        file.write("""
impl Plan {
    /// The local that holds this part whole, or its fields in brackets, to be printed.
    pub fn described(&self, id: PartId) -> String {
        let part = self.part(id);
        if part.stays {
            return String::from("stays");
        }
        if self.piece_count(id) == 0 {
            return format!("{}", self.local(id));
        }
        if self.piece_count(id) > 1 || part.is_array {
            return String::from("variants");
        }
        let mut said = String::from("[");
        for index in 0..self.field_count(id, 0) {
            said.push_str(format!(" {}", self.described(self.field(id, 0, index))).as_str());
        }
        said.push_str(" ]");
        said
    }
}
""")

    with open(f"{out}/source/optimize/terms/output.rt", "a") as file:
        file.write("""
impl<'a> Terms<'a> {
    /// All of the table's terms, under the numbers that they have in it.
    pub fn write_all(&self) -> TermBuf {
        let mut written = TermBuf::new();
        for term in 0..self.count() {
            let node = self.node(term);
            write_head(node.head, node.arguments.as_slice(), &mut written);
        }
        written
    }
}
""")

    os.makedirs(f"{out}/source/hooks")
    shutil.copyfile(f"{here}/hooks/lib.rs", f"{out}/source/hooks/lib.rs")
    shutil.copyfile(f"{root}/tools/mirdump/show.rs", f"{out}/source/hooks/show.rs")
    with open(f"{out}/source/hooks/show.rs", "a") as file:
        file.write("\npub fn whole(statements: &Body<'_>) -> String {\n    let mut out = String::new();\n    body(statements, 1, &mut out);\n    out\n}\n")

    os.makedirs(f"{out}/source/main")
    shutil.copyfile(f"{root}/tools/mir_optimize/main.rs", f"{out}/source/main/main.rs")
    edited(f"{out}/source/main/main.rs", [
        ("    if words.len() != 3 {", "    if words.len() < 3 {"),
        ("    let (mut functions, mut declarations) = (Vec::new(), Vec::new());\n",
         "    let crates = only_listed(crates);\n    show_all(\"the MIR that went in\", crates.as_slice());\n    let (mut functions, mut declarations) = (Vec::new(), Vec::new());\n"),
        ("    let folded = static_loads::fold_loads(&applied, &pool);\n",
         "    let folded = static_loads::fold_loads(&applied, &pool);\n    show_all(\"after `apply`\", &applied);\n    show_all(\"after `fold_loads`\", &folded);\n"
         "    let before: MirFile = ((limits, main), (IdVec::from_vec(applied), Rope::from_vec(Vec::new())));\n"
         "    if std::fs::write(format!(\"{}.applied\", words[2]).as_str(), encoding::to_bytes(&before)).is_err() {\n        return Err(\"can't write\");\n    }\n"),
        # The usual tool says only that something doesn't fit.
        ("    let Ok(applied) = apply::apply(crates.as_slice(), &rewrites, limits) else {\n        return Err(\"the optimizer's functions don't fit the program\");\n    };\n",
         "    let applied = match apply::apply(crates.as_slice(), &rewrites, limits) {\n        Ok(applied) => applied,\n        Err(misfit) => {\n"
         "            if let apply::Misfit::Stale(id) = misfit {\n                eprintln!(\"it read {:?}, which isn't there\", id);\n            }\n"
         "            return Err(\"the optimizer's functions don't fit the program\");\n        }\n    };\n"),
    ])
    with open(f"{out}/source/main/main.rs", "a") as file:
        file.write("""
/// The crates, with only the functions whose ids the third argument's file has, if there is one.
fn only_listed(crates: IdVec<(), Unit>) -> IdVec<(), Unit> {
    let Some(path) = std::env::args().nth(3) else {
        return crates;
    };
    let listed: Vec<String> = std::fs::read_to_string(path.as_str()).unwrap().lines().map(String::from).collect();
    let mut cut = Vec::new();
    for unit in crates.as_slice() {
        let (mut functions, mut declarations) = (Vec::new(), Vec::new());
        for named in unit.functions() {
            if listed.contains(&format!("{}", named.id().to_bits())) {
                functions.push(Named::new(named.id(), named.name().clone(), named.item().clone()));
            }
        }
        for named in unit.declarations() {
            declarations.push(Named::new(named.id(), named.name().clone(), named.item().clone()));
        }
        cut.push(Unit::new(functions, declarations));
    }
    IdVec::from_vec(cut)
}

fn show_all(what: &str, crates: &[Unit]) {
    println!("==== {}", what);
    for (number, unit) in crates.iter().enumerate() {
        println!("== crate {}: {} functions, {} declarations", number, unit.functions().len(), unit.declarations().len());
        for named in unit.functions() {
            println!("@id {:?}\\n{}", named.id(), hooks::show::function(named.name().as_str(), &named.item().get()));
            hooks::terms("@@ given", &named.item().get());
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
            crates.append(f"hooks={out}/source/hooks/lib.rs,core,std,base,mir,encoding")
            crate = f"{name}={out}/source/optimize/lib.rt," + rest.split(",", 1)[1]
        elif "hooks" in rest.split(",")[1:]:
            sys.exit(f"{name} uses hooks too")
        crates.append(crate)
    subprocess.run([f"{build.home}/bin/rattle", "build", "--unproved", "--crate-name", "mir_optimize", "--output", f"{out}/traced", "--library-crates",
                    ",".join(build.library), "--threads", str(os.cpu_count()), *(f"{name}={build.home}/lib/{name}.rti" for name in build.library), *crates,
                    f"mir_optimize={out}/source/main/main.rs,core,std,hooks,{build.USES}"], check=True)


def optimize_alone(trace, given, out):
    """Optimizes a program that has only the functions that the kernel leads to. The optimizer also looks up functions that no call leads to, such as the other methods of an impl
    of which the kernel calls one, and `apply` refuses a program without them. It names the first that is missing, so they are added one by one. Gives all of them, and those added."""
    needed, read = trace.needed(), []
    while True:
        with open(f"{out}/needed.txt", "w") as file:
            file.write("\n".join(needed))
        with open(f"{out}/alone.txt", "w") as file:
            done = subprocess.run([f"{out}/traced", given, f"{out}/alone.mir", f"{out}/needed.txt"], stdout=file, stderr=subprocess.PIPE, text=True)
        if done.returncode == 0:
            return needed, read
        missing = re.search(r"^it read ItemId \{ hash: (\d+) \}, which isn't there$", done.stderr, re.M)
        if missing is None or missing[1] in needed or missing[1] not in trace.given:
            sys.exit(f"the kernel by itself: {done.stderr}")
        read.append(missing[1])
        needed = sorted([*needed, missing[1]])


def only(one, other, where):
    names = sorted({one.applied[id][0] for id in one.now} - {other.applied[id][0] for id in other.now})
    return f"; {where}: {', '.join(names)}" if names else ""


def main():
    options = [word for word in sys.argv[1:] if word.startswith("--")]
    words = [word for word in sys.argv[1:] if not word.startswith("--")]
    if len(words) != 3 or set(options) - {"--show", "--alone"}:
        sys.exit(__doc__)
    given, out = os.path.abspath(words[0]), os.path.abspath(words[1])
    build_traced(out)
    with open(f"{out}/trace.txt", "w") as file:
        subprocess.run([f"{out}/traced", given, f"{out}/out.mir"], check=True, stdout=file)
    os.replace(f"{out}/out.mir.applied", f"{out}/applied.mir")
    subprocess.run([os.environ.get("MIR_OPTIMIZE", f"{root}/build/mir-optimize"), given, f"{out}/usual.mir"], check=True)
    with open(f"{out}/out.mir", "rb") as one, open(f"{out}/usual.mir", "rb") as other:
        if one.read() != other.read():
            sys.exit("the traced tool gave another program than build/mir-optimize")
    print(f"wrote {out}/trace.txt; the same program as build/mir-optimize")
    trace = Trace(f"{out}/trace.txt", words[2])
    report(trace, words[2], "--show" in options)
    if "--alone" in options:
        needed, read = optimize_alone(trace, given, out)
        if read:
            print("the optimizer also read these, which the kernel doesn't lead to: " + ", ".join(trace.given[id][0] for id in read))
        alone = Trace(f"{out}/alone.txt", words[2])
        same = {id: trace.applied[id][1] for id in trace.now} == {id: alone.applied[id][1] for id in alone.now}
        print(f"by itself, in a program of {len(needed)} functions and not {len(trace.given)}, the kernel comes out " +
              ("the same" if same else f"otherwise: with {len(alone.now)} functions and not {len(trace.now)}" + only(alone, trace, "only there") + only(trace, alone, "only in the whole program")))


if __name__ == "__main__":
    main()
