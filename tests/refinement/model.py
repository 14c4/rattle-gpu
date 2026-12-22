#!/usr/bin/env python3
"""Runs refinement/src/Machine.antt, the proof's model of PTX, and tools/ptxsim.py on the same random PTX.

The proofs assume that a PTX instruction does what Machine.antt says. This makes random functions out of all the
instructions that Syntax.antt has, on random arguments and memory, runs each in the simulator, and writes down every
register and the memory touched after each instruction, and the result. Up to three functions call each other, with numbers and
structs as arguments and results. AnTT then has to get the same by the rules of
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
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [here, os.path.join(os.path.dirname(os.path.dirname(here)), "tools")]
import ptxsim
from run import antt, edited, libraries, literal, project, root
from terms import INSTRUCTIONS, function_text, joined, split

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
    ("a comparison is upside down", "apply eq_u64 a b = cond (eqb a b) 1 0", "apply eq_u64 a b = cond (eqb a b) 0 1"),
    ("a choice reads another predicate", "into b32 to (get pred from cpu.registers.now) cpu", "into b32 to (get pred (suc from) cpu.registers.now) cpu"),
    ("a division by zero is defined", "IsDefined div_u64 right = 0 < right", "IsDefined div_u64 right = Unit"),
    ("a conversion reads a 64-bit register", "into b64 to (get b32 from cpu.registers.now) cpu", "into b64 to (get b64 from cpu.registers.now) cpu"),
    ("a move adds one", "into w to (get w from cpu.registers.now) cpu", "into w to (get w from cpu.registers.now + 1) cpu"),
    ("a constant is off by one", "effect (mov_constant w to number) cpu = into w to number cpu", "effect (mov_constant w to number) cpu = into w to (number + 1) cpu"),
    ("a callee starts late", "  own = own;\n  pc = 0;", "  own = own;\n  pc = 1;"),
    ("a callee gets the next argument", "parameters = λ n. (caller.passing.arguments n).cells", "parameters = λ n. (caller.passing.arguments (suc n)).cells"),
    ("a callee has its caller's registers", "entered own unknown caller = record unknown {", "entered own unknown caller = record caller {"),
    ("a call goes to the function before", "λ n. some (suc n))", "λ n. some n)"),
    ("a caller goes on in its callee's registers", "returned_to (caller ∷ rest) result _ = record { now = given_back caller result; callers = rest }",
     "returned_to (caller ∷ rest) result it =\n    record { now = record (given_back caller result) { rd = it.now.rd }; callers = rest }"),
    ("an answer is lost", "record caller { passing.answered.cells = result }", "record caller { passing.answered.cells = nothing }"),
    ("a sum with a constant skips it", "into b64 to (get b64 from cpu.registers.now + number) cpu", "into b64 to (get b64 from cpu.registers.now + 0 * number) cpu"),
    ("a store drops what is beside it", "leb (offset + bytes_in width) at || leb (at + bytes_in other) offset", "leb (offset + bytes_in width) at"),
    ("a stored number is off by one", "cond (eqb at offset) (some (width, number))", "cond (eqb at offset) (some (width, number + 1))"),
    ("a call takes any number of arguments", "count ≡ length callee.parameters", "count ≡ count"),
    ("a trap goes on", "IsSafe _ _ trap _ = ⊥", "IsSafe _ _ trap _ = Unit"),
]

UNWRITTEN = 1000  # what register 0 holds before it is written; register 1 holds one more
MEMORY = 256  # bytes


def number(rng, bits):
    """A number at an edge, near one, or anywhere."""
    top = 1 << bits
    near = rng.choice([0, 1 << 16, 1 << 31, 1 << 32, 1 << 63, top])
    return rng.choice([rng.randrange(top), rng.getrandbits(rng.randrange(1, bits + 1)), (near + rng.randrange(-3, 4)) % top])


class Function:
    """A random function that may call those after it. It reads a register, or a part of a parameter, only once it is
    written: there the simulator stops, and the model says nothing."""

    def __init__(self, rng, name, callees):
        self.name = name
        self.kinds = ["word b64"] + [self.kind(rng) for _ in range(rng.randrange(1, 4))]
        self.result = self.kind(rng)
        self.leaves = [self.parts(kind) for kind in self.kinds]
        self.count = {"b": rng.randrange(1, 3), "r": rng.randrange(3, 6), "d": rng.randrange(3, 6)}
        self.rng, self.terms = rng, []
        self.written, self.holds_address = {"b": set(), "r": set(), "d": set()}, set()
        self.load("d", "(parameter 0) whole", True)
        may = [key for key in INSTRUCTIONS if key.split()[0] in ("ld", "cvt_u64_u32", "mov", "mov_constant", "binary", "add_constant", "selp_1_0")]
        for _ in range(rng.randrange(6, 16)):
            pick = rng.random()
            if pick < 0.01:
                self.terms.append("trap")
            elif pick < 0.25:
                index = rng.randrange(len(self.kinds))
                width, spot = rng.choice(self.leaves[index])
                self.load({32: "r", 64: "d"}[width], f"(parameter {index}) {spot}", index == 0)
            elif pick < 0.35 and self.written["b"]:
                self.add("selp_1_0 # #")
            elif pick < 0.5 and callees:
                self.call(rng.choice(callees))
            else:
                able = [key for key in may if all(self.written["d" if kind == "a" else kind] for kind in INSTRUCTIONS[key][1].split() if kind in "abrd")]
                self.add(rng.choice(able))
        for width, spot in self.parts(self.result):
            self.store(width, f"retval {spot}")
        self.terms.append("ret")

    @staticmethod
    def kind(rng):
        """A number, or a struct of some."""
        if rng.random() < 0.5:
            return rng.choice(["word b32", "word b64"])
        return f"block 8 {rng.choice([8, 16, 24])}"

    def parts(self, kind):
        """The numbers in it, each with its width: by eight bytes, one or two."""
        first, *rest = kind.split()
        if first == "word":
            return [(int(rest[0][1:]), "whole")]
        found, at = [], 0
        wide = int(rest[1]) % 16 == 8  # the same for everyone who sees this kind
        while at < int(rest[1]):
            found += [(64, f"(field {at})")] if wide else [(32, f"(field {at})"), (32, f"(field {at + 4})")]
            at, wide = at + 8, not wide
        return found

    def target(self, kind, is_address=False):
        to = self.rng.randrange(self.count[kind])
        self.written[kind].add(to)
        if kind == "d":
            (self.holds_address.add if is_address else self.holds_address.discard)(to)
        return to

    def load(self, kind, where, is_address=False):
        self.terms.append(f"ld_param b{32 if kind == 'r' else 64} {self.target(kind, is_address)} {where}")

    def store(self, width, where, is_address=False):
        kind = {32: "r", 64: "d"}[width]
        if not self.written[kind]:
            self.add(f"mov_constant b{width} # #")
        if is_address and not self.holds_address:
            self.load("d", "(parameter 0) whole", True)
        held = self.holds_address if is_address else self.written[kind]
        self.terms.append(f"st_param b{width} {self.rng.choice(sorted(held))} {where}")

    def call(self, callee):
        self.terms.append("begin_call")
        for i, kind in enumerate(callee.kinds):
            self.terms.append(f"declare_argument {i} ({kind})")
            parts = self.parts(kind)
            self.rng.shuffle(parts)
            for width, spot in parts:
                self.store(width, f"(argument {i}) {spot}", i == 0)
        self.terms.append(f"declare_answer ({callee.result})")
        count = len(callee.kinds)
        if self.rng.random() < 0.03:  # ptxas would refuse it, and the model stops
            count += 1
        self.terms.append(f'call "{callee.name}" {count}')
        for width, spot in self.parts(callee.result):
            if self.rng.random() < 0.9:
                self.load({32: "r", 64: "d"}[width], f"answer {spot}")
        self.terms.append("end_call")

    def add(self, key):
        rng, values, target = self.rng, [], None
        kinds = INSTRUCTIONS[key][1].split()
        for kind in kinds:
            if kind in "BRD":
                values.append(None)
            elif kind == "a":
                good = sorted(self.holds_address)
                values.append(rng.choice(good if good and rng.random() < 0.97 else sorted(self.written["d"])))
            elif kind == "o":
                values.append(8 * rng.randrange(8) if rng.random() < 0.95 else rng.choice([4, 12, rng.randrange(1 << 30)]))
            elif kind[0] == "c":
                values.append(number(rng, int(kind[1:])))
            else:
                values.append(rng.choice(sorted(self.written[kind])))
        if key == "binary eq_u64 # # #" and rng.random() < 0.5:
            values[2] = values[1]
        keeps = key == "mov b64 # #" and values[1] in self.holds_address
        for at, kind in enumerate(kinds):
            if kind in "BRD":
                values[at] = self.target(kind.lower(), keeps)
        self.terms.append(joined(key, values))

    def text(self):
        return function_text(self.name, self.result, self.kinds, self.count["b"], self.count["r"], self.count["d"], self.terms)

    def antt(self):
        return f"""record {{
    name = "{self.name}";
    result = {self.result};
    parameters = [ {', '.join(self.kinds)} ];
    p_count = {self.count['b']};
    r_count = {self.count['r']};
    rd_count = {self.count['d']};
    body = [ {', '.join(self.terms)} ];
  }}"""


class Sample:
    """A random file of one to three functions, with arguments and memory for the first."""

    def __init__(self, rng, name):
        self.name = name
        self.functions = []
        for i in reversed(range(rng.randrange(1, 4))):
            self.functions.insert(0, Function(rng, f"{name}_{i}", self.functions))
        self.at = rng.randrange(1, 1 << 40) * 8
        self.memory = bytes(rng.randrange(256) for _ in range(MEMORY))
        # Each argument as its numbers, with their widths and offsets. The first is an address in the memory, and one in
        # ten of those may be misaligned.
        self.arguments = []
        for i, parts in enumerate(self.functions[0].leaves):
            given = []
            for width, spot in parts:
                at = int(spot.split()[1].rstrip(")")) if "field" in spot else 0
                value = number(rng, width) if i else self.at + rng.randrange(MEMORY // 8) * 8 + (rng.randrange(8) if rng.random() < 0.1 else 0)
                given.append((at, width, value))
            self.arguments.append(given)

    def text(self):
        return "".join(function.text() for function in self.functions)

    def simulated(self, machine):
        """What Samples.steps should give, by the simulator, and which instructions ran."""
        rows, ran, touched, stack = [], [], [], []
        read, run = machine.memory.read, machine.run
        own = {function.name: (i, function) for i, function in enumerate(self.functions)}

        def reading(address, size):
            touched.append((address, size))
            return read(address, size)

        def running(name, arguments):
            stack.append(name)
            result = run(name, arguments)
            stack.pop()
            return result

        def watch(pc, regs, params):
            # Before an instruction, so after the last one. That is a call before a function's first.
            index, function = own[stack[-1]]
            if ran:
                row = [n for address, size in touched for n in (1, address, size)]
                touched.clear()
                row += [index, pc]
                for prefix, kind in (("%r", "r"), ("%rd", "d"), ("%p", "b")):
                    row += [regs.get(f"{prefix}{i}", UNWRITTEN + i) for i in range(function.count[kind])]
                rows.append(row)
            ran.append(split(function.terms[pc])[0])
            called = re.fullmatch(r'call "(\w+)" (\d+)', function.terms[pc])
            if called and int(called[2]) != len(own[called[1]][1].kinds):
                raise ptxsim.Trap("a call with the wrong number of arguments")

        given = [b"".join(value.to_bytes(width // 8, "little") for _, width, value in parts) for parts in self.arguments]
        machine.memory.write(self.at, self.memory)
        machine.memory.read, machine.watch, machine.run = reading, watch, running
        try:
            result = machine.run(self.functions[0].name, given)
            # The caller's window, as Samples.caller has it, and what it was given.
            rows.append([99, 77] + [int.from_bytes(result[at:at + width // 8], "little") for at, width in self.asked()])
            stopped = False
        except ptxsim.Trap as trap:
            assert re.match("trap in|misaligned|integer division by zero|a call with", str(trap)), trap
            rows.append([])
            stopped = True
        machine.memory.read, machine.watch, machine.run = read, None, run
        return rows, ran, stopped

    def asked(self):
        first = self.functions[0]
        return [(int(spot.split()[1].rstrip(")")) if "field" in spot else 0, width) for width, spot in first.parts(first.result)]

    def antt(self, rows):
        lists = ",\n    ".join("[ " + ", ".join(map(str, row)) + " ]" if row else "[]" for row in rows)
        given = ", ".join("[ " + ", ".join(f"({at}, b{width}, {value})" for at, width, value in parts) + " ]" for parts in self.arguments)
        between = ",\n  ".join(function.antt() for function in self.functions)
        return f"""
{self.name} : File
{self.name} = [
  {between}
]

{self.name}_is_written : texts {self.name} ≡ {literal(self.text())}
unfolding {self.name}
{self.name}_is_written = refl

{self.name}_agrees : steps 2000 [ {', '.join(str(at) for at, _ in self.asked())} ] {self.name}
      (start [ {given} ] {self.at} [ {', '.join(map(str, self.memory))} ])
    ≡ [ {lists} ]
unfolding {self.name}
{self.name}_agrees = refl
"""


def constructors():
    """The instructions and operations that the model has."""
    with open(f"{root}/refinement/src/Syntax.antt") as file:
        text = file.read()
    blocks = [text.split(f"pub data {name}")[1].split("\n\n")[0] for name in ("Instruction", "Operation", "Kind", "Incoming", "Outgoing", "Spot")]
    return {name for block in blocks for line in block.splitlines()[1:] for name in line.split("--")[0].split(":")[0].split()}


def check(folder, mounts, cache, cases, edits=()):
    """Checks the cases against refinement/src, with `edits` made to its Abi.antt or Machine.antt."""
    model = f"{folder}/model"
    shutil.copytree(f"{root}/refinement/src", f"{model}/src")
    # The model alone, without the proofs.
    with open(f"{model}/src/Lib.antt", "w") as file:
        file.write("pub mod Syntax\npub mod Text\npub mod Abi\npub mod Machine\n")
    for name in os.listdir(f"{model}/src"):
        if name not in ("Lib.antt", "Syntax.antt", "Text.antt", "Abi.antt", "Machine.antt"):
            os.remove(f"{model}/src/{name}")
    for old, new in edits:
        texts = {name: open(f"{model}/src/{name}.antt").read() for name in ("Abi", "Machine")}
        (name,) = [name for name, text in texts.items() if old in text]
        with open(f"{model}/src/{name}.antt", "w") as file:
            file.write(edited(texts[name], old, new))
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
    ran, stops, texts = {"call": 0, **{name: 0 for name in INSTRUCTIONS}}, 0, []
    for sample in samples:
        rows, executed, stopped = sample.simulated(ptxsim.Machine(*parsed))
        stops += stopped
        for name in executed:
            ran["call" if name.startswith("call ") else name] += 1
        texts.append(sample.antt(rows))
    names = sorted({"call"} | {word for name in INSTRUCTIONS for word in re.findall(r"[a-z_]\w*", name) if word not in ("b32", "b64")})
    cases = f"""-- Written by tests/refinement/model.py, from what tools/ptxsim.py did.

from Prim.Native.String use String, ◌++◌
from RattlePtx.Machine use File
from RattlePtx.Syntax use b32, b64, {', '.join(names)}
from RattlePtx.Text use function
from RattlePtxSamples.Samples use start, steps
from std.List use [], ◌∷◌
from std.Path use refl, ◌≡◌

abbrev texts : File → String
texts [] = ""
texts (first ∷ rest) = function first ++ texts rest
"""

    bad = 0
    missing = constructors() ^ set(names)
    if missing:
        print(f"  WRONG: model.py and Syntax.antt differ in {', '.join(sorted(missing))}")
        bad += 1
    print("  instructions run, by their terms: " + ", ".join(f"{name}: {count}" for name, count in ran.items()))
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
            some = cases + "".join(texts[:50] if edits else texts)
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
            said = "found, " + (f"{len(differ)} of 50 functions differ" if differ else "its IsSafe isn't the test that agrees")
        bad += not ok
        print(f"  {name}: " + (said if ok else f"WRONG\n{report[:4000]}"), flush=True)
    print("the model of PTX: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
