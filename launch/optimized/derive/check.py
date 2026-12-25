#!/usr/bin/env python3
"""Checks launch/optimized/derive: that what tools/mir_optimize wrote for `walk` of kernels/calls is `AreDerived`, in upstream's sense, and so has what a launch's proof asks for.

usage: check.py REFINEMENT_DIR CALLS.mir OUT_DIR        (out/refinement and out/proved/calls/calls.mir, which scripts/check.sh leaves; under a minute)

  - build/mir-optimize gives the same three functions from the whole verdict and from only what the programs for all answers share: no `main`, and no static
  - AnTT accepts, with no axioms and from an empty cache, that the two checkers are right, and what they say of the bytes that the optimizer wrote
  - the checkers refuse the output with any one byte changed, and its steps told wrongly (Refusals.antt)
  - checkers with one test left out are refused, each where the proof needs that test

Needs scripts/setup.sh's environment and tools/mir_optimize/build.py. It isn't part of scripts/check.sh.
"""
import concurrent.futures
import importlib.util
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
sys.path.insert(0, here)
import cut
import record

spec = importlib.util.spec_from_file_location("optimized_check", f"{root}/launch/optimized/check.py")
optimized = importlib.util.module_from_spec(spec)
spec.loader.exec_module(optimized)
refinement = optimized.refinement

FUNCTIONS, TYPES, KERNEL = ["calls::walk", "calls::begin", "calls::step"], ["calls::Place"], "calls::walk"
MODULES = ["Tables", "Forms", "Heads", "Copier", "Copied", "Views", "Propagator", "Learning", "Propagates", "Stories", "Derives", "Walked", "Refusals"]
# What is left out, the file, the text and what takes its place, and what an error has to be about.
WRONG = [
    ("an assignment may go though something reads its local", "Copier", "if_so (it.is_dead x && is_pure (context_of it) e) (onward old new)", "if_so (is_pure (context_of it) e) (onward old new)", "in `dropped_so`"),
    ("a copy may have another constant", "Copier", "eqb bits bits' && it.are_same_types s t", "it.are_same_types s t", "in `right_operands`"),
    ("an inlined function may use the caller's locals", "Copier", "is_free it.bound first && have_room", "have_room", "in `inlined_so`"),
    ("an inlined function's locals may have other types", "Copier", "is_free it.bound first && have_room host_type offer.are_same_types (local_types offer.f) first", "is_free it.bound first", "in `inlined_so`"),
    ("an `exit` may leave more than the blocks that were copied", "Copier", "if_so (eqb levels found.0 && ltb levels depth)", "if_so (eqb levels found.0)", "in `first_so`"),
    ("two locals may get one name", "Views", "cond (eqb x x' && same s t) (some y) none", "cond (same s t) (some y) none", "in `renamed_so`"),
    ("a fact holds for ever", "Propagator", "operand_stands (copy y) = leb (changed_at y) time", "operand_stands (copy y) = true", "in `operand_stood`"),
    ("a field may come from another place in the struct", "Propagator", "eqb variant variant' && eqb index index' && is_same compare_operands b c", "eqb variant variant' && is_same compare_operands b c", "in `simpler_so`"),
    ("a new local may be one of the old ones", "Propagator", "eqb x moved.0 && leb count y && is_simplified", "eqb x moved.0 && is_simplified", "in `fresh_so`"),
    ("what held before a block holds after it, whatever the block did", "Propagator", "goes_on (forgetting_all (assigned_in found.0 []) known) found.1", "goes_on known found.1", "in `first_so`"),
    ("what held before a loop holds in each round", "Propagator", "bind (whole (forgetting_all (assigned_in found.0 []) known) body found.0)", "bind (whole known body found.0)", "in `first_so`"),
    ("a pointer to a struct is one to any type", "Propagator", "&& is_aligned new && is_same_value (type_of_place context new) (concrete context ty)", "&& is_aligned new", "in `base_so`"),
    ("nothing asks whether the locals have layouts", "Stories", "can_start (in_terms terms) header && can_start (in_terms new_terms) new", "can_start (in_terms new_terms) new", "in `told_so`"),
    ("a function that is done stands for the source's own", "Stories", "(with_one closed story.id new) rest", "(with_one closed story.id old) rest", "in `all_derived`"),
    ("the optimizer's output is another program's", "Walked", "kernel = decode_function Given.optimized", "kernel = decode_function Given.functions", "in `accepted`"),
    ("an axiom", "Walked", "pub optimized_example : IsProved (with_these (question 40) (around kernel)) 21 (Allowed 40 21)\noptimized_example = optimized_is_proved 40 21 right fine byte",
     "axiom pub optimized_example : IsProved (with_these (question 40) (around kernel)) 21 (Allowed 40 21)", "AxiomNotAccepted: this check does not accept the axiom `Derive.Walked.optimized_example`"),
]


def lay_out_joined(refined, out):
    """launch/thread and launch/optimized as libraries, which these files build on."""
    mounts = optimized.lay_out_thread(refined, out)
    os.makedirs(f"{out}/joined/src")
    refinement.project(f"{out}/joined", "OptimizedLaunch", mounts)
    for module, path in optimized.FILES.items():
        shutil.copyfile(path, f"{out}/joined/src/{module}.antt")
    with open(f"{out}/joined/src/Lib.antt", "w") as file:
        file.write("mod OptimizedLaunch where\n\n" + "".join(f"pub mod {module}\n" for module in optimized.FILES))
    return {**mounts, "OptimizedLaunch": f"{out}/joined"}


def check(out, mounts, given, name, changed="", old="", new="", leave_out=()):
    folder = f"{out}/{name}"
    os.makedirs(f"{folder}/src")
    refinement.project(folder, "Derive", mounts)
    with open(f"{folder}/src/Given.antt", "w") as file:
        file.write(given)
    modules = [module for module in MODULES if module not in leave_out]
    for module in modules:
        with open(f"{here}/{module}.antt") as file:
            text = file.read()
        if module == changed:
            assert text.count(old) == 1, (old, text.count(old))
            text = text.replace(old, new)
        with open(f"{folder}/src/{module}.antt", "w") as file:
            file.write(text)
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("mod Derive where\n\n" + "".join(f"pub mod {module}\n" for module in ["Given", *modules]))
    return refinement.antt(f"{folder}/src", f"{out}/cache")


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    refined, verdict, out = map(os.path.abspath, sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    all_fine = True

    def tell(what, fine, said):
        nonlocal all_fine
        all_fine = all_fine and fine
        print(f"  {what}: " + ("ok" if fine else f"WRONG\n{said[:3000]}"), flush=True)

    whole = cut.File(verdict)
    with open(f"{out}/kernel.mir", "wb") as file:
        file.write(cut.cut(whole, FUNCTIONS, TYPES))
    told = record.stories(f"{out}/kernel.mir", f"{out}/recorded", KERNEL)
    subprocess.run([os.environ.get("MIR_OPTIMIZE", f"{root}/build/mir-optimize"), verdict, f"{out}/whole.mir"], check=True)
    alone, among = cut.File(f"{out}/recorded/usual.mir"), cut.File(f"{out}/whole.mir")
    tell("without `main` and without any static, the unchanged optimizer writes the same `walk`, `begin` and `step` as from the whole verdict",
         list(alone.functions) == FUNCTIONS and all(alone.functions[name] == among.functions[name] for name in FUNCTIONS), str(list(alone.functions)))
    given = record.module(cut.File(f"{out}/kernel.mir"), alone, told)

    mounts = lay_out_joined(refined, out)
    code, report = check(out, mounts, given, "right")
    tell("the two checkers are right, and what the optimizer wrote for `walk` is `AreDerived` and `IsProved`, for every context, index and answer", refinement.accepted(code, report, "Derive"), report)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        tries = pool.map(lambda k: check(out, mounts, given, f"wrong_{k}", *WRONG[k][1:4], leave_out=("Refusals",)), range(len(WRONG)))
        for (what, *_, about), (code, report) in zip(WRONG, tries):
            tell(f"refused, {what}", code == 1 and about in report and ": Scope: " not in report and ": Parse: " not in report, report)
    print("ALL PASS" if all_fine else "FAILED")
    sys.exit(not all_fine)


if __name__ == "__main__":
    main()
