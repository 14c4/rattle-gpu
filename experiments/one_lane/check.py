#!/usr/bin/env python3
"""Asks whether the proofs of upstream's `fast` about rays and shapes hold for one lane in place of eight. For M7.

usage: check.py [WORK_DIR] [--broken]        (default: out/one_lane)

Writes a crate `lanes` with one value in place of a vector of eight, under upstream's own contracts, and the part of `fast` that says
where a ray meets a ball or a block, and where it lands. Then Rattle checks the proofs. The text of both comes from upstream's
source at RATTLE_SRC, and this script says what it cuts or changes. It fails if upstream's text isn't what it expects.
With --broken it then breaks the code in eight ways, one at a time, and each has to be refused.
Needs scripts/setup.sh's environment. Takes about a minute, and about a minute more with --broken.
"""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(root, "scripts"))
from prove import antt_files, home, template, without

source = os.environ.get("RATTLE_SRC", os.path.expanduser("~/rattle-gpu-env/rattle/rattle")) + "/examples/ray_tracer"
BELOW = {"optics": [], "lemmas": ["optics"], "lanes": [], "fast": ["optics", "lemmas", "lanes"]}
HEAD = "from RattleGenerated.Prelude use ThisTarget\nmod {} ⦃this_target : ThisTarget⦄ where\n"
TACTIC = "pub from Rattle.core.specs.Lemmas.Auto use auto as default_tactic\n"


class Text:
    """A file of upstream's, to be cut and changed."""

    def __init__(self, path):
        self.text = open(f"{source}/{path}").read()

    def swap(self, old, new):
        assert self.text.count(old) == 1, f"{self.text.count(old)} times in upstream's source: {old}"
        self.text = self.text.replace(old, new)

    def cut(self, start, end=None):
        """From the first `start` up to the next `end`, or to the end of the file."""
        at = self.text.index(start)
        rest = "" if end is None else self.text[self.text.index(end, at):]
        self.text = self.text[:at] + rest if rest else self.text[:at].rstrip() + "\n"

    def cut_functions(self, *names):
        for name in names:
            found = re.search(r"\n(    ///[^\n]*\n)*    #\[inline\(always\)\]\n    (pub(\(crate\))? )?fn " + name + r"\b.*?\n    \}\n", self.text, re.S)
            assert found, name
            self.text = self.text[:found.start()] + self.text[found.end():]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as file:
        file.write(text)


def make_lanes(to):
    """The bodies change. A contract stays as it is, or its function goes, if it tells lanes apart."""
    floats = Text("lanes/src/floats.rt")
    floats.cut_functions("from_array", "load", "set", "least", "most", "rotate", "interleave")
    for old, new in [
        ("use core::simd::StdFloat;\nuse core::simd::prelude::*;\n", "use core::num::MaybeNan;\n"),
        ("pub(crate) f32x8", "pub(crate) MaybeNan<f32>"),
        ("λ list. floats_of list", "λ x. λ _. x"),
        ("f32x8::splat(x)", "MaybeNan::<f32>::new(x)"),
        ("self.0.as_array()[lane]", "f32::from_bits(self.0.to_bits())"),
        ("Floats(flags.mask.select(on_true.0, on_false.0))", "if flags.0 { on_true } else { on_false }"),
        ("Flags {\n            mask: self.0.simd_lt(other.0),\n        }", "Flags(self.0 < other.0)"),
        ("Lanes, Loads, floats_of, fold, fused, put, select, woven, zip", "Lanes, fused, select, zip"),
    ]:
        floats.swap(old, new)
    flags = Text("lanes/src/flags.rt")
    flags.cut_functions("lanes")
    for old, new in [
        ("use crate::Set;\n", ""),
        ("use core::simd::prelude::*;\n", ""),
        ("ghost { from Rattle.core.specs.Numbers.Simd use bools };\n", ""),
        ("Any, Lanes, flags_of", "Any, Lanes"),
        ("ghost { from native.Bool use ltb };\n", ""),
        ("Flags {\n    pub(crate) mask: mask32x8,\n    ghost has_eight: { length (bools mask) ≡ 8 },\n}", "Flags(pub(crate) bool);"),
        ("λ mask. flags_of (bools mask)", "λ flag. λ _. flag"),
        ("Flags {\n            mask: mask32x8::splat(flag),\n        }", "Flags(flag)"),
        ("self.mask.any()", "self.0"),
        ("Flags { mask: !self.mask }", "Flags(!self.0)"),
        ("Flags {\n            mask: self.mask & other.mask,\n        }", "Flags(self.0 & other.0)"),
    ]:
        flags.swap(old, new)
    indices = Text("lanes/src/indices.rt")
    indices.cut_functions("from_array", "set", "gather")
    indices.cut("\n/// Three of these")
    for old, new in [
        ("use crate::{Flags, Floats};", "use crate::Flags;"),
        ("use core::simd::prelude::*;\n", ""),
        ("Gathers, Lanes, Weaves, lanes_of, put, select", "Lanes, select"),
        ("Indices {\n    low: u32x8,\n    high: u32x8,\n}\n\nconst WORD: usize = 1 << 32;", "Indices(usize);"),
        ("λ low high. λ i. lanes_of 0 low i + lanes_of 0 high i * 2 ^ 32", "λ index. λ _. index"),
        ("let (low, high) = ((index % WORD) as u32, (index / WORD) as u32);\n        Indices {\n            low: Simd::splat(low),\n"
         "            high: Simd::splat(high),\n        }", "Indices(index)"),
        ("self.low.as_array()[lane] as usize + self.high.as_array()[lane] as usize * WORD", "self.0"),
        ("let low = flags.mask.select(on_true.low, on_false.low);\n        Indices {\n            low,\n"
         "            high: flags.mask.select(on_true.high, on_false.high),\n        }", "if flags.0 { on_true } else { on_false }"),
    ]:
        indices.swap(old, new)
    vectors = Text("lanes/src/vectors.rt")
    vectors.cut_functions("least", "most")
    vectors.swap("axes, dot, fold, fused", "axes, dot, fused")
    for name, file in [("floats", floats), ("flags", flags), ("indices", indices), ("vectors", vectors)]:
        write(f"{to}/src/{name}.rt", file.text)
    write(f"{to}/src/lib.rt", "#![total]\n\nmod flags;\nmod floats;\nmod indices;\nmod vectors;\n\npub use flags::Flags;\npub use floats::Floats;\n"
                              "pub use indices::Indices;\npub use vectors::Vectors;\n")
    write(f"{to}/specs/Lib.antt", "pub mod Lanes\n")
    write(f"{to}/specs/Lanes.antt", Text("lanes/specs/Lanes.antt").text)
    write(f"{to}/proofs/Lib.antt", HEAD.format("proofs") + TACTIC)


def make_fast(to):
    """What isn't about shapes goes: the tree, the beam, tables, packets and paths."""
    whole = ["src/balls.rt", "src/blocks.rt", "src/boxes.rt", "src/numbers.rt", "src/rays.rt", "src/spans.rt", "specs/Refines.antt", "specs/Shapes.antt",
             "specs/Balls.antt", "specs/Slabs.antt", "proofs/Steps.antt", "proofs/Exact.antt", "proofs/Constants.antt", "proofs/Extremes.antt",
             *(f"proofs/Geometry/{name}.antt" for name in ("Units", "Rays", "Boxes", "Planes", "Slabs", "Faces", "Chords", "Balls"))]
    files = {name: Text(f"fast/{name}") for name in whole + ["src/surfaces.rt", "specs/Surfaces.antt", "specs/Beams.antt", "specs/Walks.antt",
                                                             "proofs/Edges.antt", "proofs/Geometry.antt", "proofs/Geometry/Spans.antt",
                                                             "proofs/Light/Surfaces.antt"]}
    it = files["src/surfaces.rt"]
    it.cut("/// Each thing's surface, packed", "impl<level l> Surfaces")
    it.cut("impl<level l> Table", "/// `gloss / 255`")
    it.cut("\nfn pack(")
    it.swap("AreSurfaces, Depicts, HasRows, IsTableOf, LandOn, Packs, Unpacks, surface", "Depicts, LandOn, surface")
    it.swap("{Flags, Floats, Indices, Vectors}", "{Flags, Floats, Vectors}")
    it = files["specs/Surfaces.antt"]
    it.cut("-- ---- Rows")
    it.swap(", surfaces-Table as Table", "")
    it = files["specs/Beams.antt"]
    it.cut("-- ---- Edges", "abbrev pub IsBehind")
    it.cut("pub record Leads")
    it.swap("from Rattle.fast.types use beam-Beam, beam-Edge\n", "")
    it.swap("from Rattle.lanes.specs.Sets use Set\n", "")
    it.swap("abbrev pub Beam : Type 0\nBeam = beam-Beam\n\n", "")
    it = files["specs/Walks.antt"]
    it.cut("-- It is in one of a part's eight lanes.")
    it.cut("from Rattle.fast.specs.Balls use", "abbrev pub IsSpread")
    it.swap("abbrev pub IsSpread", "from Rattle.fast.specs.Refines use Rays, course\nfrom Rattle.fast.specs.Shapes use Meeting\n"
            "from Rattle.fast.types use Any, First, rays-Wanted as Wanted\nfrom Rattle.lanes.specs.Lanes use nought\nfrom std.Bool use Bool, cond, false, true\n"
            "from std.Path use ◌≡◌\n\nabbrev pub IsSpread")
    files["proofs/Edges.antt"].cut("  mod _ (side : Side) (f : Floats)")
    files["proofs/Edges.antt"].swap("IsBehind, IsBeside, Side", "IsBehind, Side")
    files["proofs/Geometry.antt"].swap("pub mod Fused\n", "")  # about the assembly
    files["proofs/Geometry/Spans.antt"].swap("from Rattle.fast.specs.Bands use first\n", "")  # which it doesn't use
    files["proofs/Light/Surfaces.antt"].cut("-- ---- Rows")
    files["proofs/Light/Surfaces.antt"].swap("use AreRows, Depicts, IsFilled, parts", "use Depicts")
    for name, file in files.items():
        write(f"{to}/{name}", file.text)
    write(f"{to}/src/lib.rt", "#![total]\n\nmod balls;\nmod blocks;\nmod boxes;\nmod numbers;\nmod rays;\nmod spans;\nmod surfaces;\n\n"
                              "/// The slack that this renderer takes.\nconst EPSILON: f32 = 3e-5;\n")
    write(f"{to}/specs/Lib.antt", "".join(f"pub mod {name}\n" for name in ("Refines", "Shapes", "Balls", "Slabs", "Beams", "Surfaces", "Walks")))
    write(f"{to}/proofs/Light.antt", HEAD.format("Light") + "pub mod Surfaces\n")
    write(f"{to}/proofs/Lib.antt", HEAD.format("proofs") + "mod Steps\nmod Exact\npub mod Constants\nmod Extremes\nmod Edges\npub mod Geometry\npub mod Light\n" + TACTIC)
    print(f"  fast: {len(whole)} files as upstream has them, and {len(files) - len(whole)} cut")


def check(work, name):
    """prove.py's steps for a library. Gives the first that fails and what it said, or None."""
    crate, stem, root_file = f"{work}/{name}", f"{work}/out/{name}", f"{work}/{name}/src/lib.rt"
    os.makedirs(f"{work}/out", exist_ok=True)
    out = f"{work}/out"
    uses = [w for d in BELOW[name] for w in ("--interface", f"{out}/{d}.rti")]
    layouts = [w for d in BELOW[name] for w in ("--codegen-interface", f"{out}/{d}.rtc")]
    promises = [w for d in BELOW[name] for w in ("--contracts", f"{out}/{d}.contracts")]
    bodies = template("bodies", name, stem)[:-1]
    shared = without(template("theorem", name, stem)[:-3], ("--output",))
    plain = without(bodies, ("--export-output", "--output"))
    steps = [
        ("bodies", [*bodies, *uses, *layouts, root_file]),
        ("interface", [*plain, "--output", f"{stem}.rti", "--codegen-output", f"{stem}.rtc", *uses, *layouts, root_file]),
        ("contracts", [*shared, "--output", f"{stem}.contracts", *uses, *promises, *antt_files("--antt", crate, "specs"), "--untracked", root_file]),
        ("theorem", [*shared, "--output", f"{stem}.untyped", *uses, *promises, "--contracts", f"{stem}.contracts",
                     *antt_files("--antt", crate, "proofs"), "--untracked", root_file]),
        ("typing", [*without(shared, ("--interface",)), "--output", f"{stem}.theorem", *promises, f"{stem}.untyped"]),
    ]
    for step, words in steps:
        done = subprocess.run([f"{home}/bin/rattle", step, *words], cwd=f"{home}/toolchain/root", capture_output=True, text=True)
        if done.returncode:
            return step, done.stdout + done.stderr
    return None


BROKEN = [
    ("a sign in the test of a ball", "fast/src/balls.rt", "let back = -middle;", "let back = middle;"),
    ("a ball's smallest chord is 0", "fast/src/balls.rt", "0.3 * EPSILON", "0.0 * EPSILON"),
    ("a sign in the test of a block", "fast/src/blocks.rt", "(low - from) * inverse", "(low + from) * inverse"),
    ("boxes too large", "fast/src/boxes.rt", "EPSILON / 2.0", "EPSILON / 1.5"),
    ("a direction can be 0", "fast/src/rays.rt", "2.0 * f32::EPSILON", "0.0 * f32::EPSILON"),
    ("the gloss is rounded down", "fast/src/surfaces.rt", "+ 127) / 255", "+ 0) / 255"),
    ("<= in place of <", "lanes/src/floats.rt", "self.0 < other.0", "self.0 <= other.0"),
    ("mul_add rounds twice", "lanes/src/floats.rt", "self.0.mul_add(factor.0, term.0)", "self.0 * factor.0 + term.0"),
]


def refused(work, number, broken=BROKEN):
    """Checks a broken version, in a folder that has links to what it doesn't change, and removes the folder."""
    what, path, old, new = broken[number]
    folder = f"{work}/broken/{number}"
    changed = path.split("/")[0]
    again = [name for name in BELOW if name == changed or changed in BELOW[name]]
    for name in BELOW:
        shutil.copytree(f"{work}/{name}", f"{folder}/{name}")
    os.makedirs(f"{folder}/out")
    for file in os.listdir(f"{work}/out"):
        if file.split(".")[0] not in again:
            os.symlink(f"{work}/out/{file}", f"{folder}/out/{file}")
    text = open(f"{folder}/{path}").read()
    assert text.count(old) == 1, old
    write(f"{folder}/{path}", text.replace(old, new))
    try:
        for name in again:
            failed = check(folder, name)
            if failed:
                return f"  {what}: refused, at {name}'s {failed[0]}", failed[0] == "theorem"
        return f"  {what}: ACCEPTED", False
    finally:
        shutil.rmtree(folder)


def main():
    options = [word for word in sys.argv[1:] if word.startswith("--")]
    places = [word for word in sys.argv[1:] if not word.startswith("--")]
    if len(places) > 1 or set(options) - {"--broken"}:
        sys.exit(__doc__)
    work = os.path.abspath(places[0] if places else f"{root}/out/one_lane")
    os.environ.setdefault("THREADS", "4")
    for name in [*BELOW, "out", "broken"]:
        shutil.rmtree(f"{work}/{name}", ignore_errors=True)
    for name in ("optics", "lemmas"):
        shutil.copytree(f"{source}/{name}", f"{work}/{name}")  # copies what upstream's links lead to
    make_lanes(f"{work}/lanes")
    make_fast(f"{work}/fast")
    for name in BELOW:
        failed = check(work, name)
        if failed:
            sys.exit(f"  {name}: {failed[0]} FAILED\n{failed[1]}")
        print(f"  {name}: proved", flush=True)
    if "--broken" in options:
        with ThreadPoolExecutor(4) as pool:
            answers = list(pool.map(lambda number: refused(work, number), range(len(BROKEN))))
        print("\n".join(line for line, _ in answers))
        if not all(good for _, good in answers):
            sys.exit("a broken version wasn't refused by its theorem")


if __name__ == "__main__":
    main()
