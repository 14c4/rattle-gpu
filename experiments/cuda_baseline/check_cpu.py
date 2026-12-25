#!/usr/bin/env python3
"""Checks the kernels of this folder on the CPU, without a GPU: the same C++ as nvcc compiles.

usage: check_cpu.py                 the checks below, in about a minute on 4 cores
       check_cpu.py calibrate       where limits.json comes from, in about ten minutes: pictures that have to pass and pictures that mustn't

  1. No sine or cosine that a die can ask for is so near a tie that two good libraries could round it to different floats.
  2. cuda_same and cuda_unchecked give the bytes of the proved kernel's pictures.
  3. Every tree of cuda_best answers as trying every thing does, ray by ray, and a tree with one box missing or too small doesn't.
  4. cuda_best's pictures are within limits.json, its tiles cover a picture, and it sends as many rays, to 0.1%.
"""
import concurrent.futures
import gzip
import json
import math
import os
import struct
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, here)
import pictures  # noqa: E402

work = f"{root}/out/cuda_baseline/cpu"
FLAGS = ["-std=c++17", "-O3", "-mfma", "-fno-math-errno", "-Wall", "-Wextra", "-Wno-unknown-pragmas", "-Wno-class-memaccess", "-pthread", "-I", "cubql"]
STRICT = ["-ffp-contract=off"]
# Which walk each tree is for.
WALKS = {"wide4": "wide4", "cubql2": "cubql2", "cubql2lean1": "cubql2_lean", "cubql2lean2": "cubql2_lean", "cubql2lean4": "cubql2_lean", "cubql2early": "cubql2_early",
         "cubql4": "cubql4", "cubql4lean1": "cubql4_lean", "cubql4lean4": "cubql4_lean", "cubql4early": "cubql4_early"}
TREES = list(WALKS)
CALIBRATED = ["cubql2", "cubql4", "wide4"]
SCENES = ["stairs", "town"]
SENT = {}


def run(words, may_fail=False, **options):
    done = subprocess.run(words, capture_output=True, text=True, **options)
    if done.returncode and not may_fail:
        sys.exit(f"{' '.join(words)}\n{done.stdout}{done.stderr}")
    return done


def compiled(name, source, flags=STRICT, folder=here):
    run(["g++", *FLAGS, *flags, "-o", f"{work}/{name}", source], cwd=folder)
    return f"{work}/{name}"


def scene_dump(scene, size, to):
    """What experiments/bvh_speed/run.sh puts together for tree_4 and tree_proved. The noise is golden's."""
    kept = f"{root}/experiments/bvh_speed/gpu/tree_4.{scene}"
    own = f"{here}/gpu/{scene}.{size}.world.gz"
    with gzip.open(own if os.path.exists(own) else f"{kept}.{size}.world.gz", "rb") as world, gzip.open(f"{kept}.memory.gz", "rb") as memory, \
            open(f"{root}/golden/stairs_64x48.dump", "rb") as golden, open(to, "wb") as file:
        file.write(world.read() + memory.read() + golden.read().split(b"\n")[7] + b"\n")


def kept_picture(scene, size):
    with gzip.open(f"{root}/experiments/bvh_speed/gpu/tree_4.{scene}.{size}.pixels.gz", "rt") as file:
        return bytes.fromhex(file.read().split()[1])


def render(host, kernel, dump):
    """The picture. SENT then has how many rays it took."""
    path = f"{work}/{os.path.basename(host)}.{kernel}.{os.path.basename(dump)}.rgb"
    SENT[kernel] = int(run([host, kernel, dump, path]).stdout)
    with open(path, "rb") as file:
        picture = file.read()
    os.remove(path)
    return picture


def sines():
    """In units of the last place of an f64, how near the nearest is to halfway between two f32s."""
    nearest = math.inf
    as_float = lambda x: struct.unpack("<f", struct.pack("<f", x))[0]
    for noise in range(65536):
        angle = as_float(as_float(math.tau) * ((2 * noise + 1) * 0.5 / 65536))
        for value in (abs(math.sin(angle)), abs(math.cos(angle))):
            bits = struct.unpack("<I", struct.pack("<f", value))[0]
            around = [struct.unpack("<f", struct.pack("<I", bits + step))[0] for step in (-1, 0, 1)]
            nearest = min(nearest, *(abs(value - (a + b) / 2) / math.ulp(value) for a, b in zip(around, around[1:])))
    return nearest


def scenes(sizes, convert):
    jobs = [(scene, size) for scene in SCENES for size in sizes]
    with concurrent.futures.ThreadPoolExecutor() as pool:
        list(pool.map(lambda it: scene_dump(*it, f"{work}/{it[0]}.{it[1]}.dump"), jobs))
        list(pool.map(lambda it: run([convert, f"{work}/{it[0]}.{it[1]}.dump", it[2], f"{work}/{it[0]}.{it[1]}.{it[2]}.dump"]), [(*job, tree) for job in jobs for tree in TREES]))


def damaged(path, to, way):
    """A wide4 dump whose tree has one thing wrong, in its second node: a link gone, or a box cut to nothing."""
    with open(path) as file:
        lines = file.read().split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("wide ")) + 1
    nodes = bytearray.fromhex(lines[at])
    if way == "a link is gone":
        nodes[112 + 96:112 + 100] = struct.pack("<I", 3)
    else:
        nodes[112 + 48:112 + 52] = nodes[112:112 + 4]
    lines[at] = nodes.hex()
    with open(to, "w") as file:
        file.write("\n".join(lines))


def check():
    with open(f"{here}/limits.json") as file:
        limits = json.load(file)["limits"]
    bad = []
    margin = sines()
    print(f"sines: the nearest to a tie is {margin:.0f} units of an f64's last place from it", flush=True)
    if margin < 100:
        bad.append("sines")
    with concurrent.futures.ThreadPoolExecutor() as pool:
        host, convert, rays = pool.map(lambda name: compiled(name, f"{name}.cpp"), ["host", "convert", "rays"])
    done = run([host, "tiles"], may_fail=True)
    print(done.stdout.strip(), flush=True)
    if done.returncode:
        bad.append("tiles")
    sizes = ["64x48", "320x240"]
    scenes(sizes, convert)
    for scene in SCENES:
        for size in sizes:
            want = kept_picture(scene, size)
            for kernel in ("cuda_same", "cuda_unchecked"):
                right = render(host, kernel, f"{work}/{scene}.{size}.dump") == want
                print(f"{scene} {size} {kernel}: {'the bytes of the proved kernel' if right else 'WRONG'}", flush=True)
                if not right:
                    bad.append(f"{kernel} {scene} {size}")
            for tree in TREES:
                said = pictures.compare(render(host, WALKS[tree], f"{work}/{scene}.{size}.{tree}.dump"), want)
                # A picture of 64x48 is too small for limits on a share of its bytes, so it's only shown.
                over = pictures.faults(said, limits) if size != "64x48" else []
                rays_more = SENT[WALKS[tree]] / SENT["cuda_same"] - 1
                if abs(rays_more) > 0.001:
                    over.append(f"{rays_more:.3%} more rays")
                print(f"{scene} {size} {tree}: {pictures.line(said['all'])}  rays {rays_more:+.4%}{'  WRONG: ' + ', '.join(over) if over else ''}", flush=True)
                bad += over
        for tree in TREES:
            done = run([rays, WALKS[tree], f"{work}/{scene}.64x48.{tree}.dump", f"{work}/{scene}.64x48.dump", "7"], may_fail=True)
            print(f"{scene} {tree}: {(done.stdout + done.stderr).strip()}", flush=True)
            if done.returncode:
                bad.append(f"rays {scene} {tree}")
        for way in ("a link is gone", "a box is cut"):
            damaged(f"{work}/{scene}.64x48.wide4.dump", f"{work}/damaged.dump", way)
            found = run([rays, "wide4", f"{work}/damaged.dump", f"{work}/{scene}.64x48.dump", "7"], may_fail=True).returncode == 1
            print(f"{scene} if {way}: {'found' if found else 'NOT FOUND'}", flush=True)
            if not found:
                bad.append(way)
    print("ALL PASS" if not bad else f"FAILED: {bad}")
    return bool(bad)


# ---- Where the limits come from

# An error of up to 4 units in the last place, another for each result. The PTX ISA gives 2 and less for the fast division and roots.
ROUGH = "-DROUGH(x)=rough(x)"
ROUGH_TEXT = """
inline float rough(float x) {
    uint32_t bits;
    memcpy(&bits, &x, 4);
    bits += (bits * 2654435761u >> 16) % 9 - 4;
    float y;
    memcpy(&y, &bits, 4);
    return x == x && x != 0.0f && fabsf(x) < 1e30f ? y : x;
}
"""
# Renderers that are wrong, each by one change of best.h. Things 1 and 3 since one is out of sight in each scene: a thing whose shadow nobody sees is
# one that no picture tells about, and the rays do.
WRONG = {
    "288 throws in place of 289": [("face < THROWS; face++", "face < 288; face++")],
    "every path one bounce short": [("bounce + 1 == BOUNCES", "bounce + 2 == BOUNCES")],
    "no jitter in a pixel": [("x + dice.roll(0, across)", "x + 0.5f"), ("y + dice.roll(1, along)", "y + 0.5f")],
    "the sun is a point": [(" + dice.sphere(2, on_sun) * in.sun_radius", "")],
    "no mirrors": [("bool matte = high_gloss.w < dice.roll(6 + 3 * bounce, gloss[bounce])", "bool matte = true")],
    "a bounce takes another's die": [("dice.sphere(4 + 3 * bounce, scatter[bounce])", "dice.sphere(5 + 3 * bounce, scatter[bounce])")],
    "things 1 and 3 cast no shadow": [("if (any) return true;", "if (any && (link[lane] >> 2 | 2) == 3) continue;\n                if (any) return true;")],
    "no shadows": [("if (!walk<traversal, true>(in, it.sun)) ", "")],
    "no glow": [("it.light = it.light + it.weight * V3{glow.x, glow.y, glow.z};", "")],
    "the skin is 100 times as thick": [("normal * (HALFWAY - height)", "normal * (100.0f * HALFWAY - height)")],
    "bytes are cut and not rounded": [("+ 0.5f); }", "); }")],
    "a pixel's place is off by a tenth": [("float x = (float)(at % in.width)", "float x = 0.1f + (float)(at % in.width)")],
    "the sky is 2/255 too bright": [("it.weight * in.sky", "it.weight * (in.sky + all(2.0f / 255.0f))")],
    "a tone curve for 288 paths": [("289.0f / 32.0f", "288.0f / 32.0f")],
    "the light is 1 percent too weak": [("(in.sunlight * cosine)", "(in.sunlight * (0.99f * cosine))")],
}


def calibrate():
    size = "320x240"
    with concurrent.futures.ThreadPoolExecutor() as pool:
        host, convert, fused = pool.map(lambda it: compiled(*it), [("host", "host.cpp"), ("convert", "convert.cpp"), ("fused", "host.cpp", ["-ffp-contract=fast"])])
    scenes([size], convert)
    with open(f"{here}/best.h") as file:
        text = file.read()

    def changed(number, swaps, flags):
        folder = f"{work}/changed{number}"
        os.makedirs(folder, exist_ok=True)
        for name in ("host.cpp", "same.h", "world.h", "dump.h", "cubql"):
            if not os.path.lexists(f"{folder}/{name}"):
                os.symlink(f"{here}/{name}", f"{folder}/{name}")
        made = text
        for old, new in swaps:
            if old not in made:
                sys.exit(f"best.h has no `{old}`")
            made = made.replace(old, new)
        with open(f"{folder}/best.h", "w") as file:
            file.write(made)
        return compiled(f"host{number}", f"{folder}/host.cpp", [*flags, "-I", folder, "-I", f"{folder}/cubql"], folder)

    with concurrent.futures.ThreadPoolExecutor() as pool:
        rough = changed("rough", [("namespace best {", "#include <string.h>\n" + ROUGH_TEXT + "\nnamespace best {")], ["-ffp-contract=fast", ROUGH])
        wrong = dict(zip(WRONG, pool.map(lambda it: changed(it[0], it[1], STRICT), enumerate(WRONG.values()))))
    right = [(f"{tree}, {how}", program, tree) for how, program in (("strict", host), ("fused", fused), ("fused, and 4 units off", rough)) for tree in CALIBRATED]
    rows = {"right": {}, "wrong": {}}
    for scene in SCENES:
        want = kept_picture(scene, size)
        with gzip.open(f"{root}/experiments/bvh_speed/gpu/loop.{scene}.{size}.pixels.gz", "rt") as file:
            rows["right"][f"{scene}: the proved kernel without a tree"] = pictures.compare(bytes.fromhex(file.read().split()[1]), want)
        for name, program, tree in right:
            rows["right"][f"{scene}: {name}"] = pictures.compare(render(program, tree, f"{work}/{scene}.{size}.{tree}.dump"), want)
        for name, program in wrong.items():
            rows["wrong"][f"{scene}: {name}"] = pictures.compare(render(program, "wide4", f"{work}/{scene}.{size}.wide4.dump"), want)
        for side in rows:
            for name, said in rows[side].items():
                if name.startswith(scene):
                    print(f"{side}  {name:62} {pictures.line(said['all'])}", flush=True)
    with open(f"{root}/out/cuda_baseline/calibration.json", "w") as file:
        json.dump(rows, file, indent=1)
    if os.path.exists(f"{here}/limits.json"):
        with open(f"{here}/limits.json") as file:
            limits = json.load(file)["limits"]
        for side in rows:
            for name, said in rows[side].items():
                over = pictures.faults(said, limits)
                if bool(over) != (side == "wrong"):
                    print(f"limits.json gets this wrong: {side} {name}")


if __name__ == "__main__":
    os.makedirs(work, exist_ok=True)
    if sys.argv[1:] == ["calibrate"]:
        calibrate()
    elif sys.argv[1:]:
        sys.exit(__doc__)
    else:
        sys.exit(check())
