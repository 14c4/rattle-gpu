#!/usr/bin/env python3
"""Puts the `f32` pixel kernel's crates together: this folder's files, and the rest from upstream's `fast` and `plain`.

usage: assemble.py OUT_DIR

Writes OUT_DIR/{optics,lemmas,lanes,single}. `lanes` is that of experiments/one_lane. Upstream's text comes from RATTLE_SRC, and what is
changed in it is below. It fails if that text isn't what it expects.
"""
import os
import shutil
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, f"{root}/experiments/one_lane")
import check as one_lane
from check import Text, make_fast, make_lanes, source, write

ONE = """
    /// The value that every lane has.
    #[inline(always)]
    pub fn one(&self) -> usize
        ensures { self.now ≡ λ _. result }
    {
        self.0
    }
"""
AT = """
    /// The surface of a thing, or any if there is none.
    pub fn at(things: &[Thing], number: usize) -> Surfaces
        ensures { (i : ℕ) → IsSurface things.now number (surface result i) }
    {
        let black = Color {
            red: 0,
            green: 0,
            blue: 0,
        };
        let zero = Point { x: 0, y: 0, z: 0 };
        if number < things.len() {
            Surfaces::of(things[number])
        } else {
            Surfaces::of(Thing {
                shape: Shape::Block {
                    low: zero,
                    high: zero,
                },
                color: black,
                gloss: 0,
                glow: black,
            })
        }
    }
"""
OF_ANY = """pub surfaces-impl-Surfaces-at-returns {𝓁} : needs.surfaces-impl-Surfaces-at-returns-goal {𝓁}
surfaces-impl-Surfaces-at-returns known i = elim known.if-number-len.branch [
  | inl way ↦
      let depicts = way.of.ensures.value i in
      rw way.value-is
        ((way.element-things.value.color, depicts.tint), λ thing found. subst (Depicts _) cc depicts)
  | inr way ↦
      let past = get_elem?-eq-none known.args.things.now {n = known.args.number} omega in
      let black : Color = record { red = 0; green = 0; blue = 0 } in
      rw way.value-is ((black, (way.of-else-number-len.ensures.value i).tint), λ _ found. absurd cc)
]
"""


def assemble(out):
    for name in ("optics", "lemmas"):
        shutil.copytree(f"{source}/{name}", f"{out}/{name}")  # copies what upstream's links lead to
    make_lanes(f"{out}/lanes")
    path = f"{out}/lanes/src/indices.rt"
    text = open(path).read()
    end = "\n    #[inline(always)]\n    pub fn select"
    assert text.count(end) == 1
    write(path, text.replace(end, ONE + end))

    crate = f"{out}/single"
    make_fast(crate)

    def change(name, *swaps, folder="fast"):
        """A file of upstream's, with these changes. One of three parts is made everywhere."""
        # What the geometry's files already lost, they have lost here.
        file = Text(f"{folder}/{name}")
        if folder == "fast" and os.path.exists(f"{crate}/{name}"):
            file.text = open(f"{crate}/{name}").read()
        for old, new, *everywhere in swaps:
            if everywhere:
                assert old in file.text, old
                file.text = file.text.replace(old, new)
            else:
                file.swap(old, new)
        write(f"{crate}/{name}", file.text)

    change("specs/Lines.antt", folder="plain")
    change("src/paths.rt")
    change("src/camera.rt", ("packet: usize", "throw: u32", 1), ("packet < 32", "throw < 289", 1), ("packet", "throw", 1))
    change("src/surfaces.rt",
           ("ensures { Depicts (surface result 0) thing }", "ensures { (i : ℕ) → Depicts (surface result i) thing }"),
           ("ensures { result 0 ≈ threshold gloss }", "ensures { (i : ℕ) → result i ≈ threshold gloss }"),
           ("Depicts, LandOn, surface", "Depicts, IsSurface, LandOn, surface"),
           ("use optics::{Shape, Thing};", "use optics::{Color, Point, Shape, Thing};"),
           ("\n    #[inline(always)]\n    pub fn land(", AT + "\n    #[inline(always)]\n    pub fn land("))
    change("specs/Paths.antt", ("(32 Nat.* i Nat.+ it.number)", "it.number"))
    change("specs/Views.antt", ("(32 Nat.* i Nat.+ packet)", "throw"), ("packet", "throw", 1))
    change("specs/Means.antt", ("IsTotal 256 40 a x", "IsTotal 289 289 a x"), ("𝟙 / 256", "𝟙 / 289"))
    for name in ("Weights", "Tests", "Paths"):
        change(f"proofs/Light/{name}.antt")
    # `Finds` speaks of a thing by its number, and only if the ray doesn't end at once.
    change("proofs/Light/Ways.antt",
           ("from Rattle.fast.specs.Shapes use Clears\n", "from Rattle.fast.specs.Shapes use Clears\nfrom Rattle.fast.crate.proofs.Members use clear_of\n"),
           ("      linear (rw free at (finds.clears thing among s begun inside)) (reify atom)",
            "      linear (rw free at (clear_of finds (rw free (linear tt (reify atom))) thing among s begun inside))\n        (reify atom)"))
    change("proofs/Light/Stages.antt",
           ("from Rattle.fast.crate.proofs.Light.Tests use", "from Rattle.fast.crate.proofs.Members use clear_of\nfrom Rattle.fast.crate.proofs.Light.Tests use"),
           ("(finds.clears other among)", "(clear_of finds ((sign t finds.time.0).0 is) other among)"))
    change("proofs/Light/Camera.antt", ("32 Nat.* i Nat.+ known.args.packet", "known.args.throw"))
    change("proofs/Rolls.antt")
    change("proofs/Sums.antt", ("from Rattle.fast.crate.proofs.Search.Duties use goes_on\n", ""), ("n Nat.+ m Nat.≤ 256", "n Nat.+ m Nat.≤ 289"), ("d Nat.≤ 40", "d Nat.≤ 289"),
           ("whole_mono ℝ d 40 omega", "whole_mono ℝ d 289 omega"), ("up_to 256 m omega & up_to 256 n omega", "up_to 289 m omega & up_to 289 n omega"))
    change("proofs/Light/Surfaces.antt",
           ("surfaces-threshold-returns known =", "surfaces-threshold-returns known i ="), ("check_lane known.div.result 0", "check_lane known.div.result i"),
           ("surfaces-impl-Surfaces-of-returns known = record {", "surfaces-impl-Surfaces-of-returns known i = record {"),
           ("→ Fits (box (elim found [ some it ↦ it | none ↦ spare ]) 0) shape", "→ (i : ℕ) → Fits (box (elim found [ some it ↦ it | none ↦ spare ]) i) shape"),
           ("own_box (some _) _ around _ = (around 0).0", "own_box (some _) _ around _ i = (around i).0"),
           ("own_box none _ empty fits = absurd", "own_box none _ empty fits _ = absurd"),
           ("known.around.ensures.value fits);", "known.around.ensures.value fits i);"),
           ("gloss = known.threshold.ensures.value;", "gloss = known.threshold.ensures.value i;"),
           ("tint = known.color.ensures.value 0;", "tint = known.color.ensures.value i;"),
           ("glow = known.color-2.ensures.value 0;", "glow = known.color-2.ensures.value i;"),
           ("-- ---- Landing", OF_ANY + "\n-- ---- Landing"))

    for folder, folders, names in os.walk(here):
        if "program" in folders:
            folders.remove("program")
        for name in names:
            if name.endswith((".rt", ".antt")):
                own = os.path.join(folder, name)
                write(f"{crate}/{os.path.relpath(own, here)}", open(own).read())
    for folder, _, names in os.walk(crate):
        for name in names:
            path = os.path.join(folder, name)
            text = open(path).read()
            write(path, text.replace("Rattle.fast.", "Rattle.single."))
    specs = sorted(name[:-5] for name in os.listdir(f"{crate}/specs") if name != "Lib.antt")
    write(f"{crate}/specs/Lib.antt", "".join(f"pub mod {name}\n" for name in specs))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    target = os.path.abspath(sys.argv[1])
    for name in ("optics", "lemmas", "lanes", "single"):
        shutil.rmtree(f"{target}/{name}", ignore_errors=True)
    assemble(target)
