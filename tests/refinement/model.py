#!/usr/bin/env python3
"""Runs refinement/src/Machine.antt, the proof's model of PTX, and tools/ptxsim.py on the same random PTX.

The proofs assume that a PTX instruction does what Machine.antt says. This makes random functions out of all the
instructions that Syntax.antt has, on random arguments and memory, runs each in the simulator, and writes down every
register, the result and the memory touched after each instruction. AnTT then has to get the same by the rules of
Machine.antt, for the function whose text (Text.antt) is what the simulator read. Both have to stop at the same
place too: at a `trap` or a misaligned load.

A test with the model broken in one way at a time shows that a difference is found.

usage: model.py OUT_DIR [--seed N] [--count N] [--no-mutants]        (10 s)

It is agreement between two models that one project wrote. Neither is a GPU.
Needs scripts/setup.sh's environment.
"""
import argparse
import concurrent.futures
import os
import random
import re
import shutil
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.join(os.path.dirname(os.path.dirname(here)), "tools")]
import ptxsim
from run import antt, edited, libraries, literal, project, root
from terms import INSTRUCTIONS, function_text

# Ways to be wrong, each of which has to be found.
MUTANTS = [
    ("a 32-bit register keeps fewer bits", "set window.r to (value % 2 ^ 32)", "set window.r to (value % 2 ^ 31)"),
    ("a 64-bit register keeps more bits", "set window.rd to (value % 2 ^ 64)", "set window.rd to (value % 2 ^ 65)"),
    ("a load takes the wrong end first", "bytes address + 256 * number_at size bytes (address + 1)", "bytes (address + 1) + 256 * number_at size bytes address"),
    ("a load skips its offset", "(get b64 from window + offset) % 2 ^ 64", "(get b64 from window + 0 * offset) % 2 ^ 64"),
    ("a 64-bit load takes four bytes", "bytes_in b64 = 8", "bytes_in b64 = 4"),
    ("a load may be misaligned", "address_in address offset cpu.registers.now % bytes_in w ≡ 0", "address_in address offset cpu.registers.now % 1 ≡ 0"),
    ("a sum is off by one", "apply add_u64 a b = a + b", "apply add_u64 a b = a + b + 1"),
    ("a product takes one factor twice", "apply mul_lo_u64 a b = a * b", "apply mul_lo_u64 a b = a * a"),
    ("a quotient is upside down", "apply div_u64 a b = a / b", "apply div_u64 a b = b / a"),
    ("a remainder is a quotient", "apply rem_u32 a b = a % b", "apply rem_u32 a b = a / b"),
    ("a shift takes its amount modulo 32", "apply shr_u32 a b = a / 2 ^ min b 32", "apply shr_u32 a b = a / 2 ^ (b % 32)"),
    ("`and` is `xor`", "apply and_b32 a b = bit_and a b", "apply and_b32 a b = bit_xor a b"),
    ("`xor` is `and`", "apply xor_b32 a b = bit_xor a b", "apply xor_b32 a b = bit_and a b"),
    ("a division by zero is defined", "IsDefined div_u64 right = 0 < right", "IsDefined div_u64 right = Unit"),
    ("a conversion reads a 64-bit register", "into b64 to (get b32 from cpu.registers.now) cpu", "into b64 to (get b64 from cpu.registers.now) cpu"),
    ("a move adds one", "into w to (get w from cpu.registers.now) cpu", "into w to (get w from cpu.registers.now + 1) cpu"),
    ("a constant is off by one", "effect (mov_constant w to number) cpu = into w to number cpu", "effect (mov_constant w to number) cpu = into w to (number + 1) cpu"),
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
        self.at = rng.randrange(1, 1 << 40) * 8
        self.memory = bytes(rng.randrange(256) for _ in range(MEMORY))
        self.widths = [64] + [rng.choice([32, 64]) for _ in range(rng.randrange(1, 5))]
        self.result = rng.choice([32, 64])
        self.arguments = [number(rng, width) for width in self.widths]
        # Addresses in the memory. One in ten of them may be misaligned.
        addresses = {0} | {i for i, width in enumerate(self.widths) if width == 64 and rng.random() < 0.3}
        for i in addresses:
            self.arguments[i] = self.at + rng.randrange(MEMORY // 8) * 8 + (rng.randrange(8) if rng.random() < 0.1 else 0)
        self.count = {"r": rng.randrange(3, 7), "d": rng.randrange(3, 8)}
        self.names, self.terms = [], []
        written, holds_address = {"r": set(), "d": set()}, set()

        def add(name):
            kinds = INSTRUCTIONS[name][1].split()
            values, target, source = [], None, None
            for kind in kinds:
                if kind in "RD":
                    value = target = rng.randrange(self.count[kind.lower()])
                elif kind == "a":
                    good = sorted(holds_address)
                    value = rng.choice(good if good and rng.random() < 0.97 else sorted(written["d"]))
                elif kind == "o":
                    value = 8 * rng.randrange(8) if rng.random() < 0.95 else rng.choice([4, 12, rng.randrange(1 << 30)])
                elif kind[0] == "p":
                    fits = [i for i, width in enumerate(self.widths) if width == int(kind[1:])]
                    value = source = rng.choice([i for i in fits if i in addresses] * 4 + fits)
                elif kind[0] == "c":
                    value = number(rng, int(kind[1:]))
                else:
                    value = source = rng.choice(sorted(written[kind]))
                values.append(value)
            self.names.append(name)
            self.terms.append(" ".join([name, *map(str, values)]))
            if "D" in kinds:
                keeps = name == "ld_param b64" and source in addresses or name == "mov b64" and source in holds_address
                (holds_address.add if keeps else holds_address.discard)(target)
            for kind in kinds:
                if kind in "RD":
                    written[kind.lower()].add(target)

        add("ld_param b64")
        for _ in range(rng.randrange(8, 24)):
            may = [name for name, (_, kinds) in INSTRUCTIONS.items() if name not in ("ret", "trap")
                   and (written["r"] or "r" not in kinds.split()) and (32 in self.widths or "p32" not in kinds)
                   and name != f"st_param b{96 - self.result}"]
            add(rng.choice(may) if rng.random() < 0.99 else "trap")
        if written["r"] or self.result == 64:
            add(f"st_param b{self.result}")
        add("ret")

    def text(self):
        return function_text(self.name, self.result, self.widths, self.count["r"], self.count["d"], self.terms)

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
            assert re.match("trap in|misaligned|integer division by zero", str(trap)), trap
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
  result = b{self.result};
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
    """The instructions and operations that the model has."""
    with open(f"{root}/refinement/src/Syntax.antt") as file:
        text = file.read()
    blocks = [text.split(f"pub data {name}")[1].split("\n\n")[0] for name in ("Instruction", "Operation")]
    return {name for block in blocks for line in block.splitlines()[1:] for name in line.split(":")[0].split()}


def check(folder, mounts, cache, cases, edits=()):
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
    return antt(f"{folder}/src", cache)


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
    ran, stops, texts = {name: 0 for name in INSTRUCTIONS}, 0, []
    for sample in samples:
        rows, executed, stopped = sample.simulated(ptxsim.Machine(*parsed))
        stops += stopped
        for name in executed:
            ran[name] += 1
        texts.append(sample.antt(rows))
    names = sorted({word for name in INSTRUCTIONS for word in name.split() if word not in ("b32", "b64")})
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
    if not 0.05 < stops / len(samples) < 0.65:
        print(f"  WRONG: {stops} of {len(samples)} functions stopped early")
        bad += 1

    jobs = [("the model", ())] + ([] if options.no_mutants else [(name, [(old, new)]) for name, old, new in MUTANTS])
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        # The first one alone, since it fills the cache, which is empty at first, with the libraries.
        running = []
        for name, edits in jobs:
            some = cases + "".join(texts[:60] if edits else texts)
            running.append(pool.submit(check, f"{out}/{re.sub('[^a-z0-9]+', '_', name)}", mounts, f"{out}/cache", some, edits))
            if not edits:
                running[0].result()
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
            ok = code == 1 and failed and failed <= differ | {"safe_if", "only_if_safe", "defined_if", "only_if_defined"}
            said = "found, " + (f"{len(differ)} of 60 functions differ" if differ else "its IsSafe isn't the test that agrees")
        bad += not ok
        print(f"  {name}: " + (said if ok else f"WRONG\n{report[:4000]}"), flush=True)
    print("the model of PTX: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
