#!/usr/bin/env python3
"""Writes what experiments/f32_speed/run.sh needs to run the proved `f32` kernel on a GPU, into gpu/.

usage: make_gpu_files.py [WORK_DIR]        (default: out/f32_pixel, after check.py)

gpu/pixel_f32.ptx and gpu/optimized_f32.ptx are check.py's. gpu/SIZE.gz has, for upstream's `stairs`, the kernel's World, the boxes that it points to and the CPU's pixels by the same kernel. The
things and the noise are those of golden/stairs_SIZE.dump, so they aren't written again, and the World points to where that has them.
"""
import concurrent.futures
import gzip
import os
import shutil
import subprocess
import sys

from assemble import here, root, source

work = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else f"{root}/out/f32_pixel")
home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
libraries = ["core", "os", "access", "heap", "global", "alloc", "std"]
shutil.rmtree(f"{work}/scenes", ignore_errors=True)
shutil.copytree(f"{source}/scenes", f"{work}/scenes")
subprocess.run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "dump", "--output", f"{work}/dump", "--library-crates", ",".join(libraries),
                *(f"{name}={home}/lib/{name}.rti" for name in libraries), f"optics={work}/optics/src/lib.rt,core,std",
                f"lemmas={work}/lemmas/src/lib.rt,core,std,optics", f"scenes={work}/scenes/src/lib.rt,core,std,optics", f"lanes={work}/lanes/src/lib.rt,core,std",
                f"single={work}/single/src/lib.rt,core,std,optics,lanes,lemmas", f"dump={here}/dump.rs,core,std,optics,scenes,single"],
               check=True, capture_output=True)


def make(size):
    lines = subprocess.run([f"{work}/dump", "stairs", *size.split("x")], check=True, capture_output=True, text=True).stdout.split("\n")
    with open(f"{root}/golden/stairs_{size}.dump") as file:
        golden = file.read().split("\n")
    # size, world, its bytes, pointers, things, their bytes, solids, their bytes, surfaces, their bytes, noise, its bytes, pixels
    assert lines[0] == golden[0] and lines[5] == golden[5] and lines[11] == golden[7], "the scene isn't golden's"
    # Below golden's regions, so that none overlaps.
    solids, surfaces = lines[7], lines[9]
    places = {"things": int(golden[4].split(" ")[1], 16), "noise": int(golden[6].split(" ")[1], 16), "solids": 0x20000, "surfaces": 0x28000}
    assert len(solids) // 2 <= 0x8000, "too many things"
    moved = {int(line.split(" ")[1], 16): places[line.split(" ")[0]] for line in (lines[4], lines[6], lines[8], lines[10])}
    world = bytearray.fromhex(lines[2])
    offsets = [int(word) for word in lines[3].split(" ")[2:]]
    assert len(offsets) == 4
    for offset in offsets:
        old = int.from_bytes(world[offset:offset + 8], "little")
        world[offset:offset + 8] = moved[old].to_bytes(8, "little")
    text = "\n".join([lines[0], f"world 10000 {len(world)}", world.hex(), lines[3], f"solids 20000 {len(solids) // 2}", solids,
                      f"surfaces 28000 {len(surfaces) // 2}", surfaces, lines[12], ""])
    with open(f"{here}/gpu/{size}.gz", "wb") as file:
        file.write(gzip.compress(text.encode(), 9, mtime=0))


os.makedirs(f"{here}/gpu", exist_ok=True)
with concurrent.futures.ThreadPoolExecutor() as pool:
    list(pool.map(make, ["64x48", "320x240"]))
for name in ("pixel_f32", "optimized_f32"):
    shutil.copyfile(f"{work}/{name}.ptx", f"{here}/gpu/{name}.ptx")
print(f"wrote {here}/gpu")
