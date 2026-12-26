#!/usr/bin/env python3
"""Proves and builds `render_gpu` (gpu/build.py), then tests all that can be tested of it without a GPU.

usage: test.py [OUT_DIR]             (default: out/gpu; about two and a half minutes on 4 cores)

  - The scene that launcher/pixel_launch.c rebuilds has Rattle's own bytes in each field and in each byte that the kernel
    reads. The kernel's PTX, simulated on that very memory, gives the CPU's pixels. With two fields changed over, in C or
    in Rattle, that comparison fails.
  - A failure of any function of the driver, a PTX file with another hash and a missing one or a broken driver end the
    program with an error and no picture. A picture with no pixels and a scene with no things work.
  - A scene of 2^31 things or throws of noise isn't launched, and one with fewer by one is. A picture with no pixels needs no launch, whatever the scene.
  - Copies of the crate with one thing wrong have no proof, each because of the claim that it breaks.

The driver is gpu/tests/fake_cuda.c. scripts/check.sh runs this, as `render-gpu`. Needs scripts/setup.sh's environment.
"""
import concurrent.futures
import hashlib
import os
import re
import shutil
import struct
import subprocess
import sys

import build

root = build.root
sys.path.insert(0, f"{root}/tools")
import ptxsim

out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else f"{root}/out/gpu")
launcher = f"{root}/launcher/pixel_launch.c"
ptx = f"{root}/golden/pixel.ptx"
bad = 0


def say(what, ok, more=""):
    global bad
    bad += not ok
    print(f"  {what}: " + ("ok" if ok else f"WRONG\n{more}"), flush=True)


def edit(path, old, new):
    text = open(path).read()
    assert text.count(old) == 1, (path, old)
    with open(path, "w") as file:
        file.write(text.replace(old, new))


# ---- The harness, which has no proof

def compile_harness(folder):
    """The crates' machine code, from what the bodies step wrote for those below it."""
    uses, layouts = build.below("harness", folder, "--interface", "rti"), build.below("harness", folder, "--codegen-interface", "rtc")
    bodies = build.template("bodies", "harness", f"{folder}/harness")[:-1]
    build.run("bodies", "harness", [*bodies, *uses, *layouts, f"{root}/gpu/tests/harness.rs"])
    return build.objects("harness", folder)


def link_harness(folder, objects, source, to):
    """Joins it to an image with this launcher."""
    os.makedirs(to, exist_ok=True)
    subprocess.run(["cc", "-O2", f"{folder}/harness.imports.o", source, "-o", f"{to}/image", "-ldl", "-lpthread"], check=True)
    library = [f"{build.home}/lib/{c}.rto" for c in build.LIBRARIES]
    subprocess.run([f"{build.home}/bin/rattle", "link", "--unproved", "--crate-name", "harness", "--output", f"{to}/harness",
                    "--image", f"{to}/image", *library, *objects], check=True)
    return f"{to}/harness"


def with_fake(command, **settings):
    env = dict(os.environ, LD_LIBRARY_PATH=f"{out}/fake", PIXEL_PTX=ptx)
    env.update(settings)
    return subprocess.run(command, capture_output=True, env=env, cwd=out)


# ---- The layout

class Layout:
    """What `harness layout` prints: Rattle's bytes, and where each field is."""
    def __init__(self, harness, scene):
        self.regions, self.fields = {}, []
        said = subprocess.run([harness, "layout", scene], capture_output=True, text=True, check=True).stdout
        for line in said.splitlines():
            words = line.split(" ")
            if words[0] == "region":
                self.regions[words[1]] = bytes.fromhex(words[2])
            elif words[0] == "field":
                self.fields.append((words[1], words[2], int(words[3]), int(words[4])))
            else:
                self.pixels = bytes.fromhex(words[1])


class Launched:
    """The memory that the launcher made for the kernel, as the fake driver saw it."""
    def __init__(self, harness, scene, to):
        done = with_fake([harness, "render", scene], FAKE_CUDA_MEMORY=f"{to}/memory")
        assert done.returncode == 0, done.stderr
        first, *rest = open(f"{to}/memory").read().splitlines()
        _, context, self.out, count, _, self.block = first.split(" ")
        self.context, self.out, self.count, self.block = int(context, 16), int(self.out, 16), int(count), int(self.block)
        self.blocks = {int(line.split(" ")[1], 16): bytes.fromhex(line.split(" ")[2]) for line in rest}


def compare(rattles, launched):
    """The fields in which the rebuilt scene differs from Rattle's. Gives where the regions are too."""
    scene = launched.blocks[launched.context]
    at = {name: (offset, size) for region, name, offset, size in rattles.fields if region == "scene"}
    places, wrong = {"scene": launched.context}, []
    if len(scene) != len(rattles.regions["scene"]):
        return places, ["the size of a Scene"]
    for vec in ("things", "noise"):
        offset, _ = at[f"{vec}.pointer"]
        pointer, = struct.unpack_from("<Q", scene, offset)
        if pointer not in launched.blocks:
            wrong.append(f"{vec}.pointer")
        places[vec] = pointer
    if wrong:
        return places, wrong
    for region, name, offset, size in rattles.fields:
        ours = launched.blocks[places[region]]
        if not name.endswith(".pointer") and ours[offset:offset + size] != rattles.regions[region][offset:offset + size]:
            wrong.append(name)
    return places, wrong


def simulate(index, launched):
    """A pixel, by the kernel's PTX on the launcher's memory, and the bytes that it read there."""
    machine = ptxsim.Machine(*ptxsim.parse(ptx))
    for address, data in launched.blocks.items():
        machine.memory.write(address, data)
    dump = ptxsim.Dump()
    dump.count, dump.regions = launched.count, [(launched.context, b"")]
    ranges = [(address, address + len(data)) for address, data in launched.blocks.items()]
    seen, plain = set(), machine.memory.read

    def read(address, size):
        if any(start <= address < end for start, end in ranges):
            seen.update(range(address, address + size))
        return plain(address, size)

    machine.memory.read = read
    return ptxsim.run_entry(machine, dump, [index], "pixel"), seen


def swaps():
    """The launcher, with two neighboring fields of a `Scene` or a `Thing` changed over, for each such pair."""
    text = open(launcher).read()
    for name in ("scene", "thing"):
        start = text.index(f"struct {name} {{\n") + len(f"struct {name} {{\n")
        lines = text[start:text.index("};", start)].splitlines(keepends=True)
        for i in range(len(lines) - 1):
            changed = lines[:i] + [lines[i + 1], lines[i]] + lines[i + 2:]
            kinds = [re.match(r" *(?:struct )?(\w+) (\w+)", line).groups() for line in lines[i:i + 2]]
            yield f"{name}'s {kinds[0][1]} and {kinds[1][1]}", text[:start] + "".join(changed) + text[start + len("".join(lines)):]


def test_layout(objects, harness):
    rattles, launched = Layout(harness, "sample"), Launched(harness, "sample", f"{out}/harness")
    names = [name for region, name, _, _ in rattles.fields]
    say("each field was found once", len(names) == len(set(names)) == 28 + 3 * 7 + 4 + 6 + 4 + 1, names)
    # Within a struct no two numbers may be equal, or changing them over wouldn't show.
    numbers = {}
    for region, name, offset, size in rattles.fields:
        owner = "scene" if region == "scene" else name.split(".")[0]
        numbers.setdefault((region, owner, size), []).append(rattles.regions[region][offset:offset + size])
    say("no two fields of a struct are equal", all(len(set(all_)) == len(all_) for all_ in numbers.values()), numbers)
    places, wrong = compare(rattles, launched)
    say("the rebuilt scene has Rattle's bytes in every field", not wrong, wrong)
    say("the launch has whole blocks of 128 threads", launched.block == 128 and launched.count == 6)

    with concurrent.futures.ProcessPoolExecutor() as pool:
        got = list(pool.map(simulate, range(6), [launched] * 6))
    say("the simulated kernel gives the CPU's pixels on that memory", b"".join(pixel for pixel, _ in got) == rattles.pixels,
        b"".join(pixel for pixel, _ in got).hex() + " " + rattles.pixels.hex())
    seen = set().union(*(some for _, some in got))
    compared, read_fields, between, unknown = set(), set(), 0, []
    for region, name, offset, size in rattles.fields:
        where = set(range(places[region] + offset, places[region] + offset + size))
        compared |= where
        if where & seen:
            read_fields.add(name)
    # What the kernel reads outside of every field: the tag that says ball or block, and padding that it copies along.
    for address in sorted(seen - compared):
        region = next(name for name, start in places.items() if start <= address < start + len(launched.blocks[start]))
        offset = address - places[region]
        same = launched.blocks[places[region]][offset] == rattles.regions[region][offset]
        between += same
        if not same:
            unknown.append(f"{region}+{offset}")
    say(f"the kernel read {len(read_fields)} of the {len(names)} fields, and {between} bytes between them (tags and padding), which are Rattle's too",
        not unknown and between > 0, unknown)
    never = sorted(set(names) - read_fields)
    print(f"    never read, and compared all the same: {', '.join(never) or 'none'}")

    def swapped(numbered):
        number, (what, text) = numbered
        to = f"{out}/swaps/{number}"
        os.makedirs(to, exist_ok=True)
        with open(f"{to}/launch.c", "w") as file:
            file.write(re.sub(r"_Static_assert\(.*\n", "", text))
        return what, compare(rattles, Launched(link_harness(out, objects, f"{to}/launch.c", to), "sample", to))[1]
    with concurrent.futures.ThreadPoolExecutor() as pool:
        found = list(pool.map(swapped, enumerate(swaps())))
    unseen = [what for what, wrong in found if not wrong]
    say(f"with any two neighbors of a struct changed over in C, it differs ({len(found)} pairs)", not unseen, unseen)


def test_changed_rattle():
    """Rattle's own layout changes, and the launcher doesn't know."""
    folder = f"{out}/changed"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree(f"{out}/crates", f"{folder}/crates")
    edit(f"{folder}/crates/optics/src/lib.rt", "    pub right: Point,\n    pub down: Point,\n", "    pub down: Point,\n    pub right: Point,\n")
    for name in ("optics", "lemmas", "plain_gpu", "gpu"):
        source = f"{root}/gpu/src/lib.rt" if name == "gpu" else f"{folder}/crates/{name}/src/lib.rt"
        uses, layouts = build.below(name, folder, "--interface", "rti"), build.below(name, folder, "--codegen-interface", "rtc")
        bodies = build.template("bodies", name, f"{folder}/{name}")[:-1]
        build.run("bodies", name, [*bodies, *uses, *layouts, source])
        build.run("interface", name, [*build.without(bodies, ("--export-output", "--output")), "--output", f"{folder}/{name}.rti",
                                      "--codegen-output", f"{folder}/{name}.rtc", *uses, *layouts, source])
    harness = link_harness(folder, compile_harness(folder), launcher, f"{folder}/harness_")
    wrong = compare(Layout(harness, "sample"), Launched(harness, "sample", folder))[1]
    say("with two fields of Rattle's `Camera` declared the other way around, it differs", "camera.right.x" in wrong, wrong)


# ---- Errors and edges

def test_errors(harness):
    program = [f"{out}/render_gpu", "stairs", "64", "48"]

    def fails(what, text, **settings):
        done = with_fake(program, **settings)
        say(f"{what}: an error and no picture", done.returncode != 0 and not done.stdout and text in done.stderr.decode(),
            f"exit {done.returncode}\n{done.stderr.decode()}")

    for name in re.findall(r"\{&cu\.\w+, \"(\w+?)(?:_v2)?\"\}", open(launcher).read()):
        fails(f"{name} fails", f"{name}", FAKE_CUDA_FAIL=name)
    # An empty path wouldn't do: where there is a driver, the system finds it all the same. This file stops the search.
    os.makedirs(f"{out}/broken_driver", exist_ok=True)
    with open(f"{out}/broken_driver/libcuda.so.1", "w") as file:
        file.write("not a library")
    fails("a driver that can't be opened", "can't open libcuda", LD_LIBRARY_PATH=f"{out}/broken_driver:{out}/fake")
    text = open(ptx, "rb").read()
    with open(f"{out}/changed.ptx", "wb") as file:
        file.write(text.replace(b"add.rn.f64", b"sub.rn.f64", 1))
    fails("a PTX file with one instruction changed", "SHA-256", PIXEL_PTX=f"{out}/changed.ptx")
    fails("no PTX file", "can't open", PIXEL_PTX=f"{out}/nowhere.ptx")

    small = ptxsim.read_dump(open(f"{root}/golden/stairs_64x48.dump").read()).results
    large = ptxsim.read_dump(open(f"{root}/golden/stairs_320x240.dump").read()).results
    for what, results, code, text in (("the CPU's pixels", small, 0, "ALL PASS"), ("one bit wrong", bytes([small[0] ^ 1]) + small[1:], 1, "FAILED")):
        for pixels in (results, large):
            with open(f"{out}/results_{len(pixels) // 3}", "wb") as file:
                file.write(pixels)
        done = with_fake([f"{root}/gpu/gpu_test.sh", out], FAKE_CUDA_RESULTS=f"{out}/results")
        say(f"gpu_test.sh, on a driver that gives {what}", done.returncode == code and done.stdout.decode().endswith(f"{text}\n"),
            (done.stdout + done.stderr).decode())

    done = with_fake([harness, "render", "empty"], FAKE_CUDA_FAIL="cuInit")
    say("a picture with no pixels: no launch, and no error", done.returncode == 0 and done.stdout == b"pixels \n", done.stderr.decode())
    bare, launched = Layout(harness, "bare"), Launched(harness, "bare", f"{out}/harness")
    wrong = [name for name in compare(bare, launched)[1] if not name.startswith("things.pointer")]
    say("a scene with no things: rebuilt, and the simulated kernel gives the CPU's pixels", not wrong
        and b"".join(simulate(i, launched)[0] for i in range(6)) == bare.pixels, wrong)


def test_sizes():
    """`launch_pixels` itself, with lengths that no Rattle program here can make. Where the size is refused it reads no thing, so a pointer to none will do. The largest
    size that isn't refused gets to the driver, which fails here at once."""
    for name, source, flags in (("sizes", launcher, []), ("sizes_unchecked", f"{out}/unchecked.c", [])):
        if name == "sizes_unchecked":
            shutil.copy(launcher, source)
            edit(source, "if (things_length >= LARGEST || noise_length >= LARGEST)", "if (0)")
        subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-Werror", *flags, f"{root}/gpu/tests/sizes.c", source, "-o", f"{out}/{name}", "-ldl", "-lpthread"], check=True)

    def gives(program, things, noise, width):
        done = with_fake([f"{out}/{program}", str(things), str(noise), str(width)], FAKE_CUDA_FAIL="cuInit")
        return done.stdout.decode().strip(), done.stderr.decode()

    refused, limit = str(0xffffffff), 2**31
    for what, things, noise in (("2^31 things", limit, 0), ("2^31 throws of noise", 0, limit), ("2^63 things", 2**63, 0)):
        status, said = gives("sizes", things, noise, 4)
        say(f"{what}: refused, and the driver isn't called", status == refused and "too many things" in said and "cuInit" not in said, (status, said))
    status, said = gives("sizes", limit - 1, limit - 1, 4)
    say("one less of both: on to the driver", status == "999" and "cuInit(0) failed" in said, (status, said))
    status, said = gives("sizes", limit, limit, 0)
    say("2^31 of both and no pixels: no launch, and no error", (status, said) == ("0", ""), (status, said))
    status, said = gives("sizes_unchecked", limit, 0, 4)
    say("a launcher without the check goes on to the driver with 2^31 things", status == "999" and "cuInit(0) failed" in said, (status, said))


# ---- Broken copies

# What is changed, and a part of the error about the claim that this breaks.
BROKEN = {
    "the eye's place given as the corner's": ("src/lib.rt", "eye: raw_point(scene.camera.eye)", "eye: raw_point(scene.camera.corner)",
        "grind_qf only (known.prove, known.as_slice.ensures.value"),
    "the launch promises the first pixel's color for each pixel": ("specs/Launch.antt", "}) at (answer_of it)))", "}) 0 (answer_of it)))",
        "and the other has `0` (found)"),
    "the launch's status isn't looked at": ("src/lib.rt", """    if status != 0 {
        panic!("the launch on the GPU failed");
    }
""", "", "goal prove-2, "),
    "the launch asks for fewer threads than a picture can have": ("src/lib.rt", "< 2 ^ 32 }", "< 2 ^ 31 }",
        "goal launch_pixels-status-requires-clause-no_wrap, "),
}


def broken(what):
    path, old, new, _ = BROKEN[what]
    folder = f"{out}/broken/{list(BROKEN).index(what)}"
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)
    for part in ("src", "specs", "proofs"):
        shutil.copytree(f"{root}/gpu/{part}", f"{folder}/gpu/{part}")
    edit(f"{folder}/gpu/{path}", old, new)
    for name in build.BELOW["gpu"]:
        for file in os.listdir(out):
            if file.startswith(f"{name}."):
                os.symlink(f"{out}/{file}", f"{folder}/{file}")
    done = subprocess.run([sys.executable, "-c", f"import build; build.prove('gpu', '{folder}/gpu', '{folder}')"],
                          cwd=f"{root}/gpu", capture_output=True, text=True, env=dict(os.environ, THREADS="1"))
    return done.returncode, done.stdout + done.stderr


def main():
    subprocess.run([sys.executable, f"{root}/gpu/build.py", out], check=True)
    os.makedirs(f"{out}/fake", exist_ok=True)
    subprocess.run(["cc", "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror", "-o", f"{out}/fake/libcuda.so.1",
                    f"{root}/gpu/tests/fake_cuda.c"], check=True)
    recorded = re.search(r'PIXEL_PTX_SHA256 "(\w+)"', open(launcher).read())[1]
    say("the launcher knows golden/pixel.ptx by its hash", hashlib.sha256(open(ptx, "rb").read()).hexdigest() == recorded)
    objects = compile_harness(out)
    harness = link_harness(out, objects, launcher, f"{out}/harness")
    with concurrent.futures.ThreadPoolExecutor() as pool:
        proofs = pool.map(broken, BROKEN)
        test_layout(objects, harness)
        test_changed_rattle()
        test_errors(harness)
        test_sizes()
        for (what, (_, _, _, claim)), (code, report) in zip(BROKEN.items(), proofs):
            say(f"{what}: no proof", code == 1 and "gpu: theorem: FAILED" in report and claim in report, report)
    print("render_gpu, without a GPU: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
