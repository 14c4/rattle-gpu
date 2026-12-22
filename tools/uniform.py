#!/usr/bin/env python3
"""Finds loops that change a uniform register and make calls, in the machine code that ptxas gives for PTX files.

A uniform register is one for all 32 threads of a warp. A loop's counter there is right only while the threads go
around together, and ones that come back from a call at different times each add to it (docs/EVIDENCE.md, E27).
tools/ptxsim.py runs one thread at a time, so it can't see that.

usage: uniform.py FILE.ptx...       Exits 1 if it finds one. Needs ptxas and nvdisasm on PATH.

It reads the machine code for sm_89 as this ptxas writes it. A driver has a compiler of its own, so finding nothing
here is evidence about a GPU, and not a proof.
"""
import re
import subprocess
import sys
import tempfile


def functions(sass):
    """Each function's instructions, as (text, the positions that may run next)."""
    found, name, code, labels = {}, None, [], {}

    def close():
        if name and code:
            found[name] = [(text, following(position, text, labels, len(code))) for position, text in enumerate(code)]

    for line in sass.splitlines():
        label = re.match(r"([.$\w]+):", line)
        if label and label[1].startswith(".L_"):
            labels[label[1]] = len(code)
        elif label:
            close()
            name, code, labels = label[1], [], {}
        else:
            instruction = re.match(r"\s+/\*[0-9a-f]+\*/\s+(.*?)\s*;", line)
            if instruction:
                code.append(instruction[1])
    close()
    return found


def following(position, text, labels, count):
    guarded = text.startswith("@") and not text.startswith("@PT ")
    op = re.sub(r"^@\S+\s+", "", text)
    after = []
    if op.startswith("BRA"):
        target = re.search(r"\.L_\w+", op)
        if not target or target[0] not in labels:
            sys.exit(f"uniform.py: a branch to somewhere unknown: {text}")
        after.append(labels[target[0]])
        # `BRA P0, (...)` has a condition of its own.
        guarded = guarded or re.search(r"\bU?P[0-6]\b", op) is not None
    elif op.startswith("BRX") and "BRANCH_TARGETS" in op:
        after += [labels[target] for target in re.findall(r"\.L_\w+", op)]
    elif op.startswith(("BRX", "JMP", "JMX")):
        sys.exit(f"uniform.py: a jump that it can't follow: {text}")
    if guarded or not op.startswith(("BRA", "BRX", "RET", "EXIT")):
        after.append(position + 1)
    return [p for p in after if p < count]


def written(text):
    """The uniform registers that an instruction writes, and those that it reads."""
    op, _, operands = re.sub(r"^@\S+\s+", "", text).partition(" ")
    first, _, rest = operands.partition(",")
    target = re.fullmatch(r"\s*UR(\d+)\s*", first)
    if not target:
        return set(), set()
    pair = ".64" in op or ".WIDE" in op
    return ({int(target[1])} | ({int(target[1]) + 1} if pair else set()),
            {int(number) for number in re.findall(r"\bUR(\d+)", rest)})


def reached(start, edges):
    seen, left = set(), list(edges.get(start, ()))
    while left:
        at = left.pop()
        if at not in seen:
            seen.add(at)
            left += edges.get(at, ())
    return seen


def shared_counters(code):
    """The instructions in a loop with a call that change a uniform register from its own last value."""
    after = {position: next_ones for position, (_, next_ones) in enumerate(code)}
    found = []
    for position, (text, _) in enumerate(code):
        targets, _ = written(text)
        if not targets:
            continue
        loop = {p for p in reached(position, after) if position in reached(p, after)}
        if position not in loop or not any("CALL" in code[p][0] for p in loop):
            continue
        sources = {}
        for p in loop:
            to, read = written(code[p][0])
            for register in to:
                sources.setdefault(register, set()).update(read)
        if any(register in reached(register, sources) for register in targets):
            found.append(text)
    return found


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    bad = 0
    for path in sys.argv[1:]:
        with tempfile.TemporaryDirectory() as folder:
            cubin = f"{folder}/a.cubin"
            subprocess.run(["ptxas", "-arch=sm_89", "-o", cubin, path], check=True, capture_output=True)
            sass = subprocess.run(["nvdisasm", "-c", cubin], check=True, capture_output=True, text=True).stdout
        found = functions(sass)
        if not found:
            sys.exit(f"uniform.py: no machine code for {path}")
        for name, code in found.items():
            for text in shared_counters(code):
                print(f"{path}: {name}: a loop with a call changes a uniform register: {text}")
                bad += 1
    print(f"uniform registers: {len(sys.argv) - 1} files, " + (f"{bad} changed in loops with calls" if bad else "none changed in a loop with a call"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
