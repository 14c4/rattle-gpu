"""Puts the random programs of model.py into a form that launcher/gpu_run runs and checks on a GPU, step by step. `model.py OUT --gpu DIR` uses it.

Each program becomes a .ptx file with an `.entry`, and a .dump file. After each instruction that writes a register, the program records what it wrote
and then puts the model's value there, from a list in the .dump file. So every instruction starts from what the model has, one difference doesn't lead
to others, and ptxas can't know any value in advance. After each store, it records the eight bytes around. After each call, it records the frame of
the caller. Where the model stops, so does the program, just before.

A record is one result of gpu_run's: the place (function * 10000 + instruction), the bits, and an f64 and an f32 for the instructions that may give any NaN,
which gpu_run takes for equal. A number that the model leaves open (from a NaN) is recorded as 0.

The model's addresses are not the GPU's. The list says for each address which part of the memory it leads to, and the program computes the GPU's address
from that and the register. So the address instructions are tested by what they give next to the same place's address taken earlier, and by loads and stores.
"""
import gzip
import io
import os
import random
import re
import tarfile

import ptxsim
from terms import INSTRUCTIONS, bits_of, function_text, split, term_of, written_as

FULL = (1 << 64) - 1
SCALARS = "u64*2,f64,f32,u32"  # the last one is always 0
RECORD = 32  # bytes
RESULT = 990000  # the place of the first function's result
# What __bases holds: the GPU's address of the memory, of each table, of each open call's frame and of the entry's own frame, then what the tables'
# and the frames' addresses are in their own spaces, and 0.
MEMORY, TABLE, FRAME, PROBE, TABLE_THERE, FRAME_THERE, NOWHERE = 0, 1, 4, 7, 8, 11, 14
LAX = ("binary_f64", "sqrt_f64", "fma_f64", "binary_f32", "sqrt_f32", "fma_f32", "f32_to_f64", "f64_to_f32")
PRODUCERS = ("address_of_global", "address_of_frame", "local_to_generic", "global_to_generic")
TRANSLATED = ("ld", "st", "local_to_generic", "global_to_generic", "check_local")


def launch_for(seed, name):
    """The numbers of the thread that runs a program: its own in its block, its block's, and the block's size."""
    rng = random.Random(f"{seed} {name}")
    size = rng.choice([1, 2, 32, 64, 128, rng.randrange(1, 129)])
    return [rng.randrange(size), rng.randrange(4), size]


def refused(sample):
    """Whether ptxas refuses the program: a jump without its one label, or a call that doesn't fit."""
    functions = {function.name: function for function in sample.functions}
    for function in sample.functions:
        for term in function.terms:
            jump = re.fullmatch(r"bra(?:_if \d+|_unless \d+)? (\d+)", term)
            if jump and function.terms.count(f"label {jump[1]}") != 1:
                return True
            called = re.fullmatch(r'call "(\w+)" (\d+) (\w+)', term)
            if called and (int(called[2]) != len(functions[called[1]].kinds) or (called[3] == "true") != bool(functions[called[1]].result)):
                return True
    # Two labels that nothing jumps to are refused too.
    return any(len(set(labels)) < len(labels) for labels in ([term for term in function.terms if term.startswith("label ")] for function in sample.functions))


class Writer:
    """Writes PTX with seven 64-bit registers, one of 32 bits and a predicate that the program itself doesn't have."""

    def __init__(self, first, predicate, narrow):
        self.lines = []
        self.stream, self.out, self.want, self.value, self.mask, self.address, self.base = (f"%rd{first + i}" for i in range(7))
        self.last, self.narrow = f"%p{predicate}", f"%r{narrow}"

    def put(self, *lines):
        self.lines += [line if line.startswith("$") else f"    {line}" for line in lines]

    def cursor(self, how):
        """Loads the two places where it reads and writes next, or stores them for another function."""
        self.put(f"mov.u64 {self.base}, __cursor;")
        for at, register in ((0, self.stream), (8, self.out)):
            self.put(f"ld.global.u64 {register}, [{self.base}+{at}];" if how == "ld" else f"st.global.u64 [{self.base}+{at}], {register};")

    def listed_address(self):
        """The base and the number to add, for an address that the list describes."""
        self.put(f"ld.u64 {self.want}, [{self.stream}];", f"ld.u64 {self.address}, [{self.stream}+8];", f"add.u64 {self.stream}, {self.stream}, 16;",
                 f"mov.u64 {self.base}, __bases;", f"add.u64 {self.base}, {self.base}, {self.want};", f"ld.global.u64 {self.base}, [{self.base}];")

    def record(self, place, float_register=None):
        """Records self.value, or a float, and leaves the model's value in self.want."""
        self.put(f"ld.u64 {self.want}, [{self.stream}];", f"ld.u64 {self.mask}, [{self.stream}+8];")
        if float_register is None:
            self.put(f"and.b64 {self.value}, {self.value}, {self.mask};", f"st.u64 [{self.out}+8], {self.value};", f"mov.b64 {self.value}, 0;",
                     *(f"st.u64 [{self.out}+{at}], {self.value};" for at in (16, 24)))
        else:
            size, at, other = ("f64", 16, 24) if float_register.startswith("%fd") else ("f32", 24, 16)
            self.put(f"mov.b64 {self.value}, 0;", *(f"st.u64 [{self.out}+{zero}], {self.value};" for zero in (8, other, *([24] if at == 24 else []))),
                     f"st.{size} [{self.out}+{at}], {float_register};")
        self.put(f"mov.b64 {self.value}, {place};", f"st.u64 [{self.out}], {self.value};", f"ld.u64 {self.mask}, [{self.stream}+16];",
                 f"add.u64 {self.stream}, {self.stream}, 24;", f"add.u64 {self.out}, {self.out}, {RECORD};", f"setp.ne.u64 {self.last}, {self.mask}, 0;", f"@{self.last} exit;")


TO_64 = {"b": "selp.b64 {to}, 1, 0, %p{n};", "s": "cvt.u64.u16 {to}, %rs{n};", "r": "cvt.u64.u32 {to}, %r{n};", "d": "mov.b64 {to}, %rd{n};", "w": "mov.b64 {to}, %fd{n};",
         "v": "mov.b32 {narrow}, %f{n};\n    cvt.u64.u32 {to}, {narrow};"}
FROM_64 = {"b": "setp.ne.u64 %p{n}, {of}, 0;", "s": "cvt.u16.u64 %rs{n}, {of};", "r": "cvt.u32.u64 %r{n}, {of};", "d": "mov.b64 %rd{n}, {of};", "w": "mov.b64 %fd{n}, {of};",
           "v": "cvt.u32.u64 {narrow}, {of};\n    mov.b32 %f{n}, {narrow};"}
PREFIX = {"b": "%p", "s": "%rs", "r": "%r", "d": "%rd", "w": "%fd", "v": "%f"}


def taken_apart(term):
    """An instruction's first word, its name, its numbers, and the registers that it writes."""
    key, values = split(term)
    if key.startswith("call "):
        return "call", key, values, []
    kinds = INSTRUCTIONS[key][1].split()
    return key.split()[0], key, values, [(kind.lower(), value) for kind, value in zip(kinds, values) if kind in ("B", "S", "R", "D", "W", "V")]


def function_on_gpu(function, index, change):
    """The function's text, with all that records and replaces. `change` may break an instruction, for a test."""
    count = function.count
    w = Writer(count["d"], count["b"], count["r"])
    w.cursor("ld")
    words = function.frame // 8
    if words:
        w.put(f"ld.u64 {w.want}, [{w.stream}];", f"mov.u64 {w.base}, __bases;", f"add.u64 {w.base}, {w.base}, {w.want};", f"mov.u64 {w.value}, __frame;",
              f"st.global.u64 [{w.base}+{8 * FRAME_THERE}], {w.value};", f"cvta.local.u64 {w.address}, {w.value};", f"st.global.u64 [{w.base}+{8 * FRAME}], {w.address};")
        for i in range(words):
            w.put(f"ld.u64 {w.value}, [{w.stream}+{8 + 8 * i}];", f"st.u64 [{w.address}+{8 * i}], {w.value};")
        w.put(f"add.u64 {w.stream}, {w.stream}, {8 + 8 * words};")
    for at, term in enumerate(function.terms):
        first, key, values, targets = taken_apart(term)
        place = index * 10000 + at
        if first in ("call", "ret"):
            w.cursor("st")
        if first in TRANSLATED:
            w.listed_address()
            w.put(f"add.u64 {w.address}, {w.address}, {w.base};", f"add.u64 {w.address}, {w.address}, %rd{values[1]};")
            values = [values[0], int(w.address[3:]), *values[2:]]
            text = INSTRUCTIONS[key][0].format(*(Plus(value) for value in values))
        else:
            text = written_as(term)
        lines = [line.strip() for line in change(key, text, targets).split("\n")]
        # The `trap` of a check comes after the record.
        after = [lines.pop()] if first == "check_local" else []
        w.put(*lines)
        for kind, n in targets:
            if first in LAX:
                w.record(place, f"{PREFIX[kind]}{n}")
            else:
                w.put(TO_64[kind].format(to=w.value, n=n, narrow=w.narrow))
                if first in PRODUCERS:
                    w.listed_address()
                    w.put(f"add.u64 {w.value}, {w.value}, {w.address};", f"sub.u64 {w.value}, {w.value}, {w.base};")
                w.record(place)
            w.put(FROM_64[kind].format(of=w.want, n=n, narrow=w.narrow))
        w.put(*after)
        if first == "st":
            w.put(f"add.u64 {w.address}, {w.address}, {values[2]};", f"and.b64 {w.address}, {w.address}, 0xfffffffffffffff8;", f"ld.volatile.u64 {w.value}, [{w.address}];")
            w.record(place)
        if first == "call":
            w.cursor("ld")
            if words:
                w.put(f"mov.u64 {w.value}, __frame;", f"cvta.local.u64 {w.address}, {w.value};")
            for i in range(words):
                w.put(f"ld.volatile.u64 {w.value}, [{w.address}+{8 * i}];")
                w.record(place)
    empty = function_text(function.name, function.result, function.kinds, count["b"] + 1, count["s"], count["r"] + 1, count["d"] + 7, count["w"], [], function.frame, count["v"])
    return empty[:-2] + "\n".join(w.lines) + "\n}\n"


class Plus(int):
    def __format__(self, how):
        return ("" if self == 0 else f"+{int(self)}") if how == "+" else int(self).__format__(how)


class OnGpu:
    """One program for the GPU: its list, what its records have to be, and its text."""

    def __init__(self, sample, rows, stopped, symbols):
        self.sample, self.symbols = sample, symbols
        self.name = f"on_gpu_{sample.name}"
        self.thread, self.block, self.block_size = sample.numbers
        self.index = self.block * self.block_size + self.thread
        self.stream, self.expected, self.keys = [], [], []
        self.scratch, self.unknown = {}, set()
        self.memory = ptxsim.Memory()
        self.memory.write(sample.at, sample.memory)
        self.follow()
        if stopped:
            self.stream[-1] = 1
        else:
            for value in rows[-1][2:]:
                self.record("result", RESULT, value)
        self.count = max(len(self.expected), self.index + 1)

    def record(self, key, place, value, mask=FULL, lax=None):
        """`lax` is the letter of a register whose NaN may be another."""
        self.stream += [value, mask, 0]
        self.expected.append({"w": (place, 0, value, 0), "v": (place, 0, 0, value)}[lax] if lax else (place, value & mask, 0, 0))
        if mask:
            self.keys.append(key)

    def part(self, address, frames, is_used=True):
        """Which part of the GPU's memory the model's address leads to, and where in it."""
        for depth, (at, size) in reversed(list(enumerate(frames))):
            if at <= address < at + size:
                return FRAME + depth, address - at
        if 0 <= address - self.sample.at < len(self.sample.memory):
            return MEMORY, address - self.sample.at
        for i, at in enumerate(self.symbols):
            if at <= address < at + 24:
                return TABLE + i, address - at
        if not is_used:
            return NOWHERE, 0
        # Elsewhere the model has zeros, and the program gets a word for each word that it goes to.
        word = self.scratch.setdefault(address & ~7, len(self.scratch))
        return MEMORY, len(self.sample.memory) + 8 * word + address % 8

    def known(self, address, size):
        return sum(0xFF << 8 * i for i in range(size) if address + i not in self.unknown)

    def own_frame(self, frame):
        at, size = frame
        return [int.from_bytes(self.memory.read(at + i, 8), "little") for i in range(0, size, 8)]

    def follow(self):
        """Goes through what the simulator did, and writes the list for it."""
        trace, calls = self.sample.trace, []
        self.enter(trace[0][3], 0)
        for (index, at, regs, frames), after in zip(trace, trace[1:]):
            first, key, values, targets = taken_apart(self.sample.functions[index].terms[at])
            place, now, depth = index * 10000 + at, after[2], len(frames) - 1
            if first == "call":
                calls.append(place)
                self.enter(after[3], depth + 1)
                continue
            if first == "ret":
                self.unknown |= {frames[-1][0] + i for i in range(frames[-1][1])}
                at, place = after[3][-1][0], calls.pop()
                for i, word in enumerate(self.own_frame(after[3][-1])):
                    self.record("the caller's frame after a call", place, word, self.known(at + 8 * i, 8))
                continue
            mask, moved = FULL, None
            given = regs[f"%rd{values[1]}"] if first in TRANSLATED else None
            if first in ("ld", "st"):
                item = re.search(r"real_f32|real|[ui]\d+", key)[0]
                size, address = bits_of(item) // 8, given + values[2] & FULL
                part, offset = self.part(address, frames)
                self.stream += [8 * part, offset - values[2] - given & FULL]
                if first == "ld":
                    mask = FULL if self.known(address, size) == (1 << 8 * size) - 1 else 0
                else:
                    self.memory.write(address, (regs[f"{PREFIX[INSTRUCTIONS[key][1][0]]}{values[0]}"] & (1 << 8 * size) - 1).to_bytes(size, "little"))
                    self.unknown -= set(range(address, address + size))
                    word = address & ~7
                    self.record(key, place, int.from_bytes(self.memory.read(word, 8), "little"), self.known(word, 8))
                    continue
            elif first == "check_local":
                self.stream += [8 * PROBE, -given & FULL]
            elif first in ("local_to_generic", "global_to_generic"):
                is_local = first[0] == "l"
                part, offset = self.part(given + ptxsim.LOCAL & FULL, frames, False) if is_local else (TABLE, 0)
                if is_local and not FRAME <= part < PROBE:  # a number that is no frame's address, of which PTX says nothing
                    self.stream += [8 * NOWHERE, 0]
                    moved, mask = (NOWHERE, 0), 0
                else:
                    # `cvta.global` gets the first table's address, whatever the register has, since these programs seldom give it a table's.
                    self.stream += [8 * (part + FRAME_THERE - FRAME if is_local else TABLE_THERE), offset - given & FULL]
                    moved = part, offset
            elif first == "address_of_global":
                moved = TABLE_THERE + ["s_first_0", "s_second_1", "s_third_2"].index(values[1][:]), 0
            elif first == "address_of_frame":
                moved = FRAME_THERE + depth, 0
            elif first in ("saturate_f64", "saturate_f32"):
                x = ptxsim.f64(regs[f"%fd{values[1]}"]) if first == "saturate_f64" else ptxsim.f32(regs[f"%f{values[1]}"])
                mask = 0 if x != x else FULL
            for kind, n in targets:
                value = int(now[f"{PREFIX[kind]}{n}"])
                if moved:
                    self.stream += [8 * moved[0], value - moved[1] & FULL]
                self.record(key, place, value, mask, kind if first in LAX else None)

    def enter(self, frames, depth):
        """The start of a call: its frame gets what the model has there."""
        if frames[-1][1]:
            self.unknown -= {frames[-1][0] + i for i in range(frames[-1][1])}
            self.stream += [8 * depth, *self.own_frame(frames[-1])]

    def text(self, change=lambda key, text, targets: text):
        sample = self.sample
        tables = "".join(f".global .align 8 .b8 {name}[24];\n" for name in ("s_first_0", "s_second_1", "s_third_2"))
        size = len(sample.memory) + 8 * len(self.scratch)
        own = f".global .align 16 .b8 __work[{size}];\n.global .align 8 .b8 __bases[{8 * (NOWHERE + 1)}];\n.global .align 8 .b8 __cursor[16];\n"
        functions = [function_on_gpu(function, i, change) for i, function in enumerate(sample.functions)]
        heads = "".join(text.split("\n")[0] + ";\n" for text in functions)
        return f"// Written by tests/refinement/on_gpu.py.\n.version 8.5\n.target sm_75\n.address_size 64\n{tables}{own}{heads}" + "".join(functions) + self.entry(size)

    def entry(self, size):
        first = self.sample.functions[0]
        numbers = [(i, item, value) for i, parts in enumerate(self.sample.arguments) for _, item, value in parts]
        w = Writer(10, 1, 8)
        w.put("ld.param.b64 %rd1, [p0];", "ld.param.b64 %rd2, [p1];", "ld.param.b32 %r1, [p2];", "mov.u32 %r2, %ctaid.x;", "mov.u32 %r3, %ntid.x;", "mov.u32 %r4, %tid.x;",
              "mad.lo.u32 %r5, %r2, %r3, %r4;",
              # The threads fill the results that this program has no records for.
              f"setp.lt.u32 %p0, %r5, {len(self.expected)};", "@%p0 bra $L0;", "setp.ge.u32 %p0, %r5, %r1;", "@%p0 bra $L2;",
              "cvt.u64.u32 %rd3, %r5;", f"mad.lo.u64 %rd4, %rd3, {RECORD}, %rd2;", "mov.b64 %rd5, 0;", *(f"st.u64 [%rd4+{at}], %rd5;" for at in range(0, RECORD, 8)),
              "$L0:", f"setp.ne.u32 %p0, %r5, {self.index};", "@%p0 bra $L2;",
              "mov.u64 %rd9, __bases;", "mov.b64 %rd5, 0;", f"st.global.u64 [%rd9+{8 * NOWHERE}], %rd5;")
        for i, name in enumerate(("s_first_0", "s_second_1", "s_third_2")):
            w.put(f"mov.u64 %rd3, {name};", f"st.global.u64 [%rd9+{8 * (TABLE_THERE + i)}], %rd3;", *(f"st.global.u64 [%rd3+{at}], %rd5;" for at in (0, 8, 16)),
                  "cvta.global.u64 %rd4, %rd3;", f"st.global.u64 [%rd9+{8 * (TABLE + i)}], %rd4;")
        w.put("mov.u64 %rd3, __frame;", "cvta.local.u64 %rd4, %rd3;", f"st.global.u64 [%rd9+{8 * PROBE}], %rd4;",
              "mov.u64 %rd3, __work;", "cvta.global.u64 %rd4, %rd3;", f"st.global.u64 [%rd9+{8 * MEMORY}], %rd4;",
              f"mov.b64 %rd6, %rd1;", f"add.u64 %rd7, %rd1, {size};",
              "$L1:", "ld.u64 %rd5, [%rd6];", "st.u64 [%rd4], %rd5;", "add.u64 %rd6, %rd6, 8;", "add.u64 %rd4, %rd4, 8;", "setp.lt.u64 %p0, %rd6, %rd7;", "@%p0 bra $L1;",
              f"add.u64 {w.stream}, %rd1, {size + 8 * len(numbers)};", f"mov.b64 {w.out}, %rd2;")
        w.cursor("st")
        w.put("{")
        at = size
        for i, kind in enumerate(first.kinds):
            w.put(written_as(f"declare_argument {i} ({kind})"))
            for item, spot in first.parts(kind):
                letter = register_of(item)
                w.put({"w": f"ld.f64 %fd0, [%rd1+{at}];", "v": f"ld.f32 %f0, [%rd1+{at}];"}[letter] if letter in "wv" else f"ld.u64 %rd8, [%rd1+{at}];", *(["cvt.u32.u64 %r8, %rd8;"] if letter == "r" else []),
                      written_as(f"st_param {term_of(item)} {dict(w=0, v=0, d=8, r=8)[letter]} (argument {i}) {spot}"))
                at += 8
        if first.result:
            w.put(written_as(f"declare_answer ({first.result})"))
        w.put(written_as(f'call "{first.name}" {len(first.kinds)} {str(bool(first.result)).lower()}'))
        w.cursor("ld")
        for item, spot in first.parts(first.result):
            item = item if item.startswith("real") else "u" + item[1:]
            letter = register_of(item)
            n = dict(w=0, v=0, d=8, r=8)[letter]
            w.put(written_as(f"ld_param {term_of(item)} {n} answer {spot}"), TO_64[letter].format(to=w.value, n=n, narrow=w.narrow))
            w.record(RESULT)
        w.put("}", "$L2:", "ret;")
        registers = "    .local .align 16 .b8 __frame[16];\n    .reg .b32 %r<9>;\n    .reg .b64 %rd<17>;\n    .reg .f64 %fd<1>;\n    .reg .f32 %f<1>;\n    .reg .pred %p<2>;\n"
        return f".visible .entry {self.name}(.param .b64 p0, .param .b64 p1, .param .b32 p2)\n{{\n{registers}" + "\n".join(w.lines) + "\n}\n"

    def dump(self):
        words = [value for parts in self.sample.arguments for _, _, value in parts] + self.stream
        context = self.sample.memory + bytes(8 * len(self.scratch)) + b"".join(word.to_bytes(8, "little") for word in words)
        results = b"".join(value.to_bytes(8, "little") for record in self.expected for value in record) + bytes(RECORD * (self.count - len(self.expected)))
        return f"kernel {self.name} {self.count} {SCALARS}\ncontext 10000 {len(context)}\n{context.hex()}\nresults {results.hex()}\n"

    def simulated(self, text, dump, only=False, **broken):
        """Runs the launch, or `only` the program's thread, in the simulator, which has the addresses that it likes. Gives the differences, or how it failed."""
        machine = ptxsim.Machine(*ptxsim.parse_text(text.replace(" exit;", " trap;")))
        for name, value in broken.items():
            setattr(machine, name, value)
        dump = ptxsim.read_dump(dump)
        context, out = 0x123456780000, 0x234567890000
        machine.memory.write(context, dump.regions[0][1])
        # What nobody wrote isn't zero on a GPU.
        for at, data in machine.statics.items():
            machine.memory.write(machine.symbols[at], b"\xcd" * len(data))
        machine.memory.write(ptxsim.STACK - 4096, b"\xcd" * 4096)
        machine.limit = 10**6
        blocks = (self.count + self.block_size - 1) // self.block_size
        # As gpu_run does, all of it twice, over other bytes.
        for index in [self.index] if only else [*range(blocks * self.block_size), None, *range(blocks * self.block_size)]:
            if index is None or index == self.index and only:
                machine.memory.write(out, b"\xa5" * RECORD * self.count)
            if index is None:
                continue

            def watch(pc, regs, params):
                regs["%tid.x"], regs["%ctaid.x"], regs["%ntid.x"] = index % self.block_size, index // self.block_size, self.block_size
            machine.watch, machine.frames = watch, []
            try:
                machine.run(self.name, [context.to_bytes(8, "little"), out.to_bytes(8, "little"), self.count.to_bytes(4, "little")])
                ended = True
            except (ptxsim.Trap, KeyError, IndexError, OverflowError) as trap:
                ended = str(trap)
            if index == self.index and self.stream_ends_early() != (ended is not True):
                return f"the program ended otherwise: {ended}"
        size = RECORD * (len(self.expected) if only else self.count)
        return ptxsim.differences(SCALARS, dump.results[:size], machine.memory.read(out, size))

    def stream_ends_early(self):
        return self.stream[-1] == 1


def register_of(item):
    return "w" if item == "real" else "v" if item == "real_f32" else "d" if bits_of(item) == 64 else "r"


# Ways for a GPU to be wrong beyond a flipped bit, as one instruction in place of another.
SWAPS = [("add.rn", "sub.rn"), ("shr.s", "shr.u"), ("ld.s8", "ld.u8"), ("ld.param.s8", "ld.param.u8"), ("st.u8", "st.u16"), ("st.u16", "st.u8"), ("mul.hi.u64", "mul.lo.u64"),
         ("addc", "add"), ("div.s64", "div.u64"), ("setp.le.f64", "setp.lt.f64"), ("setp.neu", "setp.ne"), ("setp.lt.s32", "setp.lt.u32"), ("cvt.s64.s32", "cvt.s64.u32"),
         ("@!%p", "@%p"), ("%ctaid.x", "%tid.x"), ("cvta.local", "mov"), ("+8]", "+16]")]


def flipped(name):
    """A change that leaves a wrong last bit, or another float, in what one kind of instruction writes."""
    def change(key, text, targets):
        if key != name:
            return text
        kind, n = targets[-1]
        lines = text.split("\n")
        after = [lines.pop()] if key.startswith("check_local") else []
        to = f"{PREFIX[kind]}{n}"
        wrong = {"b": f"selp.b64 %rd99, 0, 1, {to};\nsetp.ne.u64 {to}, %rd99, 0;", "w": f"mov.f64 {to}, 0d4008000000000001;", "v": f"mov.f32 {to}, 0f40400001;", "d": f"xor.b64 {to}, {to}, 1;"}
        return "\n".join([*lines, wrong.get(kind, f"xor.b32 {to}, {to}, 1;"), *after])
    return change


def problems(programs):
    """Runs each program in the simulator, as a launch, and then broken ones, which have to be found."""
    found = [f"{program.name}: {result}" for program in programs if (result := program.simulated(program.text(), program.dump())) != []]
    writing = [key for key, (_, kinds) in INSTRUCTIONS.items() if re.search("[BSRDWV]", kinds)]

    def is_found(change, some):
        return any(program.simulated(program.text(change), program.dump(), True) != [] for program in some)

    for key in writing:
        if not is_found(flipped(key), [program for program in programs if key in program.keys][:5]):
            found.append(f"a wrong result of `{key}` isn't found")
    for old, new in SWAPS:
        if not is_found(lambda key, text, targets: text.replace(old, new), programs):
            found.append(f"`{new}` in place of `{old}` isn't found")
    if not any(program.simulated(program.text(), program.dump(), True, place_frame=lambda size: ptxsim.STACK - 128) for program in programs):
        found.append("frames that all have one place aren't found")
    records = sum(len(program.keys) for program in programs)
    print(f"  for a GPU: {len(programs)} programs, {records} records that count. In the simulator they are as the model says, and it is found when one of the "
          f"{len(writing)} kinds of instructions that write a register is wrong, for {len(SWAPS)} exchanged instructions, and for frames in one place")
    return found


def write(folder, programs):
    """Writes the archive that tests/gpu_model/run.sh unpacks. The control has one wrong bit in what it expects, so it has to fail."""
    files = {}
    for program in programs:
        files[f"{program.name}.ptx"], files[f"{program.name}.dump"] = program.text(), program.dump()
    first = programs[0]
    files["control.dump"] = re.sub("results (.{31})(.)", lambda found: f"results {found[1]}{int(found[2], 16) ^ 1:x}", first.dump())
    files["programs.txt"] = "".join(f"{program.name} {program.block_size}\n" for program in programs)
    os.makedirs(folder, exist_ok=True)
    with open(f"{folder}/programs.tar.gz", "wb") as file, gzip.GzipFile("", "wb", 9, file, 0) as packed, tarfile.open(fileobj=packed, mode="w") as archive:
        for name, text in sorted(files.items()):
            entry = tarfile.TarInfo(name)
            entry.size = len(text)
            archive.addfile(entry, io.BytesIO(text.encode()))
