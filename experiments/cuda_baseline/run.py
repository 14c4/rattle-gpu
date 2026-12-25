#!/usr/bin/env python3
"""Times the proved BVH renderer against CUDA on this machine's NVIDIA GPU. README.md says what is compared, and why.

usage: run.py quick                 is everything here, and does every kernel give the right picture?
       run.py scale                 how the time grows with the picture
       run.py final                 the benchmark, as config.json has it. It refuses if anything here isn't as it was committed
       run.py tune                  how the designs of cuda_best and cuda_cubql were chosen. It needs build.py candidates, and changes nothing

Needs Linux or WSL2, Python 3, gcc and g++, and NVIDIA's driver. No CUDA toolkit and no Rattle. Close whatever else uses the GPU.
It prints a report and writes it to out/cuda_baseline/STEP-TIME.txt, with every single measurement in STEP-TIME.jsonl beside it.
"""
import hashlib
import json
import math
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
import time

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, here)
import check_cpu  # noqa: E402
import pictures  # noqa: E402

out = os.environ.get("CUDA_BASELINE_OUT", f"{root}/out/cuda_baseline")
work, candidates = f"{out}/run", f"{out}/candidates"
SCENES = ["stairs", "town"]


def load(name):
    with open(f"{here}/{name}") as file:
        return json.load(file)


CONFIG, LIMITS, PICTURES = load("config.json"), load("limits.json")["limits"], load("gpu/pictures.json")


class Kernel:
    """What config.json says of one: its PTX, its entry, which tree it reads if it's one of cuda_best's, and whether its picture has to be exact."""

    def __init__(self, name, said=None):
        said = said or CONFIG["kernels"][name]
        self.name, self.entry, self.tree, self.exact = name, said["entry"], said.get("tree"), said["exact"]
        self.ptx = os.path.join(root, said["ptx"])


class Report:
    def __init__(self, step):
        os.makedirs(work, exist_ok=True)
        # No run writes over another's.
        name = f"{out}/{step}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
        self.path = f"{name}.txt"
        self.text, self.raw = open(self.path, "w"), open(f"{name}.jsonl", "w")

    def say(self, text=""):
        print(text, flush=True)
        self.text.write(text + "\n")
        self.text.flush()

    def keep(self, **said):
        self.raw.write(json.dumps(said) + "\n")
        self.raw.flush()


def smi(*fields):
    """What nvidia-smi says of each, one at a time, since WSL2 doesn't answer all."""
    program = shutil.which("nvidia-smi") or "/usr/lib/wsl/lib/nvidia-smi"
    said = {}
    for field in fields:
        try:
            done = subprocess.run([program, "-i", "0", f"--query-gpu={field}", "--format=csv,noheader"], capture_output=True, text=True, timeout=20)
            said[field] = done.stdout.strip() if done.returncode == 0 else "not said"
        except (OSError, subprocess.TimeoutExpired):
            said[field] = "not said"
    return said


def git(*words):
    done = subprocess.run(["git", "-C", root, *words], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def sha256(path):
    with open(path, "rb") as file:
        return hashlib.sha256(file.read()).hexdigest()


def prepare(kernels, sizes):
    """Builds the launcher and the scenes. The same steps on any machine give the same scenes."""
    os.makedirs(work, exist_ok=True)
    for program in ("gcc", "g++"):
        if not shutil.which(program):
            sys.exit(f"no {program}; on Ubuntu: sudo apt install build-essential")
    subprocess.run(["gcc", "-O2", "-o", f"{work}/bench", f"{here}/bench.c", "-ldl"], check=True)
    trees = sorted({it.tree for it in kernels if it.tree})
    if trees:
        # x86-64's own instructions are enough for this one: no fused operations, so the tree is the same on any machine.
        subprocess.run(["g++", "-std=c++17", "-O2", "-ffp-contract=off", "-Wno-unknown-pragmas", "-I", f"{here}/cubql", "-o", f"{work}/convert", f"{here}/convert.cpp"], check=True)
    for scene in SCENES:
        for size in sizes:
            dump = f"{work}/{scene}.{size}.dump"
            check_cpu.scene_dump(scene, size, dump)
            for tree in trees:
                subprocess.run([f"{work}/convert", dump, tree, f"{work}/{scene}.{size}.{tree}.dump"], check=True, stdout=subprocess.DEVNULL)


def about(report, kernels, step):
    probe = subprocess.run([f"{work}/bench", "--probe", *(it.ptx for it in kernels)], capture_output=True, text=True, env=environment())
    if probe.returncode:
        sys.exit(probe.stderr)
    device = json.loads(probe.stdout)
    said = smi("name", "driver_version", "memory.total", "power.limit", "clocks.max.sm", "clocks.max.memory", "display_active")
    with open("/proc/cpuinfo") as file:
        processor = next((line.split(":")[1].strip() for line in file if line.startswith("model name")), "unknown")
    changed = git("status", "--porcelain", "--", ".")
    report.say(f"rattle-gpu, the proved BVH renderer against CUDA: {step}")
    report.say(f"date       {time.strftime('%Y-%m-%dT%H:%MZ', time.gmtime())}")
    report.say(f"commit     {git('rev-parse', 'HEAD') or 'unknown'}{', with changes' if changed else ''}")
    report.say(f"system     {platform.release()}, {processor}")
    report.say(f"gpu        {device['device']}, {device['multiprocessors']} multiprocessors, compute capability {device['capability']}")
    report.say(f"driver     {said['driver_version']}, for CUDA {device['cuda']}. A limit on a kernel's time: {'yes' if device['time_limit'] else 'no'}")
    report.say("nvidia-smi " + ", ".join(f"{name} {value}" for name, value in said.items() if name not in ("name", "driver_version")))
    report.say("PTX        " + "\n           ".join(f"{it.name:24} {sha256(it.ptx)[:16]}  {'' if device['loads'][it.ptx] else 'THE DRIVER REFUSES IT'}" for it in kernels))
    report.keep(kind="about", device=device, smi=said, commit=git("rev-parse", "HEAD"), changed=changed, processor=processor, kernel=platform.release(),
                ptx={it.name: sha256(it.ptx) for it in kernels}, config=CONFIG)
    refused = [it.name for it in kernels if not device["loads"][it.ptx]]
    if refused:
        report.say(probe.stderr)
        sys.exit(f"the driver doesn't take the PTX of {', '.join(refused)}")


def environment():
    # Where WSL2 keeps the driver.
    known = os.environ.get("LD_LIBRARY_PATH")
    return dict(os.environ, LD_LIBRARY_PATH=f"{known}:/usr/lib/wsl/lib" if known else "/usr/lib/wsl/lib")


class Judge:
    """Checks each process's picture. An exact one has to have the reference's bytes. Another is compared with a picture that has them."""

    def __init__(self, report):
        self.report, self.exact, self.known, self.names, self.wrong = report, {}, {}, {}, []

    def look(self, kernel, scene, size, said, path):
        with open(path, "rb") as file:
            picture = file.read()
        key, digest, faults = f"{scene} {size}", hashlib.sha256(picture).hexdigest(), []
        if not said["same_output"]:
            faults.append("not every launch gave the same picture")
        if digest == PICTURES[key]:
            self.exact[key] = picture
        elif kernel.exact:
            faults.append("not the proved kernel's bytes")
        elif key not in self.exact:
            faults.append("there is no exact picture yet to compare it with")
        else:
            seen = self.known.get((key, digest))
            if seen is None:
                seen = pictures.compare(picture, self.exact[key])
                self.known[key, digest] = seen
                self.report.keep(kind="picture", kernel=kernel.name, scene=scene, size=size, sha256=digest, said=seen)
            self.names.setdefault((key, digest), set()).add(kernel.name)
            faults += pictures.faults(seen, LIMITS)
        for fault in faults:
            self.wrong.append(f"{kernel.name} {key}: {fault}")
            self.report.say(f"WRONG  {self.wrong[-1]}")
        return digest, not faults


def measure(report, judge, kernel, scene, size, launches, round_number, ends):
    dump = f"{work}/{scene}.{size}{'.' + kernel.tree if kernel.tree else ''}.dump"
    path = f"{work}/{kernel.name}.{scene}.{size}.rgb"
    before = smi("clocks.sm", "clocks.mem", "temperature.gpu", "power.draw")
    try:
        done = subprocess.run([f"{work}/bench", kernel.ptx, kernel.entry, dump, "--out", path, "--launches", str(launches), "--warm", str(CONFIG["warm_up"]),
                               "--block", str(CONFIG["block"]), "--stack", str(CONFIG["stack"]), "--ends", str(ends)], capture_output=True, text=True, env=environment(), timeout=1800)
    except subprocess.TimeoutExpired:
        judge.wrong.append(f"{kernel.name} {scene} {size}: still running after 1800 s")
        return None
    after = smi("clocks.sm", "clocks.mem", "temperature.gpu", "power.draw")
    if done.returncode:
        judge.wrong.append(f"{kernel.name} {scene} {size}: {done.stderr.strip()}")
        report.say(f"WRONG  {judge.wrong[-1]}")
        return None
    said = json.loads(done.stdout)
    digest, right = judge.look(kernel, scene, size, said, path)
    report.keep(kind="process", kernel=kernel.name, scene=scene, size=size, round=round_number, right=right, sha256=digest, before=before, after=after, said=said)
    return said if right else None


def rounds(report, judge, kernels, scenes, sizes, count, launches, ends=0):
    """Each round starts every kernel once on every scene and size, in another order. Gives {(kernel, scene, size): [what bench said, by round]}."""
    order, found, started = random.Random(CONFIG["seed"]), {}, time.time()
    # Pictures that aren't exact are compared with one that is, so that one comes first.
    exact = next((it for it in kernels if it.exact), None)
    for number in range(count):
        for scene in scenes:
            for size in sizes:
                turn = list(kernels)
                order.shuffle(turn)
                if f"{scene} {size}" not in judge.exact and exact:
                    turn.sort(key=lambda it: it is not exact)
                for kernel in turn:
                    said = measure(report, judge, kernel, scene, size, launches, number, ends)
                    found.setdefault((kernel.name, scene, size), []).append(said)
                    if sys.stderr.isatty():
                        print(f"\r{time.time() - started:5.0f} s  round {number + 1} of {count}: {scene} {size} {kernel.name}        ", end="", file=sys.stderr, flush=True)
    if sys.stderr.isatty():
        print("\r" + " " * 78 + "\r", end="", file=sys.stderr)
    return found


# ---- Statistics. A round is one measurement: the median of its process's launches


def per_round(runs, what="gpu"):
    return [None if it is None else statistics.median(it[what]) if isinstance(it[what], list) else it[what] for it in runs]


def interval(values, seed=1, draws=10000):
    """95%, for the median, by drawing rounds again."""
    if len(values) < 3:
        return min(values), max(values)
    draw = random.Random(seed)
    medians = sorted(statistics.median(draw.choices(values, k=len(values))) for _ in range(draws))
    return medians[int(0.025 * draws)], medians[int(0.975 * draws) - 1]


def ratio(runs, one, other, what="gpu"):
    """How many times as long `one` takes: the median over the rounds, each against the other of the same round, and its interval."""
    pairs = [a / b for a, b in zip(per_round(runs[one], what), per_round(runs[other], what)) if a and b]
    return (statistics.median(pairs), *interval(pairs)) if pairs else None


def geometric_mean(values):
    return math.exp(sum(map(math.log, values)) / len(values))


def ms(value):
    return f"{value * 1e3:.3f}"


def table(report, runs, names, scene, size, first):
    report.say(f"\n{scene} {size}, the kernel's time by CUDA events, in ms: the median of {len(runs[first, scene, size])} rounds")
    report.say(f"  {'':24} {'median':>10} {'95% interval':>23} {'least':>10} {'most':>10}   / {first} (95%)")
    for name in names:
        values = [it for it in per_round(runs[name, scene, size]) if it is not None]
        if not values:
            report.say(f"  {name:24} no right picture")
            continue
        low, high = interval(values)
        against = ratio(runs, (name, scene, size), (first, scene, size))
        report.say(f"  {name:24} {ms(statistics.median(values)):>10} {ms(low):>11} {ms(high):>11} {ms(min(values)):>10} {ms(max(values)):>10}"
                   + (f"   {against[0]:.3f} ({against[1]:.3f} to {against[2]:.3f})" if against else ""))


def others(report, runs, names, scene, size):
    report.say(f"\n{scene} {size}, other times, in ms: medians")
    report.say(f"  {'':24} {'host':>10} {'compile':>10} {'upload':>10} {'download':>10} {'cold':>10} {'warm':>10}   an empty kernel, by events and by host")
    for name in names:
        kept = [it for it in runs[name, scene, size] if it]
        if kept:
            said = {what: statistics.median(per_round(kept, what)) for what in ("host", "compile", "upload", "download", "cold", "warm", "empty_gpu", "empty_host")}
            report.say(f"  {name:24} " + " ".join(f"{ms(said[what]):>10}" for what in ("host", "compile", "upload", "download", "cold", "warm"))
                       + f"   {ms(said['empty_gpu'])}  {ms(said['empty_host'])}")


def shown_pictures(report, judge, kernels):
    report.say("\nPictures")
    report.say(f"  {', '.join(it.name for it in kernels if it.exact)}: {'see WRONG' if any(it.split()[0] in [k.name for k in kernels if k.exact] for it in judge.wrong) else "the bytes of the CPU's picture, in every process"}")
    for (key, digest), said in sorted(judge.known.items()):
        report.say(f"  not exact, {key}, sha256 {digest[:16]}, from {', '.join(sorted(judge.names[key, digest]))}")
        for channel, numbers in said.items():
            report.say(f"    {channel:6} {pictures.line(numbers)}")
    report.say(f"  limits: {', '.join(f'{name} {limit:g}' for name, limit in LIMITS.items())}")


def finish(report, judge, optional=()):
    """Exits with an error if anything went wrong, but for the kernels that a step may refuse."""
    serious = [it for it in judge.wrong if it.split()[0] not in optional]
    if judge.wrong and not serious:
        report.say("\nThese were refused, and not chosen:")
        for it in judge.wrong:
            report.say(f"  {it}")
    elif judge.wrong:
        report.say("\nSOMETHING FAILED:")
        for it in judge.wrong:
            report.say(f"  {it}")
    else:
        report.say("\nEvery picture passed, from every launch that was timed.")
    print(f"wrote {report.path}")
    return bool(serious)


# ---- The steps


def quick():
    kernels = [Kernel(name) for name in CONFIG["kernels"]]
    sizes = ["320x240", CONFIG["headline"]]
    prepare(kernels, sizes)
    report = Report("quick")
    about(report, kernels, "a quick look, and no benchmark")
    judge = Judge(report)
    runs = rounds(report, judge, kernels, SCENES, sizes, 1, 2, 1)
    for scene in SCENES:
        for size in sizes:
            table(report, runs, [it.name for it in kernels], scene, size, "tree_proved")
    others(report, runs, [it.name for it in kernels], SCENES[-1], CONFIG["headline"])
    shown_pictures(report, judge, kernels)
    return finish(report, judge)


def candidate(tree, flags):
    """A design of cuda_best: a tree, and the walk for it."""
    return Kernel(f"{tree}.{flags}", {"ptx": f"{candidates}/{check_cpu.WALKS[tree]}.{flags}.ptx", "entry": "cuda_best", "tree": tree, "exact": False})


def tune():
    """First cuBQL's best design, with nvcc's own flags, then its flags, then that against the walk by hand, whose flags the first tune chose (E122).
    What's within `close` of the best is measured again, more often."""
    said, size = CONFIG["tune"], CONFIG["headline"]
    exact, by_hand = Kernel("cuda_same"), candidate(*said["by_hand"])
    everything = [by_hand, *(candidate(tree, flags) for tree in said["cubql"] for flags in said["flags"])]
    if not all(os.path.exists(it.ptx) for it in everything):
        sys.exit("the candidates' PTX isn't there. `build.py candidates` makes it")
    prepare(everything, [size])
    report = Report("tune")
    about(report, [exact, *everything], "choosing cuda_best and cuda_cubql, and no benchmark")
    judge = Judge(report)

    def contest(kernels, count, what):
        report.say(f"\n== {what}: {len(kernels)} of them, {count} rounds of {said['launches']} launches")
        runs = rounds(report, judge, [exact, *kernels], SCENES, [size], count, said["launches"])
        for scene in SCENES:
            table(report, runs, ["cuda_same", *(it.name for it in kernels)], scene, size, "cuda_same")
        scores = {}
        for it in kernels:
            if all(None not in runs[it.name, scene, size] for scene in SCENES):
                scores[it] = geometric_mean([ratio(runs, (it.name, scene, size), ("cuda_same", scene, size))[0] for scene in SCENES])
        if not scores:
            sys.exit("no candidate gave a right picture")
        report.say("\nscore: the geometric mean over the scenes of the time as a share of cuda_same's")
        for it, score in sorted(scores.items(), key=lambda pair: pair[1]):
            report.say(f"  {it.name:24} {score:.4f}")
        return scores

    def best_of(kernels, what):
        scores = contest(kernels, said["rounds"], what)
        near = [it for it, score in scores.items() if score <= min(scores.values()) * (1 + said["close"])]
        if len(near) > 1:
            scores = contest(near, said["rounds_again"], f"{what}, again for those within {said['close']:.0%} of the best")
        return min(scores, key=scores.get)

    tree = best_of([candidate(tree, "default") for tree in said["cubql"]], "designs with cuBQL").tree
    cubql = best_of([candidate(tree, flags) for flags in said["flags"]], f"flags of {tree}")
    scores = contest([by_hand, cubql], said["rounds_again"], "cuBQL and the walk by hand")
    best = min(scores, key=scores.get)
    report.say(f"\nCHOSEN: cuda_cubql is {cubql.name}, and cuda_best is {best.name}")
    report.keep(kind="chosen", cubql=cubql.name, best=best.name)
    shown_pictures(report, judge, [exact, *everything])
    return finish(report, judge, {it.name for it in everything})


def scale():
    said = CONFIG["scale"]
    kernels = [Kernel(name) for name in said["kernels"]]
    prepare(kernels, said["sizes"])
    report = Report("scale")
    about(report, kernels, "how the time grows with the picture")
    judge = Judge(report)
    runs = rounds(report, judge, kernels, SCENES, said["sizes"], said["rounds"], said["launches"])
    for scene in SCENES:
        report.say(f"\n{scene}: ms, and ns for a pixel. If the GPU did as much at once for one size as for the next, the second would stay as it is")
        report.say("  " + " " * 24 + "".join(f"{size:>24}" for size in said["sizes"]))
        for kernel in kernels:
            line = f"  {kernel.name:24}"
            for size in said["sizes"]:
                values = [it for it in per_round(runs[kernel.name, scene, size]) if it is not None]
                width, height = map(int, size.split("x"))
                line += f"{ms(statistics.median(values)):>13}{statistics.median(values) * 1e9 / (width * height):>11.1f}" if values else f"{'-':>24}"
            report.say(line)
        for size in said["sizes"]:
            against = [f"{kernel.name} {found[0]:.3f} ({found[1]:.3f} to {found[2]:.3f})" for kernel in kernels[1:]
                       if (found := ratio(runs, (kernels[0].name, scene, size), (kernel.name, scene, size)))]
            report.say(f"  {size}: {kernels[0].name} takes as many times as long as " + ", ".join(against))
    shown_pictures(report, judge, kernels)
    return finish(report, judge)


def final():
    """The benchmark. Nothing can be chosen here: config.json has it all, and the commit has config.json."""
    if git("status", "--porcelain", "--", "experiments/cuda_baseline", "kernels/bvh_pixel/gpu", "experiments/bvh_speed/gpu", "golden") != "":
        sys.exit("something here isn't as it was committed, so this wouldn't be the frozen benchmark. See git status")
    chain = CONFIG["chain"]
    if not CONFIG.get("frozen") or any(name not in CONFIG["kernels"] for name in [*chain, "cuda_cubql", "tree_4"]):
        sys.exit("config.json isn't frozen yet: it has no cuda_best, which `run.py tune` is for")
    kernels = [Kernel(name) for name in CONFIG["kernels"]]
    names, sizes = [it.name for it in kernels], [CONFIG["headline"], CONFIG["continuity"]]
    prepare(kernels, sizes)
    report = Report("final")
    about(report, kernels, f"the benchmark, {CONFIG['rounds']} rounds of {CONFIG['launches']} launches after {CONFIG['warm_up']} to warm up")
    judge = Judge(report)
    runs = rounds(report, judge, kernels, SCENES, sizes, CONFIG["rounds"], CONFIG["launches"], CONFIG["ends"])
    for size in sizes:
        for scene in SCENES:
            table(report, runs, names, scene, size, chain[-1])
            whole = ratio(runs, (chain[0], scene, size), (chain[-1], scene, size))
            if whole and max(whole[2] - whole[0], whole[0] - whole[1]) > CONFIG["widest"] * whole[0]:
                report.say(f"  INCONCLUSIVE: the interval of {chain[0]} / {chain[-1]} reaches more than {CONFIG['widest']:.0%} to one side. Run it all again, and keep both reports")
    report.say("\nThe parts of the ratio, each measured round by round. They describe these six programs, and don't isolate a compiler or the price of a proof")
    for size in sizes:
        for scene in SCENES:
            report.say(f"  {scene} {size}")
            for one, other in [(chain[0], "tree_4"), *zip(chain, chain[1:]), (chain[0], "cuda_best_strict"), (chain[0], "cuda_cubql"), ("cuda_cubql", chain[-1]), (chain[0], chain[-1])]:
                found = ratio(runs, (one, scene, size), (other, scene, size))
                if found:
                    report.say(f"    {one + ' / ' + other:36} {found[0]:.3f}   ({found[1]:.3f} to {found[2]:.3f})")
    for size in sizes:
        for scene in SCENES:
            others(report, runs, names, scene, size)
    shown_pictures(report, judge, kernels)
    return finish(report, judge)


if __name__ == "__main__":
    steps = {"quick": quick, "tune": tune, "scale": scale, "final": final}
    if sys.argv[1:2] == [] or sys.argv[1] not in steps or len(sys.argv) > 2:
        sys.exit(__doc__)
    sys.exit(steps[sys.argv[1]]())
