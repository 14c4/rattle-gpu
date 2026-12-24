"""Walks the call graph from a function through dumped MIR (out/mirdump's output, *.mir.txt), and lists what it reaches.

usage: closure.py DIR_OF_MIR_TXT FUNCTION_NAME     (e.g. plain_gpu::pixel_kernel)
"""
import collections
import re
import sys

from mir_text import Mir

mir = Mir(sys.argv[1])
order = mir.reachable(mir.find(sys.argv[2]))
missing, methods, indirect = collections.Counter(), collections.Counter(), []
for h in order:
    name, body = mir.functions[h]
    text = "\n".join(body)
    for c in mir.callees(h):
        if c not in mir.functions:
            missing[mir.names.get(c, c)] += 1
    for m in re.findall(r"Method\(([^\n]{0,160})", text):
        methods[(name, m)] += 1
    if "Indirect" in text:
        indirect.append(name)

print("reachable functions:", len(order))
for h in order:
    print("  ", mir.functions[h][0])
print("\nnot found (no body in these files):")
for name, count in missing.most_common():
    print("  ", name, count)
print("\nmethod calls (through a witness):", sum(methods.values()))
for name, method in list(methods)[:40]:
    print("  ", name, "::", method[:150])
print("\nindirect calls in:", indirect)

kinds = {kind: collections.Counter() for kind in ("statement kinds", "rvalue kinds", "operators", "intrinsics", "types mentioned")}
patterns = {
    "rvalue kinds": r"Assign\(\d+, ([A-Za-z]+)",
    "operators": r"(?:Binary|Unary)\(([A-Za-z]+\([A-Za-z]*\)|[A-Za-z]+)",
    "intrinsics": r"Intrinsic\(([A-Za-z]+(?:\([^)]*\))?)",
    "types mentioned": r"(Float\(\w+\)|Int\(\w+\)|Usize|Isize|Simd|Bool|RawPointer|NonNull)",
}
for h in order:
    for line in mir.functions[h][1]:
        line = line.strip()
        statement = re.match(r"([A-Za-z]+)", line)
        if statement:
            kinds["statement kinds"][statement[1]] += 1
        for kind, pattern in patterns.items():
            kinds[kind].update(re.findall(pattern, line))
for kind, counts in kinds.items():
    print(f"\n{kind}:", dict(counts.most_common()))
