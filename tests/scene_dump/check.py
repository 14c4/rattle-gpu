#!/usr/bin/env python3
"""Makes the CPU's results that other tests compare with again, and says whether they are those that are committed.

usage: check.py [OUT_DIR]        (default: out/cpu_results; under a minute. Changes nothing that is committed)

scripts/check.sh and scripts/gpu_test.sh compare the simulator and a GPU with these files, and nothing else makes them again:
  golden/stairs_64x48.dump, golden/stairs_320x240.dump      a scene in memory and the CPU's pixels, by make_dump.sh beside this
  golden/stairs_320x240_cpu.ppm                             the same pixels as a picture
  tests/trig/cpu.txt                                        the CPU's sin_cos, by tests/trig/main.rs

A dump has the addresses at which the scene lay, and those differ each time. So the addresses are left out of the comparison: those of the regions, and in the
scene the words that lead to them, which have to lead to the start of the same region. All other bytes have to be equal.
It also changes the committed dump in seven ways, of which it has to find six and take the one that only moves the scene.

Needs scripts/setup.sh's environment. The CPU here has to do IEEE arithmetic, and no GPU is needed.
"""
import os
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SIZES = [(64, 48), (320, 240)]
REGIONS = ["scene", "things", "noise"]


def read(text):
    """What a dump says, without its addresses: the size, each region's length and bytes, where the scene points and to what, and the pixels."""
    lines = text.split("\n")
    if len(lines) != 10 or lines[9] or not lines[0].startswith("size ") or not lines[8].startswith("pixels "):
        raise ValueError("this isn't a dump of a scene")
    size, scene, pointers, *others, pixels = lines[0], lines[1:3], lines[3], lines[4:6], lines[6:8], lines[8]
    found, addresses = {"size": size, "pointers": pointers, "pixels": bytes.fromhex(pixels[7:])}, {}
    for name, (head, data) in zip(REGIONS, [scene, *others]):
        kind, address, length = head.split(" ")
        found[name], addresses[int(address, 16)] = bytearray.fromhex(data), name
        if kind != name or len(found[name]) != int(length):
            raise ValueError(f"the region {name} isn't as its first line says")
    for at in map(int, pointers.split(" ")[2:]):
        word = int.from_bytes(found["scene"][at:at + 8], "little")
        found[f"what the scene's bytes from {at} lead to"] = addresses.get(word, "nothing here")
        found["scene"][at:at + 8] = bytes(8)
    return found


def differences(one, other):
    """The names of what differs between two dumps."""
    try:
        one, other = read(one), read(other)
    except ValueError as error:
        return [str(error)]
    return [name for name in {**one, **other} if one.get(name) != other.get(name)]


def changed(text):
    """The dump with one thing changed, and what has to be found then."""
    lines = text.split("\n")

    def flipped(line, digit):
        was = lines[line]
        return "\n".join([*lines[:line], was[:digit] + format(int(was[digit], 16) ^ 1, "x") + was[digit + 1:], *lines[line + 1:]])

    # Everything 4096 further on: the regions, and the two words that lead to them
    moved = list(lines)
    for line in (1, 4, 6):
        name, address, length = lines[line].split(" ")
        moved[line] = f"{name} {int(address, 16) + 4096:x} {length}"
    scene = bytearray.fromhex(lines[2])
    for at in map(int, lines[3].split(" ")[2:]):
        scene[at:at + 8] = (int.from_bytes(scene[at:at + 8], "little") + 4096).to_bytes(8, "little")
    moved[2] = scene.hex()
    first = int(lines[3].split(" ")[2])
    return [("the scene lies elsewhere", "\n".join(moved), []),
            ("one bit of the last pixel", flipped(8, len(lines[8]) - 1), ["pixels"]),
            ("one bit of the scene's width", flipped(2, 2 * 64), ["scene"]),
            ("one bit of a thing", flipped(5, 40), ["things"]),
            ("one bit of the noise", flipped(7, 1000), ["noise"]),
            ("the scene leads elsewhere", flipped(2, 2 * first), [f"what the scene's bytes from {first} lead to"]),
            ("a line is missing", "\n".join(lines[:6] + lines[8:]), ["this isn't a dump of a scene"])]


def built(out):
    """The executable that prints sin_cos. make_cpu.sh in tests/trig writes over the committed file."""
    home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
    crates = ["core", "os", "access", "heap", "global", "alloc", "std"]
    subprocess.run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "trig", "--output", f"{out}/trig", "--library-crates", ",".join(crates),
                    *[f"{crate}={home}/lib/{crate}.rti" for crate in crates], f"trig={root}/tests/trig/main.rs,core,std"], check=True, capture_output=True)
    return f"{out}/trig"


def contents(path, mode="r"):
    with open(path, mode) as file:
        return file.read()


def main():
    if len(sys.argv) > 2 or sys.argv[1:2] in (["-h"], ["--help"]):
        sys.exit(__doc__)
    out = os.path.abspath(sys.argv[1] if len(sys.argv) == 2 else f"{root}/out/cpu_results")
    os.makedirs(out, exist_ok=True)
    bad = 0

    def say(what, wrong):
        nonlocal bad
        bad += bool(wrong)
        print(f"  {what}: " + (f"WRONG: {', '.join(wrong)}" if wrong else "ok"), flush=True)

    committed = contents(f"{root}/golden/stairs_64x48.dump")
    for what, text, expected in changed(committed):
        found = differences(committed, text)
        say(f"{what}, which " + ("has to be found" if expected else "makes no difference"), [] if found == expected else [f"found {found}"])

    said = subprocess.run([built(out)], check=True, capture_output=True, text=True).stdout
    say("tests/trig/cpu.txt", [] if said == contents(f"{root}/tests/trig/cpu.txt") else ["the CPU gives something else here"])

    for width, height in SIZES:
        name = f"stairs_{width}x{height}"
        with open(f"{out}/{name}.dump", "w") as file:
            subprocess.run([f"{root}/tests/scene_dump/make_dump.sh", "stairs", str(width), str(height)], check=True, stdout=file)
        new = contents(f"{out}/{name}.dump")
        say(f"golden/{name}.dump, but for its addresses", differences(contents(f"{root}/golden/{name}.dump"), new))
    picture = b"P6 320 240 255\n" + read(new)["pixels"]
    say("golden/stairs_320x240_cpu.ppm", [] if picture == contents(f"{root}/golden/stairs_320x240_cpu.ppm", "rb") else ["it has other pixels"])

    print("SOME WRONG" if bad else "ALL AS COMMITTED")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
