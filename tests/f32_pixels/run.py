#!/usr/bin/env python3
"""Compares the optimized PTX of an `f32` pixel kernel with the CPU, in the simulator, on a few pixels (docs/EVIDENCE.md, E126).

usage: run.py f32_pixel|bvh_pixel [INDEX...]        (after that kernel's check.py and make_gpu_files.py, in out/KERNEL. About a minute on 4 cores)

No proof connects the MIR that upstream's optimizer writes to the MIR of the verdict, and the proof of the PTX starts from the first (C36, C38). So a mistake of the optimizer has a
proof too, and only a run can show it. This runs the PTX that check.py has just made on the memory of `stairs`, and for the kernel with a tree on that of `town` too, at 64 x 48, and
wants the bytes of the CPU's pixels. Those are the same source's on this machine, as make_gpu_files.py has just made them again. Its build uses an optimizer too. One without any gave the same
pictures when this was written (E126).

It also wants every function of the file to run but two, NOT_RUN, and it has to find a kernel that takes 288 paths for a pixel in place of 289. AnTT accepts the proof of that one.
This is a test of these pixels, and no proof. Needs scripts/setup.sh's environment.
"""
import concurrent.futures
import gzip
import multiprocessing
import os
import re
import sys

sys.dont_write_bytecode = True
root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, f"{root}/tools")
import ptxsim

# For each kernel its file, and for each scene the pixels: one row after another, 64 in each. PATHS_SHOW is where one path less gives another color, which it does for a third of the pixels.
KERNELS = {"f32_pixel": ("optimized_f32", {"stairs": [558, 1700, 2285]}), "bvh_pixel": ("tree_proved", {"stairs": [558, 2285], "town": [1700]})}
PATHS_SHOW = {"f32_pixel": ("stairs", 558), "bvh_pixel": ("stairs", 558)}
# What none of these pixels runs: the way in `f64` for a sine or cosine that `f32` can't round for sure. Any other function has to run.
NOT_RUN = re.compile(r"f_core__num__elementary__narrow__(?:sin|cos)_by_f64_\d+")
PATHS = re.compile(r"(    mov\.b32 %r\d+, )0x00000121;")  # 289


def unpacked(path):
    with gzip.open(path, "rt") as file:
        return file.read()


def memory(kernel, scene):
    """The scene in memory and the CPU's pixels, put together as the scripts that run the kernel on a GPU do."""
    with open(f"{root}/golden/stairs_64x48.dump") as file:
        golden = file.read().split("\n")
    if kernel == "f32_pixel":
        lines = unpacked(f"{root}/kernels/f32_pixel/gpu/64x48.gz").split("\n")
        return "\n".join([*lines[:8], *golden[4:8], *lines[8:]])
    files = f"{root}/experiments/bvh_speed/gpu/tree_4.{scene}"
    return unpacked(f"{files}.64x48.world.gz") + unpacked(f"{files}.memory.gz") + golden[7] + "\n" + unpacked(f"{files}.64x48.pixels.gz")


def simulated(job):
    """A pixel's color by the PTX, the CPU's, how many instructions it took, and which functions ran."""
    ptx, text, index = job
    machine, ran, run = ptxsim.Machine(*ptxsim.parse(ptx)), set(), ptxsim.Machine.run

    def noted(self, name, args):
        ran.add(name)
        return run(self, name, args)

    ptxsim.Machine.run = noted
    try:
        dump = ptxsim.read_dump(text)
        for region in dump.regions:
            machine.memory.write(*region)
        size = ptxsim.element_size(dump.scalars)
        got = ptxsim.run_entry(machine, dump, [index])
        return got, dump.results[size * index:size * (index + 1)], machine.steps, ran & machine.functions.keys(), set(machine.functions)
    finally:
        ptxsim.Machine.run = run


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in KERNELS:
        sys.exit(__doc__)
    kernel = sys.argv[1]
    name, scenes = KERNELS[kernel]
    if sys.argv[2:]:
        scenes = {scene: list(map(int, sys.argv[2:])) for scene in scenes}
    ptx, wrong = f"{root}/out/{kernel}/{name}.ptx", f"{root}/out/{kernel}/{name}_288_paths.ptx"
    with open(ptx) as file:
        text = file.read()
    if len(PATHS.findall(text)) != 1:
        sys.exit(f"{ptx} has no number of paths, or more than one, so this can't tell what a wrong one gives")
    with open(wrong, "w") as file:
        file.write(PATHS.sub(r"\g<1>0x00000120;", text))
    texts = {scene: memory(kernel, scene) for scene in scenes}
    pixels = [(scene, index) for scene in scenes for index in scenes[scene]]
    jobs = [(ptx, texts[scene], index) for scene, index in pixels] + [(wrong, texts[PATHS_SHOW[kernel][0]], PATHS_SHOW[kernel][1])]
    bad, ran, there = 0, set(), set()
    with concurrent.futures.ProcessPoolExecutor(os.cpu_count(), multiprocessing.get_context("spawn")) as pool:
        *found, (other, cpu, _, _, _) = pool.map(simulated, jobs)
    for (scene, index), (got, want, steps, some, functions) in zip(pixels, found):
        bad += got != want
        ran, there = ran | some, there | functions
        print(f"  {name}, pixel {index} of {scene}: {got.hex()}, " + ("as the CPU" if got == want else f"and the CPU has {want.hex()}: WRONG") + f" ({steps} steps)")
    missed = sorted(there - ran)
    surprise = [one for one in missed if not NOT_RUN.fullmatch(one)]
    bad += bool(surprise)
    print(f"  {len(ran)} of {len(there)} functions ran, the entry among them" + (f". Not tested here: {', '.join(missed)}" if missed else "") + (f". WRONG: {', '.join(surprise)}" if surprise else ""))
    bad += other == cpu
    print("  with 288 paths in place of 289, " + (f"another color: {other.hex()}" if other != cpu else f"pixel {PATHS_SHOW[kernel][1]} looks the same: WRONG"))
    print(f"{kernel}: " + (f"{bad} problems" if bad else f"{len(found)} pixels equal the CPU's bytes"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
