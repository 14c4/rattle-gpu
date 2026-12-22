#!/usr/bin/env python3
"""Runs refinement/src/Machine.antt, the proof's model of PTX, and tools/ptxsim.py on the same random PTX.

The proofs assume that a PTX instruction does what Machine.antt says. This makes random functions out of all the
instructions that Syntax.antt has, on random arguments and memory, runs each in the simulator, and writes down every
register and the memory touched after each instruction, and the result. Up to three functions call each other, with numbers and
structs as arguments and results. Where an operation of floats gives a NaN, a random one takes its place. AnTT then has to get the same by the rules of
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
    ("a float register keeps fewer bits", "set window.fd to (value % 2 ^ 64)", "set window.fd to (value % 2 ^ 63)"),
    ("a float sum is a difference", "calculate add_f64 = Arithmetic.add binary64", "calculate add_f64 = Arithmetic.sub binary64"),
    ("a float difference is a sum", "calculate sub_f64 = Arithmetic.sub binary64", "calculate sub_f64 = Arithmetic.add binary64"),
    ("a float product has a single's digits", "calculate mul_f64 = Arithmetic.mul binary64", "calculate mul_f64 = Arithmetic.mul RattleIeee.Float.binary32"),
    ("a float quotient is upside down", "calculate div_f64 = Arithmetic.div binary64", "calculate div_f64 = λ x y. Arithmetic.div binary64 y x"),
    ("a root has a single's digits", "Arithmetic.sqrt binary64 (of_bits", "Arithmetic.sqrt RattleIeee.Float.binary32 (of_bits"),
    ("a fused product is rounded before its sum", "(Arithmetic.mul_add binary64 (of_bits binary64 a) (of_bits binary64 b) (of_bits binary64 c))",
     "(Arithmetic.add binary64 (Arithmetic.mul binary64 (of_bits binary64 a) (of_bits binary64 b)) (of_bits binary64 c))"),
    ("`and` with a constant is `xor`", "apply_constant and_b64 a n = bit_and a n", "apply_constant and_b64 a n = bit_xor a n"),
    ("`xor` with a constant is `and`", "apply_constant xor_b64 a n = bit_xor a n", "apply_constant xor_b64 a n = bit_and a n"),
    ("a float's bits lose the sign", "effect (mov_b64_f64 to from) cpu = into b64 to (get f64 from cpu.registers.now) cpu",
     "effect (mov_b64_f64 to from) cpu = into b64 to (get f64 from cpu.registers.now % 2 ^ 63) cpu"),
    ("bits become another float", "effect (mov_f64_b64 to from) cpu = into f64 to (get b64 from cpu.registers.now) cpu",
     "effect (mov_f64_b64 to from) cpu = into f64 to (get b64 from cpu.registers.now + 1) cpu"),
    ("a NaN is always the same", "cond (is_nan x) (some_nan binary64 nan)", "cond (is_nan x) (some_nan binary64 (0 * nan))"),
    ("a result that is a number may be a NaN", "(some_nan binary64 nan) (to_bits binary64 x)", "(some_nan binary64 nan) (some_nan binary64 nan)"),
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


FLOATS = [0, 1, 0xFFFFFFFFFFFFF, 0x10000000000000, 0x3CA0000000000000, 0x3FE0000000000000, 0x3FF0000000000000, 0x3FF0000000000001,
          0x4340000000000000, 0x7FEFFFFFFFFFFFFF, 0x7FF0000000000000, 0x7FF0000000000001, 0x7FF8000000000000, 0x7FFFFFFFFFFFFFFF]


def a_float(rng):
    """A float's bits: at an edge (zero, the subnormals' ends, half a unit in 1's last place, 1 and the next, the largest, infinity and
    NaNs), of either sign, an everyday number, or any."""
    return rng.choice([rng.choice(FLOATS), ptxsim.bits64(rng.uniform(0, 4)), ptxsim.bits64(float(rng.randrange(1, 100))), rng.getrandbits(63)]) | rng.getrandbits(1) << 63


def telling(rng, key):
    """Operands for an operation that random ones seldom hit: an infinity, a result among the subnormals, or a product that is lost if
    it is rounded before the sum."""
    if rng.random() < 0.2:
        others = [ptxsim.bits64(rng.uniform(1, 4)) for _ in range(INSTRUCTIONS[key][1].count("w") - 1)]
        return [0x7FF << 52, *others]
    x, y = rng.uniform(1, 4), rng.uniform(1, 4)
    small = [rng.randrange(1 << 51, 1 << 53) for _ in range(2)]  # just above and below the least normal number
    if key.startswith("fma_f64"):
        return [ptxsim.bits64(x), ptxsim.bits64(y), ptxsim.bits64(-(x * y))]
    if key.startswith("sqrt_f64"):
        return [ptxsim.bits64(x)]
    if "div_f64" in key:
        return [small[0], ptxsim.bits64(x)]
    if "mul_f64" in key:
        return [small[0], ptxsim.bits64(1 / x)]
    return small


def kind_of(bits):
    size = bits % (1 << 63)
    return "NaN" if size > 0x7FF << 52 else "infinity" if size == 0x7FF << 52 else "zero" if not size else "subnormal" if size < 1 << 52 else "number"


def a_nan(rng):
    """Any NaN, a signaling one too."""
    return rng.getrandbits(1) << 63 | 0x7FF << 52 | (rng.choice([1, 1 << 51, rng.getrandbits(52)]) or 1)


# The operations of floats, whose result may be any NaN.
CALCULATIONS = ("binary_f64", "sqrt_f64", "fma_f64")
BYTES = {"b32": 4, "b64": 8, "f64": 8}
REGISTER = {"b32": "r", "b64": "d", "f64": "w"}
# The numbers in a struct, by its size.
STRUCTS = {8: ["f64"], 16: ["b32", "b32", "b64"], 24: ["b64", "f64", "b32", "b32"], 32: ["f64", "f64", "b64", "f64"]}


class Function:
    """A random function that may call those after it. It reads a register, or a part of a parameter, only once it is
    written: there the simulator stops, and the model says nothing."""

    def __init__(self, rng, name, callees):
        self.name = name
        self.kinds = ["word b64"] + [self.kind(rng) for _ in range(rng.randrange(1, 4))]
        self.result = self.kind(rng)
        self.leaves = [self.parts(kind) for kind in self.kinds]
        self.count = {"b": rng.randrange(1, 3), "r": rng.randrange(3, 6), "d": rng.randrange(3, 6), "w": rng.randrange(3, 6)}
        self.rng, self.terms = rng, []
        self.written, self.holds_address = {"b": set(), "r": set(), "d": set(), "w": set()}, set()
        self.load("b64", "(parameter 0) whole", True)
        may = [key for key in INSTRUCTIONS if key.split()[0] in ("ld", "cvt_u64_u32", "mov", "mov_constant", "binary", "add_constant", "selp_1_0", "mov_b64_f64", "mov_f64_b64", "bit_constant") + CALCULATIONS]
        floats = [key for key in may if key.split()[0] in CALCULATIONS]
        for _ in range(rng.randrange(10, 26)):
            pick = rng.random()
            if pick < 0.01:
                self.terms.append("trap")
            elif pick < 0.25:
                index = rng.randrange(len(self.kinds))
                width, spot = rng.choice(self.leaves[index])
                self.load(width, f"(parameter {index}) {spot}", index == 0)
            elif pick < 0.28 and len(self.written["b"]) < self.count["b"]:
                self.add("binary eq_u64 # # #")
            elif pick < 0.35 and self.written["b"]:
                self.add("selp_1_0 # #")
            elif pick < 0.38 and self.written["w"]:
                self.add("mov_b64_f64 # #")
            elif pick < 0.5 and callees:
                self.call(rng.choice(callees))
            elif pick < 0.7 and self.written["w"]:
                key = rng.choice(floats)
                if rng.random() < 0.3:
                    # As constants first, in registers of their own.
                    values = telling(rng, key)
                    sources = rng.sample(range(self.count["w"]), len(values))
                    for register, value in zip(sources, values):
                        self.written["w"].add(register)
                        self.terms.append(f"mov_constant f64 {register} {value}")
                    self.terms.append(joined(key, [self.target("w"), *sources]))
                else:
                    self.add(key)
            else:
                able = [key for key in may if all(self.written["d" if kind == "a" else kind] for kind in INSTRUCTIONS[key][1].split() if kind in "abrdw")]
                self.add(rng.choice(able))
        for width, spot in self.parts(self.result):
            self.store(width, f"retval {spot}")
        self.terms.append("ret")

    @staticmethod
    def kind(rng):
        """A number, or a struct of some."""
        if rng.random() < 0.5:
            return f"word {rng.choice(list(BYTES))}"
        return f"block 8 {rng.choice(list(STRUCTS))}"

    def parts(self, kind):
        """The numbers in it, each with its width."""
        first, *rest = kind.split()
        if first == "word":
            return [(rest[0], "whole")]
        found, at = [], 0
        for width in STRUCTS[int(rest[1])]:
            found.append((width, f"(field {at})"))
            at += BYTES[width]
        return found

    def target(self, kind, is_address=False):
        to = self.rng.randrange(self.count[kind])
        self.written[kind].add(to)
        if kind == "d":
            (self.holds_address.add if is_address else self.holds_address.discard)(to)
        return to

    def load(self, width, where, is_address=False):
        self.terms.append(f"ld_param {width} {self.target(REGISTER[width], is_address)} {where}")

    def store(self, width, where, is_address=False):
        kind = REGISTER[width]
        if not self.written[kind]:
            self.add(f"mov_constant {width} # #")
        if is_address and not self.holds_address:
            self.load("b64", "(parameter 0) whole", True)
        held = self.holds_address if is_address else self.written[kind]
        self.terms.append(f"st_param {width} {self.rng.choice(sorted(held))} {where}")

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
                self.load(width, f"answer {spot}")
        self.terms.append("end_call")

    def add(self, key):
        rng, values, target = self.rng, [], None
        kinds = INSTRUCTIONS[key][1].split()
        for kind in kinds:
            if kind in "BRDW":
                values.append(None)
            elif kind == "a":
                good = sorted(self.holds_address)
                values.append(rng.choice(good if good and rng.random() < 0.97 else sorted(self.written["d"])))
            elif kind == "o":
                values.append(8 * rng.randrange(8) if rng.random() < 0.95 else rng.choice([4, 12, rng.randrange(1 << 30)]))
            elif kind == "cw":
                values.append(a_float(rng))
            elif kind[0] == "c":
                values.append(number(rng, int(kind[1:])))
            else:
                values.append(rng.choice(sorted(self.written[kind])))
        if key == "binary eq_u64 # # #" and rng.random() < 0.5:
            values[2] = values[1]
        keeps = key == "mov b64 # #" and values[1] in self.holds_address
        for at, kind in enumerate(kinds):
            if kind in "BRDW":
                values[at] = self.target(kind.lower(), keeps)
        self.terms.append(joined(key, values))

    def text(self):
        return function_text(self.name, self.result, self.kinds, self.count["b"], self.count["r"], self.count["d"], self.count["w"], self.terms)

    def antt(self):
        return f"""record {{
    name = "{self.name}";
    result = {self.result};
    parameters = [ {', '.join(self.kinds)} ];
    p_count = {self.count['b']};
    r_count = {self.count['r']};
    rd_count = {self.count['d']};
    fd_count = {self.count['w']};
    body = [ {', '.join(self.terms)} ];
  }}"""


class Sample:
    """A random file of one to three functions, with arguments and memory for the first."""

    def __init__(self, rng, name):
        self.name = name
        self.rng = rng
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
                value = (a_float(rng) if width == "f64" else number(rng, 8 * BYTES[width])) if i else self.at + rng.randrange(MEMORY // 8) * 8 + (rng.randrange(8) if rng.random() < 0.1 else 0)
                given.append((at, width, value))
            self.arguments.append(given)

    def text(self):
        return "".join(function.text() for function in self.functions)

    def simulated(self, machine):
        """What Samples.steps should give, by the simulator, and which instructions ran. Where an operation of floats gives a
        NaN, any other takes its place, as the model allows."""
        rows, ran, touched, stack = [], [], [], []
        self.nans, self.kinds = [], []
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
                if ran[-1].split()[0] in CALCULATIONS:
                    to = f"%fd{self.last[1][0]}"
                    self.kinds.append((ran[-1].split(" #")[0].split()[-1], kind_of(regs[to])))
                    if self.kinds[-1][1] == "NaN":
                        regs[to] = a_nan(self.rng)
                    self.nans.append(regs[to])
                row = [n for address, size in touched for n in (1, address, size)]
                touched.clear()
                row += [index, pc]
                for prefix, kind in (("%r", "r"), ("%rd", "d"), ("%fd", "w"), ("%p", "b")):
                    row += [regs.get(f"{prefix}{i}", UNWRITTEN + i) for i in range(function.count[kind])]
                rows.append(row)
            self.last = split(function.terms[pc])
            ran.append(self.last[0])
            called = re.fullmatch(r'call "(\w+)" (\d+)', function.terms[pc])
            if called and int(called[2]) != len(own[called[1]][1].kinds):
                raise ptxsim.Trap("a call with the wrong number of arguments")

        given = [b"".join(value.to_bytes(BYTES[width], "little") for _, width, value in parts) for parts in self.arguments]
        machine.memory.write(self.at, self.memory)
        machine.memory.read, machine.watch, machine.run = reading, watch, running
        try:
            result = machine.run(self.functions[0].name, given)
            # The caller's window, as Samples.caller has it, and what it was given.
            rows.append([99, 77] + [int.from_bytes(result[at:at + BYTES[width]], "little") for at, width in self.asked()])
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
        given = ", ".join("[ " + ", ".join(f"({at}, {width}, {value})" for at, width, value in parts) + " ]" for parts in self.arguments)
        nans = "[ " + ", ".join(map(str, self.nans)) + " ]" if self.nans else "[]"
        between = ",\n  ".join(function.antt() for function in self.functions)
        return f"""
{self.name} : File
{self.name} = [
  {between}
]

{self.name}_is_written : texts {self.name} ≡ {literal(self.text())}
unfolding {self.name}
{self.name}_is_written = refl

{self.name}_agrees : steps 2000 [ {', '.join(str(at) for at, _ in self.asked())} ] {nans} {self.name}
      (start [ {given} ] {self.at} [ {', '.join(map(str, self.memory))} ])
    ≡ [ {lists} ]
unfolding {self.name}
{self.name}_agrees = refl
"""


def constructors():
    """The instructions and operations that the model has."""
    with open(f"{root}/refinement/src/Syntax.antt") as file:
        text = file.read()
    blocks = [text.split(f"pub data {name}")[1].split("\n\n")[0] for name in ("Instruction", "Operation", "FloatOperation", "BitOperation", "Kind", "Incoming", "Outgoing", "Spot")]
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
    names = sorted({"call"} | {word for name in INSTRUCTIONS for word in re.findall(r"[a-z_]\w*", name) if word not in BYTES})
    cases = f"""-- Written by tests/refinement/model.py, from what tools/ptxsim.py did.

from Prim.Native.String use String, ◌++◌
from RattlePtx.Machine use File
from RattlePtx.Syntax use b32, b64, f64, {', '.join(names)}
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
    kinds = {}
    for sample in samples:
        for operation, kind in sample.kinds:
            kinds.setdefault(operation, {}).setdefault(kind, 0)
            kinds[operation][kind] += 1
    print("  what the operations of floats gave: " + "; ".join(f"{operation}: " + ", ".join(f"{count} {kind}" for kind, count in sorted(some.items()))
                                                              for operation, some in sorted(kinds.items())))
    # A root is never subnormal.
    few = [f"{operation} {kind}" for operation, some in kinds.items() for kind in ("NaN", "infinity", "zero", "subnormal", "number")
           if some.get(kind, 0) < 2 and (operation, kind) != ("sqrt_f64", "subnormal")]
    if len(kinds) != 6 or few:
        print(f"  WRONG: too few of these: {', '.join(few)}")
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
