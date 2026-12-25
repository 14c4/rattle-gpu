#!/usr/bin/env python3
"""Builds what run.py needs and this folder keeps in gpu/, so that a GPU run needs no Rattle and no CUDA toolkit.

usage: build.py ptx [--version 13.5.79]     the CUDA kernels' PTX, by a pinned nvcc that it gets from NVIDIA's packages on PyPI (about 100 MB)
       build.py reference [SIZE...]         the scenes at each size, and the SHA-256 of the CPU's pictures by the proved kernel's own source

`reference` needs scripts/setup.sh's compiler, and takes about ten minutes on 4 cores for all sizes. Neither needs a GPU.
"""
import concurrent.futures
import gzip
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
import zipfile

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
gpu, work = f"{here}/gpu", f"{root}/out/cuda_baseline/build"
SCENES = ["stairs", "town"]
# 1280x720 is the size to report, and 320x240 that of the earlier runs. The others are for how the time grows with the picture.
SIZES = ["320x240", "320x180", "640x360", "1280x720", "1920x1080"]

# ---- PTX

STRICT = ["-fmad=false", "-prec-div=true", "-prec-sqrt=true", "-ftz=false"]
DEFAULT = ["-fmad=true"]  # nvcc's own choice, with IEEE division and roots
FAST = ["-use_fast_math"]
FLAGS = {"strict": STRICT, "default": DEFAULT, "fast": FAST}


def design(traversal, regenerate, tiled):
    return [f"-DTRAVERSAL={traversal.upper()}", f"-DREGENERATE={int(regenerate)}", f"-DTILED={int(tiled)}"]


KERNELS = {"cuda_same": [*STRICT, "-DKERNEL_cuda_same"], "cuda_unchecked": [*STRICT, "-DKERNEL_cuda_unchecked"]}
# What `run.py tune` chooses from: first the design, with nvcc's own flags, and then the flags of the best one.
DESIGNS = {f"{traversal}{'_regenerate' if regenerate else ''}{'_tiled' if tiled else ''}": design(traversal, regenerate, tiled)
           for traversal in ("cubql2", "cubql4", "wide4") for regenerate in (False, True) for tiled in (False, True)}
# nvcc in parts, as NVIDIA packs it, by their SHA-256. 13.0 writes PTX 9.0, which driver R580 and later take, and 13.5 PTX 9.5, for R620 and later.
# scripts/setup.sh's ptxas 12.9.86 is another package, and stays what it is.
TOOLKITS = {
    "13.0.88": [("nvidia-cuda-nvcc", "13.0.88", "56fe502eb77625a12f25172caa3cdddb4e4c8ba2c8c17dba44b164761b380f03"), ("nvidia-nvvm", "13.0.88", "c5f41ffeb6466944a026dfa5317d7d85355c119bbec279205d22f1869d1054e0"),
                ("nvidia-cuda-crt", "13.0.88", "2c8043c7c9e02492716426e9919fc78d2c5b3b2a7a768a88e952676b08aa55a4"), ("nvidia-cuda-runtime", "13.0.96", "7f82250d7782aa23b6cfe765ecc7db554bd3c2870c43f3d1821f1d18aebf0548")],
    "13.5.79": [("nvidia-cuda-nvcc", "13.5.79.post1", "f798d20ae5a3684b4dd08b4d38e72c284023d21c2c99fee5917d02268e81fd6d"), ("nvidia-nvvm", "13.5.79", "6344a46b0d656b8a895ccce0e6e8d0d367b323dccaa6d8c3b0018d6d06c7caa9"),
                ("nvidia-cuda-crt", "13.5.79", "3f0bb34086652b99925eba59087b095fd10d5f9569c25bcb73e666ba4ebebb94"), ("nvidia-cuda-runtime", "13.5.76", "9b23c3a1cfd00e47ab730c5f74c5ae75521feb803bf4e65b7870e8b6bbff5f13")],
}
PINNED = "13.0.88"


def run(words, **options):
    done = subprocess.run(words, capture_output=True, **options)
    if done.returncode:
        sys.exit(f"{' '.join(words)[:300]}\n{(done.stdout + done.stderr).decode(errors='replace')[-3000:]}")
    return done.stdout


def toolkit(version):
    """The folder with nvcc, which it downloads once."""
    place = os.path.expanduser(f"~/rattle-gpu-env/cuda-{version}")
    if not os.path.exists(f"{place}/done"):
        shutil.rmtree(place, ignore_errors=True)
        os.makedirs(place)
        for package, number, digest in TOOLKITS[version]:
            with urllib.request.urlopen(f"https://pypi.org/pypi/{package}/{number}/json") as reply:
                files = json.load(reply)["urls"]
            wheel = next((it for it in files if it["digests"]["sha256"] == digest), None) or sys.exit(f"PyPI has no {package} {number} with SHA-256 {digest}")
            print(f"downloading {wheel['filename']}", flush=True)
            path = f"{place}/{package}.whl"
            urllib.request.urlretrieve(wheel["url"], path)
            with open(path, "rb") as file:
                if hashlib.sha256(file.read()).hexdigest() != digest:
                    sys.exit(f"{wheel['filename']} doesn't have the SHA-256 {digest}")
            with zipfile.ZipFile(path) as archive:
                archive.extractall(place)
            os.remove(path)
        for folder in ("bin", "nvvm/bin"):
            for name in os.listdir(f"{place}/nvidia/cu13/{folder}"):
                os.chmod(f"{place}/nvidia/cu13/{folder}/{name}", 0o755)
        open(f"{place}/done", "w").close()
    return f"{place}/nvidia/cu13"


def compile_ptx(words, version, to):
    tools = toolkit(version)
    os.makedirs(os.path.dirname(to), exist_ok=True)
    run([f"{tools}/bin/nvcc", "-ptx", "-arch=sm_89", "-O3", "-Icubql", *words, "kernels.cu", "-o", to], cwd=here)
    # Its header names the compiler's build. It has no path and no date, so the file is the same each time.
    said = subprocess.run([f"{tools}/bin/ptxas", "-v", "-arch=sm_89", to, "-o", os.devnull], capture_output=True, text=True, check=True).stderr
    if "warning" in said:
        sys.exit(said)
    print(f"  {os.path.basename(to)}: {', '.join(re.findall(r'Used [0-9]+ registers|[0-9]+ bytes cumulative stack size', said))}")


# ---- The scenes, and the CPU's pictures


def module(name, path):
    given = importlib.util.spec_from_file_location(name, path)
    made = importlib.util.module_from_spec(given)
    given.loader.exec_module(made)
    return made


def reference(sizes):
    """As kernels/bvh_pixel/make_gpu_files.py builds its program: the proved kernel's source, by Rattle's compiler, on the CPU."""
    speed = module("speed_build", f"{root}/experiments/bvh_speed/build.py")
    sys.modules.pop("assemble", None)
    crate = module("bvh_assemble", f"{root}/kernels/bvh_pixel/assemble.py")
    bvh, name = f"{root}/kernels/bvh_pixel", "tree_proved"
    speed.work = work
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(f"{work}/{name}")
    crate.assemble(work)
    shutil.copytree(f"{speed.tracer}/scenes", f"{work}/scenes")
    crates = {"optics": (f"{work}/optics/src/lib.rt", []), "lemmas": (f"{work}/lemmas/src/lib.rt", ["optics"]), "scenes": (f"{work}/scenes/src/lib.rt", ["optics"]),
              "lanes": (f"{work}/lanes/src/lib.rt", []), "single": (f"{work}/single/src/lib.rt", ["optics", "lanes", "lemmas"]),
              "builder": (f"{bvh}/builder.rs", ["optics", "lanes", "single"]), "dump": (f"{bvh}/dump.rs", ["optics", "scenes", "lanes", "single", "builder"])}
    run([f"{speed.home}/bin/rattle", "build", "--unproved", "--crate-name", "dump", "--output", f"{work}/{name}/dump", "--library-crates", ",".join(speed.library),
         *(f"{it}={speed.home}/lib/{it}.rti" for it in speed.library),
         *(f"{it}={path},{','.join(['core', 'std', *uses])}" for it, (path, uses) in crates.items())])
    known = {}
    if os.path.exists(f"{gpu}/pictures.json"):
        with open(f"{gpu}/pictures.json") as file:
            known = json.load(file)
    os.makedirs(gpu, exist_ok=True)
    for scene in SCENES:
        for size in sizes:
            texts, pointers = speed.memory(name, scene, size)
            world = texts.pop("world")
            memory = [line for region in sorted(texts, key=lambda it: it == "noise") for line in texts[region]]
            with gzip.open(f"{root}/experiments/bvh_speed/gpu/tree_4.{scene}.memory.gz", "rt") as file:
                if file.read() != "\n".join(memory) + "\n":
                    sys.exit(f"{scene}'s things and tree aren't those that experiments/bvh_speed has")
            speed.pack(f"{gpu}/{scene}.{size}.world.gz", [f"size {size.replace('x', ' ')}", *world, pointers])
            picture = bytes.fromhex(speed.picture(name, scene, size))
            kept = f"{root}/experiments/bvh_speed/gpu/tree_4.{scene}.{size}.pixels.gz"
            if os.path.exists(kept):
                with gzip.open(kept, "rt") as file:
                    if bytes.fromhex(file.read().split()[1]) != picture:
                        sys.exit(f"{scene} {size} isn't the picture that experiments/bvh_speed has")
            with open(f"{root}/out/cuda_baseline/{scene}.{size}.rgb", "wb") as file:
                file.write(picture)
            known[f"{scene} {size}"] = hashlib.sha256(picture).hexdigest()
            print(f"  {scene} {size}: {known[f'{scene} {size}']}", flush=True)
            with open(f"{gpu}/pictures.json", "w") as file:
                file.write(json.dumps(known, indent=1, sort_keys=True) + "\n")


if __name__ == "__main__":
    step, rest = (sys.argv[1:] or [""])[0], sys.argv[2:]
    if step == "ptx" and rest[:1] in ([], ["--version"]):
        chosen = rest[1] if rest else PINNED
        toolkit(chosen)
        with concurrent.futures.ThreadPoolExecutor() as pool:
            folder = gpu if chosen == PINNED else f"{gpu}/nvcc-{chosen}"
            jobs = [(words, f"{folder}/{name}.ptx") for name, words in KERNELS.items()]
            jobs += [([*FLAGS[flags], *words], f"{folder}/tune/{name}.{flags}.ptx") for name, words in DESIGNS.items() for flags in FLAGS]
            list(pool.map(lambda it: compile_ptx(it[0], chosen, it[1]), jobs))
    elif step == "reference":
        reference(rest or SIZES)
    else:
        sys.exit(__doc__)
