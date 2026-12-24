"""Every operator and cast, by type, reached from a function.

usage: ops.py DIR_OF_MIR_TXT FUNCTION_NAME
"""
import collections
import re
import sys

from mir_text import Mir

CAST = r"(RoundingCast|TruncatingCast|SaturatingCast|BitCast|Cast)\((?:(\w+), )?([A-Za-z]+\(?\w*\)?), ([A-Za-z]+\(?\w*\)?)"
OPERATOR = r"(Binary|Unary)\((\w+(?:\(\w+\))?), ([A-Za-z]+(?:\(\w+\))?)"

mir = Mir(sys.argv[1])
counts = collections.Counter()
for h in mir.reachable(mir.find(sys.argv[2])):
    for line in mir.functions[h][1]:
        counts.update(m.groups() for m in re.finditer(CAST, line))
        counts.update(m.groups() for m in re.finditer(OPERATOR, line))
        counts.update(("MulAdd", *m.groups()) for m in re.finditer(r"MulAdd\(([^,]+), ([^,]+)", line))
        counts.update(("Intrinsic", m[1]) for m in re.finditer(r"Intrinsic\((\w+)", line))
        if "Switch" in line:
            counts[("Switch", line.strip()[:60])] += 1
for key, count in sorted(counts.items(), key=lambda item: (item[0][0], str(item[0]))):
    print(count, *[part for part in key if part])
