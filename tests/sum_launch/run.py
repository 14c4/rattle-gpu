#!/usr/bin/env python3
"""Tests launcher/sum_launch.c without a GPU: the launches of the sum (M13). It is a trusted file, and this is no proof of it.

usage: run.py OUT_DIR        (about 20 seconds)

  - what it has in common with launcher/pixel_launch.c is that file's text, and the hashes that it knows are those of golden/proved
  - on a driver that computes what the kernels' contracts say, it gives the CPU's sum for 80 slices (launcher/sum_run.c), also when built to catch C's undefined behavior
  - the PTX of both kernels, simulated on the memory that it made, leaves what the next launch finds, and the sum at last
  - whatever fails, it gives an error and leaves the result alone: each call of the driver, another PTX file, none, no driver, memory at an address that the proof doesn't cover, and too many bytes
  - it refuses what the driver gives if the proof doesn't cover it: a stack that is too small, and memory below, above or across the ends of what the proof covers. Without the test for one
    of these it doesn't
  - changed versions of it are found, each for what was changed

The driver is fake_cuda.c. It ends the program if a launch begins before the last one has ended, or if the host writes to the memory between two.
"""
import concurrent.futures
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, f"{root}/tools")
import ptxsim

LAUNCHER = f"{root}/launcher/sum_launch.c"
UNTOUCHED = str(0xdeadbeef)
fine = True

# What is wrong, the text, what takes its place, and what shows it
WRONG = [
    ("it doesn't wait for a launch", "        TRY(CtxSynchronize());\n", "", "fake driver: the memory is given back while a launch runs"),
    ("it waits only once, after the last launch", "        TRY(CtxSynchronize());\n", "        if (i + 1 == launches) TRY(CtxSynchronize());\n", "a launch begins before the one before it has ended"),
    ("it waits for all launches but the last", "        TRY(CtxSynchronize());\n", "        if (i + 1 < launches) TRY(CtxSynchronize());\n", "the memory is given back while a launch runs"),
    ("a later launch reads the bytes again", "        from = results[launches];\n", "", "FAIL"),
    ("a later launch reads the array that it writes", "(struct slice){from, many}", "(struct slice){launches ? results[launches] : from, many}", "FAIL"),
    ("it forgets that fewer numbers are left", "        many = count;\n", "        many = launches ? many : count;\n", "more launches than are proved to be enough"),
    ("the last chunk is left out if it isn't full", "(many + CHUNK - 1) / CHUNK : 1;", "many / CHUNK + !(many / CHUNK) : 1;", "FAIL"),
    ("it stops with two numbers left", "while (many > 1);", "while (many > 2);", "FAIL"),
    ("it uses the first kernel for all launches", "i ? sum_words : sum_bytes", "i < 0 ? sum_words : sum_bytes", "FAIL"),
    ("the launches run in the other order", "{&contexts[i], &results[i], &counts[i]}", "{&contexts[launches - 1 - i], &results[launches - 1 - i], &counts[launches - 1 - i]}", "FAIL"),
    ("the result is the first launch's", "results[launches - 1];", "results[0];", "FAIL"),
    ("no bytes get no thread", "CHUNK : 1; /*", "CHUNK : 0; /*", "error"),
    ("the host writes to an array between two launches", "        void *parameters[] = {&contexts[i]", "        if (i) *(uint64_t *)(uintptr_t)results[i] = 7;\n        void *parameters[] = {&contexts[i]",
     "somebody has written to the program's memory between two launches"),
    ("it has too few threads", "(((uint64_t)counts[i] + BLOCK - 1) / BLOCK)", "(((uint64_t)counts[i] + BLOCK - 1) / BLOCK - (counts[i] > BLOCK))", "failed: 1\n"),
]

# What the proof asks of the driver, and the launcher has to look at: the case, the driver's setting for it, what the launcher says, and the test in its text with what takes its place if it
# doesn't look. The bytes are 700, so memory 8 bytes below the end doesn't fit.
PLACE, STACK = "an address that the proof doesn't cover", "too small a stack"
END = 2**47 - 4096
GUARDS = [
    ("a stack a byte too small", {"FAKE_CUDA_STACK": "16383"}, STACK, "if (stack < GPU_STACK)", "if (0)"),
    ("memory that isn't at a multiple of 8", {"FAKE_CUDA_LOW": "1"}, PLACE, "given % 8", "given % 4"),
    ("memory below 4096", {"FAKE_CUDA_PLACE": "4088"}, PLACE, " || given < 4096", ""),
    ("memory past 4096 below 2^47", {"FAKE_CUDA_PLACE": hex(END + 8)}, PLACE, " || given > ((uint64_t)1 << 47) - 4096", ""),
    ("memory that begins before that and ends past it", {"FAKE_CUDA_PLACE": hex(END - 8)}, PLACE, " || size > ((uint64_t)1 << 47) - 4096 - given", ""),
]


def say(what, right, more=""):
    global fine
    fine = fine and right
    print(f"  {what}: " + ("ok" if right else f"WRONG\n{str(more)[:2500]}"), flush=True)


def read(path):
    with open(path) as file:
        return file.read()


def build(launcher, to, *flags, program=f"{root}/launcher/sum_run.c"):
    subprocess.run(["cc", "-O2", "-Wall", "-Wextra", *flags, "-o", to, program, launcher, "-ldl", "-lpthread"], check=True)
    return to


def run(*command, **settings):
    env = {**os.environ, "LD_LIBRARY_PATH": f"{out}/fake", "SUM_PTX": f"{root}/golden/proved", **settings}
    done = subprocess.run(command, capture_output=True, text=True, env=env)
    return done.returncode, done.stdout + done.stderr


def same_text():
    ours, theirs = read(LAUNCHER), read(f"{root}/launcher/pixel_launch.c")
    parts = re.findall(r"^/\* ---- [^\n]*as in pixel_launch\.c \*/\n\n(.*?)/\* ---- to here \*/", ours, re.S | re.M)
    say("the driver's functions and the SHA-256 are pixel_launch.c's text", len(parts) == 3 and all(len(part) > 300 and part in theirs for part in parts), [part[:80] for part in parts])
    for name in ("sum_bytes", "sum_words"):
        with open(f"{root}/golden/proved/{name}.ptx", "rb") as file:
            digest = hashlib.sha256(file.read()).hexdigest()
        say(f"it knows the hash of golden/proved/{name}.ptx", f'#define {name.upper()}_SHA256 "{digest}"' in ours, digest)


def simulated(program):
    """Each launch by the kernels' own PTX, on what the launcher had made for it."""
    with open(f"{out}/bytes", "wb") as file:
        file.write(bytes((i * 91 + 7) % 256 for i in range(700)))
    code, said = run(program, "--file", f"{out}/bytes", FAKE_CUDA_MEMORY=f"{out}/memory")
    states = [(line.split(" "), {}) for line in read(f"{out}/memory").splitlines() if not line.startswith("block")]
    at = -1
    for line in read(f"{out}/memory").splitlines():
        if line.startswith("block"):
            _, address, data = line.split(" ")
            states[at][1][int(address, 16)] = bytes.fromhex(data)
        else:
            at += 1
    wrong = []
    for (words, before), (_, after) in zip(states[::2], states[1::2]):
        _, name, context, results, count, blocks, block = words
        machine = ptxsim.Machine(*ptxsim.parse(f"{root}/golden/proved/{name}.ptx"))
        for address, data in before.items():
            machine.memory.write(address, data)
        entry = machine.functions[name]
        code_of = entry.code
        for index in range(int(blocks) * int(block)):
            # The simulator has blocks of one thread, so each thread gets its index as its block's number.
            entry.code = [line.replace("%ctaid.x", str(index)) for line in code_of]
            machine.run(name, [struct.pack("<Q", int(context, 16)), struct.pack("<Q", int(results, 16)), struct.pack("<I", int(count))])
        entry.code = code_of
        wrong += [(name, hex(address)) for address, data in after.items() if machine.memory.read(address, len(data)) != data]
    say(f"both kernels' PTX, simulated on its memory, leaves what the next launch finds ({len(states) // 2} launches)", code == 0 and len(states) == 4 and not wrong, (code, said, wrong))


def errors(program):
    small = f"{out}/bytes"
    calls = {"cuModuleLoadDataEx": 2, "cuModuleGetFunction": 2, "cuMemAllocManaged": 5, "cuLaunchKernel": 2, "cuCtxSynchronize": 2}
    names = re.findall(r"\{&cu\.\w+, \"(\w+?)(?:_v2)?\"\}", read(LAUNCHER))
    jobs = [(f"call {k} of {name} fails", {"FAKE_CUDA_FAIL": name, "FAKE_CUDA_FAIL_AT": str(k)}, f"{name}") for name in names for k in range(1, calls.get(name, 1) + 1)]
    for folder in ("changed", "nowhere", "broken"):
        os.makedirs(f"{out}/{folder}")
    for name in ("sum_bytes", "sum_words"):
        text = read(f"{root}/golden/proved/{name}.ptx")
        with open(f"{out}/changed/{name}.ptx", "w") as file:
            file.write(text.replace("add.u64", "sub.u64", 1) if name == "sum_words" else text)
    with open(f"{out}/broken/libcuda.so.1", "w") as file:
        file.write("not a library")
    jobs += [("a PTX file with one instruction changed", {"SUM_PTX": f"{out}/changed"}, "SHA-256"), ("no PTX file", {"SUM_PTX": f"{out}/nowhere"}, "can't open"),
             ("a driver that can't be opened", {"LD_LIBRARY_PATH": f"{out}/broken"}, "can't open libcuda"), ("memory at an address that isn't a multiple of 8", {"FAKE_CUDA_LOW": "1"}, "an address that the proof doesn't cover")]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        found = list(pool.map(lambda job: run(program, "--file", small, **job[1]), jobs))
    bad = [(what, code, said) for (what, _, text), (code, said) in zip(jobs, found) if code != 1 or text not in said or "  error " not in said or f"  {UNTOUCHED}, and" not in said]
    say(f"{len(jobs)} failures: an error each time, and the result is left alone", len(names) == 12 and not bad, bad[:3])


def is_refused(found, text):
    """Whether it gave an error for that reason, and left the result alone."""
    code, said = found
    return code == 1 and text in said and "  error " in said and f"  {UNTOUCHED}, and" in said


def guards(program):
    """Each case is refused, and isn't if the launcher doesn't look."""
    small = f"{out}/bytes"
    for number, (what, settings, text, old, new) in enumerate(GUARDS):
        source = read(LAUNCHER)
        assert source.count(old) == 1, (old, source.count(old))
        with open(f"{out}/careless_{number}.c", "w") as file:
            file.write(source.replace(old, new))
        careless = build(f"{out}/careless_{number}.c", f"{out}/careless_{number}", "-Wno-unused-variable", "-Wno-unused-but-set-variable")
        found, other = (run(one, "--file", small, **settings) for one in (program, careless))
        say(f"{what}: refused, and only since it looks", is_refused(found, text) and not is_refused(other, text), (found, other))
    code, said = run(program, "--file", small, FAKE_CUDA_STACK="16384")
    say("a stack that is just large enough: the sum", code == 0 and "  PASS  " in said, (code, said))


def lengths():
    with open(f"{out}/lengths.c", "w") as file:
        file.write("""#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
uint32_t launch_sum(const uint8_t *bytes, uint64_t length, uint64_t *sum);
int main(int count, char **words) { uint64_t sum = 5; (void)count; uint32_t error = launch_sum(NULL, strtoull(words[1], NULL, 0), &sum); printf("%u %llu\\n", error, (unsigned long long)sum); return 0; }
""")
    program = build(LAUNCHER, f"{out}/lengths", "-Werror", program=f"{out}/lengths.c")
    most = 2**40 - 2**15
    for what, length, wanted, text in ((f"2^40 - 2^15 bytes: on to the driver", most, "999 5", "cuInit"), ("one more: refused, and the driver isn't called", most + 1, f"{0xffffffff} 5", "more bytes than the proof covers"),
                                       ("2^64 - 1 bytes: refused", 2**64 - 1, f"{0xffffffff} 5", "more bytes than the proof covers")):
        code, said = run(program, str(length), FAKE_CUDA_FAIL="cuInit")
        say(what, wanted in said and text in said and ("cuInit" in said) == (length == most), said)


def wrong(number):
    _, old, new, shows = WRONG[number]
    text = read(LAUNCHER)
    assert text.count(old) == 1, (old, text.count(old))
    source = f"{out}/wrong_{number}.c"
    with open(source, "w") as file:
        file.write(text.replace(old, new))
    code, said = run(build(source, f"{out}/wrong_{number}", "-Wno-unused-variable", "-Wno-unused-but-set-variable"))
    return code != 0 and shows in said, said[:600] + said[-900:]


def main():
    global out
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = os.path.abspath(sys.argv[1])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(f"{out}/fake")
    subprocess.run(["cc", "-O2", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", f"{out}/fake/libcuda.so.1", f"{here}/fake_cuda.c"], check=True)
    same_text()
    program = build(LAUNCHER, f"{out}/sum_run", "-Werror")
    strict = build(LAUNCHER, f"{out}/sum_run_strict", "-Werror", "-fsanitize=undefined", "-fno-sanitize-recover=all")
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        plain, checked = pool.submit(run, program), pool.submit(run, strict)
        found = list(pool.map(wrong, range(len(WRONG))))
        for what, (code, said) in (("it gives the CPU's sum for 80 slices", plain.result()), ("and so it does when built to stop at undefined behavior", checked.result())):
            say(what, code == 0 and said.count("  PASS  ") == 80 and "ALL 80 PASS\n" in said, said[-1500:])
    simulated(program)
    code, said = run(f"{root}/scripts/gpu_sum.sh", GPU_SUM_OUT=f"{out}/report")
    say("scripts/gpu_sum.sh, on that driver", code == 0 and "ALL 80 PASS\n" in said and "report.txt" in said, said[-1500:])
    code, said = run(f"{root}/scripts/gpu_sum.sh", GPU_SUM_OUT=f"{out}/report", FAKE_CUDA_FAIL="cuLaunchKernel", FAKE_CUDA_FAIL_AT="3")
    say("and it is red if one launch fails", code == 1 and "79 passed, 1 FAILED" in said, said[-1500:])
    errors(program)
    guards(program)
    lengths()
    for (what, *_), (right, said) in zip(WRONG, found):
        say(f"found, {what}", right, said)
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
