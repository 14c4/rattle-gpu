#!/usr/bin/env python3
"""Breaks the two kernels of a sum over several launches, and adds up bytes with the PTX of the right ones.

usage: check.py PROVED_DIR OUT_DIR        (PROVED_DIR is out/proved, which tests/proved/run.py leaves; about half a minute)

  - each wrong version of a kernel has to be refused by the theorem step, at the goal named here. Those goals are about the mistake itself
  - in the simulator, launches of `sum_bytes` and then `sum_words`, each on what the one before left, have to give the CPU's sum, at lengths around the ends of
    chunks and with up to three launches. Nothing else in memory may change. In the wrong order they have to give something else

**The second part is a test of a few lengths, one thread after another.** That launches of these kernels can be put together isn't proved here.
Needs scripts/setup.sh's environment.
"""
import multiprocessing
import os
import random
import shutil
import struct
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, f"{root}/tools")
import ptxsim

REQUIRES = "    requires { specs.total context.now.now < 2 ^ 64 }\n"
# What is wrong, the kernel, some text of its body and what takes its place, and the goal or the error that has to come of it. A last pair changes the proof too, where it
# would be refused for naming what isn't there any more.
WRONG = [
    ("chunks overlap by a byte", "sum_bytes", "index as usize * 256", "index as usize * 255", "goal loop-at-init"),
    ("each chunk's last byte is missed", "sum_bytes", "let end = at + 256;", "let end = at + 255;", "goal loop-at-init"),
    ("each chunk's first byte is missed", "sum_bytes", "index as usize * 256;", "index as usize * 256 + 1;", "goal loop-at-init"),
    ("a chunk has its end's byte too", "sum_bytes", "at < end &&", "at <= end &&", "goal loop-at-preserved"),
    ("a chunk that isn't full is read to its end", "sum_bytes", " && at < length", "", "goal in_bounds-all"),
    ("the byte after the last is read", "sum_bytes", "at < length", "at <= length", "goal in_bounds-all"),
    ("a chunk that isn't full gives 0", "sum_bytes", "    while at < end", "    if end > length {\n        return 0;\n    }\n    while at < end", "goal returns"),
    ("the loop never ends", "sum_bytes", "at = at + 1;", "at = at + 0;", "goal loop-at-smaller"),
    ("sums are kept in 32 bits", "sum_words", "sum = sum + all[at];", "sum = (sum as u32 + all[at] as u32) as u64;", "goal cast-sum"),
    ("nothing is asked of the sums' size", "sum_words", REQUIRES, "", "the goal does not follow", ("omega (known.requires, ", "omega (")),
]


def body_of(text, kernel):
    start = text.index(f"pub fn {kernel}")
    return start, text.index("\n}\n", start)


def refused(out, number):
    what, kernel, old, new, about, *more = WRONG[number]
    folder = f"{out}/wrong_{number}"
    shutil.copytree(here, f"{folder}/sums", ignore=shutil.ignore_patterns("*.py"))
    changes = [("src/main.rt", old, new)] + [("proofs/Lib.antt", *pair) for pair in more]
    for name, old, new in changes:
        with open(f"{folder}/sums/{name}") as file:
            text = file.read()
        start, end = body_of(text, kernel) if name == "src/main.rt" else (0, len(text))
        assert text.count(old, start, end) == 1, (what, old)
        with open(f"{folder}/sums/{name}", "w") as file:
            file.write(text[:start] + text[start:end].replace(old, new) + text[end:])
    done = subprocess.run([sys.executable, f"{root}/scripts/prove.py", f"{folder}/out", f"sums={folder}/sums"], capture_output=True, text=True, env=dict(os.environ, THREADS="1"))
    said = done.stdout + done.stderr
    return done.returncode == 1 and "sums: theorem: FAILED" in said and about in said, said


# ---- A sum over several launches, in the simulator. Everything has its place before the first launch: a context and an array for each.

BYTES, CONTEXTS, ARRAYS, UNTOUCHED = 0x10000000, 0x8000, 0x40000000, b"\xaa"


def chunks(count):
    return (count + 255) // 256


def add_up(proved, data, backwards=False):
    """What is left at the end, how many results each launch had, and what is wrong with any array or with the rest of memory."""
    counts = [max(1, chunks(len(data)))]
    while counts[-1] > 1:
        counts.append(chunks(counts[-1]))
    arrays = [ARRAYS + 8 * sum(counts[:n]) + 64 * (n + 1) for n in range(len(counts))]
    end = arrays[-1] + 8 * counts[-1] + 64
    memory = ptxsim.Memory()
    memory.write(BYTES, data + UNTOUCHED * 64)
    memory.write(ARRAYS, UNTOUCHED * (end - ARRAYS))
    given = [(BYTES, len(data)), *zip(arrays, counts)]
    contexts = b"".join(struct.pack("<QQ", *each) for each in given[:-1])
    memory.write(CONTEXTS, contexts)
    launches = [("sum_bytes" if n == 0 else "sum_words", CONTEXTS + 16 * n, arrays[n], counts[n]) for n in range(len(counts))]
    for name, context, results, count in reversed(launches) if backwards else launches:
        machine = ptxsim.Machine(*ptxsim.parse(f"{proved}/{name}.ptx"))
        machine.memory = memory
        entry = machine.functions[name]
        code = entry.code
        for index in range(count):
            entry.code = [line.replace("%ctaid.x", str(index)) for line in code]
            machine.run(name, [struct.pack("<Q", context), struct.pack("<Q", results), struct.pack("<I", count)])
    # What each array should have, from Python's own sums
    problems, level, expected = [], list(data), bytearray(UNTOUCHED * (end - ARRAYS))
    for place, count in zip(arrays, counts):
        level = [sum(level[256 * i:256 * i + 256]) for i in range(count)]
        expected[place - ARRAYS:place - ARRAYS + 8 * count] = struct.pack(f"<{count}Q", *level)
    if memory.read(ARRAYS, end - ARRAYS) != expected:
        problems.append("an array, or what is between them")
    if memory.read(BYTES, len(data) + 64) != data + UNTOUCHED * 64 or memory.read(CONTEXTS, len(contexts)) != contexts:
        problems.append("the bytes or a context")
    return int.from_bytes(memory.read(arrays[-1], 8), "little"), counts, problems


def sums_right(proved, length, fill):
    data = random.Random(length).randbytes(length) if fill is None else bytes([fill]) * length
    got, counts, problems = add_up(proved, data)
    return got == sum(data) and not problems, f"{length} bytes{'' if fill is None else f' of {fill}'}, launches of {', '.join(map(str, counts))}: {got}, and the CPU has {sum(data)}. {problems or ''}"


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    proved, out = (os.path.abspath(path) for path in sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    bad = 0

    def say(what, fine, more=""):
        nonlocal bad
        bad += not fine
        print(f"  {what}: " + ("ok" if fine else f"WRONG\n{more[:3000]}"), flush=True)

    # Longest first, so that no process is left with a long one at the end.
    cases = [(length, None) for length in (65537, 65536, 65535, 513, 512, 511, 257, 256, 255, 1, 0)] + [(65537, 255), (256, 255), (1, 255), (300, 0)]
    # Not by `fork`, Python 3.13's default here. A process that is forked just as a thread starts prove.py can get the pipe for its output too. It keeps that open, and the thread waits for
    # the pipe's end forever.
    with ThreadPoolExecutor(3) as pool, ProcessPoolExecutor(2, multiprocessing.get_context("forkserver")) as others:
        broken = [pool.submit(refused, out, number) for number in range(len(WRONG))]
        added = [others.submit(sums_right, proved, *case) for case in cases]
        for (what, kernel, *_), each in zip(WRONG, broken):
            say(f"{kernel}, {what}: refused, for that", *each.result())
        for each in added:
            fine, what = each.result()
            say(f"simulated, {what}", fine)
    data = random.Random(5).randbytes(70000)
    say("simulated, 70000 bytes with the launches in the wrong order: another sum", add_up(proved, data, backwards=True)[0] != sum(data) == add_up(proved, data)[0])
    print("sums: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
