#!/usr/bin/env python3
"""Checks the proofs that rattle-ptx writes: that the PTX of some kernels does what their proved MIR says.

`rattle-ptx --proof` writes a file of AnTT for each kernel, and refinement/ has the theorem behind it. refinement/README.md says
what they mean. This script copies each kernel's .ptx file and its MIR into AnTT as literals, in a module of their own.
AnTT itself decodes the MIR, compares the PTX's text and runs the checker. Then:
  - the theorem of refinement/ has to check, with no axioms and no holes
  - each kernel's file has to check, just as rattle-ptx wrote it
  - with its .ptx file or its MIR changed, it has to fail
  - so it has to with something else in the .ptx file than what is proved, as a function in a comment or one that no proof covers (wrong_files.py)
  - with two registers exchanged that hold no local of MIR, the checker still has to accept it
  - the checker has to refuse the PTX with one instruction changed, for every such change that changes what the function
    gives in tools/ptxsim.py, and MIR with one byte changed, but for bytes that mean nothing here

usage: run.py PROVED_DIR OUT_DIR [PROOF...]        (after tests/proved/run.py; about a minute, or only these proofs, in an OUT_DIR that a whole run left)

Needs scripts/setup.sh's environment.
"""
import concurrent.futures
import copy
import hashlib
import json
import multiprocessing
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [here, f"{root}/tools"]
import ptxsim
from terms import INSTRUCTIONS, Name, function_text, joined, split, written_as
from wrong_files import between, only_cut, pieces, refused_at, with_reasons, wrong_files

upstream = os.path.abspath(os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle")))
extensions = ["nat", "char", "string"]

# Upstream's crates whose specs say how a file of MIR is decoded, each after those that it uses.
crates = [("core", "library/core"), ("std", "library/std"), ("std_lemmas", "compiler/lemmas/std"), ("base", "compiler/base"),
          ("limits", "compiler/limits"), ("encoding", "compiler/encoding"), ("mir", "compiler/mir")]


def project(folder, name, mounts):
    with open(f"{folder}/antt-project.json", "w") as file:
        json.dump({"name": name, "mounts": mounts, "native-extensions": extensions}, file, indent=1)


def libraries(out):
    """Lays out upstream's libraries, as its bootstrap/recheck/claim.sh does, and returns their mounts."""
    logic = {}
    for top in ("logic", "compiler", "antt/lib"):
        for place, folders, names in os.walk(f"{upstream}/{top}", followlinks=True):
            if "tests" in folders:
                folders.remove("tests")
            if "antt-project.json" in names:
                with open(f"{place}/antt-project.json") as file:
                    logic[json.load(file)["name"]] = place
    mounts = {name: place for name, place in logic.items() if re.fullmatch(r"Rattle[A-Z]\w*|std|native|text", name)}

    def add(crate, part):
        place = f"{out}/{crate}-{part}"
        key = f"Rattle.{crate}.{part.replace('-', '.')}"
        project(place, f"Rattle-{crate}-{part}", {**mounts, key: "."})
        mounts[key] = place

    def written(crate, part):
        """Types that the compiler makes from a crate's source, which upstream keeps a copy of."""
        path = f"{upstream}/bootstrap/recheck/types/{crate}-{part}.antt"
        if os.path.exists(path):
            os.makedirs(f"{out}/{crate}-{part}/src")
            shutil.copy(path, f"{out}/{crate}-{part}/src/Lib.antt")
            add(crate, part)

    for crate, folder in crates:
        written(crate, "types")
        shutil.copytree(f"{upstream}/{folder}/specs", f"{out}/{crate}-specs/src")
        if os.path.isdir(f"{upstream}/{folder}/lemmas"):
            shutil.copytree(f"{upstream}/{folder}/lemmas", f"{out}/{crate}-specs/src/Lemmas", dirs_exist_ok=True)
        add(crate, "specs")
        written(crate, "crate-declarations")
    # Lemmas about its toy processor, some of which hold of any.
    mounts["RattleFunctionTests"] = f"{upstream}/compiler/backend/refinement/function/tests"
    return mounts


class Mir:
    """A verdict's file: upstream's `MirFile`, as rattle-ptx reads it. Gives each item's id and bytes by its name."""

    def __init__(self, path):
        with open(path, "rb") as file:
            self.data = file.read()
        self.at = 0
        self.max_type_depth = self.number(4)
        self.number(8)  # the id of `main`
        self.functions, self.declarations = {}, {}
        for _ in range(self.count()):
            for items in (self.functions, self.declarations):
                for _ in range(self.count()):
                    id = self.number(8)
                    name = self.take(self.count()).decode()
                    items[name] = (id, self.take(self.number(4)))

    def take(self, size):
        assert self.at + size <= len(self.data), "the file of MIR ends early"
        self.at += size
        return self.data[self.at - size:self.at]

    def number(self, size):
        return int.from_bytes(self.take(size), "little")

    def count(self):
        first = self.number(1)
        return first if first < 255 else self.number(4)


def literal(text):
    assert re.fullmatch(r"[ -~\n\t]*", text), "the PTX isn't plain ASCII"
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def entry_in(ptx):
    """The text of the file's entry, which is its last function."""
    return ptx[ptx.index(".visible .entry "):]


def write_files(folder, ptx, texts, functions, types, entry=None):
    """The files, as a module. The texts of the tables and functions cut the PTX in pieces, and so does that of the entry. For a changed file that has to be the right one's."""
    def bytes_of(items):
        return "[ " + ", ".join(f"({id}, [ {', '.join(map(str, data))} ])" for id, data in items) + " ]" if items else "[]"

    os.makedirs(f"{folder}/src")
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write(f"""-- Written by tests/refinement/run.py from a .ptx file and a file of MIR.

from Prim.Native.Nat use ℕ
from Prim.Native.String use String
from std.List use List, [], ◌∷◌

abbrev pub ptx : String
ptx = {literal(ptx)}

-- What is before, between and after the tables and functions in it.
abbrev pub others : List String
others = [ {', '.join(map(literal, between(ptx, texts)))} ]

-- And what is around all that a kernel's file has: its header, the tables, a prototype of each function, the functions and the entry.
abbrev pub others_too : List String
others_too = [ {', '.join(map(literal, between(ptx, pieces(texts, entry or entry_in(ptx)))))} ]

-- MIR's functions, by their ids.
abbrev pub functions : List (ℕ × List ℕ)
functions = {bytes_of(functions)}

-- What the program declares, by its ids: types, statics and more.
abbrev pub types : List (ℕ × List ℕ)
types = {bytes_of(types)}
""")
    project(folder, "RattlePtxFiles", {name: MOUNTS[name] for name in ("std", "native")})


def edited(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def antt(folder, cache):
    # The cache starts empty in each run, so that the answer rests on this run alone.
    done = subprocess.run(["antt", "check", folder], capture_output=True, text=True, env=dict(os.environ, ANTT_CACHE_DIR=cache))
    return done.returncode, done.stdout + done.stderr


def accepted(code, report, library):
    summary = re.search(rf"library `{library}`: .*?(\d+) declaration\(s\) admitted, (\d+) not", report)
    return code == 0 and summary is not None and summary[2] == "0" and "axiom" not in report


MOUNTS = {}
# What tests/proved/run.py wrote a proof of: its name, the verdict's file of MIR and the .ptx file.
PROOFS = [("double", "double/double", "double")] + [(name, "integers/integers", name) for name in ("add", "shift", "line", "mask", "half")] + [
    ("mirror", "structs/structs", "mirror"), ("walk", "calls/calls", "walk"), ("is_empty", "pixel/pixel_program", "pixel"),
    ("into_iter", "pixel/pixel_program", "pixel"), ("deref", "pixel/pixel_program", "pixel"), ("blend", "floats/floats", "blend"),
    ("slope", "floats/floats", "slope"), ("dot", "pixel/pixel_program", "pixel"), ("unit", "pixel/pixel_program", "pixel"),
    ("product", "pixel/pixel_program", "pixel"), ("narrow", "numbers/numbers", "narrow"), ("signed", "numbers/numbers", "signed")] + [
    (name, "conversions/conversions", name) for name in ("rounded", "clamped", "ordered")] + [
    (name, "tables/tables", name) for name in ("looked_up", "entered")] + [(name, "wide/wide", name) for name in ("carried", "added", "shifted")] + [
    (name, "branches/branches", name) for name in ("sorted", "graded", "limited")] + [(name, "frames/frames", name) for name in ("kept", "nested", "copied", "ignored")] + [
    (name, "loops/loops", name) for name in ("divisor", "halved", "rounds", "stored", "called")] + [
    (name, "enums/enums", name) for name in ("asked", "enclosed", "picked", "loaded", "moved", "joined")] + [(name, "arrays/arrays", name) for name in ("filled", "drawn", "sliced", "given")] + [
    (name, "recursion/recursion", name) for name in ("folded", "layered", "traded")] + [(name, "sums/sums", name) for name in ("sum_bytes", "sum_words")] + [
    (name, "pixel/pixel_program", "pixel") for name in ("split_at", "color", "point", "develop", "across", "dice_line", "mark", "word", "digits", "part", "slab", "nonzero", "to_bits", "max", "min", "turns_of", "reduce", "split_further", "sine", "chord", "hit", "next", "dice_shifted", "first_hit", "sunlight", "radiance", "sample",
                                                    "pixel", "pixel_kernel")]

# Proofs whose functions aren't all broken on purpose, but only these. `reduce` has 21 functions, and each broken version has the text of all. `turns_of`
# is broken in a proof of its own. What is wrong with a frame, a store or a load is tried in every function. All of `sine` takes four minutes, and
# passed once (docs/EVIDENCE.md, E45), and so did all of `called` (E49).
BROKEN_ONLY = {"reduce": ("quarter_turns__reduce_large_", "quarter_turns__reduce_"), "kept": ("frames__turned_",), "nested": ("frames__nested_",),
               "split_further": ("trig__split_further_",), "sine": ("tables__sine__mark_",), "called": ("loops__shorter_",), "hit": ("impl_Ray__hit_",), "chord": ("impl_Ray__chord_",),
               "dice_shifted": ("dice__shifted_",), "loaded": ("enums__again_",), "moved": ("enums__moved_",), "joined": ("enums__joined_",),
               "first_hit": ("Tracer__first_hit_",), "sunlight": ("Tracer__sunlight_",),
               "radiance": ("Tracer__radiance_",), "pixel": ("Tracer__pixel_",), "pixel_kernel": ("pixel_kernel_",), "sample": ("Tracer__sample_", "RangeFrom_usize__index_"), "sliced": ("arrays__sliced_", "arrays__all_of_"), "given": ("arrays__given_", "arrays__turned_")}

# What is wrong with a frame, a store, a load or the zero is tried in every function of a proof, but for these only in functions that no other proof has.
FRAMES_OF = {"radiance": r"Tracer__radiance_\d+$|RangeFrom_usize__index_\d+$|trig__split_\d+$", "sample": r"Tracer__sample_\d+$",
             "pixel": r"Tracer__pixel_\d+$", "pixel_kernel": r"pixel_kernel_\d+$"}

# Functions with so many instructions and registers that only this many changes are tried of those that `changes` has, by chance. All the others are tried in full.
CHANGES_TRIED = {"dice_shifted": 1500, "loaded": 1500, "moved": 1500, "joined": 1500, "first_hit": 1500, "radiance": 1500, "sample": 1500, "pixel": 1500}

# How many changed versions of MIR one declaration has, if a function is so large that 600 are too many.
MIR_AT_ONCE = {"radiance": 150, "sample": 150, "pixel": 150, "pixel_kernel": 150}

# Proofs whose tables are changed in smaller ones: `mark` and `word` have the same two. In a file as large as these AnTT refuses the changed ones, but doesn't
# say any more which part of the theorem is wrong.
TABLES_ELSEWHERE = {"radiance", "sample", "pixel", "pixel_kernel"}

# Proofs whose broken versions take AnTT several gigabytes, so only one of them is checked at a time. `sunlight` has 32 functions, and each broken version has the
# text of all.
HEAVY = {*CHANGES_TRIED, "sunlight", "chord", "filled", "sliced", "pixel_kernel"}

# Proofs of which each register that is broken holds a local, and no constant is there, so that nothing can be renumbered or written in another way.
NOTHING_BETWEEN = {"pixel_kernel"}

# Changed bytes of MIR that leave its meaning as it was, so that the checker has to accept them: the proof, the function's
# number in it, the byte's place from the end, and what is added to it.
SAME_MEANING = {
    # Another way to write the constant 0. It decodes to the same MIR.
    ("into_iter", 2, 13, 1),
    ("turns_of", 0, 206, 1),
    ("sunlight", 13, 35, 1),
    # `context.up` is read as the second field of a `Step` and not of a `Point`. Both have an `f64` there.
    ("blend", 0, 42, 255),
    # `with_addr` takes the address from its second operand, and from the first only which memory the pointer may reach. In PTX a pointer is only
    # its address, so the code is right for any pointer there. The changed one names a local that has no value yet, which MIR leaves undefined.
    ("split_at", 1, 11, 255),
    # The type of what a pointer leads to, where only its address is taken again.
    ("called", 0, 150, 255),
    ("filled", 0, 74, 3),
    *(("filled", 0, 73, more) for more in (1, 3, 255)),
    *(("given", 0, at, more) for at in (74, 66) for more in (1, 255)),
    *(("pixel", 0, at, more) for at in (274, 206) for more in (1, 3, 255)),
    # The cast that keeps the low bits, from `u32` to `u64`, where it keeps them all.
    ("called", 1, 127, 1),
    # The same from `i32` to `u16`, for a loop's counter below 3.
    ("given", 0, 116, 1),
    # Casts that keep the low bits, where they keep them all, and sums and a product that may wrap, where none does.
    *(("asked", 3, at, 1) for at in (65, 54, 36)),
    *(("enclosed", 3, at, 1) for at in (181, 170, 152, 93, 82, 56, 45, 27, 16)),
    *(("loaded", 5, at, 1) for at in (591, 580, 562, 527, 516, 498, 487, 469, 458)),
    # The first field of the other variant, which has the same address.
    ("enclosed", 3, 193, 1),
    ("enclosed", 3, 120, 255),
    # The first field that the other variant would have, which has the same place. MIR leaves it undefined.
    ("hit", 11, 90, 1),
    ("hit", 11, 41, 255),
    # `usize` for `u64`, which are one type here.
    *(("filled", 0, at, 3) for at in (600, 201, 6)),
    # The array's 0 written in another way, as in `into_iter`.
    ("dice_shifted", 0, 415, 1),
    ("dice_shifted", 0, 264, 1),
    # A loop's counter that may wrap, and doesn't.
    ("dice_shifted", 0, 147, 255),
    ("moved", 0, 104, 1),
    *(("filled", 0, at, 255) for at in (418, 98)),
    *(("given", k, at, 255) for k, at in ((0, 153), (2, 108))),
    ("pixel", 0, 337, 255),
    # The same address with and without a first field, or with that of another type, where only the address is taken.
    *(("first_hit", 8, at, more) for at, more in ((579, 3), (579, 255), (578, 255), (498, 1), (498, 3), (498, 255))),
    ("joined", 0, 211, 255),
    # A cast, a product and a loop's counter, as above.
    *(("joined", 0, at, 1) for at in (819, 772, 761, 277)),
    # The same, and the subtractions that find an element from a slice's end. The code computes both in 64 bits, whether MIR lets them wrap or not.
    ("sliced", 3, 36, 1),
    *(("sliced", k, at, 255) for k, at in ((0, 320), (3, 157))),
    *(("sliced", 3, at, 1) for at in (85, 75)),
    # A block of memory for a value of another type, too small for what is stored there next. MIR is undefined then.
    *(("first_hit", 8, 436, more) for more in (1, 255)),
    ("joined", 0, 780, 255),
    # And for a reference to the array in place of the array.
    ("pixel", 0, 313, 1),
    # A block made into a loop, whose body always leaves it.
    *(("joined", 0, at, 1) for at in (609, 317)),
    # A block's last exit left out, or an exit to an outer block, where nothing stands between the two ends.
    *(("filled", 0, at, 255) for at in (496, 466, 176, 146)),
    *(("filled", 0, at, more) for at, more in ((336, 1), (336, 3), (334, 1), (16, 1), (16, 3), (14, 1))),
    *(("dice_shifted", 0, at, 255) for at in (225, 195)),
    *(("first_hit", 8, at, 255) for at in (538, 365, 275, 137)),
    *(("first_hit", 8, at, 1) for at in (318, 158, 64)),
    *(("joined", 0, at, 255) for at in (316, 290)),
    *(("sliced", k, at, 255) for k, at in ((0, 398), (0, 368), (3, 247), (3, 205))),
    *(("sliced", k, at, more) for k, at, more in ((0, 238, 1), (0, 238, 3), (0, 236, 1), (3, 13, 1), (3, 13, 3), (3, 11, 1))),
    *(("given", k, at, 255) for k, at in ((0, 233), (0, 202), (2, 186), (2, 156))),
    *(("given", k, at, more) for k, at, more in ((0, 13, 1), (0, 13, 3), (0, 11, 1), (2, 16, 1), (2, 16, 3), (2, 14, 1))),
    *(("pixel", 0, at, more) for at, more in ((417, 255), (386, 255), (147, 1), (147, 3), (145, 1))),
    ("dice_shifted", 0, 16, 1),
    ("dice_shifted", 0, 16, 3),
    ("dice_shifted", 0, 14, 1),
    # The two sums (docs/EVIDENCE.md, E160, has each by itself). All are in the loop, which Alike.antt doesn't look into. The body of the source's `while` is a block in a
    # block, and that is all that the loop has.
    # The outer of the two made into a loop. The way that went on at its end, and from there at the head of the loop around it, now goes on at its own head, which is the same place.
    ("sum_bytes", 0, 177, 1),
    ("sum_words", 0, 168, 1),
    # The two ways out of the `while`: straight to the end of the block around the loop, and not by way of the inner block's end, where an exit goes there.
    *(("sum_bytes", 0, at, 3) for at in (146, 126)),
    *(("sum_words", 0, at, 3) for at in (137, 117)),
    # What is left of the slice after this element, which nothing reads: two subtractions that may wrap, and don't.
    *(("sum_bytes", 0, at, 1) for at in (97, 87)),
    *(("sum_words", 0, at, 1) for at in (88, 78)),
    # The element's type in its address and in its load: the function's first term, which is `u8`, for `u8`.
    *(("sum_bytes", 0, at, 3) for at in (68, 53)),
    # The cast from `u8` to `u64` that keeps the low bits, where it keeps them all.
    ("sum_bytes", 0, 48, 1),
    # The sum and the counter that may wrap, and don't.
    *(("sum_bytes", 0, at, 1) for at in (37, 26)),
    *(("sum_words", 0, at, 1) for at in (37, 26)),
    # The way to the next round: straight to the loop's head, and not by way of the outer block's end, after which the loop goes there.
    ("sum_bytes", 0, 11, 1),
    ("sum_words", 0, 11, 1),
}
# And those that the checker refuses, though Alike.antt finds nothing wrong with them: a block for a value of another type, which is at the same place in
# MIR. Here it is a `u128` where there is room for a `u64`, an `f32` in place of an enum, and in place of an array something larger, a `usize` or no type at all.
REFUSED_ANYWAY = {("picked", 0, 207, 1), ("enclosed", 0, 293, 255), ("drawn", 0, 342, 1), ("drawn", 0, 342, 255), ("filled", 0, 629, 255), ("filled", 0, 620, 255),
                  ("dice_shifted", 0, 474, 255), ("dice_shifted", 0, 465, 255), ("joined", 0, 953, 3), ("radiance", 9, 1038, 1),
                  *(("sliced", 0, 513, more) for more in (1, 3, 255)),
                  *(("first_hit", 8, 530, more) for more in (1, 3, 255)), *(("given", 2, 233, more) for more in (1, 255))}


def width_of(scalar):
    """The register that Abi.antt has for a scalar."""
    if scalar in ("a_float", "a_maybe_nan"):
        return "f64"
    if scalar in ("a_float_f32", "a_maybe_nan_f32"):
        return "f32"
    return "b64" if scalar == "a_pointer" or scalar.endswith("64") else "b32"


class Function:
    """One function of a proof, as rattle-ptx wrote it."""

    def __init__(self, text):
        self.claim = re.match(r"abbrev pub (\w+) : Claim", text)[1]
        self.id = int(re.search(r"^  id = (\d+);", text, re.M)[1])
        self.name = re.search(r'name = "(\w+)";', text)[1]
        result = re.search(r"result = (.*);", text)[1]
        self.result = None if result == "none" else re.fullmatch(r"some \((.*)\)", result)[1]
        listed = re.search(r"parameters = \[(.*)\];", text)[1].strip()
        self.parameters = listed.split(", ") if listed else []
        self.counts = [int(re.search(rf" {kind}_count = (\d+);", text)[1]) for kind in ("p", "rs", "r", "rd", "fd", "f")]
        self.frame = int(re.search(r"^    frame = (\d+);", text, re.M)[1])
        self.terms = [line.strip().rstrip(",") for line in text.split("    body = [\n")[1].split("    ];")[0].splitlines()]
        self.has_halves = "halves (" in text
        self.places = {(width_of(scalar), int(n)) for scalar, n in re.findall(r"\((an_integer \w+|a_\w+), (\d+)\)", text)}

    def text(self, terms=None):
        return function_text(self.name, self.result, self.parameters, *self.counts[:5], terms or self.terms, self.frame, self.counts[5])

    def end(self):
        """The last `ret` that anything leads to. rattle-ptx ends each function with a `trap` and a `ret` more."""
        assert self.terms[-3:] == ["ret", "trap", "ret"], self.name
        return len(self.terms) - 3


class Table:
    """A table of constants, as rattle-ptx wrote it in a proof."""

    def __init__(self, name, id, align, bytes):
        self.name, self.id, self.align, self.bytes = name, int(id), int(align), [int(byte) for byte in bytes.split(",")]

    def text(self):
        lines = [", ".join(map(str, self.bytes[at:at + 16])) for at in range(0, len(self.bytes), 16)]
        return f".global .align {self.align} .b8 {self.name}[{len(self.bytes)}] = {{\n    " + ", \n    ".join(lines) + "};\n"

    def term(self):
        return f'record {{ name = "{self.name}"; id = {self.id}; align = {self.align}; bytes = [ {", ".join(map(str, self.bytes))} ] }}'

    def changed(self, **fields):
        other = copy.copy(self)
        other.__dict__.update(fields)
        return other


def functions_in(proof):
    return [Function(text) for text in re.findall(r"^abbrev pub claim_\d+ : Claim\n.*?^\}\n", proof, re.M | re.S)]


def tables_in(proof):
    return [Table(*found) for found in re.findall(r'record \{ name = "([^"]+)"; id = (\d+); align = (\d+); bytes = \[ ([\d, ]*) \] \}', proof)]


class Proof:
    """A proof that rattle-ptx wrote, of one function and all that it calls."""

    def __init__(self, proved, name, mir, ptx):
        self.name, self.mir_file = name, mir
        mir = Mir(f"{proved}/{mir}.mir")
        # `Contains` assumes this of the program.
        with open(f"{root}/refinement/src/Statement.antt") as file:
            assert mir.max_type_depth >= int(re.search(r"^depth = (\d+)$", file.read(), re.M)[1])
        with open(f"{proved}/{ptx}.ptx") as file:
            self.ptx = file.read()
        self.entry = entry_in(self.ptx)
        with open(f"{proved}/{name}.antt") as file:
            self.text = file.read()
        self.functions = functions_in(self.text)
        # The one that no other calls, which leads to all of them. It may call itself. Two instances of a generic function make two of these, and
        # then there is only the proof to check, since the simulator runs one.
        called = {called for function in self.functions for called in re.findall(r'^call "(\w+)"', "\n".join(function.terms), re.M) if called != function.name}
        roots = [function for function in self.functions if function.name not in called]
        self.first = roots[0] if len(roots) == 1 else None
        # The file's tables, for the simulator.
        self.statics = ptxsim.statics_in(self.ptx)
        self.tables = tables_in(self.text)
        by_id = dict(mir.functions.values())
        # Two instances of a generic function have the same MIR.
        self.mir = [(id, by_id[id]) for id in dict.fromkeys(function.id for function in self.functions)]
        self.types = list(mir.declarations.values())

    def lay_out(self, folder, ptx=None, mir=None, types=None, text=None):
        """A project with this proof's files and the proof as rattle-ptx wrote it, or with some of these changed."""
        write_files(f"{folder}/files", ptx or self.ptx, [part.text() for part in tables_in(text or self.text) + functions_in(text or self.text)],
                    mir or self.mir, types or self.types, self.entry)
        os.makedirs(f"{folder}/src")
        with open(f"{folder}/src/Lib.antt", "w") as file:
            file.write(text or self.text)
        project(folder, "Proof", {**MOUNTS, "RattlePtxFiles": f"{folder}/files"})
        return folder


# ---- Changes to the tables

# What a theorem ends with: that the file has the text, that the checker accepts the code, that each table is named once and has a static that nobody
# writes, and that MIR's static has its alignment, size and bytes.
PARTS = ("the text", "the code", "the names and statics", "the contents")


def failed_part(text, report):
    """Which of these AnTT refuses."""
    if re.search(r"TypeMismatch: in `accepted`", report):
        return "the code"
    last = next(n for n, line in enumerate(text.splitlines(), 1) if line.startswith("theorem = "))
    line = text.splitlines()[last - 1]
    at = [found.start() + 1 for found in re.finditer(r"(?<= )(refl|accepted|λ _ _\. refl)", line)]
    assert len(at) == len(PARTS), line
    where = re.search(rf"Lib\.antt:{last}:(\d+): TypeMismatch: in `theorem`", report)
    return PARTS[max((k for k in range(len(at)) if at[k] <= int(where[1])), default=0)] if where else None


def by_itself(proof):
    """The same theorem, which asks the checker itself. Then a mistake that the checker sees too doesn't hide what else is wrong."""
    head, accepted = proof.split("\n-- What the checker says of the code.")
    theorem = accepted[accepted.index("\npub theorem : "):].split("\n-- And that each thread of a launch")[0]
    assert theorem.count(" accepted ") == 1
    return head + theorem.replace(" accepted ", " refl ")


def refusal(proof):
    """The same file, with a theorem that the checker refuses it."""
    head, accepted = proof.split("\naccepted : ")
    said = accepted[:accepted.index("\naccepted = ")]
    assert said.count(" ≡ true\n") == 1
    return f"{head}\nrefused : {said.replace(' ≡ true', ' ≡ false')}\nrefused = refl\n"


def changed_tables(proof):
    """Each table with something wrong: what, the .ptx file, the declarations and the proof, and which part has to refuse it, or None if it is
    right all the same. With "only the entry" the functions keep their theorem, and the kernel's whole file has none, since a table that no proof covers is in it."""
    for table in proof.tables:
        middle = len(table.bytes) // 2
        wrong = table.bytes[:middle] + [(table.bytes[middle] + 1) % 256] + table.bytes[middle + 1:]

        def both(other):
            return edited(proof.ptx, table.text(), other.text()), None, edited(proof.text, table.term(), other.term())

        def renamed(name):
            return tuple(re.sub(rf"\b{table.name}\b", name, text) if text else None for text in (proof.ptx, None, proof.text))

        def static(change):
            """MIR's static with a byte changed, counted from the end."""
            return proof.ptx, [(id, change(bytes_) if id == table.id else bytes_) for id, bytes_ in proof.types], None

        yield "one wrong number in the file", (edited(proof.ptx, table.text(), table.changed(bytes=wrong).text()), None, None), "the text"
        for what, other in (("one wrong number", table.changed(bytes=wrong)), ("a wrong first number", table.changed(bytes=[table.bytes[0] ^ 1, *table.bytes[1:]])),
                            ("a wrong last number", table.changed(bytes=[*table.bytes[:-1], table.bytes[-1] ^ 1])),
                            ("a number too many", table.changed(bytes=[*table.bytes, 0])), ("a number too few", table.changed(bytes=table.bytes[:-1])),
                            ("half the alignment", table.changed(align=table.align // 2)), ("twice the alignment", table.changed(align=table.align * 2))):
            yield f"{what}, in the file and the proof", both(other), "the contents"
        yield "one wrong number in MIR", static(lambda data: data[:-9] + bytes([data[-9] ^ 1]) + data[-8:]), "the contents"
        yield "a static that can be written", static(lambda data: data[:-1] + b"\1"), "the names and statics"
        for id, data in proof.types:
            if data[0] == 3 and id not in [own.id for own in proof.tables]:
                yield "another static, in the proof", (proof.ptx, None, edited(proof.text, table.term(), table.changed(id=id).term())), "the code"
                break
        elsewhere = edited(proof.ptx, table.text(), table.text() + "HERE")
        for what, more in (("declared again", f".extern .global .align {table.align} .b8 {table.name}[{len(table.bytes)}];\n"),
                           ("declared again in a list", f".global .u32 {table.name}_, {table.name};\n"),
                           ("declared again in a function", f".func f() {{\n\t.global\t.u64 {table.name} = 1;\n\tret;\n}}\n")):
            yield what, (elsewhere.replace("HERE", more), None, None), "the names and statics"
        twin = table.changed(name="another")
        yield "a second name for its static", (elsewhere.replace("HERE", twin.text()), None, edited(proof.text, table.term(), f"{table.term()}, {twin.term()}")), "the names and statics"
        # The text for such a name is another one, so it may be that.
        yield "a name that isn't one", renamed("%rd1"), "the text or the names and statics"
        yield "another name everywhere", renamed("another$name_0"), None
        yield "a longer name beside it", (elsewhere.replace("HERE", f".global .u32 {table.name}_, x{table.name};\n"), None, None), "only the entry" if "entry_theorem" in proof.text else None
    if len(proof.tables) > 1:
        one, other = proof.tables[:2]

        def exchanged(text):
            return re.sub(rf"\b({one.name}|{other.name})\b", lambda found: other.name if found[0] == one.name else one.name, text)

        def with_statics_of(text):
            """The proof with each of the two tables said to hold the other's static."""
            return edited(edited(text, one.term(), "HERE"), other.term(), other.changed(id=one.id).term()).replace("HERE", one.changed(id=other.id).term())

        yield "two names exchanged", (exchanged(proof.ptx), None, None), "the text"
        yield "two statics exchanged, in the proof", (proof.ptx, None, with_statics_of(proof.text)), "the code"
        # The code reads the wrong table each time, and the proof agrees with it.
        after = proof.ptx.index(other.text()) + len(other.text())
        head, tail = proof.text.split("abbrev pub tables ")
        yield "two names exchanged in the code, and the proof along with it", (
            proof.ptx[:after] + exchanged(proof.ptx[after:]), None, with_statics_of(exchanged(head) + "abbrev pub tables " + tail)), "the contents"


# ---- Changes to the code

WRITES = {"B": "b", "S": "s", "R": "r", "D": "d", "W": "w", "V": "v"}


def changes(proof, function):
    """The function's instructions with one thing changed, up to its last `ret`."""
    written = {kind: set() for kind in "bsrdwv"}
    for at, term in enumerate(function.terms[:function.end()]):
        name, values = split(term)

        def with_term(new, at=at):
            return function.terms[:at] + new + function.terms[at + 1:]

        yield f"without `{written_as(term)}`", with_term([])
        if term.startswith("call "):
            _, callee, count, answers = term.split()
            for other in proof.functions:
                if f'"{other.name}"' != callee:
                    yield f"`{written_as(term)}` calls {other.name}", with_term([f'call "{other.name}" {count} {answers}'])
            for new in {max(int(count) - 1, 0), int(count) + 1} - {int(count)}:
                yield f"`{written_as(term)}` with {new} arguments", with_term([f"call {callee} {new} {answers}"])
            yield f"`{written_as(term)}` {'without its' if answers == 'true' else 'with an'} answer", with_term([f"call {callee} {count} {'false' if answers == 'true' else 'true'}"])
            continue
        kinds = INSTRUCTIONS[name][1].split()
        for other, (_, others) in INSTRUCTIONS.items():
            if other != name and others.split() == kinds and kinds and other != otherwise(name):
                yield f"`{joined(other, values)}` for `{term}`", with_term([joined(other, values)])
        for k, kind in enumerate(kinds):
            if kind[0] in "cofk":
                news = [values[k] + 1, values[k] + 4, values[k] + 8]
            elif kind[0] in "pq":
                news = range(len(function.parameters))
            elif kind == "n":
                news = range(3)
            elif kind == "l":
                news = sorted({split(other)[1][-1] for other in function.terms if other.startswith("label ")})
            elif kind == "t":
                news = [Name(other) for other in proof.statics]
            elif kind in WRITES:
                news = range(min(3, function.counts["BSRDWV".index(kind)]))
            else:
                news = sorted(written["d" if kind == "a" else kind])
            for new in news:
                if new != values[k]:
                    changed = joined(name, values[:k] + [new] + values[k + 1:])
                    yield f"`{written_as(changed)}` for `{written_as(term)}`", with_term([changed])
        for kind, value in zip(kinds, values):
            if kind in WRITES:
                written[WRITES[kind]].add(value)


def otherwise(name):
    """A move of a constant that has it in decimal in place of base 16, or the other way round, which is no change."""
    if name.startswith("mov_constant") and "f64" not in name and "f32" not in name:
        return name.replace("digits", "decimal") if "digits" in name else name.replace("decimal", "digits")
    return None


def respelled(function):
    """The same code with each constant that a register gets written the other way, or None if there are none."""
    terms = [joined(otherwise(split(term)[0]), split(term)[1]) if otherwise(split(term)[0]) else term for term in function.terms]
    return terms if terms != function.terms else None


def broken_halves(function):
    """The function's instructions with something wrong with the halves of a `u128`. The simulator sees no difference where nothing reads the
    high half, but the checker has to refuse each: a function has to hand on all of a value."""
    def with_terms(changed):
        return [changed.get(at, term) for at, term in enumerate(function.terms)]

    # Two numbers of 64 bits beside each other in a variable that is aligned to 16 bytes: which instructions, with their registers and offset.
    terms = function.terms[:function.end() + 1]
    kinds = {f"(parameter {i})": kind for i, kind in enumerate(function.parameters)} | {"retval": function.result}
    found = []
    for at, term in enumerate(terms):
        if declares := re.fullmatch(r"declare_(answer|argument)( \d+)? \((.*)\)", term):
            kinds["answer" if declares[1] == "answer" else f"(argument{declares[2]})"] = declares[3]
        if moved := re.fullmatch(r"(?:ld|st)_param \(integer u64\) (\d+) (.*) \(field (\d+)\)", term):
            if kinds[moved[2]].startswith("block 16 "):
                found.append((at, int(moved[1]), moved[2], int(moved[3])))
    for (one, low, place, offset), (other, high, where, next_offset) in zip(found, found[1:]):
        if other != one + 1 or place != where or offset % 16 != 0 or next_offset != offset + 8:
            continue
        what = f"at {offset} in {place}"

        def moving(at, register, spot):
            return re.sub(r"\d+ (\S+|\(\w+ \d+\)) \(field \d+\)$", rf"{register} \1 (field {spot})", function.terms[at])

        yield f"the halves {what} exchanged", with_terms({one: moving(one, high, offset), other: moving(other, low, next_offset)})
        is_store = function.terms[one].startswith("st_param")
        yield f"the low half {what} in both", with_terms({other: moving(other, low, next_offset) if is_store else moving(other, high, offset)})
        yield f"the high half {what} 8 bytes late", with_terms({other: moving(other, high, next_offset + 8)})
        yield f"the high half {what} 4 bytes early", with_terms({other: moving(other, high, next_offset - 4)})
    for at, term in enumerate(terms):
        # Only the high half of a `u64` as a `u128` is a constant in decimal.
        if zero := re.fullmatch(r"mov_constant b64 (\d+) \(decimal 0\)", term):
            for wrong in (1, 1 << 63):
                yield f"a high half of {wrong}", with_terms({at: f"mov_constant b64 {zero[1]} (decimal {wrong})"})


def broken_branches(function):
    """The function's instructions with something wrong with a branch that the checker has to refuse, whatever the simulator says. Most wrong branches
    are among `changes`."""
    for at, term in enumerate(function.terms):
        if not term.startswith("bra_unless "):
            continue
        test, other = split(term)[1]

        def with_term(at, new):
            return function.terms[:at] + new + function.terms[at + 1:]

        label = function.terms.index(f"label {other}")
        # ptxas refuses these two.
        yield f"the label {other} twice", with_term(label, [f"label {other}"] * 2)
        yield f"the label {other} not at all", with_term(label, [])
        if function.counts[0] > 1:
            yield f"the guard of `{written_as(term)}` reads another predicate", with_term(at, [f"bra_unless {(test + 1) % function.counts[0]} {other}"])
        comparison = next(place for place in range(at, -1, -1) if re.match(rf"binary_constant \(compare is_ne u32\) {test} ", function.terms[place]))
        yield f"the test of `{written_as(term)}` turned round", with_term(comparison, [function.terms[comparison].replace("is_ne", "is_eq")])
    terms = function.terms
    for at, term in enumerate(terms):
        head = terms.index(f"label {split(term)[1][0]}") if term.startswith("bra ") else at
        if head < at:
            yield f"`{written_as(term)}`, which goes back, left out", terms[:at] + terms[at + 1:]
            if not terms[head + 1].startswith("label ") and not terms[head - 1].startswith("label "):
                yield f"`{written_as(term)}` goes back to one instruction later", terms[:head] + [terms[head + 1], terms[head]] + terms[head + 2:]


def broken_zeros(function):
    """The function's instructions with something wrong with the zero that a loop with a call adds. The simulator has one thread, whose number is 0,
    so it can't tell most of these from the right one."""
    terms = function.terms
    for at, term in enumerate(terms):
        if not term.startswith("read_thread "):
            continue
        product, mask, wide = terms[at + 1:at + 4]
        zero, high = split(term)[1][0], split(wide)[1][0]
        yield "the zero isn't masked", terms[:at + 2] + terms[at + 3:]
        yield "the zero has two bits", terms[:at + 2] + [re.sub(r"\d+\)$", "3)", mask)] + terms[at + 3:]
        yield "the zero is odd or even", terms[:at + 1] + terms[at + 2:]
        yield "the zero is masked first", terms[:at + 1] + [mask, product, wide] + terms[at + 4:]
        yield "the wide zero is made first", terms[:at + 1] + [wide, product, mask] + terms[at + 4:]
        yield "the wide zero isn't made", terms[:at + 3] + terms[at + 4:]
        added = [place for place, one in enumerate(terms) if re.fullmatch(rf"binary \(arithmetic add u32\) (\d+) \1 {zero}|binary \(arithmetic add u64\) (\d+) \2 {high}", one)]
        for place in added[:2] + added[-2:]:
            name, (to, left, right) = split(terms[place])
            yield f"`{written_as(terms[place])}` adds another register", terms[:place] + [joined(name, [to, left, to])] + terms[place + 1:]


def broken_enums(function):
    """The function's instructions with something wrong with an enum's tag, a question for its variant, a `switch` or a copy of one. The checker has to
    refuse each, also where the inputs here lead to the same result."""
    terms = function.terms

    def with_terms(changed):
        return [new for at, term in enumerate(terms) for new in changed.get(at, [term])]

    for at, term in enumerate(terms):
        if term.startswith(("selp_0 b32 ", "selp_1 ")) and terms[at - 1].startswith("binary_constant (compare is_eq "):
            name, (to, other, test) = split(term)
            what = f"`{written_as(term)}` after `{written_as(terms[at - 1])}`"
            yield f"{what} gives the other variant", with_terms({at: [joined("selp_1 # # #" if name.startswith("selp_0") else "selp_0 b32 # # #", [to, other, test])]})
            yield f"{what} left out", with_terms({at: []})
            compared, (into, tag, number) = split(terms[at - 1])
            yield f"{what} for another tag", with_terms({at - 1: [joined(compared, [into, tag, number ^ 1])]})
        if term.startswith("bra_if "):
            test, label = split(term)[1]
            what = f"`{written_as(terms[at - 1])}` and `{written_as(term)}`"
            compared, (into, value, key) = split(terms[at - 1])
            yield f"{what} for another key", with_terms({at - 1: [joined(compared, [into, value, key + 1])]})
            yield f"{what} turned round", with_terms({at: [f"bra_unless {test} {label}"]})
            yield f"{what} left out", with_terms({at - 1: [], at: []})
            if function.counts[0] > 1:
                yield f"{what} with another predicate", with_terms({at: [f"bra_if {(test + 1) % function.counts[0]} {label}"]})
            place = terms.index(f"label {label}")
            yield f"the label {label} twice", with_terms({place: [terms[place]] * 2})
            yield f"the label {label} not at all", with_terms({place: []})
            following = split(terms[at + 1])[1] if terms[at + 1].startswith("bra ") else split(terms[at + 2])[1][1:]
            yield f"{what} goes to the next arm", with_terms({at: [f"bra_if {test} {following[0]}"]})
        # A copy of eight bytes or fewer: from a `.param` variable or the frame into memory, or from the frame to a `.param` variable.
        if term.startswith(("ld ", "ld_param ")) and at + 1 < len(terms) and terms[at + 1].startswith(("st ", "st_param ")):
            what = f"`{written_as(term)}` and `{written_as(terms[at + 1])}`"
            yield f"{what} left out", with_terms({at: [], at + 1: []})
            yield f"{what} the other way round", with_terms({at: [terms[at + 1]], at + 1: [term]})
        if term.startswith("mov_constant ") and at + 1 < len(terms) and terms[at + 1].startswith("st ") and "real" not in terms[at + 1]:
            name, (to, number) = split(term)
            if split(terms[at + 1])[1][0] == to:
                yield f"`{written_as(term)}` says another variant", with_terms({at: [joined(name, [to, number ^ 1])]})
                yield f"`{written_as(term)}` and its store left out", with_terms({at: [], at + 1: []})


def broken_checks(function):
    """The function's instructions with something wrong with a check whether a pointer leads to the stack. The checker has to refuse each. One that is left out
    is no mistake: the store after it has to be right by itself."""
    terms = function.terms

    def with_terms(changed):
        return [new for at, term in enumerate(terms) for new in changed.get(at, [term])]

    for at, term in enumerate(terms):
        if term.startswith("check_local "):
            test, address = split(term)[1]
            what = f"`{written_as(term)}`"
            others = [n for n in range(function.counts[3]) if n != address]
            for other in others[:3] + others[-1:]:
                yield f"{what} for %rd{other}", with_terms({at: [f"check_local {test} {other}"]})
            yield f"{what} twice", with_terms({at: [term] * 2})
            yield f"{what} after the store", with_terms({at: [terms[at + 1]], at + 1: [term]})
            yield f"{what} at the start", with_terms({0: [term, terms[0]], at: []})
            yield f"{what} and a trap", with_terms({at: [term, "trap"]})


def broken_carries(function):
    """The function's instructions with something wrong with a sum or a product of 128 bits. The checker has to refuse each, also where the inputs
    here have no carry, or lose it."""
    for at, term in enumerate(function.terms):
        def with_term(*new):
            return function.terms[:at] + list(new) + function.terms[at + 1:]

        if term.startswith("add_u128 "):
            low, high, a, b, c, d = split(term)[1]
            one, other = f"binary (arithmetic add u64) {low} {a} {b}", f"binary (arithmetic add u64) {high} {c} {d}"
            what = f"the sum in %rd{low} and %rd{high}"
            yield f"{what} without its carry", with_term(one, other)
            yield f"{what} with a carry each time", with_term(one, other, f"binary_constant (arithmetic add u64) {high} {high} (decimal 1)")
            yield f"{what} with the halves of the result exchanged", with_term(f"add_u128 {high} {low} {a} {b} {c} {d}")
            yield f"{what} with the high halves added first", with_term(f"add_u128 {low} {high} {c} {d} {a} {b}")
        if term.startswith("binary mul_hi_u64 "):
            yield f"the low half of `{written_as(term)}`", with_term(term.replace("mul_hi_u64", "(arithmetic mul_lo u64)"))


def broken_frames(function):
    """The function with something wrong with its frame, a store or a load, as its instructions and the size of its frame. The checker has to
    refuse each, also where the inputs here lead to the same result."""
    terms, frame = function.terms, function.frame
    stores = [at for at, term in enumerate(terms) if term.startswith("st ")]
    # A pointer to a part of the frame.
    blocks = [at for at, term in enumerate(terms) if frame and re.match(rf"binary_constant \(arithmetic add u64\) \d+ {split(terms[1])[1][0]} ", term)]

    def with_terms(changed):
        return [new for at, term in enumerate(terms) for new in changed.get(at, [term])]

    for at in stores:
        name, (source, base, offset) = split(terms[at])
        what = f"`{written_as(terms[at])}`"
        yield f"{what} left out", with_terms({at: []}), frame
        yield f"{what} twice", with_terms({at: [terms[at]] * 2}), frame
        yield f"{what} moved by 8", with_terms({at: [joined(name, [source, base, offset + 8])]}), frame
        # The same kind of register, and one that something else was put in before.
        letter = INSTRUCTIONS[name][1].split()[0]
        others = {value for term in terms[:at] if split(term)[0] in INSTRUCTIONS for value, kind in zip(split(term)[1], INSTRUCTIONS[split(term)[0]][1].split())
                  if kind == letter.upper()} - {source}
        for other in sorted(others)[:2] + sorted(others)[-1:]:
            yield f"{what} from register {other}", with_terms({at: [joined(name, [other, base, offset])]}), frame
        if at + 1 in stores:
            yield f"{what} after the next one", with_terms({at: [terms[at + 1]], at + 1: [terms[at]]}), frame
    for at, term in enumerate(terms):
        if term.startswith("ld "):
            name, (to, base, offset) = split(term)
            yield f"`{written_as(term)}` left out", with_terms({at: []}), frame
            yield f"`{written_as(term)}` moved by 8", with_terms({at: [joined(name, [to, base, offset + 8])]}), frame
            following = terms[at + 1] if at + 1 < len(terms) else ""
            # Two numbers of one load of a struct, each into the other's register.
            if following.startswith("ld ") and split(following)[1][0] != to and split(following)[1][1] == base and split(following)[0] == name:
                other, there = split(following)[1][0], split(following)[1][2]
                yield f"`{written_as(term)}` and the next load exchanged", with_terms({at: [joined(name, [other, base, offset])], at + 1: [joined(name, [to, base, there])]}), frame
    if not frame:
        return
    assert terms[0].startswith("address_of_frame ") and terms[1].startswith("local_to_generic ")
    register = split(terms[1])[1][0]
    # A frame's size is rounded up, so only one that ends before the last number stored in it is too small.
    parts = {split(terms[at])[1][0]: split(terms[at])[1][2] for at in blocks} | {register: 0}
    ends = [parts[base] + offset + int(re.search(r"[ui](\d+)|real", terms[at])[1] or 64) // 8
            for at in stores for _, base, offset in [split(terms[at])[1]] if base in parts]
    needed = max(ends, default=frame)
    for size in sorted(size for size in {0, 8, needed - 8, needed - 1} if 0 <= size < needed):
        yield f"a frame of {size} bytes", terms, size
    yield "the frame's address not made generic", with_terms({1: []}), frame
    yield "the frame's address never taken", with_terms({0: []}), frame
    yield "the frame's address is overwritten", with_terms({1: [terms[1], f"mov_constant b64 {register} (digits 0)"]}), frame
    if blocks:
        yield "the frame's address is overwritten later", with_terms({blocks[-1]: [terms[blocks[-1]], f"mov_constant b64 {register} (digits 0)"]}), frame
    for at in blocks:
        name, (to, base, offset) = split(terms[at])
        # Where it isn't aligned, where it doesn't fit, and where each other one is.
        for new in {offset + 1, frame} | {split(terms[other])[1][2] for other in blocks} - {offset}:
            yield f"a part of the frame at {new} and not at {offset}", with_terms({at: [joined(name, [to, base, new])]}), frame


def renumbered(function):
    """The same code with two registers exchanged that hold no local of MIR, or None if there aren't two."""
    split_terms = [split(term) for term in function.terms]
    kinds = [INSTRUCTIONS[name][1].split() if name in INSTRUCTIONS else [] for name, _ in split_terms]
    for written, width, count in (("R", "b32", function.counts[2]), ("D", "b64", function.counts[3]), ("W", "f64", function.counts[4]), ("V", "f32", function.counts[5])):
        own = {written, written.lower()} | ({"a"} if written == "D" else set())
        free = [n for n in range(count) if (width, n) not in function.places]
        used = {v for (_, values), each in zip(split_terms, kinds) for v, kind in zip(values, each) if kind in own} & set(free)
        if used and len(free) > 1:
            one = min(used)
            other = next(n for n in free if n != one)
            swap = {one: other, other: one}
            return [joined(name, [swap.get(v, v) if kind in own else v for v, kind in zip(values, each)]) if each else term
                    for term, (name, values), each in zip(function.terms, split_terms, kinds)]
    return None


# How many instructions a function may take in the simulator, if it is more than this.
STEPS, MORE_STEPS = 5000, {"sum_bytes": 12000, "sum_words": 12000, "radiance": 30000, "sample": 50000, "pixel": 100000}

# In the simulator, and only there, these functions give numbers made from their arguments, in the right code and in the changed one alike. `pixel` calls the
# first two 289 times, and with them one run would take a million instructions or more. The proof is about the real ones. For a pointer to an array this says how
# many bytes are there, which are taken too.
STAND_INS = {"pixel": {"dice__shifted_": {}, "Tracer__sample_": {3: 32}}, "pixel_kernel": {"Tracer__pixel_": {}}}
# How many inputs each version of a proof's functions gets, if not 12.
INPUTS = {"pixel": 2}


class Machine(ptxsim.Machine):
    """The simulator, with some functions replaced."""

    def __init__(self, functions, statics, proof):
        super().__init__(functions, statics)
        self.others = {name: arrays for name in functions for start, arrays in STAND_INS.get(proof.name, {}).items() if re.search(start + r"\d+$", name)}
        assert len(self.others) == len(STAND_INS.get(proof.name, {}))

    def run(self, name, args):
        if name not in self.others:
            return super().run(name, args)
        function = self.functions[name]
        if len(args) < len(function.params):
            raise KeyError(f"p{len(args)}")
        taken = hashlib.sha256()
        for number, ((_, size), data) in enumerate(zip(function.params, args)):
            taken.update(bytes(data[:size]).ljust(size, b"\0"))
            if number in self.others[name]:
                at = int.from_bytes(data, "little")
                if at % 2:
                    raise ptxsim.Trap(f"a misaligned pointer for {name}")
                taken.update(self.memory.read(at, self.others[name][number]))
        size = function.result[1]
        if size == 24:  # three floats, from 0 to 1
            return bytearray(b"".join(ptxsim.bits64(int.from_bytes(taken.digest()[at:at + 6], "little") / 2 ** 48).to_bytes(8, "little") for at in (0, 8, 16)))
        return bytearray(taken.digest()[:size])


def results(proof, inputs, changed=None, terms=None, right=None):
    """What the simulator gives for each input to the function that calls the others, or why it stops, with one function changed. If `right` is there,
    only up to the first that differs from it."""
    machine = Machine({function.name: parse_function(function.text(terms if function is changed else None))
                       for function in proof.functions}, proof.statics, proof)
    given = []
    for memory, arguments in inputs:
        machine.memory = ptxsim.Memory()
        machine.steps, machine.limit = 0, MORE_STEPS.get(proof.name, STEPS)  # a changed jump may go round without end
        machine.place_tables()
        machine.memory.write(memory_of(proof), memory)
        try:
            # With what is then in memory, for a function that stores there.
            given.append(bytes(machine.run(proof.first.name, arguments) or b"") + bytes(machine.memory.read(memory_of(proof), len(memory))))
        except (ptxsim.Trap, ValueError, RecursionError):  # a changed call may be one of the function itself, without end
            given.append(None)
        except KeyError as key:  # a register or an argument that nobody has written, or a frame that isn't there
            assert re.match(r"%|[apr]\d*$|\$L|__frame$", key.args[0]), key
            given.append(None)
        if right and given[-1] != right[len(given) - 1]:
            break
    return given


def parse_function(text):
    with tempfile.NamedTemporaryFile("w", suffix=".ptx") as file:
        file.write(text)
        file.flush()
        (function,) = ptxsim.parse(file.name)[0].values()
    return function


AT = 0x10000


def memory_of(proof):
    """Where the memory is that the first argument leads to. An iterator is in its caller's frame, and the code asks whether it is on the stack."""
    return ptxsim.LOCAL + AT if proof.name == "next" else AT


# Functions that take an index into a table, or the bits of a positive float, and what these are below.
WITHIN_TABLES = {"mark": 1 << 64, "word": 21, "digits": 1280, "turns_of": 2047 << 52}
# Arguments of `looked_up` that lead to a number of 16 bits with the highest one set: with a context of 1, these indices do. It is the only
# way to see whether the load extends it with a sign. Those of `graded` are floats that its tests tell apart, NaNs among them. Those of `limited` make
# neither, one, the other and both of its two `bool`s true, and then give it a NaN on the left, on the right and on both sides.
CHOSEN = {"looked_up": [((1).to_bytes(64, "little"), [index]) for index in (1, 6, 7, 19)],
          "graded": [(bits.to_bytes(64, "little"), [1]) for bits in (0x7FF8 << 48, 0xFFF0000000000001, 0x3FE0 << 48, 0x3FF0 << 48, 0, 0xBFE0 << 48, 0xFE37E43C8800759C)],
          "limited": [((1).to_bytes(64, "little"), [index]) for index in (0, 32, 256, 288, 0x0B, 0xB0, 0xDB)]}


def some_float(rng):
    return ptxsim.bits64(rng.choice([rng.uniform(-3, 3), rng.uniform(0.1, 1e3), 1.0, 0.0])).to_bytes(8, "little")


def any_float(rng):
    """One that may also be too large for an integer, or a NaN."""
    return rng.choice([some_float(rng), ptxsim.bits64(rng.uniform(-1, 1) * 10.0 ** rng.randrange(20)).to_bytes(8, "little"),
                       (0x7FF8 << 48).to_bytes(8, "little")])


def random_argument(proof, kind, rng):
    """A pointer to the memory for a 64-bit number, any 32-bit number or float, and for a struct two 64-bit numbers, three floats, or narrow
    integers."""
    if proof.name in WITHIN_TABLES:
        return rng.randrange(WITHIN_TABLES[proof.name]).to_bytes(8, "little")
    if proof.name == "reduce":  # an angle, most of the time one that needs 128 bits
        return ptxsim.bits64(10.0 ** rng.uniform(-3, 300)).to_bytes(8, "little")
    if kind == "word b64":
        return memory_of(proof).to_bytes(8, "little")
    if kind == "word b32":
        return rng.getrandbits(rng.choice([3, 8, 32])).to_bytes(4, "little")
    if kind == "word f64":
        return any_float(rng)
    if kind == "block 8 24":
        return b"".join(some_float(rng) for _ in range(3))
    if kind in ("block 1 3", "block 2 6"):
        return rng.randbytes(int(kind.split()[2]))
    assert kind in ("block 8 16", "block 16 16"), kind
    return b"".join(rng.choice([0, rng.getrandbits(3), rng.getrandbits(64)]).to_bytes(8, "little") for _ in range(2))


def random_arguments(proof, rng):
    """All of them. For a ray and what it may meet, half of the rays go toward it."""
    if proof.name == "dice_shifted":  # up to two rows, any pixel and one of the throws
        rows = rng.randrange(3)
        return [AT.to_bytes(8, "little") + rows.to_bytes(8, "little"), rng.getrandbits(32).to_bytes(4, "little"), rng.randrange(289).to_bytes(4, "little")]
    if proof.name == "sunlight":  # a hit, and a place of the sun
        return [AT.to_bytes(8, "little"), b"".join(some_float(rng) for _ in range(3)), b"".join(some_float(rng) for _ in range(7))]
    if proof.name == "sample":  # any pixel, and the throw's dice
        return [AT.to_bytes(8, "little"), rng.randrange(64).to_bytes(4, "little"), rng.randrange(48).to_bytes(4, "little"), (AT + DICE).to_bytes(8, "little")]
    if proof.name in ("pixel", "pixel_kernel"):  # any pixel
        return [AT.to_bytes(8, "little"), rng.randrange(64 * 48).to_bytes(4, "little")]
    if proof.name in ("sum_bytes", "sum_words"):  # most of the time the first chunk, which `random_slice` fills to different ends
        return [AT.to_bytes(8, "little"), rng.choice([0, 0, 0, 1]).to_bytes(4, "little")]
    if proof.name not in ("chord", "hit", "first_hit", "radiance"):
        return [random_argument(proof, kind, rng) for kind in proof.first.parameters]
    # A 16-bit number stands for itself divided by 2 ** 15.
    center, reach = [rng.randrange(-20000, 20000) for _ in range(3)], rng.randrange(1, 10000)
    start = [value / 32768 + rng.uniform(-2, 2) for value in center]
    way = [value / 32768 - from_there + rng.uniform(-0.1, 0.1) for value, from_there in zip(center, start)] if rng.random() < 0.6 else [rng.uniform(-1, 1) for _ in range(3)]
    length = sum(value * value for value in way) ** 0.5
    ray = b"".join(ptxsim.bits64(value).to_bytes(8, "little") for value in start + [value / length for value in way])

    def small(values):
        return b"".join(value.to_bytes(2, "little", signed=True) for value in values)

    if proof.name == "chord":
        return [ray, small(center), reach.to_bytes(4, "little")]
    if proof.name in ("first_hit", "radiance"):  # what is in the scene stands around the middle, so many rays go there
        ray = b"".join(ptxsim.bits64(value).to_bytes(8, "little") for value in (0.0, 0.0, -2.0, rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), 1.0))
        if proof.name == "first_hit":
            return [AT.to_bytes(8, "little"), ray]
        # The sun's direction, how many bounces are left, up to two, and three dice for each.
        bounces = rng.choice([0, 1, 2, 2])
        return [AT.to_bytes(8, "little"), b"".join(some_float(rng) for _ in range(3)), bounces.to_bytes(8, "little"),
                (AT + DICE).to_bytes(8, "little") + (3 * bounces + rng.randrange(3)).to_bytes(8, "little"), ray]
    # A ball with its size, or a block from its low corner to its high one. Before them is which of the two it is, and after a ball what may be anything.
    if rng.random() < 0.5:
        return [ray, bytes(2) + small([*center, reach]) + rng.randbytes(4)]
    return [ray, b"\1\0" + small([value - reach for value in center]) + small([value + reach for value in center])]


# Where the dice are in such a memory, after room for three things.
DICE = 96 + 3 * 22 + 6


def random_scene(rng):
    """Up to three things, balls and blocks around the middle, some one behind the other. First comes the list of them, as its place and its length, at 32
    the color of the sun, and at 40 the camera, which looks at the middle. Last come sixteen dice."""
    things = b""
    count = rng.choice([0, 1, 2, 2, 3, 3])
    for _ in range(count):
        center, reach = [rng.randrange(-6000, 6000) for _ in range(2)] + [rng.randrange(-20000, 20000)], rng.randrange(4000, 12000)
        numbers = [0, *center, reach, 0, 0] if rng.random() < 0.5 else [1, *(value - reach for value in center), *(value + reach for value in center)]
        things += b"".join(value.to_bytes(2, "little", signed=True) for value in numbers) + rng.randbytes(7) + bytes(1)
    # The eye, and from there the picture's top left corner and its edges.
    camera = b"".join(value.to_bytes(2, "little", signed=True) for value in (0, 0, -32768, -8000, 6000, 32767, 16000, 0, 0, 0, -12000, 0))
    scene = b"".join(n.to_bytes(8, "little") for n in (AT + 96, count, count)) + rng.randbytes(16) + camera + (64).to_bytes(2, "little") + (48).to_bytes(2, "little") + rng.randbytes(28)
    return (scene + things).ljust(DICE, b"\0") + rng.randbytes(32)


def random_slice(size, counts, rng):
    """A slice, as its place and its length, and then its elements, each of so many bytes. Other bytes come after them, so that reading one too many shows. The
    elements of 8 bytes are below 2 ** 48, so that their sum fits in 64 bits, as `sum_words` asks."""
    count = rng.choice(counts)
    elements = b"".join(rng.getrandbits(min(8 * size, 48)).to_bytes(size, "little") for _ in range(count))
    return ((AT + 16).to_bytes(8, "little") + count.to_bytes(8, "little") + elements).ljust(16 + size * (max(counts) + 1), b"\xa5")


def random_memory(proof, rng):
    """What a pointer leads to: floats, an integer and a float, or any bytes, by what the kernel's context is."""
    if proof.name in ("blend", "slope"):
        return b"".join(some_float(rng) for _ in range(8))
    if proof.name in ("rounded", "clamped", "ordered"):
        return rng.randbytes(8) + any_float(rng) + rng.randbytes(48)
    if proof.name in ("first_hit", "sunlight", "radiance", "sample", "pixel", "pixel_kernel"):
        return random_scene(rng)
    if proof.name == "next":  # where the slice is, how many elements it has, and how many of them were there already
        count = rng.randrange(4)
        return b"".join(n.to_bytes(8, "little") for n in (AT, count, rng.randrange(count + 1)))
    if proof.name == "sum_bytes":  # up to a chunk's end, and past it
        return random_slice(1, [0, 1, 3, 9, 255, 256, 257, 260], rng)
    if proof.name == "sum_words":
        return random_slice(8, [0, 1, 2, 5, 9, 256, 258], rng)
    return rng.randbytes(64)


def decoder_names():
    """All of upstream's decoder of MIR that AnTT has to be told to look into. rattle-ptx names what a proof needs, and
    changed MIR can have anything."""
    names = []
    for module in ("Parser", "Shape", "Shapes", "Grammar", "Sound", "Nesting"):
        with open(f"{upstream}/compiler/mir/specs/Internal/{module}.antt") as file:
            names += [f"{module}.{name}" for name in re.findall(r"^\s*unfoldable pub ([^\s:]+)", file.read(), re.M)]
    return "unfolding bodies Bodies.body_of Constants.constants_of " + " ".join(names)


def to_break(proof):
    """The functions that are broken in every way."""
    return [function for function in proof.functions if re.search("|".join(rf"{name}\d+$" for name in BROKEN_ONLY.get(proof.name, ())), function.name)]


def only_counting(text):
    """For each part of the changed MIR in such a file, a file that only counts those that leave the code right."""
    start = text[:text.index("-- The function that is changed, and all of them.")] + text[text.index("-- MIR with one byte changed:"):text.index("\nbodies_0 : ")]
    bodies = re.findall(r"^bodies_\d+ : .*?\n  \]\n", text, re.M | re.S)
    counts = re.findall(r"^fine_\d+ : .*?\nfine_\d+ = .*?\n", text, re.M | re.S)
    assert len(bodies) == len(counts) > 0
    return [f"{start}\n{listed}\n{count}" for listed, count in zip(bodies, counts)]


def with_frames_broken(proof):
    """The functions in which something is wrong with a frame, a store, a load or the zero."""
    return [function for function in proof.functions if re.search(FRAMES_OF.get(proof.name, ""), function.name)]


def claims(proof, rng):
    """AnTT that says that the checker refuses what is wrong: each changed code that gives something else in the simulator,
    and MIR with any byte of a function's body changed. Gives that, and the counts of both, of changes to the code that
    make no difference, and of functions with other registers that are still accepted."""
    inputs = [(random_memory(proof, rng), random_arguments(proof, rng)) for _ in range(INPUTS.get(proof.name, 12))]
    inputs += [(memory, [AT.to_bytes(8, "little"), index.to_bytes(4, "little")]) for memory, (index,) in CHOSEN.get(proof.name, [])]
    right = results(proof, inputs)
    assert None not in right

    def one_line(what):
        return re.sub(r"\s+", " ", what)  # an `add_u128` is two lines

    def with_code(changed, terms, frame=None):
        other_frame = "" if frame is None else f"; code.frame = {frame}"
        listed = [f"record {f.claim} {{ code.body = [ {', '.join(terms)} ]{other_frame} }}" if f is changed else f.claim for f in proof.functions]
        return f"[ {', '.join(listed)} ]"

    same, wrong, moved, halved, branched, carries, framed, asked, checked = 0, [], [], 0, 0, 0, 0, 0, 0
    broken = to_break(proof)
    for function in broken:
        tried = list(changes(proof, function))
        if proof.name in CHANGES_TRIED:
            tried = random.Random(7).sample(tried, min(CHANGES_TRIED[proof.name], len(tried)))
        for what, terms in tried:
            if results(proof, inputs, function, terms, right) == right:
                same += 1
            else:
                wrong.append(f"-- in {function.name}, {one_line(what)}\n    (\"{function.name}\", {with_code(function, terms)})")
        for what, terms in broken_halves(function):
            assert terms != function.terms
            halved += 1
            wrong.append(f"-- in {function.name}, {one_line(what)}\n    (\"{function.name}\", {with_code(function, terms)})")
        for what, terms in broken_branches(function):
            branched += 1
            wrong.append(f"-- in {function.name}, {one_line(what)}\n    (\"{function.name}\", {with_code(function, terms)})")
        for what, terms in broken_carries(function):
            carries += 1
            wrong.append(f"-- in {function.name}, {one_line(what)}\n    (\"{function.name}\", {with_code(function, terms)})")
        for what, terms in broken_enums(function):
            assert terms != function.terms
            asked += 1
            wrong.append(f"-- in {function.name}, {one_line(what)}\n    (\"{function.name}\", {with_code(function, terms)})")
        for what, terms in broken_checks(function):
            assert terms != function.terms
            checked += 1
            wrong.append(f"-- in {function.name}, {one_line(what)}\n    (\"{function.name}\", {with_code(function, terms)})")
        for terms in filter(None, (renumbered(function), respelled(function))):
            assert terms != function.terms and results(proof, inputs, function, terms) == right
            moved.append(with_code(function, terms))
    for function in with_frames_broken(proof):
        for what, terms in broken_zeros(function):
            assert terms != function.terms
            branched += 1
            wrong.append(f"-- in {function.name}, {one_line(what)}\n    (\"{function.name}\", {with_code(function, terms)})")
        for what, terms, frame in broken_frames(function):
            assert terms != function.terms or frame != function.frame
            framed += 1
            wrong.append(f"-- in {function.name}, {one_line(what)}\n    (\"{function.name}\", {with_code(function, terms, frame)})")
    # The chosen arguments are there for this one.
    assert proof.name != "looked_up" or any(re.search(r"`ld \(integer i16\)[^`]*` for `ld \(integer u16\)", each.splitlines()[0]) for each in wrong)
    # And for these.
    for other in ("bits_and", "bits_xor"):
        assert proof.name != "limited" or any(re.search(rf"__limited_\d+, `binary \(logical {other} b32\)[^`]*` for `binary \(logical bits_or b32\)", each.splitlines()[0]) for each in wrong)
    # A changed type in the function's header can leave the theorem true: a value of another type than its local's is
    # undefined in MIR. So this changes only the statements, which come last, after their count and size.
    bodies = []
    for k, (id, body) in enumerate(proof.mir):
        if id not in [function.id for function in broken]:
            continue
        size = next(n for n in range(len(body)) if body[-n - 4:-n or None][:4] == n.to_bytes(4, "little"))
        for at in range(len(body) - size - 5, len(body)):
            for more in (1, 3, 255):
                changed = body[:at] + bytes([(body[at] + more) % 256]) + body[at + 1:]
                this = proof.name, k, len(body) - at, more
                bodies.append((k, id, changed, "some true" if this in SAME_MEANING else "some false" if this in REFUSED_ANYWAY else "none"))
    unfolding = proof.text[proof.text.index("unfolding "):proof.text.index("\naccepted = ")]
    uses = "\n".join(line for line in proof.text.splitlines() if line.startswith("use Rattle.mir."))
    # The names that the changed instructions may have, some of which the proof doesn't need.
    syntax = "from RattleLanguage.Syntax use i16, i32, i64, i8, u16, u32, u64, u8\n" + re.search(r"from RattlePtx.Syntax use\n.*?(?=\n\S)", proof.text, re.S)[0]

    # In parts, since AnTT has a limit for each declaration.
    size = MIR_AT_ONCE.get(proof.name, 600)
    parts = [bodies[at:at + size] for at in range(0, len(bodies), size)]

    def mir_part(number, some):
        listed = ",\n    ".join(f"({k}, [ {', '.join(map(str, changed))} ], {known})" for k, _, changed, known in some)
        return f"""
bodies_{number} : List Change
bodies_{number} = [
    {listed}
  ]

refuses_mir_{number} : map (λ change. accepts_those (has_id (id_of change)) (with_change change) Given.types tables claims) bodies_{number} ≡ map is_fine bodies_{number}
{decoder_names().replace("unfolding bodies ", f"unfolding bodies_{number} ")}
refuses_mir_{number} = refl

-- How many of them leave the code right.
fine_{number} : ℕ
{decoder_names().replace("unfolding bodies ", f"unfolding bodies_{number} ")}
fine_{number} = count (map is_fine bodies_{number})
"""

    whole = "".join(f"\nabbrev mir_{k} : ℕ × List ℕ\nmir_{k} = ({id}, [ {', '.join(map(str, body))} ])\n" for k, (id, body) in enumerate(proof.mir))
    newline = ",\n    "
    return f"""-- Written by tests/refinement/run.py: the checker refuses these changed versions of `{proof.name}`.

mod Alike

{uses}
from Prim.Native.Nat use ℕ
from Prim.Native.String use String
from Proof use {', '.join(function.claim for function in proof.functions)}, claims, tables
from RattlePtx.Proved use Claim, accepts_claims
from Refused.Alike use accepts_those, are_alike, bytes_at, count, has_id, has_name, nth, replaced
{syntax}
use RattlePtxFiles as Given
from std.Bool use Bool, false, true
from std.List use List, [], map, ◌∷◌
from std.Option use Option, none, some
from std.Path use refl, ◌≡◌
{whole}
-- The function that is changed, and all of them.
codes : List (String × List Claim)
codes = [
    {newline.join(wrong)}
  ]

refuses_code : map (λ change. accepts_those (has_name change.0) Given.functions Given.types tables change.1) codes ≡ [ {', '.join(['false'] * len(wrong))} ]
{unfolding.replace('unfolding ', 'unfolding codes ', 1)}
refuses_code = refl

-- The proof is about what the code does, so it doesn't mind which registers hold what is in between.
renumbered : List (List Claim)
renumbered = {f"[ {newline.join(moved)} ]" if moved else "[]"}

accepts_renumbered : map (accepts_claims Given.functions Given.types tables) renumbered ≡ {f"[ {', '.join(['true'] * len(moved))} ]" if moved else "[]"}
{unfolding.replace('unfolding ', 'unfolding renumbered ', 1)}
accepts_renumbered = refl

-- MIR with one byte changed: which function, the changed one, and whether the code is right for it, where Alike.antt can't say.
abbrev Change : Type 0
Change = ℕ × List ℕ × Option Bool

abbrev with_change : Change → List (ℕ × List ℕ)
with_change (k, bytes, _) = replaced k bytes [ {', '.join(f"mir_{k}" for k in range(len(proof.mir)))} ]

abbrev id_of : Change → ℕ
id_of (k, _, _) = nth [ {', '.join(str(id) for id, _ in proof.mir)} ] k

-- Whether the code is right for it all the same.
abbrev is_fine : Change → Bool
is_fine (_, _, some known) = known
is_fine (k, bytes, none) = are_alike (bytes_at k [ {', '.join(f"mir_{k}" for k in range(len(proof.mir)))} ]) bytes

{"".join(mir_part(number, part) for number, part in enumerate(parts))}
""", len(wrong), same, len(bodies), len(moved), halved, branched, carries, framed, asked, checked


def loses_only_entry(report):
    """Whether AnTT refuses `entry_theorem` for its type, with `entry_names`, which is about it, and no other. Its notes, which name others too, don't count."""
    errors = re.findall(r"antt:\d+:\d+: ([A-Z]\w+): in `(\w+)`", report)
    lost = re.search(r"DependsOnUnadmitted: .*?`entry_theorem`, which was rejected.*?: entry_names\b", report)
    return errors == [("TypeMismatch", "entry_theorem")] and lost is not None and re.search(r"library `Proof`: .*? admitted, 2 not[, ]", report) is not None


def changed_entries(ptx):
    """The file with something wrong in its entry: what, and the file."""
    entry = entry_in(ptx)
    size = re.search(r"mad\.lo\.u64 %rd4, %rd3, (\d+), %rd2;", entry)[1]
    for what, old, new in (("that takes its block's size for its number", "%ctaid.x", "%ntid.x"),
                           ("that also computes a result past the last", "setp.ge.u32", "setp.gt.u32"),
                           ("without the test for that", "    @%p1 bra $L0;\n", ""),
                           ("whose results overlap", f"%rd3, {size},", f"%rd3, {int(size) // 2},"),
                           ("that gives the kernel its thread's number", "[a1], %r5", "[a1], %r4"),
                           ("that stores to the array's start", "[%rd4]", "[%rd2]")):
        assert entry.count(old) == 1, (old, entry)
        yield what, ptx.replace(entry, entry.replace(old, new))
    # A struct is moved one number at a time.
    moves = re.findall(r"    ld\.param\.u\d+ %\w+, \[r\+\d+\];\n    st\.u\d+ \[%rd4\+\d+\], %\w+;\n", entry)
    if moves:
        yield "that leaves a number out", ptx.replace(entry, entry.replace(moves[-1], ""))
        yield "that stores one twice", ptx.replace(entry, entry.replace(moves[-1], re.sub(r"\[r\+\d+\]", "[r]", moves[-1])))


def check_whole(proof, folder, cache, pool=None):
    """Whether files with something else in them than what is proved have no `entry_theorem`, each for the reason that wrong_files.py names, and by the theorem and not by how it is
    cut here. Gives how many there are, and what is wrong. `pool` checks them side by side."""
    texts = [part.text() for part in proof.tables + proof.functions]
    parts = pieces(texts, proof.entry)
    files = [("the right one", proof.ptx, set(), True)] + wrong_files(proof.ptx, texts, proof.entry)
    assert len(files) == 14 and len({ptx for _, ptx, _, _ in files}) == 14

    def problem(number):
        what, ptx, wrong, is_ptx = files[number]
        text = with_reasons(proof.text, ptx, texts, proof.entry, wrong, literal)
        place = proof.lay_out(f"{folder}_{number}", ptx, text=text)
        code, report = antt(f"{place}/src", cache)
        if number == 0:
            fine = accepted(code, report, "Proof") and only_cut(ptx, parts) == between(ptx, parts)
        else:
            # All else is accepted in the same run: the functions' theorem, the statement from before M11a, and the reason. Without the right header neither the text nor what is between
            # is right, and AnTT names one of the two.
            fine = (code == 1 and loses_only_entry(report) and refused_at(text, report) in (("the text", "the comments") if wrong is None else ("the comments",))
                    and only_cut(ptx, parts) is None)
        with open(f"{place}/file.ptx", "w") as file:
            file.write(ptx)
        made = subprocess.run(["ptxas", "-arch=sm_75", f"{place}/file.ptx", "-o", f"{place}/file.cubin"], capture_output=True, text=True)
        if fine and (made.returncode == 0) == is_ptx:
            shutil.rmtree(place)
            return None
        return f"{what}: refused at {refused_at(text, report)}, ptxas gives {made.returncode}\n{report[:3000]}\n{(made.stdout + made.stderr)[:500]}"

    return len(files) - 1, [found for found in (pool.map if pool else map)(problem, range(len(files))) if found]


def template(proof):
    """How the proof names its entry: a term for its instructions, which only the names and the result's type choose."""
    return "entry_of " + re.search(r"^    runs_kernel \w[\w.]* [\w.]+ tables claims (.*) Given\.others Given\.others_too$", proof.text, re.M)[1]


def write_entries(folder, term, entries):
    """A file of AnTT that says of each of these texts that it is what the template prints."""
    os.makedirs(f"{folder}/src")
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("from RattlePtx.Entry use a_number, a_struct, entry_of\nfrom RattlePtx.Syntax use b32, b64, f64, integer\nuse RattlePtx.Text\n"
                   "from RattleLanguage.Syntax use u16, u32, u64, u8\nfrom std.List use [], ◌∷◌\nfrom std.Path use refl, ◌≡◌\n")
        for number, entry in enumerate(entries):
            file.write(f"\nentry_{number} : Text.entry ({term}) ≡ {literal(entry)}\nentry_{number} = refl\n")
    project(folder, "Entries", dict(MOUNTS))
    return folder


def check(proof, out, cache, broken=None):
    """Every check of one proof. Gives lines to print, and how many are wrong. `broken` is what `claims` gives, if that is there already."""
    said, bad = [], 0

    def say(what, ok, report=""):
        nonlocal bad
        bad += not ok
        said.append(f"  {proof.name}: {what}" + ("" if ok else f": WRONG\n{report}"))

    texts = [function.text() for function in proof.functions]
    assert all(text in proof.ptx for text in texts)
    folder = proof.lay_out(f"{out}/{proof.name}")
    code, report = antt(f"{folder}/src", cache)
    calls = "" if len(texts) == 1 else f", with the {len(texts) - 1} that it calls" if proof.first else f", {len(texts)} functions in all"
    say(f"the PTX does what its MIR says{calls}, by the proof that rattle-ptx wrote", accepted(code, report, "Proof"), report)

    # Kernels are proved with their entry. Another entry has no theorem, and the functions keep theirs.
    is_kernel = proof.mir_file.split("/")[0] != "pixel" or proof.name == "pixel_kernel"
    if ("entry_theorem" in proof.text) != is_kernel:
        say("a theorem for its entry" if is_kernel else "no theorem for an entry", False)
    elif is_kernel:
        said[-1] += ", and each thread of a launch stores what it gives"
        wrong = [(what, other) for what, other in changed_entries(proof.ptx) if other != proof.ptx]
        gives_struct = "(a_struct " in template(proof)
        if proof.name == "pixel_kernel":
            # AnTT needs minutes for this one, so it only compares the entries here.
            place = write_entries(f"{out}/{proof.name}_entries", template(proof), [entry_in(proof.ptx)] + [entry_in(other) for _, other in wrong])
            code, report = antt(f"{place}/src", cache)
            refused = re.findall(r"antt:\d+:\d+: TypeMismatch: in `entry_(\d+)`", report)
            if code != 1 or sorted(map(int, refused)) != list(range(1, len(wrong) + 1)):
                say("other entries: refused, and only those", False, report)
            wrong_ones = []
        else:
            wrong_ones = wrong
        for number, (what, other) in enumerate(wrong_ones):
            code, report = antt(f"{proof.lay_out(f'{out}/{proof.name}_entry_{number}', other)}/src", cache)
            if code != 1 or not loses_only_entry(report):
                say(f"an entry {what}: refused, and only that", False, report)
        count, problems = check_whole(proof, f"{out}/{proof.name}_file", cache)
        say(f"all of its .ptx file is proved text, its header, prototypes and comments, and {count} files with something else in them have no theorem, each for that reason",
            not problems, "\n".join(problems))
        say(f"no theorem for {len(wrong)} other entries, as {', '.join(what for what, _ in wrong)}", len(wrong) == (8 if gives_struct else 6))

    # A changed file with the proof as it is: a digit of the last function's text, or the last byte of its MIR.
    start = proof.ptx.index(texts[-1])
    at = max(place.start() for place in re.finditer(r"\d;", texts[-1][:texts[-1].index("ret;")])) + start
    other_ptx = proof.ptx[:at] + str((int(proof.ptx[at]) + 1) % 10) + proof.ptx[at + 1:]
    id, body = proof.mir[-1]
    other_mir = proof.mir[:-1] + [(id, body[:-1] + bytes([body[-1] + 1]))]
    for name, ptx, mir in (("its .ptx file", other_ptx, None), ("its MIR", None, other_mir)):
        place = proof.lay_out(f"{out}/{proof.name}_{'mir' if mir else 'ptx'}_changed", ptx, mir)
        code, report = antt(f"{place}/src", cache)
        say(f"no theorem with {name} changed", code == 1 and f"TypeMismatch: in `{'accepted' if mir else 'theorem'}`" in report, report)

    refused, taken = 0, 0
    for number, (what, (ptx, types, text), part) in enumerate([] if proof.name in TABLES_ELSEWHERE else changed_tables(proof)):
        place = proof.lay_out(f"{out}/{proof.name}_table_{number}", ptx, None, types, text)
        code, report = antt(f"{place}/src", cache)
        if part == "the code":
            # AnTT may name only later parts, where a mistake shows too, so this asks the checker by itself.
            place = proof.lay_out(f"{place}_code", ptx, None, types, refusal(text or proof.text))
            said_no, answer = antt(f"{place}/src", cache)
            right = code == 1 and accepted(said_no, answer, "Proof")
        elif part == "only the entry":
            right = code == 1 and loses_only_entry(report) and refused_at(text or proof.text, report) == "the comments"
        else:
            if part and failed_part(text or proof.text, report) == "the code":
                text = by_itself(text or proof.text)
                code, report = antt(f"{proof.lay_out(f'{place}_by_itself', ptx, None, types, text)}/src", cache)
            right = accepted(code, report, "Proof") if part is None else code == 1 and (failed_part(text or proof.text, report) or "nothing") in part
        keeps = part in (None, "only the entry")
        refused, taken = refused + (not keeps), taken + keeps
        if not right:
            say(f"a table with {what}: refused by {part}" if part else f"a table with {what}: accepted", False, report[:1500])
    if refused:
        say(f"{refused} files and proofs with a table changed have no theorem, and {taken} with other names do, but for the entry's where that adds a table", refused > 15 and taken > 1)

    if proof.first is None:
        return said, bad
    text, codes, same, bodies, moved, halved, branched, carries, framed, asked, checked = broken or claims(proof, random.Random(6))
    os.makedirs(f"{folder}/refused/src")
    with open(f"{folder}/refused/src/Lib.antt", "w") as file:
        file.write(text)
    shutil.copy(f"{here}/Alike.antt", f"{folder}/refused/src")
    project(f"{folder}/refused", "Refused", {**MOUNTS, "RattlePtxFiles": f"{folder}/files", "Proof": folder})
    code, report = antt(f"{folder}/refused/src", cache)
    fine, counted = 0, True
    for number, counting in enumerate(only_counting(text)):
        # In a file of its own, since AnTT reads all of a file for each answer.
        os.makedirs(f"{folder}/fine_{number}/src")
        with open(f"{folder}/fine_{number}/src/Lib.antt", "w") as file:
            file.write(counting)
        shutil.copy(f"{here}/Alike.antt", f"{folder}/fine_{number}/src")
        project(f"{folder}/fine_{number}", "Refused", {**MOUNTS, "RattlePtxFiles": f"{folder}/files", "Proof": folder})
        found = subprocess.run(["antt", "nf", f"{folder}/fine_{number}/src/Lib.antt", f"fine_{number}"], capture_output=True, text=True, env=dict(os.environ, ANTT_CACHE_DIR=cache)).stdout.strip()
        counted = counted and found.isdigit()
        fine += int(found) if found.isdigit() else 0
    say(f"refused: {codes} changed instructions ({same} more give the same results) and {bodies - fine} changed bytes of MIR ({fine} more leave the code right)."
        + ("" if proof.name in NOTHING_BETWEEN else " Accepted: other registers for what is in between, and constants written the other way")
        + (f". {halved} of the changed instructions have something wrong with the halves of a `u128`" if halved else "")
        + (f". {carries} have a wrong carry, or a wrong half in a sum or a product of 128 bits" if carries else "")
        + (f". {framed} have something wrong with a frame, a store or a load" if framed else "")
        + (f". {branched} have a branch without its label, with two or with a wrong test, a loop that doesn't go back to its head, or a zero that isn't one" if branched else "")
        + (f". {asked} have something wrong with an enum's tag, its copy, or a `switch`" if asked else "")
        + (f". {checked} have something wrong with a check whether a pointer leads to the stack" if checked else ""),
        # Copies of a struct leave the same number in several registers, so exchanging those changes nothing.
        accepted(code, report, "Refused") and counted and codes > 20 and same <= codes and (moved > 0) != (proof.name in NOTHING_BETWEEN)
        # Each kind of mistake is there if a function that is broken has a place for it.
        and (halved > 3) == any(function.has_halves for function in to_break(proof))
        and (carries > 3) == any("add_u128 " in line for function in to_break(proof) for line in function.terms)
        and (framed > 20 or not any(function.frame for function in with_frames_broken(proof)))
        and (branched > 2) == (any(line.startswith("bra_unless ") for function in to_break(proof) for line in function.terms)
                               or any(line.startswith("read_thread ") for function in with_frames_broken(proof) for line in function.terms))
        and (checked > 5) == any(line.startswith("check_local ") for function in to_break(proof) for line in function.terms)
        and (asked > 5 or not any(line.startswith("bra_if ") for function in to_break(proof) for line in function.terms)), report)
    return said, bad


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    proved, out = (os.path.abspath(path) for path in sys.argv[1:3])
    only = sys.argv[3:]
    for name in [name for name in os.listdir(out) if name != "cache" or not only] if os.path.isdir(out) else []:
        shutil.rmtree(f"{out}/{name}")
    os.makedirs(out, exist_ok=True)
    MOUNTS.update(libraries(f"{out}/libraries"))
    cache = f"{out}/cache"

    shutil.copytree(f"{root}/refinement/src", f"{out}/theorem/src")
    project(f"{out}/theorem", "RattlePtx", dict(MOUNTS))
    code, report = antt(f"{out}/theorem/src", cache)
    if not accepted(code, report, "RattlePtx"):
        sys.exit(f"  the theorem behind the proofs: WRONG\n{report}")
    count = re.search(r"library `RattlePtx`: .*?(\d+) declaration", report)[1]
    print(f"  the theorem behind the proofs: {count} declarations, no axioms, no holes")
    MOUNTS["RattlePtx"] = f"{out}/theorem"

    proofs = [Proof(proved, *each) for each in PROOFS if not only or each[0] in only]
    bad = 0
    # Processes, since most of the time goes to the simulator.
    fork = multiprocessing.get_context("fork")
    one_at_a_time = any(proof.name in HEAVY for proof in proofs)
    with concurrent.futures.ProcessPoolExecutor(1, fork) as heavy, \
            concurrent.futures.ProcessPoolExecutor(max(os.cpu_count() - one_at_a_time, 1), fork) as light:
        heavy.submit(int)  # starts its process before this one has more threads
        # Of a heavy proof, only what AnTT does takes much memory, so the simulator runs beside the others. The last ones take longest.
        simulated = {light.submit(claims, proof, random.Random(6)): proof for proof in reversed(proofs) if proof.name in HEAVY}
        running = {proof.name: light.submit(check, proof, out, cache) for proof in proofs if proof.name not in HEAVY}
        for each in concurrent.futures.as_completed(simulated):
            running[simulated[each].name] = heavy.submit(check, simulated[each], out, cache, each.result())
        for proof in proofs:
            said, wrong = running[proof.name].result()
            print("\n".join(said), flush=True)
            bad += wrong
    print("refinement: " + (f"{bad} problems" if bad else f"{len(proofs)} proofs, all as expected"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
