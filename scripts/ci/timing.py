#!/usr/bin/env python3
"""Measures scripts/check.sh from outside, for the CI. It only reads /proc and files, and no result rests on it.

usage: timing.py sample DIR        until it gets a signal: a line a second to DIR/machine.tsv, and at the end DIR/processes.tsv with each run of antt and rattle
       timing.py report DIR        those and DIR/stages.tsv, which check.sh writes, as Markdown. Needs Python 3.13, as tests/refinement/run.py does

A process that ends within a second may be missed, and what one used in its last second is. The stages' processor time is exact.
"""
import os
import re
import signal
import sys
import time

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WATCHED = {"antt", "rattle"}


def read(path):
    with open(path, errors="replace") as file:
        return file.read()


def processes():
    """(pid, start) of each watched process: its processor time in seconds, the most memory that it had in MB, and its arguments."""
    ticks, found = os.sysconf("SC_CLK_TCK"), {}
    for pid in filter(str.isdigit, os.listdir("/proc")):
        try:
            name, _, rest = read(f"/proc/{pid}/stat").partition("(")[2].rpartition(")")
            if name not in WATCHED:
                continue
            fields = rest.split()
            peak = re.search(r"VmHWM:\s+(\d+)", read(f"/proc/{pid}/status"))
            words = read(f"/proc/{pid}/cmdline").split("\0")
            found[pid, fields[19]] = ((int(fields[11]) + int(fields[12])) / ticks, int(peak[1]) // 1024 if peak else 0, name, " ".join(words[1:3])[:300])
        except (OSError, IndexError):  # it has just ended
            pass
    return found


def machine():
    """Processor time since the start, busy and in all, and the MB of memory that are free to use."""
    times = [int(word) for word in read("/proc/stat").split("\n", 1)[0].split()[1:9]]
    return sum(times) - times[3] - times[4], sum(times), int(re.search(r"MemAvailable:\s+(\d+)", read("/proc/meminfo"))[1]) // 1024


def sample(place):
    os.makedirs(place, exist_ok=True)
    going = True

    def stop(*_):
        nonlocal going
        going = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    seen, before = {}, machine()
    with open(f"{place}/machine.tsv", "w") as file:
        while going:
            time.sleep(1)
            now, after = time.time(), machine()
            file.write(f"{now:.1f}\t{(after[0] - before[0]) / max(after[1] - before[1], 1):.3f}\t{after[2]}\n")
            file.flush()
            before = after
            for key, (used, peak, name, words) in processes().items():
                began = seen[key][0] if key in seen else now
                seen[key] = (began, now, used, max(peak, seen[key][3] if key in seen else 0), name, words)
    with open(f"{place}/processes.tsv", "w") as file:
        for began, ended, used, peak, name, words in sorted(seen.values()):
            file.write(f"{began:.1f}\t{ended:.1f}\t{used:.2f}\t{peak}\t{name}\t{words}\n")


def rows(path):
    return [line.split("\t") for line in read(path).splitlines()] if os.path.exists(path) else []


def report(place):
    sys.dont_write_bytecode = True
    stages = [(name, float(began), float(ended), float(used), status) for name, began, ended, used, status in rows(f"{place}/stages.tsv")]
    seconds = [(float(at), float(busy), int(free)) for at, busy, free in rows(f"{place}/machine.tsv")]
    runs = [(float(began), float(ended), float(used), int(peak), name, words) for began, ended, used, peak, name, words in rows(f"{place}/processes.tsv")]
    model = re.search(r"model name\s*: (.*)", read("/proc/cpuinfo"))
    print(f"### Times\n\n{os.cpu_count()} processors, {model[1] if model else 'unknown'}\n")
    if stages:
        first = stages[0][1]
        print("| Stage | From (min) | Took (min) | Processor time (min) | Processors busy | Least free memory (GB) | Exit |\n|---|---|---|---|---|---|---|")
        for name, began, ended, used, status in sorted(stages, key=lambda stage: stage[1]):
            inside = [(busy, free) for at, busy, free in seconds if began <= at <= ended]
            busy = f"{100 * sum(busy for busy, _ in inside) / len(inside):.0f}%" if inside else ""
            free = f"{min(free for _, free in inside) / 1024:.1f}" if inside else ""
            print(f"| {name} | {(began - first) / 60:.1f} | {(ended - began) / 60:.1f} | {used / 60:.1f} | {busy} | {free} | {status} |")
    # tests/refinement/run.py isn't changed for this: its folders say which proof AnTT is at.
    sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
    import run
    names, proofs = sorted((proof[0] for proof in run.PROOFS), key=len, reverse=True), {}
    for began, ended, used, peak, name, words in runs:
        found = re.search(r"/out/refinement/(\w+)", words)
        if name == "antt" and found:
            proof = next((one for one in names if found[1] == one or found[1].startswith(f"{one}_")), found[1])
            old = proofs.get(proof, (began, ended, 0, 0, 0))
            proofs[proof] = (min(old[0], began), max(old[1], ended), old[2] + ended - began, old[3] + used, max(old[4], peak))
    if proofs:
        print("\n### AnTT in tests/refinement/run.py, by proof\n\nThose marked are checked one at a time (`HEAVY`). Runs of under a second may be missing.\n")
        print("| Proof | One at a time | Ran for (min) | Processor time (min) | Most memory (GB) | First to last (min) |\n|---|---|---|---|---|---|")
        for proof, (began, ended, ran, used, peak) in sorted(proofs.items(), key=lambda item: -item[1][2]):
            print(f"| {proof} | {'yes' if proof in run.HEAVY else ''} | {ran / 60:.1f} | {used / 60:.1f} | {peak / 1024:.1f} | {(ended - began) / 60:.1f} |")
        for what, some in (("one at a time", [value for name, value in proofs.items() if name in run.HEAVY]), ("the others", [value for name, value in proofs.items() if name not in run.HEAVY])):
            print(f"\nIn all, {what}: {sum(value[2] for value in some) / 60:.1f} min, {sum(value[3] for value in some) / 60:.1f} min of processor time.")


if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] not in ("sample", "report"):
        sys.exit(__doc__)
    {"sample": sample, "report": report}[sys.argv[1]](sys.argv[2])
