#!/usr/bin/env python3
"""Checks launch/ray_tracer/thread: how a thread of the ray tracer's kernel starts and what it stores, tried on the scene of one_call/proofs/Example.antt (M6, step 4).

usage: check.py REFINEMENT_DIR STATICS_DIR THREAD_DIR OUT_DIR

  - REFINEMENT_DIR is out/refinement, which scripts/check.sh leaves
  - STATICS_DIR is what launch/ray_tracer/statics.py left
  - THREAD_DIR is what launch/thread/check.py left

Three modules are made here, so that nothing is written twice: `Bits`, the scene as numbers and its statics, out of one_call/proofs, and `Given`, the MIR of `ask`, from
the verdict. The kernel's functions and tables come from the proof that rattle-ptx wrote of it, which is checked again beside the MIR
of the program that is linked. `Decoded` is that MIR as AnTT decodes it. About half a minute.
"""
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
import run as refinement

FILES = ["Program", "Reaches", "Linked", "Colors", "Stores", "Answers", "Joined", "Pictures", "Painted", "Promises", "Promised", "Example", "PictureExample"]
# What `Bits` takes from each file of one_call/proofs, in an order in which each uses only earlier ones.
BITS = [("Numbers", "PointBits ColorBits ShapeBits ThingBits SceneBits all_of point_constant color_constant shape_constant thing_constant things_constant dice_constant "
                    "noise_constant"),
        ("Whole", "Lists Parts"), ("Scene", "header_constant vec_constant"), ("Whole", "scene_constant"),
        ("Numbers", "parts_of Sixteen things_static noise_static scene_terms scene_static"), ("Launch", "main-mir"),
        ("Loads", "PointFits ColorFits ShapeFits ThingFits Each SceneFits"), ("Example", "at_point gray a_scene")]
# What is wrong, the file, the text in it, what takes its place, and what an error has to be about.
WRONG = [
    ("the ball has another radius in memory", "Example", "0, 32, 0, 0, 0, 0, 128, 128, 128, 0,", "0, 33, 0, 0, 0, 0, 128, 128, 128, 0,", "in `things_there`"),
    ("the scene leads elsewhere for its noise", "Example", "0, 1, 16, 0, 0, 0, 0, 0,", "0, 2, 16, 0, 0, 0, 0, 0,", "in `scene_there`"),
    ("the names of the two tables are exchanged", "Example", '"s_f_core__num__elementary__tables__sine__SINES__promoted_0_0"', '"s_f_core__num__elementary__quarter_turns__TWO_OVER_PI__promoted_0_1"', "in `holds`"),
    ("the scene is on the thread's stack", "Example", "stack = range 2097152 16384;", "stack = range 1049088 16384;", "in `holds`"),
    ("two statics are in one place", "Example", "(cond (eqb id 202) 1048832", "(cond (eqb id 202) 1048576", "in `it_loads`"),
    ("the program asks about another index", "Example", "(some (main-mir index wanted)) (cond (eqb id ask_id) (some ask_mir) (decode_function Given'.functions id))\n\n", "(some (main-mir 2 wanted)) (cond (eqb id ask_id) (some ask_mir) (decode_function Given'.functions id))\n\n", "in `linked_for`"),
    ("the thread is at another function", "Example", "{ own = 88;", "{ own = 87;", "in `is_launched`"),
    ("`ask` compares the parts in another order", "Program", "(extract (copy 6) 0 1)", "(extract (copy 6) 0 2)", "in `is_ask`"),
    ("the entry calls another function", "Linked", 'claims) "f_plain_gpu__pixel_kernel_0" kernel_id ≡ true', 'claims) "f_plain_gpu__picture__impl_Tracer__pixel_1" kernel_id ≡ true', "in `is_pixel_kernel`"),
    ("a color is read with green and blue exchanged", "Stores", "green = bytes (at + 1); blue = bytes (at + 2)", "green = bytes (at + 2); blue = bytes (at + 1)", "in `reads_it`"),
    ("`ask` says yes if two parts are the same", "Reaches", "(cond (r && g && b) 1 0)))\n    compares", "(cond (r && g) 1 0)))\n    compares", "in `compares`"),
    ("a color's green is taken for its blue", "Colors", "green = green.is_own.n; blue = blue.is_own.n", "green = blue.is_own.n; blue = blue.is_own.n", "in `three`"),
    ("the kernel's color is another one", "Answers", "green = sym green i; blue = sym blue i", "green = sym blue i; blue = sym green i", "in `asks_so`"),
    ("the linked program is only given for gray", "Stores", "((wanted : ColorBits)\n        → IsLinked", "((wanted : ColorBits) → Path ℕ wanted.red 128\n        → IsLinked", "in `stores_a_color_of`"),
    ("nothing says that the crates below have the kernel's functions", "Joined", "are_functions : found_in (all_code below).functions mir ≡ what_is mir", "are_functions : found_in (all_code below).functions mir ≡ found_in (all_code below).functions mir", "in `is_linked`"),
    ("nothing says that their functions pass the test", "Joined", "all_quiet (all_code below).functions ≡ true", "all_quiet (all_code below).functions ≡ all_quiet (all_code below).functions", "in `is_linked`"),
    ("a thread may have an index that isn't in the picture", "Joined", "→ it.count ≤ pixels\n", "→ it.count ≤ it.count\n", "in `threads_are_right`"),
    ("the picture has more pixels than there are threads", "PictureExample", "block_size = 128;\n  globals", "block_size = 3;\n  globals", "in `is_a_launch`"),
    ("every thread of the launch has the number 0", "PictureExample", "thread = who % 128;", "thread = 0;", "in `is_a_launch`"),
    ("a launch may have more results than the picture has pixels", "Pictures", "→ it.count ≤ pixels\n", "→ it.count ≤ it.count\n", "in `picture_is_right`"),
    ("a launch's colors are four bytes apart", "Pictures", "(it.results + index * 3)", "(it.results + index * 4)", "in `picture_is_right`"),
    ("a launch for any number of things may give 0", "Promises", "few_things : things < 2 ^ 31", "few_things : things < 2 ^ 32", "in `kept`"),
    ("a launch for fewer pixels may give 0", "Promises", "for_all : it.count ≡ pixels", "for_all : it.count ≡ it.count", "in `kept`"),
    ("`out` needn't be a copy of the array", "Promises", "→ color ≡ color_at last.shared (it.results + at * 3)", "→ color ≡ color", "in `kept`"),
    ("`out` may be shorter than the picture", "Promises", "is_long : length out ≡ pixels", "is_long : length out ≡ length out", "in `kept`"),
    ("nothing says how large the index is", "Linked", "(few : at < 2 ^ 32)", "(few : at < 2 ^ 33)", "in `has_called`"),
]


def bits(mir):
    """The definitions, word for word but for the ids that the compiler's own modules name."""
    taken = []
    for file, names in BITS:
        with open(f"{root}/launch/ray_tracer/one_call/proofs/{file}.antt") as opened:
            paragraphs = opened.read().split("\n\n")
        for name in names.split():
            found = [one for one in paragraphs if re.search(rf"^(?:abbrev )?(?:pub )?(?:record |data )?{re.escape(name)} [:(]", one, re.M)]
            assert len(found) == 1, (file, name, len(found))
            taken.append(re.sub(r"^abbrev (?!pub )", "abbrev pub ", found[0], flags=re.M))
    text = "\n\n".join(taken)
    ids = {"alloc_types.vec-Vec-head.id": mir.declarations["alloc::vec::Vec"][0], "alloc_types.vec-Header-head.id": mir.declarations["alloc::vec::Header"][0],
           "ask.ask-contract.id": mir.functions["ask::ask"][0]}
    for name, number in ids.items():
        text = text.replace(name, str(number))
    return """-- Made by check.py out of launch/ray_tracer/one_call/proofs.

mod Bits where
from Prim.Native.Nat use ℕ, ◌<◌, ◌^◌
from RattleLanguage.Syntax use
    Constant, Constants, Function, Static, StaticId, Term, Ty, aggregate_constant, assign, call, constant, copy, function, i16, impl_term, named_term,
    next_constant, no_constants, non_null, operand, return, scalar_constant, skip, static_constant, static_pointer, type_term, u16, u32, u8,
    ◌⨾◌ as ◌⨟◌
from native.List use length
from std.Bool use false
from std.List use List, [], ◌∷◌
from std.Path use ◌≡◌

""" + text + "\n"


def given(mir):
    def bytes_of(data):
        return f"[ {', '.join(map(str, data))} ]"

    return f"""-- Made by check.py from the verdict of launch/ray_tracer/one_call.

mod Given where
from Prim.Native.Nat use ℕ
from std.List use List, [], ◌∷◌

abbrev pub ask_bytes : List ℕ
ask_bytes = {bytes_of(mir.functions["ask::ask"][1])}
"""


def opened(path):
    """The definitions that decoding MIR opens, and where they are, as rattle-ptx's own proofs have them"""
    with open(path) as file:
        text = file.read()
    start = text.index("unfolding", text.index("pub theorem"))
    # The kernel's list of types has a few other declarations in it, which `Decoded` opens too.
    more = " Grammar.impl Grammar.method Grammar.thread_local Shapes.impl Shapes.method Shapes.thread_local"
    return "".join(re.findall(r"^use Rattle\.mir\.specs\..+\n", text, re.M)), text[start:text.index("theorem =", start)].rstrip() + more


# The verdict's crates that the link leaves out: `main.rt` and the allocator (launch/ray_tracer/unfinished/trim.py).
NOT_LINKED = ("one_call", "global")


def its_proof(out, mir):
    """rattle-ptx's proof of the kernel, beside the MIR of the program that is linked here (E69). The program that scripts/check.sh proves the kernel in declares more
    types, and a thread's theorem asks that the linked one has all that the proof is about. The PTX and the proof's text are the same."""
    with open(f"{refined}/pixel_kernel/src/Lib.antt") as file:
        text = file.read()
    with open(f"{refined}/pixel_kernel/antt-project.json") as file:
        refinement.MOUNTS.update(json.load(file)["mounts"])
    with open(f"{root}/golden/pixel.ptx") as file:
        ptx = file.read()
    by_id = dict(mir.functions.values())
    parts = refinement.functions_in(text)
    os.makedirs(f"{out}/kernel/src")
    refinement.write_files(f"{out}/kernel/files", ptx, [part.text() for part in refinement.tables_in(text) + parts],
                           [(id, by_id[id]) for id in dict.fromkeys(part.id for part in parts)], [one for name, one in mir.declarations.items() if name.split("::")[0] not in NOT_LINKED])
    with open(f"{out}/kernel/src/Lib.antt", "w") as file:
        file.write(text)
    refinement.project(f"{out}/kernel", "Proof", {**refinement.MOUNTS, "RattlePtxFiles": f"{out}/kernel/files"})


def general(out):
    """The modules of launch/thread but for the one that names double's files, since two proofs' files have one name."""
    shutil.copytree(f"{thread}/right/src", f"{out}/general/src", ignore=shutil.ignore_patterns("Example.antt"))
    with open(f"{out}/general/src/Lib.antt") as file:
        text = file.read()
    with open(f"{out}/general/src/Lib.antt", "w") as file:
        file.write(edited(text, "pub mod Example\n", ""))
    with open(f"{thread}/right/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    refinement.project(f"{out}/general", "LaunchThread", {name: place for name, place in mounts.items() if name != "RattlePtxFiles"})


def decoded(out):
    """`Decoded`: the MIR that rattle-ptx was given, as AnTT decodes it. `Joined` has AnTT check that it is that."""
    with open(f"{refined}/double/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    os.makedirs(f"{out}/decoding/src")
    refinement.project(f"{out}/decoding", "Decoding", {**mounts, "RattlePtxFiles": f"{out}/kernel/files"})
    modules, unfolding = opened(f"{refined}/double/src/Lib.antt")
    with open(f"{out}/decoding/src/Lib.antt", "w") as file:
        file.write(f"""mod Decoding where
{modules}from Prim.Native.Nat use ℕ
from Rattle.mir.specs.Internal.Sound use loaded
from RattleLanguage.Options use bind
from RattleLanguage.Syntax use Function, Static, TypeDefinition
from RattlePtx.Statement use decode, definition_in, static_in
use RattlePtxFiles as Given'
from std.List use List, map
from std.Option use Option

pub mir : List (ℕ × Option Function)
{unfolding}
mir = map (λ (one : ℕ × List ℕ). (one.0, decode one.1)) Given'.functions

pub types : List (ℕ × Option TypeDefinition)
{unfolding}
types = map (λ (one : ℕ × List ℕ). (one.0, bind (loaded Shapes.declaration Grammar.declaration one.1) definition_in)) Given'.types

pub statics : List (ℕ × Option Static)
{unfolding}
statics = map (λ (one : ℕ × List ℕ). (one.0, bind (loaded Shapes.declaration Grammar.declaration one.1) static_in)) Given'.types
""")
    texts = {}
    for name in ("mir", "types", "statics"):
        done = subprocess.run(["antt", "nf", f"{out}/decoding/src/Lib.antt", name], capture_output=True, text=True, env={**os.environ, "ANTT_CACHE_DIR": f"{thread}/cache"})
        assert done.returncode == 0, done.stderr[:3000]
        texts[name] = done.stdout.strip().replace("std.List.", "").replace("std.Option.", "")
    return """-- Made by check.py: the MIR that rattle-ptx was given for the kernel, as AnTT decodes it.

mod Decoded where
from Prim.Native.Nat use ℕ
from RattleLanguage.Syntax use Function, Static, TypeDefinition
from std.Bool use false, true
from std.List use List, [], ◌∷◌
from std.Option use Option, none, some

abbrev pub mir : List (ℕ × Option Function)
mir = """ + texts["mir"] + """

abbrev pub types : List (ℕ × Option TypeDefinition)
types = """ + texts["types"] + """

abbrev pub statics : List (ℕ × Option Static)
statics = """ + texts["statics"] + "\n"


def edited(text, old, new):
    assert text.count(old) == 1, (old, text.count(old))
    return text.replace(old, new)


def check(out, name, made, changed="", old="", new=""):
    folder = f"{out}/{name}"
    os.makedirs(f"{folder}/src")
    with open(f"{refined}/double/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    refinement.project(folder, "PixelThread", {**mounts, "LaunchThread": f"{out}/general", "Proof": f"{out}/kernel", "RattlePtxFiles": f"{out}/kernel/files"})
    modules, unfolding = opened(f"{refined}/double/src/Lib.antt")
    for module in FILES:
        with open(f"{here}/{module}.antt") as file:
            text = file.read()
        if module == changed:
            text = edited(text, old, new)
        # `unfolding decoding` stands for all that opens a file of MIR.
        with open(f"{folder}/src/{module}.antt", "w") as file:
            file.write(text.replace("use decoding\n", modules).replace("unfolding decoding", unfolding))
    for module, text in made.items():
        with open(f"{folder}/src/{module}.antt", "w") as file:
            file.write(text)
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("mod PixelThread where\n\n" + "".join(f"pub mod {module}\n" for module in [*made, *FILES]))
    return refinement.antt(f"{folder}/src", f"{thread}/cache")


def main():
    global refined, thread
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    refined, statics, thread, out = (os.path.abspath(path) for path in sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    general(out)
    mir = refinement.Mir(f"{statics}/lent/one_call.mir")
    its_proof(out, mir)
    made = {"Bits": bits(mir), "Given": given(mir), "Decoded": decoded(out)}
    code, report = check(out, "right", made)
    fine = refinement.accepted(code, report, "PixelThread")
    print("  a thread of the ray tracer's kernel starts as `Starting` asks and stores a color that the contract allows, and a launch leaves the picture: " + ("ok" if fine else f"WRONG\n{report[:6000]}"))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (what, _, _, _, about), (code, report) in zip(WRONG, pool.map(lambda k: check(out, f"wrong_{k}", made, *WRONG[k][1:4]), range(len(WRONG)))):
            right = code == 1 and about in report and ": Scope: " not in report
            fine = fine and right
            print(f"  refused, {what}: " + ("ok" if right else f"WRONG\n{report[:3000]}"))
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
