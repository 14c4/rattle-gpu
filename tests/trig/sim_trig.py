#!/usr/bin/env python3
"""Runs the generated f64::sin_cos on angles from 0.5 to 1e300 in the simulator, against the CPU.

Large angles take core's 128-bit argument reduction, which the ray tracer's pixels never reach.
cpu.txt holds the CPU's bits, from main.rs built with Rattle: angle, sin, cos.

usage: sim_trig.py FILE.ptx        (run from the repository's root; exits 1 on any difference)
"""
import os
import sys
import struct
import collections
import importlib.util

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
spec = importlib.util.spec_from_file_location("ptxsim", os.path.join(root, "tools", "ptxsim.py"))
ptxsim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ptxsim)
functions, statics = ptxsim.parse(sys.argv[1])
m = ptxsim.Machine(functions, statics)
calls = collections.Counter()
original = ptxsim.Machine.run


def counted(self, name, args):
    calls[name] += 1
    return original(self, name, args)


ptxsim.Machine.run = counted
name = [n for n in functions if 'trig__impl_f64__sin_cos' in n][0]
bad = 0
for line in open(os.path.join(root, "tests", "trig", "cpu.txt")):
    a, s, c = (int(x, 16) for x in line.split())
    out = m.run(name, [struct.pack('<Q', a)])
    gs, gc = struct.unpack('<QQ', bytes(out))
    ok = (gs, gc) == (s, c)
    bad += not ok
    angle = struct.unpack("<d", struct.pack("<Q", a))[0]
    print(f'{angle:>10.4g}: sin {gs:016x} cos {gc:016x}  cpu {s:016x} {c:016x}  {"same" if ok else "DIFFERENT"}')
never = [n for n in ('reduce_large', 'turns_of', 'digits', 'part', 'word', 'Double__mul', 'exact__product')
         if not any(n in k for k in calls)]
print('128-bit functions never run:', never or 'none')
print('all equal' if bad == 0 else f'{bad} differ')
sys.exit(1 if bad or never else 0)
