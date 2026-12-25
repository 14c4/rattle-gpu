#!/usr/bin/env python3
"""UNFINISHED, see NOTES.md. Puts the crates of the `f32` pixel kernel with a tree together: those of kernels/f32_pixel, and what this folder changes and adds.

usage: assemble.py OUT_DIR

Writes OUT_DIR/{optics,lemmas,lanes,single}. It fails if a text that it changes isn't what it expects.
"""
import os
import re
import shutil
import sys

here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path.insert(0, f"{root}/kernels/f32_pixel")
import assemble as loop  # noqa: E402

ONES = {
    "floats": ("\n    /// Copies one lane to all.", """
    /// The number that every lane has.
    #[inline(always)]
    pub fn one(&self) -> f32
        ensures { self.now ≡ λ _. canonicalize result }
    {
        f32::from_bits(self.0.to_bits())
    }
"""),
    "flags": ("\n    #[inline(always)]\n    pub fn any(", """
    /// The flag that every lane has.
    #[inline(always)]
    pub fn one(self) -> bool
        ensures { self ≡ λ _. result }
    {
        self.0
    }
"""),
}


# Lemmas of kernels/f32_pixel/proofs/Cast.antt that this folder's proofs use too.
CITED = ["either", "listed", "Clears-sooner", "no_later", "if_first-either", "as_wanted", "kind_of", "nowhere"]


def change(path, *swaps):
    with open(path) as file:
        text = file.read()
    for old, new, *count in swaps:
        assert text.count(old) == (count[0] if count else 1), f"{path}: {old}"
        text = text.replace(old, new)
    with open(path, "w") as file:
        file.write(text)


def assemble(out):
    loop.assemble(out)
    for name, (before, text) in ONES.items():
        change(f"{out}/lanes/src/{name}.rt", (before, text + before))
    crate = f"{out}/single"
    for folder in ("src", "specs", "proofs"):
        for name in sorted(os.listdir(f"{here}/{folder}")):
            if name != "Invariants.antt":
                shutil.copyfile(f"{here}/{folder}/{name}", f"{crate}/{folder}/{name}")
    with open(f"{here}/proofs/Invariants.antt") as file:
        own = file.read()
    with open(f"{crate}/proofs/Invariants.antt") as file:
        text = file.read()
    uses, rest = own.split("-- ---- The invariants\n")
    place = text.index("abbrev pub ")
    with open(f"{crate}/proofs/Invariants.antt", "w") as file:
        file.write(merged(text[:place] + uses.split("-- ---- Names\n")[1]) + "\n" + text[place:] + rest)
    names = sorted(name[:-5] for name in os.listdir(f"{crate}/specs") if name != "Lib.antt")
    with open(f"{crate}/specs/Lib.antt", "w") as file:
        file.write("".join(f"pub mod {name}\n" for name in names))
    change(f"{crate}/proofs/Cast.antt", *((f"\n{name} :", f"\npub {name} :") for name in CITED),
           ("\n  ends :", "\n  pub ends :"), ("\nonly {κ} :", "\npub only {κ} :"),
           ("\nabbrev OfKind :", "\nabbrev pub OfKind :"))
    change(f"{crate}/proofs/Lib.antt", ("pub mod Cast\n", "pub mod Cast\nmod Ways\npub mod Walk\npub mod Sealed\n"))
    change(f"{crate}/src/lib.rt",
           ("place of eight, and tests every thing in place of a tree.", "place of eight. Its tree has four boxes to a node, and anything may propose it."),
           ("mod rays;\n", "mod rays;\nmod sealed;\nmod search;\n"), ("mod surfaces;\n", "mod surfaces;\nmod tree;\n"),
           ("mod cast;", "pub mod cast;"), ("mod boxes;", "pub mod boxes;"),
           ("use crate::surfaces::Surfaces;\n", "use crate::surfaces::Surfaces;\n\npub use crate::sealed::{Place, Proposal};\npub use crate::tree::{BALL, BLOCK, Branch, NODE, NOTHING, Tree, WIDTH};\n"),
           ("ghost { from Rattle.single.specs.Surfaces use surface };\n", "ghost { from Rattle.single.specs.Surfaces use surface };\nghost { from Rattle.single.specs.Trees use IsTree };\n"),
           ("    pub none: Surfaces,\n", "    pub none: Surfaces,\n    pub tree: Tree,\n"), ("    ghost depicts:", "    ghost leads: { IsTree scene.things tree },\n    ghost depicts:"),
           ("pub fn new(scene: Scene) -> World<l>", "pub fn new(scene: Scene, propose: Proposal) -> World<l>"),
           ("        let surfaces = Surfaces::each(&scene.things);\n", "        let surfaces = Surfaces::each(&scene.things);\n        let tree = Tree::sealed(propose, &solids);\n"),
           ("            none: Surfaces::none(),\n", "            none: Surfaces::none(),\n            tree,\n"), ("        &world.solids,\n", "        &world.tree,\n        &world.solids,\n"))
    change(f"{crate}/src/pixel.rt",
           ("use crate::cast::{Solid, cast};", "use crate::cast::Solid;"), ("use crate::rays::{Rays, Wanted};\n", "use crate::rays::{Rays, Wanted};\nuse crate::search::search;\n"),
           ("use crate::surfaces::Surfaces;\n", "use crate::surfaces::Surfaces;\nuse crate::tree::{Stack, Tree, stack};\n"),
           ("ghost { from Rattle.single.specs.Surfaces use surface };\n", "ghost { from Rattle.single.specs.Surfaces use surface };\nghost { from Rattle.single.specs.Trees use IsTree };\n"),
           ("    pub solids: &'a [Solid],\n", "    pub tree: &'a Tree,\n    pub solids: &'a [Solid],\n"), ("        solids: &'a [Solid],\n", "        tree: &'a Tree,\n        solids: &'a [Solid],\n"),
           ("            solids,\n", "            tree,\n            solids,\n"),
           ("× AreDepicted scene.now.things surfaces.now", "× IsTree scene.now.things tree.now × AreDepicted scene.now.things surfaces.now"),
           ("        for throw in 0..THROWS {\n            total = self.path(throw) + total;", "        let mut stack = stack();\n        for throw in 0..THROWS {\n            total = self.path(throw, &mut stack) + total;"),
           ("fn path(&self, throw: u32) -> Vectors", "fn path(&self, throw: u32, stack: &mut Stack) -> Vectors"),
           ("cast(self.solids, &mut rays, Wanted::First);", "search(self.tree, self.solids, &mut rays, Wanted::First, stack);"),
           ("cast(self.solids, &mut sun, Wanted::Any);", "search(self.tree, self.solids, &mut sun, Wanted::Any, stack);"))
    change(f"{crate}/specs/Pixels.antt", ("from Rattle.single.specs.Surfaces use surface\n", "from Rattle.single.specs.Surfaces use surface\nfrom Rattle.single.specs.Trees use IsTree\n"),
           ("  pub surfaces : AreDepicted", "  pub tree : IsTree it.scene.now.things it.tree.now\n  pub surfaces : AreDepicted"))
    change(f"{crate}/proofs/Pixel.antt", ("surfaces = known.requires.2;", "tree = known.requires.2;\n        surfaces = known.requires.3;"), ("none = known.requires.3;", "none = known.requires.4;"),
           ("known.borrow-cast.new", "known.borrow-search.new", 3), ("known.cast.ensures.value it.scene.things ready.solids", "known.search.ensures.value it.scene.things ready.solids ready.tree", 2),
           ("known.borrow-cast-2.new", "known.borrow-search-3.new", 2), ("known.cast-2.ensures.value it.scene.things ready.solids", "known.search-2.ensures.value it.scene.things ready.solids ready.tree", 1))


def merged(uses):
    """Two lines that take names from one module are one."""
    found, others = {}, []
    for whole in re.findall(r"^(?:.+\n(?:    .+\n)*|\n)", uses, re.M):
        name = re.match(r"from (\S+) use\s+((?:.|\n)*)", whole)
        if name:
            found.setdefault(name[1], []).extend(word.strip() for word in name[2].split(","))
        elif whole.strip():
            others.append(whole)
    return "".join(others) + "\n" + "".join(f"from {name} use {', '.join(dict.fromkeys(words))}\n" for name, words in found.items())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    target = os.path.abspath(sys.argv[1])
    for name in ("optics", "lemmas", "lanes", "single"):
        shutil.rmtree(f"{target}/{name}", ignore_errors=True)
    assemble(target)
