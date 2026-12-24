"""Recursion cycles, 128-bit uses, generic calls and statics reached from a function.

usage: detail.py DIR_OF_MIR_TXT FUNCTION_NAME
"""
import re
import sys

from mir_text import Mir

mir = Mir(sys.argv[1])
root = mir.find(sys.argv[2])
order = mir.reachable(root)
edges = {h: {c for c in mir.callees(h) if c in mir.functions} for h in order}


def cycles():
    found, done = [], {}

    def visit(function, path):
        done[function] = False
        path.append(function)
        for callee in edges[function]:
            if done.get(callee) is False:
                found.append([mir.functions[x][0] for x in path[path.index(callee):]])
            elif callee not in done:
                visit(callee, path)
        path.pop()
        done[function] = True

    visit(root, [])
    return found


print("recursion cycles:", cycles())
print("\n128-bit uses:")
for h in order:
    name, body = mir.functions[h]
    hits = [line.strip() for line in body if "U128" in line or "I128" in line]
    if hits:
        print(" ", name, len(hits))
        for line in hits[:6]:
            print("     ", line[:160])
print("\ngeneric calls (with type arguments):")
for h in order:
    for line in mir.functions[h][1]:
        call = re.search(r"Function\(ItemId \{ hash: (\d+) \}, \[(.+?)\]\)", line)
        if call:
            print("  ", mir.functions[h][0], "->", mir.names.get(call[1]), call[2])
print("\nstatics, Unreachable, SizeOf, ChooseBits samples:")
for h in order:
    for line in mir.functions[h][1]:
        if any(k in line for k in ("StaticPointer", "Unreachable", "SizeOf", "ConstValue")):
            print("  ", mir.functions[h][0], "|", line.strip()[:150])
print()
for h in order:
    for line in mir.functions[h][1]:
        if "ChooseBits" in line or "RoundingCast" in line:
            print("  sample", mir.functions[h][0], "|", line.strip()[:150])
            break
