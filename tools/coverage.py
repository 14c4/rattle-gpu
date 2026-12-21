#!/usr/bin/env python3
"""Lists which functions of a PTX file a simulated run executes.

usage: coverage.py FILE.ptx DUMP INDEX...      e.g. coverage.py golden/pixel.ptx golden/stairs_64x48.dump 2285
"""
import os
import sys
import collections
import importlib.util

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ptxsim", os.path.join(here, "ptxsim.py"))
ptxsim = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ptxsim)
calls = collections.Counter()
original = ptxsim.Machine.run


def counted(self, name, args):
    calls[name] += 1
    return original(self, name, args)


ptxsim.Machine.run = counted
ptx, dump, indices = sys.argv[1], sys.argv[2], sys.argv[3:]
functions, _ = ptxsim.parse(ptx)
entry = next(f.name for f in functions.values() if f.is_entry)
sys.argv = ["ptxsim.py", ptx, entry, dump] + indices
try:
    ptxsim.main()
except SystemExit:
    pass
never = sorted(n for n in functions if n not in calls)
print(f"\nexecuted {len(calls)} of {len(functions)} functions; never executed ({len(never)}):")
for n in never:
    print("  ", n)
