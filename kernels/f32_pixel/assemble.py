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
    /// The surface of each thing, made once for a scene.
    pub fn each(things: &[Thing]) -> Vec<Surfaces>
        ensures { AreDepicted things.now result }
    {
        let mut surfaces = Vec::new();
        for number in 0..things.len() {
            surfaces.push(Surfaces::of(things[number]));
        }
        surfaces
    }

    /// One for a path that meets nothing.
    pub fn none() -> Surfaces
        ensures { (i : ℕ) → HasColor (surface result i) }
    {
        let zero = Floats::all(0.0);
        let black = color(Color {
            red: 0,
            green: 0,
            blue: 0,
        });
        Surfaces {
            bounds: Boxes::empty(),
            round: zero,
            gloss: zero,
            color: black,
            glow: black,
        }
    }

    /// The surface of a thing, or that of none.
    pub fn at<'a>(surfaces: &'a [Surfaces], none: &'a Surfaces, number: usize) -> &'a Surfaces
        requires { (i : ℕ) → HasColor (surface none.now i) }
        ensures {
            (things : _)
            → AreDepicted things surfaces.now
            → (i : ℕ) → IsSurface things number (surface result.now i)
        }
    {
        if number < surfaces.len() { &surfaces[number] } else { none }
    }
"""
OF_ANY = """-- ---- One for each thing

pub has : {A : Type 0} (list : List A) (n : ℕ)
    → n Nat.< length list
    → (a : A) × (get_elem? list n ≡ some a)
has [] _ small = absurd grind_qf
has (a ∷ _) Nat.zero _ = (a, refl)
has (_ ∷ rest) (Nat.suc n) small = has rest n grind_qf

pub surfaces-impl-Surfaces-each-loop-number-init {𝓁} :
    needs.surfaces-impl-Surfaces-each-loop-number-init-goal {𝓁}
surfaces-impl-Surfaces-each-loop-number-init known =
    rw known.new-surfaces.ensures.value
      record { same = refl; each = λ n thing it small there. absurd grind_qf }

pub surfaces-impl-Surfaces-each-loop-number-preserved {𝓁} :
    needs.surfaces-impl-Surfaces-each-loop-number-preserved-goal {𝓁}
surfaces-impl-Surfaces-each-loop-number-preserved known =
    let n = known.loop-number.number in
    let before = known.loop-number.invariant in
    let next : (n Nat.+ 1) Nat.% address_space known.target ≡ Nat.suc n = grind_qf in
    rw (next, known.push.ensures.value) record {
      same = grind (lengths, before.same);
      each = λ m thing it there made.
          let cases : (m Nat.< n) ⊎ ((m ≡ n) ⊎ (n Nat.< m)) = omega in
          elim cases [
            | inl early ↦ before.each m thing it there (rw (at_front _ _ m (omega before.same)) at made)
            | inr (inl same) ↦
                let is : thing ≡ known.element-things.value = grind_qf in
                let place : m ≡ length known.loop-number.surfaces = grind_qf (before.same) in
                let last = at_back known.loop-number.surfaces [ known.of.result ] m 0 omega in
                let is_new : it ≡ known.of.result = some-injective _ _ (sym made ∙ last) in
                rw (is, is_new) known.of.ensures.value
            | inr (inr late) ↦ absurd (grind (lengths, before.same, get_elem?-eq-none))
          ];
    }

pub surfaces-impl-Surfaces-each-returns {𝓁} : needs.surfaces-impl-Surfaces-each-returns-goal {𝓁}
surfaces-impl-Surfaces-each-returns known =
    let all : known.loop-number.number ≡ length known.args.things.now = grind_qf in
    subst (λ n. AreDepictedTo n known.args.things.now known.loop-number.surfaces) all
      known.loop-number.invariant

pub surfaces-impl-Surfaces-none-returns {𝓁} : needs.surfaces-impl-Surfaces-none-returns-goal {𝓁}
surfaces-impl-Surfaces-none-returns known i =
    let black : Color = record { red = 0; green = 0; blue = 0 } in
    (black, known.color-black.ensures.value i)

pub surfaces-impl-Surfaces-at-returns {𝓁} : needs.surfaces-impl-Surfaces-at-returns-goal {𝓁}
surfaces-impl-Surfaces-at-returns known things table i = elim known.if-number-len.branch [
  | inl way ↦
      let small : known.args.number Nat.< length things =
        grind_qf (table.same, known.len.ensures.value, way.if-number-len.is) in
      let (thing, found) = has things known.args.number small in
      let depicts = table.each _ thing _ found way.element-surfaces.is i in
      rw way.value-is
        ((thing.color, depicts.tint), λ other same. subst (Depicts _) cc depicts)
  | inr way ↦
      let past : length things Nat.≤ known.args.number =
        grind_qf (table.same, known.len.ensures.value, way.if-number-len.is) in
      rw way.value-is
        (known.requires i, λ _ found. absurd (grind (past, found, get_elem?-eq-none)))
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
           ("ghost { from Rattle.fast.specs.Refines use ◌≈◌ };", "ghost { from Rattle.fast.specs.Refines use ◌≈◌ };\nghost { from Rattle.fast.specs.Tables use AreDepicted, HasColor };"),
           ("use optics::{Shape, Thing};", "use optics::{Color, Shape, Thing};"),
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
           ("from Rattle.fast.specs.Surfaces use Depicts\n", "from Rattle.fast.specs.Surfaces use Depicts\nfrom Rattle.fast.specs.Tables use AreDepictedTo\n"),
           ("from Rattle.core.specs.Lemmas.Auto use auto\n", "from Rattle.core.specs.Lemmas.Auto use auto\nfrom Rattle.core.specs.Lemmas.Unsafe.Elements use at_back, at_front\nfrom RattleLanguage.Target use address_space\n"),
           ("    get_elem?-eq-get_or, get_elem?-eq-none, get_or-append, get_or-append_right, length\n", "    get_elem?, get_elem?-eq-get_or, get_elem?-eq-none, get_or-append, get_or-append_right, length, lengths\n"),
           ("from std.Option use Option, none, some\n", "from std.Option use Option, none, some, some-injective\n"),
           ("from std.Path use subst, subst₂, sym, ◌∙◌, ◌≡◌\n", "from std.Path use refl, subst, subst₂, sym, ◌∙◌, ◌≡◌\n"),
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
