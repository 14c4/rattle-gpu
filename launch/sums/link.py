#!/usr/bin/env python3
"""Has `antt-core` check both halves of launch/sums as one: what the compiler proves of the kernels, and what several launches of their PTX leave (M13).

usage: link.py BAZEL_BIN CHAIN_DIR ANTT_CORE OUT_DIR

  - BAZEL_BIN is bazel-bin of a copy of upstream whose library is proved from source, with `//gpu/sums` built from what check.py leaves in OUT/calls (README.md)
  - CHAIN_DIR is what launch/chain/check.py left, after launch/sums/check.py has run on it: the checked modules are in its cache
  - ANTT_CORE is upstream's small checker, built from source

It writes a term with no premise about the kernels, and gives antt-core that and the modules that it reaches. `Final.sum`, which is about the launches, and `Final.launch_sum`,
which is about launcher/sum_launch.c if it keeps `Promises`, have to be accepted with no axioms. Two wrong terms have to be
refused.
"""
import os
import re
import shutil
import subprocess
import sys

TARGET = '("RattleSpecs.ThisTarget.targeting" "RattleLanguage.Target.x86_64")'
LIBRARY = ("core", "os", "access", "heap", "global", "alloc", "std")
CLAIMS = ("Final.sum", "Final.launch_sum")
KERNELS = {"sum_bytes": ("Kernel", "Call"), "sum_words": ("Words", "CallWords")}
AXIOMS = "Prim.Axiom.lem,Prim.Axiom.ac"  # Upstream's logic declares these two, so antt-core has to let them be there.


def term(kernels, hidden):
    """`hidden` has the arguments that each theorem of the compiler's takes before anything of ours: what the library keeps to itself of its types. It holds for all such, and gets the
    library's own. Each half has a copy of `Slice`, so `IsProved` and `Suits` are two records with the same fields. They are taken apart and put together again."""
    suits = "(record {few = suits.few; index = suits.index; small = suits.small; asked = suits.asked})"
    text = ""
    for name, (module, call) in kernels.items():
        kernel = "sum_words" if call == "CallWords" else "sum_bytes"
        its = "".join(" " + one for one in hidden[kernel])
        text += f'"Final.goal_{name}" : "Rattle-sums-crate-proofs.{call}.KernelIsProved" {{0}}\n\n"Final.goal_{name}" = λ R S. "Rattle-sums-crate-theorems.{kernel}" {{0}} {TARGET}{its} R S\n\n'
        claim = lambda field: f'λ xs i v suits below trace run. ("Rattle-sums-crate-proofs.{call}.has_its_contract" {{0}} "Final.goal_{name}").{field} xs i v {suits} below trace run'
        text += f'"Final.{name}" : "Sums.{module}.IsProved"\n\n"Final.{name}" = record {{gives = {claim("gives")}; never_faults = {claim("never_faults")}}}\n\n'
    return text + '"Final.sum" : "Sums.Sum.LeavesTheSum"\n\n"Final.sum" = "Sums.Sum.leaves_the_sum" "Final.sum_bytes" "Final.sum_words"\n\n' \
        '"Final.launch_sum" : "Sums.Promised.GivesTheSum"\n\n"Final.launch_sum" = "Sums.Promised.gives_the_sum" "Final.sum_bytes" "Final.sum_words"\n'


def taken(statement):
    """What a statement takes of what the library hides, in its order"""
    return re.findall(r'→ (?:\([^\s()]+ : )?"([^"]*)-Hidden" \{𝓁\} this_target(?: [^\s()→]+)*\)?(?= →)', statement)


def value_of(one, where):
    """The name of the library's own value for that, in the module that defines it for others"""
    short = re.sub(r"^.*[.]piece'[0-9_]*[.]", "", one)
    crate = one.split("-contracts-")[0]
    for kind in ("private", "theorems"):
        found = [f"{module}.{short}" for module, (path, _) in where.items() if module.startswith(f"{crate}-crate-{kind}") and f"{module}.{short}".encode() in read(path)]
        if found:
            break
    assert len(found) == 1, (one, found)
    return found[0]


def applied(one, where, statements):
    """That value, for this target. One of a crate that rests on others takes in turn what those hide."""
    name = value_of(one, where)
    return f'("{name}" {{0}} {TARGET}{"".join(" " + applied(other, where, statements) for other in taken(statements[name]))})'


def read(path, kept={}):
    if path not in kept:
        with open(path, "rb") as file:
            kept[path] = file.read()
    return kept[path]


def modules(bin, cache):
    """Each checked module's file, its content's hash and what it imports. Where two folders have one module, it has to be the same."""
    logic = f"{bin}/bazel/checked_linux_logic"
    folders = [f"{bin}/library/{crate}/{crate}.{step}.cache" for crate in LIBRARY for step in ("contracts", "theorem")] + [
        f"{bin}/gpu/sums/sums.{step}.cache" for step in ("contracts", "theorem")] + [cache]
    where, imports, clash = {}, {}, []
    for folder in folders:
        for place, _, files in os.walk(folder):
            for file in files:
                if not file.endswith(".oantt"):
                    continue
                with open(f"{place}/{file}", "rb") as opened:
                    data = opened.read()
                head = data[:data.find(b"--@ interface")]
                name = re.search(rb"--@ module (.*)\n", head)
                content = re.search(rb"--@ content (.*)\n", head)
                if name is None or content is None:
                    continue
                name = name[1].decode()
                if folder == cache and os.path.exists(f"{logic}/{file}"):
                    with open(f"{logic}/{file}", "rb") as opened:
                        if re.search(rb"--@ content (.*)\n", opened.read(1 << 16))[1] != content[1]:
                            clash.append(name)
                    continue
                if name in where:
                    if where[name][1] != content[1]:
                        clash.append(name)
                    continue
                where[name] = (f"{place}/{file}", content[1])
                imports[name] = [one.decode().split(" ")[0] for one in re.findall(rb"--@ (?:import|saw) (.*)\n", head)]
    return logic, where, imports, clash


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    bin, chain, core, out = (os.path.abspath(path) for path in sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    logic, where, imports, clash = modules(bin, f"{chain}/cache")
    def reach(folder, names):
        """The checked modules that these names need, in a folder"""
        os.makedirs(f"{out}/{folder}")
        todo, seen = {name.rsplit(".", k)[0] for name in names for k in (1, 2, 3)} & set(where), set()
        while todo:
            name = todo.pop()
            if name not in seen:
                seen.add(name)
                todo |= {one for one in imports[name] if one in where}
                os.symlink(os.path.realpath(where[name][0]), f"{out}/{folder}/{os.path.basename(where[name][0])}")
        return seen

    def check(folder, text, *shown):
        path = f"{out}/{folder}.core.antt"
        with open(path, "w") as file:
            file.write(text)
        done = subprocess.run([core, "--kernel", "new", "-j", "4", "--step-limit", "400000000000", "--memory-limit", "10GiB", "--arena-nodes", "2000000000", "--allow-native-ext", "nat,char,string",
                               "--allow-axioms", AXIOMS, *(word for name in shown for word in ("--show", name)), logic, need, path], capture_output=True, text=True)
        with open(f"{out}/{folder}.log", "w") as file:
            file.write(done.stdout + done.stderr)
        return done.returncode, done.stdout + done.stderr

    def statements_of(folder, names):
        nonlocal need
        reach(folder, names)
        need = f"{out}/{folder}"
        code, report = check(f"{folder}_shown", '"Final.nothing" : "Prim.Native.Nat.ℕ"\n\n"Final.nothing" = \\nat 0\n', *names)
        found = {line[1:line.index('"', 1)]: line for line in report.splitlines() if line.startswith('"') and '" {𝓁} : ' in line}
        assert code == 0 and set(names) <= set(found), report[-3000:]
        return found

    # First what the compiler's theorems take, and what the library's values for that take in turn, as antt-core prints it
    need = ""
    theorems = {name: f"Rattle-sums-crate-theorems.{name}" for name in KERNELS}
    shown = statements_of("theorems", list(theorems.values()))
    takes = {name: taken(shown[theorem]) for name, theorem in theorems.items()}
    statements = statements_of("values", sorted({value_of(one, where) for each in takes.values() for one in each}))
    hidden = {name: [applied(one, where, statements) for one in each] for name, each in takes.items()}
    print(f"  the compiler's theorems take {len(hidden['sum_bytes'])} and {len(hidden['sum_words'])} things that the library hides", flush=True)
    terms = {"right": term(KERNELS, hidden), "the_other_kernel": term({"sum_bytes": ("Kernel", "CallWords"), "sum_words": ("Words", "Call")}, hidden),
             "one_kernel_only": term(KERNELS, hidden).replace('"Final.sum_bytes" "Final.sum_words"\n', '"Final.sum_words" "Final.sum_words"\n')}
    seen = reach("need", {name for text in terms.values() for name in re.findall(r'"([^"]+)"', text)})
    need = f"{out}/need"
    # The installed library has statements alone, so the second half was checked beside other files of those modules. antt-core gets the ones from source, and checks all that rests on them.
    print(f"  {len(seen)} modules reached, beside the logic's; {len(set(clash) & seen)} are the library's from source", flush=True)
    fine = True
    for name, text in terms.items():
        code, report = check(name, text, *(CLAIMS if name == "right" else []))
        if name == "right":
            axioms = dict(re.findall(r'^"(Final\.\w+)" : .*\n-- it rests on .*; axioms: (.*)$', report, re.M))
            right = code == 0 and axioms == dict.fromkeys(CLAIMS, "none")
            what = "the launches leave the sum, and so does `launch_sum` if it keeps its promise, with no premise about the kernels and no axioms"
        else:
            right = code == 1 and '"Final.' in report
            what = f"refused, {name.replace('_', ' ')}"
        fine = fine and right
        print(f"  {what}: " + ("ok" if right else f"WRONG (exit {code})\n" + "\n".join(line[:600] for line in report.splitlines()[-25:])), flush=True)
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
