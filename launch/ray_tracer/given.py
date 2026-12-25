#!/usr/bin/env python3
"""Runs launcher/pixel_launch.c on the arguments of `Final.raw_things` in unfinished/join.py, on a fake driver, and compares the memory that it makes for the GPU with
the bytes that AnTT has for that scene (thread/Example.antt), which Rattle's own `initial_memory` agrees with.

usage: given.py OUT_DIR        (needs cc and golden/pixel.ptx; a second)

The claim about `launch_pixels` takes this step on trust, for every scene. gpu/test.py compares each field for a larger scene, and changed launchers.
"""
import os
import re
import subprocess
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
CALL = r"""
#include <stdint.h>
#include <stdio.h>
#include <stddef.h>
struct point { int16_t x, y, z; };
struct color { uint8_t red, green, blue; };
struct raw_thing { struct point low, high; int16_t radius; uint8_t is_ball, gloss; struct color color, glow; };
struct raw_view { struct point eye, corner, right, down, sun_center; int16_t sun_radius; uint16_t width, height; struct color sun_color, sky; };
uint32_t launch_pixels(const struct raw_thing *, size_t, const uint16_t (*)[16], size_t, const struct raw_view *, struct color *, size_t);
#define GRAY {128, 128, 128}
int main(void) {
    struct raw_thing things[] = {{{0, 0, 0}, {0, 0, 0}, 8192, 1, 0, GRAY, GRAY}, {{100, 0, -1}, {200, 10, 3}, 0, 0, 255, GRAY, GRAY}};
    uint16_t noise[1][16] = {{1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 65535}};
    struct raw_view view = {{0, 0, 24576}, {-8192, 8192, -16384}, {16384, 0, 0}, {0, -16384, 0}, {0, 16384, 16384}, 512, 2, 2, GRAY, GRAY};
    struct color out[4];
    return launch_pixels(things, 2, (const uint16_t (*)[16])noise, 1, &view, out, 4) != 0;
}
"""
# Bytes that Rattle gives no value: the gaps between fields, and what a ball leaves of the place for a block's second corner
FREE = {"things": [10, 11, 12, 13, 21, 43], "scene": [35, 39, 68, 69, 70, 71], "noise": []}


def listed(name):
    """A list of bytes in Example.antt"""
    with open(f"{here}/thread/Example.antt") as file:
        return [int(n) for n in re.findall(r"\d+", re.search(rf"^{name}_bytes = \[(.*?)\]", file.read(), re.M | re.S)[1])]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    out = os.path.abspath(sys.argv[1])
    os.makedirs(out, exist_ok=True)
    with open(f"{out}/call.c", "w") as file:
        file.write(CALL)
    subprocess.run(["cc", "-shared", "-fPIC", f"{root}/gpu/tests/fake_cuda.c", "-o", f"{out}/libcuda.so.1"], check=True)
    subprocess.run(["cc", "-O2", f"{out}/call.c", f"{root}/launcher/pixel_launch.c", "-o", f"{out}/call", "-ldl", "-lpthread"], check=True)
    subprocess.run([f"{out}/call"], check=True, env={**os.environ, "LD_LIBRARY_PATH": out, "PIXEL_PTX": f"{root}/golden/pixel.ptx", "FAKE_CUDA_MEMORY": f"{out}/memory"})
    with open(f"{out}/memory") as file:
        first, *blocks = file.read().split("\n")
    _, scene_at, _, count, groups, size = first.split()
    memory = {int(at, 16): bytes.fromhex(data) for _, at, data in (line.split() for line in blocks if line)}
    scene = memory[int(scene_at, 16)]
    # The two pointers lead to the things and the noise, wherever the driver put them.
    leads = [int.from_bytes(scene[at:at + 8], "little") for at in (0, 72)]
    found = {"things": memory[leads[0]], "noise": memory[leads[1]], "scene": scene}
    fine = (count, groups, size) == ("4", "1", "128")
    print(f"  one block of 128 threads for 4 pixels: {'ok' if fine else 'WRONG'}")
    for name, data in found.items():
        expected = listed(name)
        skipped = FREE[name] + ([*range(0, 8), *range(72, 80)] if name == "scene" else [])
        wrong = [at for at in range(max(len(expected), len(data))) if at not in skipped and data[at:at + 1] != bytes(expected[at:at + 1])]
        fine = fine and not wrong and len(expected) == len(data)
        print(f"  the {name}, {len(data)} bytes, as AnTT has them: " + ("ok" if not wrong and len(expected) == len(data) else f"WRONG at {wrong}, {len(expected)} expected"))
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
