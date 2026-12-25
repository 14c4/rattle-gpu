#!/usr/bin/env python3
"""Writes what experiments/bvh_speed/run.sh needs to run the proved kernel with a tree on a GPU, into gpu/.

usage: make_gpu_files.py [WORK_DIR]        (after check.py, whose folder WORK_DIR is; default: out/bvh_pixel. About a minute on 4 cores)

That is check.py's gpu/tree_proved.ptx alone. The rest is in experiments/bvh_speed/gpu already: for upstream's `stairs` and `town`, the World that the timed `tree_4` reads, and the CPU's
pixels by that kernel. This makes both again for the proved kernel, with the tree that builder.rs proposes, and fails if a byte differs, if the tree is rejected, or if a tree
with one thing wrong isn't.
"""
import concurrent.futures
import gzip
import importlib.util
import os
import shutil
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
given = importlib.util.spec_from_file_location("speed_build", f"{root}/experiments/bvh_speed/build.py")
speed = importlib.util.module_from_spec(given)
given.loader.exec_module(speed)

name = "tree_proved"
work = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else f"{root}/out/bvh_pixel")
speed.work, speed.gpu = work, f"{work}/files"
shutil.rmtree(speed.gpu, ignore_errors=True)
shutil.rmtree(f"{work}/scenes", ignore_errors=True)
shutil.copytree(f"{speed.tracer}/scenes", f"{work}/scenes")
os.makedirs(f"{work}/{name}", exist_ok=True)
os.makedirs(speed.gpu)
crates = {"optics": (f"{work}/optics/src/lib.rt", []), "lemmas": (f"{work}/lemmas/src/lib.rt", ["optics"]), "scenes": (f"{work}/scenes/src/lib.rt", ["optics"]),
          "lanes": (f"{work}/lanes/src/lib.rt", []), "single": (f"{work}/single/src/lib.rt", ["optics", "lanes", "lemmas"]),
          "builder": (f"{here}/builder.rs", ["optics", "lanes", "single"]), "dump": (f"{here}/dump.rs", ["optics", "scenes", "lanes", "single", "builder"])}
speed.run([f"{speed.home}/bin/rattle", "build", "--unproved", "--crate-name", "dump", "--output", f"{work}/{name}/dump", "--library-crates", ",".join(speed.library),
           *(f"{crate}={speed.home}/lib/{crate}.rti" for crate in speed.library),
           *(f"{crate}={path},{','.join(['core', 'std', *uses])}" for crate, (path, uses) in crates.items())])
for scene in speed.SCENES:
    nodes, things = map(int, speed.run([f"{work}/{name}/dump", "tree", scene, "64", "48"]).split())
    if nodes == 0:
        sys.exit(f"{scene}: the tree was rejected")
    rejected, tried = map(int, speed.run([f"{work}/{name}/dump", "wrong", scene, "64", "48"]).split())
    print(f"  {scene}: a tree with {nodes} nodes for {things} things, and {rejected} of {tried} wrong trees rejected", flush=True)
    if rejected != tried or tried == 0:
        sys.exit("a wrong tree was taken")
with concurrent.futures.ThreadPoolExecutor(speed.parts) as pool:
    list(pool.map(speed.write_scene, [(name, scene) for scene in speed.SCENES]))
for scene in speed.SCENES:
    for size in speed.SIZES:
        speed.pack(f"{speed.gpu}/{name}.{scene}.{size}.pixels.gz", [f"pixels {speed.picture(name, scene, size)}"])
for file in sorted(os.listdir(speed.gpu)):
    with open(f"{speed.gpu}/{file}", "rb") as made, open(f"{root}/experiments/bvh_speed/gpu/{file.replace(name, 'tree_4')}", "rb") as kept:
        if gzip.decompress(made.read()) != gzip.decompress(kept.read()):
            sys.exit(f"{file} isn't as it is for tree_4")
print(f"  {len(os.listdir(speed.gpu))} files with worlds, trees and pictures: the same as tree_4's, to the byte")
os.makedirs(f"{here}/gpu", exist_ok=True)
shutil.copyfile(f"{work}/{name}.ptx", f"{here}/gpu/{name}.ptx")
print(f"wrote {here}/gpu/{name}.ptx")
