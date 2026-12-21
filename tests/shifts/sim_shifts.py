#!/usr/bin/env python3
"""Runs the generated wrapping shifts, at every integer width, in the simulator, against the CPU.

cpu.txt holds the CPU's answers, from main.rs built with Rattle: value, amount, then 24 results.

usage: sim_shifts.py FILE.ptx        (exits 1 on any difference)
"""
import os
import struct
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "..", "tools"))
import ptxsim

NAMES = [f"{t} {op}" for t in ("u8", "i8", "u16", "i16", "u32", "i32", "u64", "i64") for op in ("shl", "shr")]
NAMES += [f"{t} {op} {half}" for t in ("u128", "i128") for op in ("shl", "shr") for half in ("low", "high")]

functions, statics = ptxsim.parse(sys.argv[1])
machine = ptxsim.Machine(functions, statics)
context = 0x1000
cases = bad = 0
for line in open(os.path.join(here, "cpu.txt")):
    value, amount, *want = (int(x, 16) for x in line.split())
    assert len(want) == len(NAMES)
    machine.memory.write(context, struct.pack("<Q", value))
    name = next(n for n in functions if n.startswith("f_shifts__shifts"))
    got = struct.unpack("<24Q", bytes(machine.run(name, [struct.pack("<Q", context), struct.pack("<I", amount)])))
    for what, g, w in zip(NAMES, got, want):
        cases += 1
        if g != w:
            bad += 1
            print(f"{what} of {value:016x} by {amount}: {g:016x}, cpu {w:016x}  DIFFERENT")
print(f"wrapping shifts: {cases} results, " + ("all equal" if bad == 0 else f"{bad} differ"))
sys.exit(1 if bad or not cases else 0)
