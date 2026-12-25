#!/usr/bin/env python3
"""Proves the `f32` pixel kernel, and compiles the MIR that its verdict covers.

usage: check.py [WORK_DIR] [--broken]        (default: out/f32_pixel)

Puts the crates together (assemble.py), proves a program that calls the kernel (scripts/prove.py), which has to need no axioms, and has
rattle-ptx compile the verdict's MIR to WORK_DIR/pixel_f32.ptx, and what upstream's optimizer makes of it (tools/mir_optimize) to
WORK_DIR/optimized_f32.ptx. ptxas has to accept both without warnings.
With --broken it also breaks the code in eight ways, one at a time, and each has to be refused.
Needs scripts/setup.sh's environment and build/rattle-ptx (or RATTLE_PTX) and build/mir-optimize (or MIR_OPTIMIZE). Takes about a minute, and about a minute more with --broken.
"""
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import assemble
from assemble import here, one_lane, root

BROKEN = [
    ("the first thing is never tried", "single/src/cast.rt", "for number in 0..solids", "for number in 1..solids"),
    ("the sun has the sky's color", "single/src/pixel.rt", "paths.bask(&sun, self.sun)", "paths.bask(&sun, self.sky)"),
    ("one path is missing", "single/src/pixel.rt", "THROWS: u32 = 289", "THROWS: u32 = 288"),
    ("the tone curve is that of 256 paths", "single/src/mean.rt", "289.0 / 32.0", "8.0"),
    ("a bounce takes another's die", "single/src/pixel.rt", "dice.die(noise, at, 9)", "dice.die(noise, at, 8)"),
    ("the table of sines is a little off", "single/src/dice.rt", "454 * face", "452 * face"),
    ("a ball is taken for a block", "single/src/cast.rt", "Shape::Ball { .. } => true", "Shape::Ball { .. } => false"),
    ("a path that meets nothing is taken for one that does", "single/src/surfaces.rt", "&surfaces[number]", "&surfaces[0]"),
]


def main():
    options = [word for word in sys.argv[1:] if word.startswith("--")]
    places = [word for word in sys.argv[1:] if not word.startswith("--")]
    if len(places) > 1 or set(options) - {"--broken"}:
        sys.exit(__doc__)
    work = os.path.abspath(places[0] if places else f"{root}/out/f32_pixel")
    os.environ.setdefault("THREADS", "4")
    for name in ("optics", "lemmas", "lanes", "single", "out", "broken"):
        shutil.rmtree(f"{work}/{name}", ignore_errors=True)
    assemble.assemble(work)
    crates = [f"optics={work}/optics", f"lemmas={work}/lemmas,optics", f"lanes={work}/lanes", f"single={work}/single,optics,lemmas,lanes",
              f"f32_program={here}/program,optics,single"]
    subprocess.run([sys.executable, f"{root}/scripts/prove.py", f"{work}/out", *crates], check=True)
    if os.path.exists(f"{work}/out/f32_program.mir.axioms"):
        sys.exit("the verdict rests on axioms")
    mir = f"{work}/out/f32_program.mir"
    subprocess.run([os.environ.get("MIR_OPTIMIZE", f"{root}/build/mir-optimize"), mir, f"{work}/optimized.mir"], check=True)
    for name, given in (("pixel_f32", mir), ("optimized_f32", f"{work}/optimized.mir")):
        ptx = f"{work}/{name}.ptx"
        subprocess.run([os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx"), "--verdict", given, "--kernel", "single::pixel_kernel",
                        "--entry", "pixel_f32", "--output", ptx], check=True)
        for target in ("sm_75", "sm_89"):
            done = subprocess.run(["ptxas", f"-arch={target}", "-o", f"{work}/{name}.{target}.cubin", ptx], capture_output=True, text=True)
            if done.returncode or done.stdout or done.stderr:
                sys.exit(f"ptxas for {target}: {done.stdout}{done.stderr}")
        print(f"ptxas accepts {ptx} for sm_75 and sm_89")
    if "--broken" in options:
        one_lane.BELOW.clear()
        one_lane.BELOW.update({"optics": [], "lemmas": ["optics"], "lanes": [], "single": ["optics", "lemmas", "lanes"]})
        with ThreadPoolExecutor(3) as pool:
            answers = list(pool.map(lambda number: one_lane.refused(work, number, BROKEN), range(len(BROKEN))))
        print("\n".join(line for line, _ in answers))
        if not all(good for _, good in answers):
            sys.exit("a broken version wasn't refused by its theorem")


if __name__ == "__main__":
    main()
