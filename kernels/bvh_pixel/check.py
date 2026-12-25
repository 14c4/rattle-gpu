#!/usr/bin/env python3
"""Proves the `f32` pixel kernel with a tree, and compiles the MIR that its verdict covers.

usage: check.py [WORK_DIR] [--broken]        (default: out/bvh_pixel)

As kernels/f32_pixel/check.py. It puts the crates together (assemble.py), and makes sure that the kernel's contract and the specs that it speaks of are that
kernel's, to the letter. Then it proves a program that calls the kernel, which has to need no axioms, and has rattle-ptx compile the verdict's MIR to
WORK_DIR/tree_whole.ptx, and what upstream's optimizer makes of it to WORK_DIR/tree_proved.ptx. ptxas has to accept both without warnings.
With --broken it also breaks the code in eleven ways, one at a time, and each has to be refused by the theorem.
Needs scripts/setup.sh's environment, build/rattle-ptx (or RATTLE_PTX) and build/mir-optimize (or MIR_OPTIMIZE).
"""
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, f"{root}/experiments/one_lane")
import check as one_lane  # noqa: E402

given = importlib.util.spec_from_file_location("bvh_assemble", f"{here}/assemble.py")
bvh = importlib.util.module_from_spec(given)
given.loader.exec_module(bvh)

BROKEN = [
    ("a thing's box isn't compared", "single/src/sealed.rt", " && are_same(&it.bounds, &solid.bounds)", ""),
    ("a node's box needn't be around its own", "single/src/sealed.rt", " && !spans(&up.bounds, &it.bounds)", " && false"),
    ("the links to nodes aren't checked", "single/src/sealed.rt", " && tree.is_linked(&parents)", ""),
    ("a thing may have no link", "single/src/sealed.rt", " && tree.has_places(solids, &places)", ""),
    ("a link may go back up", "single/src/sealed.rt", "place.node as usize >= node || ", ""),
    ("a lane is left out", "single/src/tree.rt", "for lane in 0..WIDTH", "for lane in 1..WIDTH"),
    ("too much is taken for behind the ray's end", "single/src/tree.rt", "way.next.t < t)", "way.next.t < t * 0.5)"),
    ("the farther box is forgotten", "single/src/tree.rt", "*place = later;", "*place = next;"),
    ("a ray that gives up says that it is done", "single/src/tree.rt", "        false\n    }\n\n    /// Tries", "        true\n    }\n\n    /// Tries"),
    ("a ray that gave up doesn't try every thing", "single/src/search.rt", "if !tree.walk(", "if tree.walk("),
    ("a ball is taken for a block", "single/src/tree.rt", "bounds.meet_ball(ray)", "bounds.meet(ray)"),
]
# What differs from the specs of kernels/f32_pixel: what a walk promises, and that a pixel's tree is one. Neither is in the kernel's contract.
OWN = {"Trees.antt", "Pixels.antt", "Lib.antt"}


def contract(path):
    with open(path) as file:
        return re.search(r"^pub fn pixel_kernel.*?^\{", file.read(), re.M | re.S)[0]


def is_the_same_promise(work):
    """The kernel's contract, and every spec that it can speak of, as kernels/f32_pixel has them."""
    other = f"{work}/loop"
    shutil.rmtree(other, ignore_errors=True)
    bvh.loop.assemble(other)
    if contract(f"{work}/single/src/lib.rt") != contract(f"{other}/single/src/lib.rt"):
        sys.exit("the kernel's contract isn't that of kernels/f32_pixel")
    for crate in ("optics", "lemmas", "lanes", "single"):
        for name in sorted({name for place in (work, other) for name in os.listdir(f"{place}/{crate}/specs")} - (OWN if crate == "single" else set())):
            if subprocess.run(["diff", "-rq", f"{work}/{crate}/specs/{name}", f"{other}/{crate}/specs/{name}"]).returncode:
                sys.exit("a spec isn't that of kernels/f32_pixel")
    print("the kernel's contract and its specs are those of kernels/f32_pixel, to the letter")


def main():
    options = [word for word in sys.argv[1:] if word.startswith("--")]
    places = [word for word in sys.argv[1:] if not word.startswith("--")]
    if len(places) > 1 or set(options) - {"--broken"}:
        sys.exit(__doc__)
    work = os.path.abspath(places[0] if places else f"{root}/out/bvh_pixel")
    os.environ.setdefault("THREADS", "4")
    for name in ("optics", "lemmas", "lanes", "single", "out", "broken"):
        shutil.rmtree(f"{work}/{name}", ignore_errors=True)
    bvh.assemble(work)
    is_the_same_promise(work)
    crates = [f"optics={work}/optics", f"lemmas={work}/lemmas,optics", f"lanes={work}/lanes", f"single={work}/single,optics,lemmas,lanes",
              f"tree_program={here}/program,optics,single"]
    subprocess.run([sys.executable, f"{root}/scripts/prove.py", f"{work}/out", *crates], check=True)
    if os.path.exists(f"{work}/out/tree_program.mir.axioms"):
        sys.exit("the verdict rests on axioms")
    print("a verdict with no axioms", flush=True)
    mir = f"{work}/out/tree_program.mir"
    subprocess.run([os.environ.get("MIR_OPTIMIZE", f"{root}/build/mir-optimize"), mir, f"{work}/optimized.mir"], check=True)
    for name, source in (("tree_whole", mir), ("tree_proved", f"{work}/optimized.mir")):
        ptx = f"{work}/{name}.ptx"
        subprocess.run([os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx"), "--verdict", source, "--kernel", "single::pixel_kernel",
                        "--entry", "tree_proved", "--output", ptx], check=True)
        for target in ("sm_75", "sm_89"):
            done = subprocess.run(["ptxas", f"-arch={target}", "-o", f"{work}/{name}.{target}.cubin", ptx], capture_output=True, text=True)
            if done.returncode or done.stdout or done.stderr:
                sys.exit(f"ptxas for {target}: {done.stdout}{done.stderr}")
        print(f"ptxas accepts {ptx} for sm_75 and sm_89", flush=True)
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
