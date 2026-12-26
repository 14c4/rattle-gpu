#!/usr/bin/env python3
"""Makes the two kernels of the blur, breaks them, and blurs pictures with their PTX in the simulator.

usage: check.py OUT_DIR [--update-golden]        (a minute on 4 cores)

  - Rattle has to give a verdict with no axioms, and rattle-ptx a proof of each kernel. ptxas has to accept the PTX. That PTX and the CPU's results have to be what golden/blur holds
  - each wrong version of the kernels, of the specification or of a bound has to be refused by the theorem step, at the goal or in the lemma named here, which is about the mistake
  - in the simulator, a launch of `rows` and one of `columns` on what it left have to give what `reference` says, which is written from the definition and knows of no passes. So has the
    picture in between. Nothing else in memory may change

**The last part is a test of some pictures, one thread after another.** That the two launches can be put together isn't proved here.
Needs scripts/setup.sh's environment, and build/rattle-ptx (or RATTLE_PTX).
"""
import math
import multiprocessing
import os
import random
import re
import shutil
import struct
import subprocess
import sys
from fractions import Fraction
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, f"{root}/tools")
import ptxsim

rattle_ptx = os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx")
LIBRARIES = ["core", "os", "access", "heap", "global", "alloc", "std"]
KERNELS = {"rows": "u32", "columns": "u8"}

MAIN, SPEC, PLACES, ROUNDING, PASSES, BOUNDS = "src/main.rt", "specs/Lib.antt", "proofs/Places.antt", "proofs/Rounding.antt", "proofs/Passes.antt", "proofs/Bounds.antt"
MEAN = "(a + 4 * b + 6 * c + 4 * d + e + 128) / 256"
# What is wrong, the layer that has to see it, and the goal or lemma at which it does. Then the changes: a file, some text of it, and what takes its place.
WRONG = [
    # ---- the code, against its contract
    ("a neighborhood that goes one past the axis", "contract", "goal returns-clause-inside", [(MAIN, "moved - 2 < count", "moved - 2 <= count")]),
    ("a neighborhood that starts one step too far", "contract", "goal overflow_sub-moved", [(MAIN, "moved < 2", "moved < 1")]),
    ("past the end of an axis it goes on at the start", "contract", "goal returns", [(MAIN, "        count - 1\n", "        0\n")]),
    ("past the end of an axis it takes the last point but one", "contract", "goal returns", [(MAIN, "        count - 1\n", "        count - 2\n")]),
    ("a pixel of the row is missing", "contract", "rows-returns", [(MAIN, "    a + 4 * b + 6 * c + 4 * d + e\n", "    a + 4 * b + 6 * c + 4 * d\n")]),
    ("a pixel of the row is there twice", "contract", "rows-returns", [(MAIN, "near(width, x, 3)", "near(width, x, 2)")]),
    ("two weights changed places", "contract", "rows-returns", [(MAIN, "    a + 4 * b + 6 * c + 4 * d + e\n", "    a + 6 * b + 4 * c + 4 * d + e\n")]),
    ("a pixel of the column is there twice", "contract", "columns-returns", [(MAIN, "near(height, y, 4)", "near(height, y, 3)")]),
    ("divided by 255", "contract", "columns-returns", [(MAIN, MEAN, MEAN.replace("256", "255"))]),
    ("divided by 16 only", "contract", "goal cast-result", [(MAIN, MEAN, MEAN.replace("256", "16"))]),
    ("rounded down", "contract", "columns-returns", [(MAIN, MEAN, MEAN.replace(" + 128", ""))]),
    ("the row's sum is divided already", "contract", "rows-returns", [(MAIN, "    a + 4 * b + 6 * c + 4 * d + e\n", "    (a + 4 * b + 6 * c + 4 * d + e + 8) / 16\n")]),
    ("the row's sum is kept in 8 bits", "contract", "goal cast-result", [(MAIN, "    a + 4 * b + 6 * c + 4 * d + e\n", "    (a + 4 * b + 6 * c + 4 * d + e) as u8 as u32\n")]),
    ("nothing is asked of the sums' size", "contract", "goal overflow_mul-result", [(MAIN, "    requires small { specs.are_small context.now.sums.now }\n", "")]),
    ("a row is as long as the picture is high", "contract", "goal in_bounds", [(MAIN, "let row = index as usize / width * width;", "let row = index as usize / width * context.height as usize;")]),
    ("a row is one longer than it is", "contract", "goal in_bounds", [(MAIN, "near(height, y, 1) * width + x", "near(height, y, 1) * (width + 1) + x")]),
    ("x and y changed places", "contract", "goal near-requires-clause-inside", [(MAIN, "    let x = index as usize % width;\n    let y = index as usize / width;\n", "    let y = index as usize % width;\n    let x = index as usize / width;\n")]),
    ("the pixel after the last is read", "contract", "goal in_bounds", [(MAIN, "pixels[row + near(width, x, 4)]", "pixels[row + near(width, x, 4) + 1]")]),
    ("the picture may have fewer pixels than its size says", "contract", "goal in_bounds", [(MAIN, "    requires whole { length context.now.pixels.now ≡ context.now.width * context.now.height }\n", "")]),
    ("each result is that of the next index", "contract", "rows-returns", [(MAIN, "let x = index as usize % width;\n    let row", "let x = (index as usize + 1) % width;\n    let row")]),
    # ---- the two passes, against the blur. Code and contract agree with each other in the first three, so only the theorem about both can see the mistake
    ("both passes round, and both contracts say so", "the two passes", "gives_the_blur", [
        (SPEC, "across xs width x y = sum 5 λ k. weight k * pixel xs width (near width x k) y", "across xs width x y = (sum 5 (λ k. weight k * pixel xs width (near width x k) y) + 8) / 16"),
        (SPEC, "(near height y j)) + 128) / 256\n\nabbrev pub down_at", "(near height y j)) + 8) / 16\n\nabbrev pub down_at"),
        (SPEC, "get_or sums place 0 ≤ 4080", "get_or sums place 0 ≤ 255"), ("proofs/Lib.antt", "≡ Some x → x ≤ 4080", "≡ Some x → x ≤ 255"),
        (MAIN, "    a + 4 * b + 6 * c + 4 * d + e\n", "    (a + 4 * b + 6 * c + 4 * d + e + 8) / 16\n"), (MAIN, MEAN, "(a + 4 * b + 6 * c + 4 * d + e + 8) / 16")]),
    ("the second pass rounds down, and its contract says so", "the two passes", "gives_the_blur", [
        (SPEC, "(near height y j)) + 128) / 256\n\nabbrev pub down_at", "(near height y j)) + 0) / 256\n\nabbrev pub down_at"), (MAIN, MEAN, MEAN.replace(" + 128", ""))]),
    ("the second pass looks a pixel up in the wrong row, and its contract says so", "the two passes", "gives_the_blur", [
        (SPEC, "(λ j. weight j * pixel sums width x (near height y j))", "(λ j. weight j * pixel sums width x (near height y 2))"),
        *((MAIN, f"near(height, y, {j})", "near(height, y, 2)") for j in (0, 1, 3, 4)),
        *(("proofs/Lib.antt", f"on {j} known.near{more}.result known.element-sums", f"on 2 known.near{more}.result known.element-sums") for j, more in ((0, ""), (1, "-2"), (3, "-4"), (4, "-5")))]),
    # ---- the bounds and the rounding, which no code shows
    ("one block of threads more has an index for each", "the bounds", "one_each", [(BOUNDS, "one_each : (n : ℕ) → n ≤ 2 ^ 32 - 128 →", "one_each : (n : ℕ) → n ≤ 2 ^ 32 - 127 →")]),
    ("weights of 4,101 together fit in 32 bits", "the bounds", "the_last", [(BOUNDS, "largest 4100 <", "largest 4101 <")]),
    ("the bound is an axiom", "the bounds", "Bounds.the_last`", [(BOUNDS, "pub the_last : largest 4100 < 2 ^ 32\nthe_last = omega\n", "axiom the_last : largest 4100 < 2 ^ 32\n")]),
    ("rounding twice gives the same", "the rounding", "twice_is_close", [(ROUNDING, "≤ blurred xs width height x y + 1)", "≤ blurred xs width height x y)")]),
    ("it differs for a picture where it doesn't", "the rounding", "it_differs", [(ROUNDING, "it_differs : twice [ 0, 0, 0, 1 ] 2 2 1 1 ≢ blurred [ 0, 0, 0, 1 ] 2 2 1 1", "it_differs : twice [ 0, 0, 0, 3 ] 2 2 1 1 ≢ blurred [ 0, 0, 0, 3 ] 2 2 1 1")]),
]


def refused(out, number):
    what, layer, about, changes = WRONG[number]
    folder = f"{out}/wrong_{number}"
    shutil.copytree(here, f"{folder}/blur", ignore=shutil.ignore_patterns("*.py"))
    for name, old, new in changes:
        with open(f"{folder}/blur/{name}") as file:
            text = file.read()
        assert text.count(old) == 1, (what, old, text.count(old))
        with open(f"{folder}/blur/{name}", "w") as file:
            file.write(text.replace(old, new))
    done = subprocess.run([sys.executable, f"{root}/scripts/prove.py", f"{folder}/out", f"blur={folder}/blur"], capture_output=True, text=True, env=dict(os.environ, THREADS="1"))
    said = done.stdout + done.stderr
    # Where it was refused: the goals that the compiler names, and each lemma or answer in proofs/ with an error in it.
    found, files = set(re.findall(r"^    (goal \S+?)(?:-pixels|-sums)?(?:-\d)?, line", said, re.M)), set()
    for name, line in re.findall(r"^ +--> \S*/blur/(\S+?):(\d+):", said, re.M):
        files.add(name)
        if name.endswith(".antt"):
            with open(f"{folder}/blur/{name}") as file:
                above = "".join(file.readlines()[:int(line)])
            found.update(re.findall(r"^ *(?:pub )?(\S+)(?: \{\S+\})? : ", above, re.M)[-1:])
    found |= {f"{name}`" for name in re.findall(r"rests on the axiom `\S*proofs\.(\S+)`", said)}
    # Where the code keeps its contract, nothing but the theorem about both passes may complain.
    alone = layer != "the two passes" or files == {PASSES}
    return done.returncode == 1 and "blur: theorem: FAILED" in said and about in found and alone, f"at {', '.join(sorted(found))} in {', '.join(sorted(files))}"


# ---- The reference. It is written from the definition: one sum over 25 pixels, with places that may be negative and are then moved to the edge, and one exact division.

def held(at, count):
    return min(max(at, 0), count - 1)


def nearest(number):
    return math.floor(number + Fraction(1, 2))


def whole_sum(pixel, width, height, x, y):
    return sum(math.comb(4, 2 + across) * math.comb(4, 2 + down) * pixel(held(x + across, width), held(y + down, height)) for down in range(-2, 3) for across in range(-2, 3))


def reference(pixels, width, height):
    """The blurred picture"""
    return [nearest(Fraction(whole_sum(lambda x, y: pixels[y * width + x], width, height, x, y), 256)) for y in range(height) for x in range(width)]


def between(pixels, width, height):
    """What the first launch has to leave"""
    return [sum(math.comb(4, 2 + across) * pixels[y * width + held(x + across, width)] for across in range(-2, 3)) for y in range(height) for x in range(width)]


def rounded_twice(pixels, width, height):
    """What a program gives that rounds after each pass, for pictures that tell the two apart"""
    rows = [nearest(Fraction(each, 16)) for each in between(pixels, width, height)]
    turned = between([rows[y * width + x] for x in range(width) for y in range(height)], height, width)
    return [nearest(Fraction(turned[x * height + y], 16)) for y in range(height) for x in range(width)]


# ---- Two launches, in the simulator. Both contexts are written before the first one, as M13 asks.

CONTEXTS, PICTURE, SUMS, RESULT, UNTOUCHED = 0x8000, 0x1000000000, 0x2000000000, 0x8000000000, 0xAA


class Launches:
    def __init__(self, ptx, width, height):
        self.width, self.height, self.count, self.memory, self.machines = width, height, width * height, ptxsim.Memory(), {}
        for name in KERNELS:
            machine = ptxsim.Machine(*ptxsim.parse(f"{ptx}/{name}.ptx"))
            machine.memory = self.memory
            self.machines[name] = machine, machine.functions[name], machine.functions[name].code
        # A context, as Rattle lays out a `Picture` and a `Sums`
        for number, data in enumerate((PICTURE, SUMS)):
            self.memory.write(CONTEXTS + 32 * number, struct.pack("<QQII", data, self.count, width, height))

    def run(self, name, indices, swapped=False):
        """The threads with these numbers, one after another"""
        machine, entry, code = self.machines[name]
        context, results = (CONTEXTS, SUMS) if name == "rows" else (CONTEXTS + 32, RESULT)
        for index in indices:
            entry.code = [line.replace("%ctaid.x", str(index)) for line in code]
            machine.run(name, [struct.pack("<Q", context), struct.pack("<Q", results), struct.pack("<I", self.count)])

    def launch(self, name):
        self.run(name, range(max(1, (self.count + 127) // 128) * 128))

    def pages(self):
        return {number: bytes(page) for number, page in self.memory.pages.items() if any(page)}


def blurred(ptx, what, width, height, pixels, order=("rows", "columns")):
    """Blurs a picture, and gives what is in between, the result, and what is wrong with the rest of memory."""
    it = Launches(ptx, width, height)
    guard = bytes([UNTOUCHED]) * 64
    for place, size in ((PICTURE, 1), (SUMS, 4), (RESULT, 1)):
        it.memory.write(place - 64, guard + bytes([UNTOUCHED]) * (size * it.count) + guard)
    it.memory.write(PICTURE, bytes(pixels))
    before = it.pages()
    for name in order:
        it.launch(name)
    sums, result = list(struct.unpack(f"<{it.count}I", it.memory.read(SUMS, 4 * it.count))), list(it.memory.read(RESULT, it.count))
    # With the two arrays as they were, all of memory has to be as it was.
    it.memory.write(SUMS, bytes([UNTOUCHED]) * (4 * it.count))
    it.memory.write(RESULT, bytes([UNTOUCHED]) * it.count)
    return sums, result, "" if it.pages() == before else "something else in memory has changed"


def pictures():
    some = random.Random(12)
    for width, height in ((0, 0), (5, 0), (0, 3)):
        yield "no pixels", width, height, []
    for value in (0, 7, 255):
        yield f"one pixel of {value}", 1, 1, [value]
    yield "the least that tells rounding once from rounding twice", 2, 2, [0, 0, 0, 1]
    yield "the least that tells the order of two rounded passes", 2, 2, [0, 0, 0, 2]
    for width, height in ((9, 1), (1, 9), (2, 1), (1, 2), (2, 3), (3, 2), (4, 3), (3, 7), (6, 5), (13, 10), (16, 9)):
        yield "random", width, height, list(some.randbytes(width * height))
    for value in (0, 1, 254, 255):
        yield f"all {value}", 6, 5, [value] * 30
    for x, y in ((3, 3), (0, 0), (6, 0), (1, 5), (6, 5)):
        yield f"one 255, at {x}, {y}", 7, 6, [255 * (at == y * 7 + x) for at in range(42)]
    yield "a checkerboard", 8, 7, [255 * ((at % 8 + at // 8) % 2) for at in range(56)]
    yield "one step from left to right", 9, 4, [255 * (at % 9 > 4) for at in range(36)]
    yield "a gradient along the rows", 11, 5, [25 * (at % 11) for at in range(55)]
    yield "a gradient along the columns", 5, 11, [25 * (at // 5) for at in range(55)]


def picture_right(ptx, what, width, height, pixels):
    sums, result, problem = blurred(ptx, what, width, height, pixels)
    right = reference(pixels, width, height)
    if sums != between(pixels, width, height):
        problem += "the picture in between is wrong. "
    if result != right:
        problem += f"the result is wrong: {result}, and not {right}. "
    return not problem, f"{width} by {height}, {what}", problem, rounded_twice(pixels, width, height) != right


def far_right(ptx, width, height):
    """A picture with about as many pixels as a launch can have, of which only those exist that a few results need: around each corner, and in the middle."""
    it = Launches(ptx, width, height)
    pixel = lambda x, y: (x * 37 + y * 101 + x * y) % 256
    some = lambda count: sorted(at for at in {0, 1, count // 2, count - 2, count - 1} if 0 <= at < count)
    wrong, asked = [], [(x, y) for x in some(width) for y in some(height)]
    for x, y in asked:
        needed = sorted({held(y + down, height) for down in range(-2, 3)})
        for row in needed:
            for across in range(-2, 3):
                at = held(x + across, width)
                it.memory.write(PICTURE + row * width + at, bytes([pixel(at, row)]))
        it.run("rows", [row * width + x for row in needed])
        it.run("columns", [y * width + x])
        got = it.memory.read(RESULT + y * width + x, 1)[0]
        if got != nearest(Fraction(whole_sum(pixel, width, height, x, y), 256)):
            wrong.append((x, y, got))
    return not wrong, f"{width} by {height}, which is 2^32 - {2 ** 32 - width * height} pixels, {len(asked)} of them", str(wrong), False


# ---- This machine's own results, for golden/blur and a GPU

CPU = """fn dump(name: &str, scalar: &str, count: u32, elements: &[u8], number: usize, width: u32, height: u32, results: &[u8]) {
    println!("kernel {} {} {}", name, count, scalar);
    print!("context 10000 24\\n");
    for byte in 0x20000_u64.to_le_bytes() { print!("{:02x}", byte); }
    for byte in (number as u64).to_le_bytes() { print!("{:02x}", byte); }
    for byte in width.to_le_bytes() { print!("{:02x}", byte); }
    for byte in height.to_le_bytes() { print!("{:02x}", byte); }
    print!("\\npointers 1 0\\nelements 20000 {}\\n", elements.len());
    for byte in elements { print!("{:02x}", *byte); }
    print!("\\nresults ");
    for byte in results { print!("{:02x}", *byte); }
    println!();
}

fn main() {
    let width = 61_u32;
    let height = 47_u32;
    let count = width * height;
    let mut pixels: Vec<u8> = Vec::new();
    let mut state = 12_u64;
    for index in 0..count {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let (x, y) = (index % width, index / width);
        // Noise, and beside it a checkerboard, a white and a black field, a gradient and single points.
        pixels.push(if y < 20 { (state >> 56) as u8 } else if x < 15 { if (x + y) % 2 == 0 { 255 } else { 0 } } else if x < 25 { 255 } else if x < 32 { 0 }
            else if x < 47 { (y * 9 % 256) as u8 } else if x % 5 == 0 && y % 6 == 0 { 255 } else { 0 });
    }
    let picture = Picture { pixels: &pixels, width, height };
    let mut sums: Vec<u32> = Vec::new();
    let mut bytes: Vec<u8> = Vec::new();
    for index in 0..count {
        let sum = rows(&picture, index);
        sums.push(sum);
        for byte in sum.to_le_bytes() { bytes.push(byte); }
    }
    dump("rows", "u32", count, &pixels, pixels.len(), width, height, &bytes);
    let between = Sums { sums: &sums, width, height };
    let mut result: Vec<u8> = Vec::new();
    for index in 0..count { result.push(columns(&between, index).value); }
    dump("columns", "u8", count, &bytes, sums.len(), width, height, &result);
}
"""


def on_cpu(folder):
    shutil.copytree(here, folder, ignore=shutil.ignore_patterns("*.py"))
    with open(f"{folder}/{MAIN}") as file:
        text = file.read()
    with open(f"{folder}/{MAIN}", "w") as file:
        file.write(text[:text.index("fn main()")] + CPU)
    home = os.environ.get("RATTLE_HOME", os.path.expanduser("~/.rattle"))
    done = subprocess.run([f"{home}/bin/rattle", "build", "--unproved", "--crate-name", "blur", "--output", f"{folder}/cpu", "--library-crates", ",".join(LIBRARIES),
                           *[f"{c}={home}/lib/{c}.rti" for c in LIBRARIES], "blur=src/main.rt,core,std"], cwd=folder, capture_output=True, text=True)
    if done.returncode:
        sys.exit(done.stdout + done.stderr)
    said = subprocess.run([f"{folder}/cpu"], capture_output=True, text=True, check=True).stdout
    return dict(zip(KERNELS, re.split(r"(?m)^(?=kernel )", said)[1:], strict=True))


def main():
    update = "--update-golden" in sys.argv
    given = [word for word in sys.argv[1:] if word != "--update-golden"]
    if len(given) != 1:
        sys.exit(__doc__)
    out = os.path.abspath(given[0])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    bad = 0

    def say(what, fine, more=""):
        nonlocal bad
        bad += not fine
        print(f"  {what}: " + ("ok" if fine else f"WRONG\n{more[:3000]}"), flush=True)

    # As tests/proved/run.py leaves other kernels
    proved = f"{out}/proved"
    done = subprocess.run([sys.executable, f"{root}/scripts/prove.py", f"{proved}/blur", f"blur={here}"], capture_output=True, text=True)
    report = done.stdout + done.stderr
    say("a verdict with no axioms, for the two kernels, the blur in two passes, the rounding and the bounds", done.returncode == 0 and "with no axioms" in report, report)
    if bad:
        sys.exit(1)
    files = {f"{name}.dump": dump for name, dump in on_cpu(f"{out}/cpu").items()}
    for name in KERNELS:
        done = subprocess.run([rattle_ptx, "--kernel", f"blur::{name}", "--entry", name, "--output", f"{proved}/{name}.ptx", "--proof", f"{proved}/{name}.antt", "--verdict", f"{proved}/blur/blur.mir"],
                              capture_output=True, text=True)
        say(f"{name}: rattle-ptx compiles the verdict's MIR, and writes a proof", done.returncode == 0 and os.path.exists(f"{proved}/{name}.antt"), done.stdout + done.stderr)
        with open(f"{proved}/{name}.ptx") as file:
            files[f"{name}.ptx"] = file.read()
        made = [subprocess.run(["ptxas", f"-arch={arch}", f"{proved}/{name}.ptx", "-o", f"{proved}/{name}.cubin"], capture_output=True, text=True) for arch in ("sm_75", "sm_89")]
        report = "".join(done.stdout + done.stderr for done in made)
        say(f"{name}: ptxas accepts it with no warnings", not any(done.returncode for done in made) and not report, report)
    golden = f"{root}/golden/blur"
    if update and not bad:
        os.makedirs(golden, exist_ok=True)
        for name, text in files.items():
            with open(f"{golden}/{name}", "w") as file:
                file.write(text)
    current = {name: open(f"{golden}/{name}").read() for name in os.listdir(golden)} if os.path.isdir(golden) else {}
    differing = sorted(name for name in files.keys() | current.keys() if files.get(name) != current.get(name))
    say("golden/blur is current", not differing, f"{', '.join(differing)}; if intended, --update-golden")

    # The CPU's results are right by the reference, which the kernels' code has no part in.
    first, second = (ptxsim.read_dump(files[f"{name}.dump"]) for name in KERNELS)
    width, height = struct.unpack("<II", first.regions[0][1][16:24])
    say(f"this machine's results for {width} by {height} pixels are the reference's, in between too",
        list(struct.unpack(f"<{first.count}I", first.results)) == between(first.regions[1][1], width, height) and list(second.results) == reference(first.regions[1][1], width, height)
        and second.regions[1][1] == first.results)

    # Not by `fork`, Python 3.13's default here. A process that is forked just as a thread starts prove.py can get the pipe for its output too. It keeps that open, and the thread waits for
    # the pipe's end forever.
    with ThreadPoolExecutor(3) as pool, ProcessPoolExecutor(2, multiprocessing.get_context("forkserver")) as others:
        broken = [pool.submit(refused, out, number) for number in range(len(WRONG))]
        tried = [others.submit(picture_right, proved, *each) for each in pictures()]
        # The last has the most pixels that a launch can have.
        tried += [others.submit(far_right, proved, *size) for size in ((65536, 65535), (2 ** 31 - 64, 2), (1, 2 ** 32 - 128), (2 ** 32 - 128, 1))]
        for (what, layer, about, _), each in zip(WRONG, broken):
            fine, report = each.result()
            say(f"wrong, {what}: refused by {layer}, at {about}", fine, report)
        tell = 0
        for each in tried:
            fine, what, problem, tells = each.result()
            tell += tells
            say(f"simulated, {what}", fine, problem)
    say(f"rounding after each pass would give another picture for {tell} of them", tell >= 10)
    pixels = list(random.Random(5).randbytes(12 * 9))
    once = blurred(proved, "", 12, 9, pixels)[1]
    say("simulated, blurred and blurred again", blurred(proved, "", 12, 9, once)[1] == reference(reference(pixels, 12, 9), 12, 9))
    say("simulated, the launches in the wrong order: another picture", blurred(proved, "", 12, 9, pixels, order=("columns", "rows"))[1] != once)
    print("blur: " + (f"{bad} problems" if bad else "all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
