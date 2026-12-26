#!/usr/bin/env python3
"""Builds what experiments/bvh_speed/run.sh needs: UNPROVEN kernels that go down a tree, scenes for them, and the CPU's pictures.

usage: build.py [--quick | --ptx]        writes to experiments/bvh_speed/gpu, in about 25 minutes on 4 cores. --quick takes one, and leaves
                                         the pictures of `town` that try every thing for every ray as they are. --ptx makes only the PTX

Each kernel is the proved one of kernels/f32_pixel with another search (kernel/), through tools/mir_optimize and rattle-ptx as that one goes.
Needs scripts/setup.sh's environment, build/rattle-ptx, build/mir-optimize, and a CPU with AVX2, which upstream's `fast` builds its tree with.
"""
import concurrent.futures
import gzip
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.dont_write_bytecode = True
sys.path.insert(0, f"{root}/kernels/f32_pixel")
from assemble import assemble  # noqa: E402

source = os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle"))
home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
tracer = f"{source}/examples/ray_tracer"
library = ["core", "os", "access", "heap", "global", "alloc", "std"]
below = {"core": [], "os": ["core"], "access": ["core", "os"], "heap": ["core", "os", "access"], "global": ["core"], "alloc": ["core", "global"],
         "std": ["core", "os", "access", "heap", "global", "alloc"]}
work, gpu = f"{root}/out/bvh_speed", f"{here}/gpu"
# Each kernel's files in kernel/: its search and its branches, then the boxes in a node and the entries in a stack. That of 8 is upstream's own
# tree, as it is for AVX2. Those after `tree_8` change one thing in `tree_4`, or both.
KERNELS = {
    "tree_2": ("narrow", "full", 2, 64),
    "tree_4": ("narrow", "full", 4, 64),
    "tree_8": ("wide", "full", 8, 64),
    "tree_4_stack32": ("narrow", "full", 4, 32),
    "tree_4_small": ("narrow", "small", 4, 64),
    "tree_4_both": ("narrow", "small", 4, 32),
}
SCENES = ["stairs", "town"]
SIZES = ["64x48", "320x240"]
parts = os.cpu_count()


def run(words, **options):
    done = subprocess.run(words, capture_output=True, **options)
    if done.returncode:
        sys.exit(f"{' '.join(words)[:300]}\n{(done.stdout + done.stderr).decode(errors='replace')[-3000:]}")
    return done.stdout


def change(path, *swaps):
    with open(path) as file:
        text = file.read()
    for old, new in swaps:
        if old not in text:
            sys.exit(f"{path} has no `{old}`")
        text = text.replace(old, new)
    with open(path, "w") as file:
        file.write(text)


def make_kernel(name):
    """The crate `single`, with the search in place of its loop."""
    search, branches, width, depth = KERNELS[name]
    crate = f"{work}/{name}/single"
    shutil.rmtree(f"{work}/{name}", ignore_errors=True)
    shutil.copytree(f"{work}/base/single", crate)
    shutil.copyfile(f"{here}/kernel/{search}.rt", f"{crate}/src/tree.rt")
    shutil.copyfile(f"{here}/kernel/{branches}.rt", f"{crate}/src/branch.rt")
    shutil.copyfile(f"{here}/kernel/search.rt", f"{crate}/src/search.rt")
    with open(f"{crate}/src/width.rs", "w") as file:
        file.write(f"pub const WIDTH: usize = {width};\npub const DEPTH: usize = {depth};\n")
    change(f"{crate}/src/lib.rt", ("#![total]\n", ""), ("mod boxes;", "pub mod boxes;\npub mod branch;"), ("mod cast;", "pub mod cast;"),
           ("mod surfaces;", "mod search;\npub mod surfaces;\npub mod tree;\npub mod width;"), ("    pub none: Surfaces,\n", "    pub none: Surfaces,\n    pub tree: crate::tree::Tree,\n"),
           ("pub fn new(scene: Scene) -> World<l>", "pub fn new(scene: Scene, build: fn(&[optics::Thing], &[Solid]) -> crate::tree::Tree) -> World<l>"),
           ("        World {\n", "        let tree = build(&scene.things, &solids);\n        World {\n            tree,\n"),
           ("        &world.solids,\n", "        &world.tree,\n        &world.solids,\n"))
    change(f"{crate}/src/pixel.rt", ("use crate::cast::{Solid, cast};", "use crate::cast::Solid;\nuse crate::search::search;\nuse crate::tree::{Stack, Tree, stack};"),
           ("    pub solids: &'a [Solid],\n", "    pub tree: &'a Tree,\n    pub solids: &'a [Solid],\n"),
           ("        solids: &'a [Solid],\n", "        tree: &'a Tree,\n        solids: &'a [Solid],\n"),
           ("            solids,\n", "            tree,\n            solids,\n"), ("cast(self.solids,", "search(self.tree, self.solids,"), ("Wanted::First);", "Wanted::First, stack);"),
           ("Wanted::Any);", "Wanted::Any, stack);"), ("fn path(&self, throw: u32)", "fn path(&self, throw: u32, stack: &mut Stack)"),
           ("for throw in 0..THROWS {\n            total = self.path(throw)", "let mut stack = stack();\n        for throw in 0..THROWS {\n            total = self.path(throw, &mut stack)"))


def make_fast():
    """Upstream's `fast` with its modules public, for its tree. Its crate `lanes` gets another name, since the kernel has a `lanes` too."""
    for name, place in (("fast", "fast"), ("kernel", "kernel"), ("lanes8", "lanes"), ("width", "avx2/width"), ("machine", "avx2/machine"), ("routine", "routine")):
        shutil.rmtree(f"{work}/base/{name}", ignore_errors=True)
        shutil.copytree(f"{tracer}/{place}/src", f"{work}/base/{name}/src")
        for folder, _, files in os.walk(f"{work}/base/{name}/src"):
            for file in files:
                with open(f"{folder}/{file}") as text:
                    changed = re.sub(r"\blanes::", "lanes8::", text.read())
                if name == "fast" and file == "lib.rt":
                    changed = re.sub(r"^mod ", "pub mod ", changed, flags=re.M)
                with open(f"{folder}/{file}", "w") as text:
                    text.write(changed)


def crates_of(name):
    base = f"{work}/base"
    return {"optics": (f"{base}/optics/src/lib.rt", []), "lemmas": (f"{base}/lemmas/src/lib.rt", ["optics"]), "lanes": (f"{base}/lanes/src/lib.rt", []),
            "single": (f"{work}/{name}/single/src/lib.rt", ["optics", "lanes", "lemmas"])}


def build_dump(name):
    base = f"{work}/base"
    search, branches, _, _ = KERNELS[name]
    crates = crates_of(name)
    crates["scenes"] = (f"{base}/scenes/src/lib.rt", ["optics"])
    uses = ["optics", "lanes", "single"]
    if search == "wide":
        crates.update({"lanes8": (f"{base}/lanes8/src/lib.rt", []), "width": (f"{base}/width/src/lib.rt", []), "routine": (f"{base}/routine/src/lib.rt", ["lanes8", "width", "kernel"]),
                       "kernel": (f"{base}/kernel/src/lib.rt", ["width", "lanes8"]), "machine": (f"{base}/machine/src/lib.rt", ["kernel", "routine"]),
                       "fast": (f"{base}/fast/src/lib.rt", ["machine", "kernel", "lanes8", "lemmas", "optics"])})
        # In the order of what is below what.
        crates["routine"] = crates.pop("routine")
        crates["machine"], crates["fast"] = crates.pop("machine"), crates.pop("fast")
        uses.append("fast")
    else:
        crates["branches"] = (f"{here}/{branches}_branches.rs", uses)
        uses = [*uses, "branches"]
    crates["builder"] = (f"{here}/{search}_builder.rs", uses)
    crates["dump"] = (f"{here}/dump.rs", ["optics", "scenes", "single", "builder"])
    run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "dump", "--output", f"{work}/{name}/dump", "--library-crates", ",".join(library),
         *(f"{name}={home}/lib/{name}.rti" for name in library), *(f"{name}={path},{','.join(['core', 'std', *deps])}" for name, (path, deps) in crates.items())])


def build_loop():
    """The proved kernel, which tries every thing, as it is: only its dump is new, so that parts of a picture can be made at once."""
    place, base = f"{work}/loop", f"{work}/base"
    os.makedirs(place, exist_ok=True)
    shutil.copyfile(f"{root}/kernels/f32_pixel/dump.rs", f"{place}/dump.rs")
    change(f"{place}/dump.rs", ("        let p = single::pixel_kernel(&world, at);\n", """        // As dump.rs of experiments/bvh_speed: `PART PARTS` at the end asks for some of the pixels, and without them there are none.
        if args.len() < 6 || at % args[5].parse::<u32>().unwrap() != args[4].parse::<u32>().unwrap() {
            continue;
        }
        let p = single::pixel_kernel(&world, at);
"""))
    crates = {**crates_of("tree_2"), "single": (f"{base}/single/src/lib.rt", ["optics", "lanes", "lemmas"]), "scenes": (f"{base}/scenes/src/lib.rt", ["optics"]),
              "dump": (f"{place}/dump.rs", ["optics", "scenes", "single"])}
    run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "dump", "--output", f"{place}/dump", "--library-crates", ",".join(library),
         *(f"{name}={home}/lib/{name}.rti" for name in library), *(f"{name}={path},{','.join(['core', 'std', *deps])}" for name, (path, deps) in crates.items())])


def build_ptx(name):
    """The whole program's MIR, unproven, then upstream's optimizer, rattle-ptx and ptxas."""
    crates = {name: (f"{source}/library/{name}/src/lib.rt", below[name]) for name in library}
    crates.update({crate: (path, ["core", "std", *deps]) for crate, (path, deps) in crates_of(name).items()})
    archive = io.BytesIO()
    with tarfile.open(fileobj=archive, mode="w", format=tarfile.USTAR_FORMAT, dereference=True) as tar:
        for crate, (path, _) in crates.items():
            for folder, _, files in sorted(os.walk(os.path.dirname(path), followlinks=True)):
                for file in sorted(files):
                    tar.add(f"{folder}/{file}", f"{crate}/{os.path.relpath(f'{folder}/{file}', os.path.dirname(path))}")
        main = b"fn main() {}\n"
        info = tarfile.TarInfo("program/lib.rs")
        info.size = len(main)
        tar.addfile(info, io.BytesIO(main))
    crates["program"] = ("lib.rs", ["core", "std", "single"])
    place = f"{work}/{name}"
    mir = run([f"{work}/unproved-mir", "mir", "--library-crates", ",".join(library), "--threads", "4",
               *(f"{crate}={crate}/{os.path.basename(path)},{','.join(deps)}".rstrip(",") for crate, (path, deps) in crates.items())], input=archive.getvalue())
    with open(f"{place}/whole.mir", "wb") as file:
        file.write(mir)
    run([os.environ.get("MIR_OPTIMIZE", f"{root}/build/mir-optimize"), f"{place}/whole.mir", f"{place}/optimized.mir"])
    run([os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx"), "--verdict", f"{place}/optimized.mir", "--kernel", "single::pixel_kernel", "--entry", name,
         "--output", f"{gpu}/{name}.ptx"])
    for target in ("sm_75", "sm_89"):
        done = subprocess.run(["ptxas", f"-arch={target}", "-o", f"{place}/{target}.cubin", f"{gpu}/{name}.ptx"], capture_output=True, text=True)
        if done.returncode or done.stdout or done.stderr:
            sys.exit(f"ptxas for {target}: {done.stdout}{done.stderr}")


def pack(path, lines):
    with open(path, "wb") as file:
        file.write(gzip.compress(("\n".join(lines) + "\n").encode(), 9, mtime=0))


def memory(name, scene, size):
    """The regions of a dump with addresses that are the same each time: a list of (name, address, bytes in hex), and the line of pointers."""
    lines = run([f"{work}/{name}/dump", *(["memory"] if name != "loop" else []), scene, *size.split("x")]).decode().split("\n")
    if name == "loop":
        # It also has the picture's size and pixels.
        lines = [*lines[1:-2], ""]
    regions = [(lines[i].split(" "), lines[i + 1]) for i in [0, *range(3, len(lines) - 1, 2)]]
    pointers, moved, places, at = lines[2], {}, {}, 0x100000
    for (region, address, length), _ in regions:
        moved[int(address, 16)] = places[region] = at
        at += (int(length) + 0xffff) // 0x10000 * 0x10000
    world = bytearray.fromhex(regions[0][1])
    for offset in map(int, pointers.split(" ")[2:]):
        world[offset:offset + 8] = moved[int.from_bytes(world[offset:offset + 8], "little")].to_bytes(8, "little")
    texts = {region: [f"{region} {places[region]:x} {length}", text] for (region, _, length), text in regions}
    # The last 4 bytes of a tree's world are padding, with whatever was there. No kernel reads them.
    if name != "loop":
        world[-4:] = bytes(4)
    texts["world"][1] = world.hex()
    # The noise is 2 MB and golden's, so run.sh takes its bytes from there.
    with open(f"{root}/golden/stairs_64x48.dump") as file:
        if texts["noise"].pop() != file.read().split("\n")[7]:
            sys.exit("the noise isn't golden's")
    return texts, pointers


def write_scene(job):
    name, scene = job
    heads = {}
    for size in SIZES:
        texts, pointers = memory(name, scene, size)
        world = texts.pop("world")
        pack(f"{gpu}/{name}.{scene}.{size}.world.gz", [f"size {size.replace('x', ' ')}", *world, pointers])
        heads[size] = [line for region in sorted(texts, key=lambda it: it == "noise") for line in texts[region]]
    if heads[SIZES[0]] != heads[SIZES[1]]:
        sys.exit("a scene's memory changes with the picture's size")
    pack(f"{gpu}/{name}.{scene}.memory.gz", heads[SIZES[0]])


def picture(name, scene, size):
    with concurrent.futures.ThreadPoolExecutor(parts) as pool:
        if name == "loop":
            texts = list(pool.map(lambda part: run([f"{work}/loop/dump", scene, *size.split("x"), str(part), str(parts)]).decode().split()[-1], range(parts)))
            found = [[text[at:at + 6] for at in range(0, len(text), 6)] for text in texts]
        else:
            found = list(pool.map(lambda part: run([f"{work}/{name}/dump", "pixels", scene, *size.split("x"), str(part), str(parts)]).decode().split(), range(parts)))
    return "".join(found[at % parts][at // parts] for at in range(sum(map(len, found))))


def main():
    os.makedirs(gpu, exist_ok=True)
    os.makedirs(f"{work}/base", exist_ok=True)
    for name in ("optics", "lemmas", "lanes", "single", "scenes"):
        shutil.rmtree(f"{work}/base/{name}", ignore_errors=True)
    assemble(f"{work}/base")
    shutil.copytree(f"{tracer}/scenes", f"{work}/base/scenes")
    make_fast()
    run([sys.executable, f"{here}/unproved_mir/build.py"])
    for name in KERNELS:
        make_kernel(name)
    if "--ptx" in sys.argv:
        with concurrent.futures.ThreadPoolExecutor(parts) as pool:
            list(pool.map(build_ptx, KERNELS))
        print(f"wrote the PTX of {len(KERNELS)} kernels to {gpu}")
        return
    names = ["loop", *KERNELS]
    with concurrent.futures.ThreadPoolExecutor(parts) as pool:
        list(pool.map(lambda job: job[0](job[1]), [(step, name) for name in KERNELS for step in (build_ptx, build_dump)] + [(lambda _: build_loop(), 0)]))
        list(pool.map(write_scene, [(name, scene) for name in names for scene in SCENES]))
    print(f"wrote the kernels and scenes to {gpu}")
    for scene in SCENES:
        for size in SIZES:
            for name in names:
                if "--quick" in sys.argv and (name, scene) == ("loop", "town"):
                    continue
                pack(f"{gpu}/{name}.{scene}.{size}.pixels.gz", [f"pixels {picture(name, scene, size)}"])
    print("wrote the CPU's pictures")


if __name__ == "__main__":
    main()
