#!/usr/bin/env python3
"""Runs refinement/src/Machine.antt, the proof's model of PTX, and tools/ptxsim.py on the same random PTX.

The proofs assume that a PTX instruction does what Machine.antt says. This makes random functions out of all the
instructions that Syntax.antt has, on random arguments and memory, runs each in the simulator, and writes down every
register, the result and the memory touched after each instruction. AnTT then has to get the same by the rules of
Machine.antt, for the function whose text (Text.antt) is what the simulator read. Both have to stop at the same
place too: at a `trap` or a misaligned load.

A test with the model broken in one way at a time shows that a difference is found.

usage: model.py OUT_DIR [--seed N] [--count N] [--no-mutants]        (half a minute)

It is agreement between two models that one project wrote. Neither is a GPU.
Needs scripts/setup.sh's environment.
"""
import argparse
import concurrent.futures
import os
import random
import re
import shutil
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.join(os.path.dirname(os.path.dirname(here)), "tools")]
import ptxsim
from run import edited, libraries, literal, project, root

# How each constructor of Syntax.antt is written, and its operands in the constructor's order: a register that it
# writes (R, 32 bits, or D, 64), one that it reads (r or d), one that holds an address (a), or a parameter by its width
# (p32, p64). Text.antt has the last word on the text.
INSTRUCTIONS = [
    ("ld_param b32", "ld.param.b32 {}, [p{}]", "R p32"),
    ("ld_param b64", "ld.param.b64 {}, [p{}]", "D p64"),
    ("ld_u32", "ld.u32 {}, [{}]", "R a"),
    ("cvt_u64_u32", "cvt.u64.u32 {}, {}", "D r"),
    ("mul_lo_u64", "mul.lo.u64 {}, {}, {}", "D d d"),
    ("mov_b64", "mov.b64 {}, {}", "D d"),
    ("st_param_b64", "st.param.b64 [retval], {}", "d"),
    ("ret", "ret", ""),
    ("trap", "trap", ""),
]

# Ways to be wrong, each of which has to be found.
MUTANTS = [
    ("a 32-bit register keeps fewer bits", "to (value % 2 ^ 32)", "to (value % 2 ^ 31)"),
    ("a 64-bit register keeps more bits", "to (value % 2 ^ 64)", "to (value % 2 ^ 65)"),
    ("a load takes the wrong end first", "    bytes address\n    + 256 * bytes (address + 1)", "    bytes (address + 1)\n    + 256 * bytes address"),
    ("a load touches two bytes", "(cpu.registers.now.rd address) 4))", "(cpu.registers.now.rd address) 2))"),
    ("a load may be aligned to two bytes", "rd address % 4 ≡ 0", "rd address % 2 ≡ 0"),
    ("a product takes one factor twice", "cpu.registers.now.rd left * cpu.registers.now.rd right", "cpu.registers.now.rd left * cpu.registers.now.rd left"),
    ("a conversion reads a 64-bit register", "put_rd to (cpu.registers.now.r from) cpu", "put_rd to (cpu.registers.now.rd from) cpu"),
    ("a move adds one", "put_rd to (cpu.registers.now.rd from) cpu", "put_rd to (cpu.registers.now.rd from + 1) cpu"),
    ("a result keeps 32 bits", "registers.now.retval = cpu.registers.now.rd from % 2 ^ 64", "registers.now.retval = cpu.registers.now.rd from % 2 ^ 32"),
    ("a return leaves zero", "returned = word }", "returned = 0 }"),
    ("a trap goes on", "IsSafe trap _ = ⊥", "IsSafe trap _ = Unit"),
]

UNWRITTEN = 1000  # what register 0 holds before it is written; register 1 holds one more
MEMORY = 256  # bytes


def number(rng, bits):
    """A number at an edge, near one, or anywhere."""
    top = 1 << bits
    near = rng.choice([0, 1 << 16, 1 << 31, 1 << 32, 1 << 63, top])
    return rng.choice([rng.randrange(top), rng.getrandbits(rng.randrange(1, bits + 1)), (near + rng.randrange(-3, 4)) % top])


class Sample:
    """A random function with its arguments and memory. A register is read only once it is written, since the simulator
    stops there and the model gives it an unknown value."""

    def __init__(self, rng, name):
        self.name = name
        self.at = rng.randrange(1, 1 << 40) * 4
        self.memory = bytes(rng.randrange(256) for _ in range(MEMORY))
        self.widths = [64] + [rng.choice([32, 64]) for _ in range(rng.randrange(1, 5))]
        self.arguments = [number(rng, width) for width in self.widths]
        # Addresses in the memory. One in ten of them may be misaligned.
        addresses = {0} | {i for i, width in enumerate(self.widths) if width == 64 and rng.random() < 0.3}
        for i in addresses:
            self.arguments[i] = self.at + rng.randrange(MEMORY // 4) * 4 + (rng.randrange(4) if rng.random() < 0.1 else 0)
        self.count = {"r": rng.randrange(3, 7), "d": rng.randrange(3, 8)}
        self.names, self.terms, self.lines = [], [], []
        written, holds_address = {"r": set(), "d": set()}, set()

        def add(row):
            constructor, text, kinds = row
            values, names, target, source = [], [], None, None
            for kind in kinds.split():
                if kind in "RD":
                    value = target = rng.randrange(self.count[kind.lower()])
                elif kind == "a":
                    good = sorted(holds_address)
                    value = rng.choice(good if good and rng.random() < 0.97 else sorted(written["d"]))
                elif kind[0] == "p":
                    fits = [i for i, width in enumerate(self.widths) if width == int(kind[1:])]
                    value = source = rng.choice([i for i in fits if i in addresses] * 4 + fits)
                else:
                    value = source = rng.choice(sorted(written[kind]))
                values.append(value)
                names.append({"r": "%r", "d": "%rd", "a": "%rd", "p": ""}[kind[0].lower()] + str(value))
            self.names.append(constructor)
            self.terms.append(" ".join([constructor, *map(str, values)]))
            self.lines.append(text.format(*names))
            if "D" in kinds:
                keeps = constructor == "ld_param b64" and source in addresses or constructor == "mov_b64" and source in holds_address
                (holds_address.add if keeps else holds_address.discard)(target)
            for kind in kinds.split():
                if kind in "RD":
                    written[kind.lower()].add(target)

        rows = {row[0]: row for row in INSTRUCTIONS}
        add(rows["ld_param b64"])
        for _ in range(rng.randrange(6, 20)):
            may = [row for row in INSTRUCTIONS if row[0] not in ("ret", "trap")
                   and (written["r"] or "r" not in row[2].split()) and (32 in self.widths or "p32" not in row[2])]
            add(rng.choice(may) if rng.random() < 0.99 else rows["trap"])
        if rng.random() < 0.9:
            add(rows["st_param_b64"])
        add(rows["ret"])

    def text(self):
        parameters = ", ".join(f".param .b{width} p{i}" for i, width in enumerate(self.widths))
        body = "".join(f"    {line};\n" for line in self.lines)
        return (f".func (.param .b64 retval) {self.name}({parameters})\n{{\n    .reg .b32 %r<{self.count['r']}>;\n"
                f"    .reg .b64 %rd<{self.count['d']}>;\n{body}}}\n")

    def simulated(self, machine):
        """What Samples.steps should give, by the simulator, and which instructions ran."""
        rows, ran, touched = [], [], []
        read = machine.memory.read

        def reading(address, size):
            touched.append((address, size))
            return read(address, size)

        def shown(pc, regs, params):
            row = [n for address, size in touched for n in (1, address, size)]
            touched.clear()
            row += [pc, int.from_bytes(params["retval"], "little")]
            for prefix, kind in (("%r", "r"), ("%rd", "d")):
                row += [regs.get(f"{prefix}{i}", UNWRITTEN + i) for i in range(self.count[kind])]
            return row

        def watch(pc, regs, params):
            if pc:
                rows.append(shown(pc, regs, params))
            ran.append(pc)

        machine.memory.write(self.at, self.memory)
        machine.memory.read, machine.watch = reading, watch
        try:
            result = machine.run(self.name, [n.to_bytes(width // 8, "little") for n, width in zip(self.arguments, self.widths)])
            rows.append([int.from_bytes(result, "little"), 77, 78])  # the caller's window, as Samples.caller has it
            stopped = False
        except ptxsim.Trap as trap:
            assert re.match("trap in|misaligned", str(trap)), trap
            rows.append([])
            stopped = True
        machine.memory.read, machine.watch = read, None
        return rows, [self.names[pc] for pc in ran], stopped

    def antt(self, rows):
        widths = ", ".join(f"b{width}" for width in self.widths)
        lists = ",\n    ".join("[ " + ", ".join(map(str, row)) + " ]" if row else "[]" for row in rows)
        return f"""
{self.name} : Function
{self.name} = record {{
  name = "{self.name}";
  result = b64;
  parameters = [ {widths} ];
  r_count = {self.count['r']};
  rd_count = {self.count['d']};
  body = [ {', '.join(self.terms)} ];
}}

{self.name}_is_written : function {self.name} ≡ {literal(self.text())}
unfolding {self.name}
{self.name}_is_written = refl

{self.name}_agrees : steps 100 {self.name}
      (start [ {', '.join(map(str, self.arguments))} ] {self.at} [ {', '.join(map(str, self.memory))} ])
    ≡ [ {lists} ]
unfolding {self.name}
{self.name}_agrees = refl
"""


def constructors():
    """The instructions that the model has."""
    with open(f"{root}/refinement/src/Syntax.antt") as file:
        block = file.read().split("pub data Instruction")[1].split("\n\n")[0]
    return {name for line in block.splitlines()[1:] for name in line.split(":")[0].split()}


def check(folder, mounts, cases, edits=()):
    """Checks the cases against refinement/src, with `edits` made to its Machine.antt."""
    model = f"{folder}/model"
    shutil.copytree(f"{root}/refinement/src", f"{model}/src")
    # The model alone, without the proofs.
    with open(f"{model}/src/Lib.antt", "w") as file:
        file.write("pub mod Syntax\npub mod Text\npub mod Machine\n")
    for name in os.listdir(f"{model}/src"):
        if name not in ("Lib.antt", "Syntax.antt", "Text.antt", "Machine.antt"):
            os.remove(f"{model}/src/{name}")
    for old, new in edits:
        with open(f"{model}/src/Machine.antt") as file:
            text = edited(file.read(), old, new)
        with open(f"{model}/src/Machine.antt", "w") as file:
            file.write(text)
    project(model, "RattlePtx", mounts)
    os.makedirs(f"{folder}/src")
    shutil.copy(f"{here}/Samples.antt", f"{folder}/src")
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("pub mod Samples\npub mod Cases\n")
    with open(f"{folder}/src/Cases.antt", "w") as file:
        file.write(cases)
    project(folder, "RattlePtxSamples", {**mounts, "RattlePtx": model})
    done = subprocess.run(["antt", "check", "--no-cache", f"{folder}/src"], capture_output=True, text=True)
    return done.returncode, done.stdout + done.stderr


def main():
    options = argparse.ArgumentParser()
    options.add_argument("out")
    options.add_argument("--seed", type=int, default=6)
    options.add_argument("--count", type=int, default=200)
    options.add_argument("--no-mutants", action="store_true")
    options = options.parse_args()
    out = os.path.abspath(options.out)
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    mounts = libraries(f"{out}/libraries")

    rng = random.Random(options.seed)
    samples = [Sample(rng, f"s{i}") for i in range(options.count)]
    with open(f"{out}/samples.ptx", "w") as file:
        file.write("".join(sample.text() for sample in samples))
    parsed = ptxsim.parse(f"{out}/samples.ptx")
    ran, stops, texts = {row[0]: 0 for row in INSTRUCTIONS}, 0, []
    for sample in samples:
        rows, executed, stopped = sample.simulated(ptxsim.Machine(*parsed))
        stops += stopped
        for name in executed:
            ran[name] += 1
        texts.append(sample.antt(rows))
    names = sorted({row[0].split()[0] for row in INSTRUCTIONS})
    cases = f"""-- Written by tests/refinement/model.py, from what tools/ptxsim.py did.

from RattlePtx.Syntax use Function, b32, b64, {', '.join(names)}
from RattlePtx.Text use function
from RattlePtxSamples.Samples use start, steps
from std.List use [], ◌∷◌
from std.Path use refl, ◌≡◌
"""

    bad = 0
    missing = constructors() ^ set(names)
    if missing:
        print(f"  WRONG: model.py and Syntax.antt differ in {', '.join(sorted(missing))}")
        bad += 1
    print("  instructions run: " + ", ".join(f"{name} {count}" for name, count in ran.items()))
    if min(ran.values()) < 5:
        print("  WRONG: some instruction ran fewer than 5 times")
        bad += 1
    if not 0.05 < stops / len(samples) < 0.5:
        print(f"  WRONG: {stops} of {len(samples)} functions stopped early")
        bad += 1

    jobs = [("the model", ())] + ([] if options.no_mutants else [(name, [(old, new)]) for name, old, new in MUTANTS])
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        running = [pool.submit(check, f"{out}/{re.sub('[^a-z0-9]+', '_', name)}", mounts, cases + "".join(texts[:60] if edits else texts), edits)
                   for name, edits in jobs]
    for (name, edits), job in zip(jobs, running):
        code, report = job.result()
        failed = set(re.findall(r"antt:\d+:\d+: \w+: in `(\w+)`", report))
        if not edits:
            summary = re.search(r"library `RattlePtxSamples`: .*?(\d+) declaration\(s\) admitted, (\d+) not", report)
            ok = code == 0 and summary is not None and summary[2] == "0" and "axiom" not in report
            said = f"{len(samples)} random functions, {sum(ran.values())} instructions, {stops} functions stop early: the simulator agrees"
        else:
            # A comparison has to fail, or the lemmas that tie the test `is_safe` to the model's IsSafe. A model that
            # doesn't check at all would say nothing.
            differ = {name for name in failed if name.endswith("_agrees")}
            ok = code == 1 and failed and failed <= differ | {"safe_if", "only_if_safe"}
            said = "found, " + (f"{len(differ)} of 60 functions differ" if differ else "its IsSafe isn't the test that agrees")
        bad += not ok
        print(f"  {name}: " + (said if ok else f"WRONG\n{report[:4000]}"), flush=True)
    print("the model of PTX: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
