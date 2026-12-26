#!/usr/bin/env python3
"""Checks launch/optimized/derive: that what tools/mir_optimize wrote for `walk` of kernels/calls is `AreDerived`, in upstream's sense, and so has what a launch's proof asks for.

usage: check.py REFINEMENT_DIR CALLS.mir OUT_DIR        (out/refinement and out/proved/calls/calls.mir, which scripts/check.sh leaves; under a minute)

  - build/mir-optimize gives the same three functions from the whole verdict and from only what the programs for all answers share: no `main`, and no static
  - AnTT accepts, with no axioms and from an empty cache, that the two checkers are right, and what they say of the bytes that the optimizer wrote
  - the checkers refuse the output with any one byte changed, and its steps told wrongly (Refusals.antt)
  - the same claim comes out of the general way: each function in pieces, and `AreDerived` by a lemma for any program and list of functions (WalkedInPieces.antt)
  - `walk` is derived in any program that has its functions and its type, whatever else it declares, and not in one that declares the type otherwise (InAnyProgram.antt)
  - for each rule of `switch`, known variants and constants, right steps are taken, and ones that break a premise aren't (Rules.antt)
  - checkers, and lemmas that join their answers, with one test or premise left out are refused, each where the proof needs it.
    For the rules in Rules.antt, the tests of that premise then come out otherwise

Needs scripts/setup.sh's environment and tools/mir_optimize/build.py. scripts/check.sh runs it, as `m10-derived`.
"""
import concurrent.futures
import importlib.util
import os
import re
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
MODULES = ["Tables", "Forms", "Heads", "Wider", "Copier", "Copied", "Views", "Folds", "Propagator", "Learning", "Propagates", "Rearranger", "Rearranged", "Splitter", "Splits", "Promoter", "Promoted", "Stories", "Derives", "Walked", "Refusals", "Resolves", "Pieces", "Assembled", "Shared", "WalkedInPieces", "InAnyProgram", "Rules", "MoreRules"]
# What is left out, the file, the text and what takes its place, what an error has to be about, and the tests of Rules.antt and MoreRules.antt that have to come out otherwise.
WRONG = [
    ("an assignment may go though something reads its local", "Copier", "if_so (it.is_dead x && is_pure (context_of it) e) (onward old new)", "if_so (is_pure (context_of it) e) (onward old new)", "in `dropped_so`", ["drops_an_arm_that_is_read"]),
    ("a copy may have another constant", "Copier", "eqb bits bits' && it.are_same_types s t", "it.are_same_types s t", "in `right_operands`", ["copies_with_arms_exchanged"]),
    ("an inlined function may use the caller's locals", "Copier", "is_free it.bound first && have_room", "have_room", "in `inlined_so`"),
    ("an inlined function's locals may have other types", "Copier", "is_free it.bound first && have_room host_type offer.are_same_types (local_types offer.f) first", "is_free it.bound first", "in `inlined_so`"),
    ("an `exit` may leave more than the blocks that were copied", "Copier", "if_so (eqb levels found.0 && ltb levels depth)", "if_so (eqb levels found.0)", "in `first_so`", ["copies_an_exit_from_no_block"]),
    ("two locals may get one name", "Views", "cond (eqb x x' && same s t) (some y) none", "cond (same s t) (some y) none", "in `renamed_so`"),
    ("a fact holds for ever", "Propagator", "operand_stands (copy y) = leb (changed_at y) time", "operand_stands (copy y) = true", "in `operand_stood`", ["steps_another_way"]),
    ("a field may come from another place in the struct", "Propagator", "eqb variant variant' && eqb index index' && is_same compare_operands b c", "eqb variant variant' && is_same compare_operands b c", "in `simpler_so`"),
    ("a new local may be one of the old ones", "Propagator", "eqb x moved.0 && leb count y && is_simplified", "eqb x moved.0 && is_simplified", "in `fresh_so`"),
    ("what held before a block holds after it, whatever the block did", "Propagator", "goes_on (forgetting_all (assigned_in found.0 []) known) found.1", "goes_on known found.1", "in `first_so`"),
    ("what held before a loop holds in each round", "Propagator", "bind (whole (forgetting_all (assigned_in found.0 []) known) body found.0)", "bind (whole known body found.0)", "in `first_so`", ["knows_in_a_loop_what_an_arm_changes"]),
    ("a pointer to a struct is one to any type", "Propagator", "&& is_aligned new && is_same_value (type_of_place context new) (concrete context ty)", "&& is_aligned new", "in `base_so`"),
    ("nothing asks whether the locals have layouts", "Stories", "can_start (in_terms terms) header && can_start (in_terms new_terms) new", "can_start (in_terms new_terms) new", "in `told_so`"),
    ("a function that is done stands for the source's own", "Stories", "(with_one closed story.id new) rest", "(with_one closed story.id old) rest", "in `all_derived_wider`"),
    ("the optimizer's output is another program's", "Walked", "kernel = decode_function Given.optimized", "kernel = decode_function Given.functions", "in `accepted`"),
    ("nothing asks whether the locals have layouts, in pieces", "Pieces", "some (can_start (in_terms declarations terms) header))", "some true)", "in `begin_so`"),
    ("a piece may start at another version than the one before it ended at", "Pieces", "      → goes_on its closed header inlined from versions ≡ true\n      → Reached header callee from →", "      → goes_on its closed header inlined from versions ≡ true\n      → Reached header callee (0, []) →", "in `on_wider`"),
    ("a piece ends where it starts", "Pieces", "end_of _ (next ∷ rest) = end_of (point_of next) rest", "end_of from (_ ∷ rest) = end_of from rest", "in `ends_so`"),
    ("a piece may be refused", "Pieces", "      → goes_on its closed header inlined from versions ≡ true", "      → goes_on its closed header inlined from versions ≡ goes_on its closed header inlined from versions", "in `on_wider`"),
    ("the source's function needn't be the program's", "Pieces", "source ≡ some old → program.functions id ≡ some old)\n      → is_begun its", "source ≡ some old → source ≡ some old)\n      → is_begun its", "in `begun_wider`"),
    ("a function may inline one that isn't done", "Assembled", "only made ids id = cond (is_among ids id) (made id) none", "only made ids id = cond (is_among ids id) (made id) (made id)", "in `only_so`"),
    ("a function that isn't listed may have changed", "Assembled", "(instances id ≡ none) × (functions id ≡ program.functions id))\n", "(instances id ≡ none) × (functions id ≡ functions id))\n", "in `assembled`"),
    ("a listed function may be another than the optimizer's", "Assembled", "is_among changed id ≡ true → functions id ≡ made id)", "is_among changed id ≡ true → functions id ≡ functions id)", "in `assembled`"),
    ("a listed function may be missing", "Assembled", "all_made (first ∷ rest) = cond (is_made (made first)) (all_made rest) false", "all_made (first ∷ rest) = all_made rest", "in `made_at`"),
    ("an instance may take the id of one of the program's functions", "Assembled", "(program.functions id ≡ none) × (program.foreign id ≡ no_foreign_code id))\n      → IsTame", "(program.functions id ≡ program.functions id) × (program.foreign id ≡ no_foreign_code id))\n      → IsTame", "in `assembled`"),
    ("`walk`'s second piece leaves a step out", "WalkedInPieces", "late number = drop 1 (story number).versions", "late number = drop 2 (story number).versions", "in `late_on`"),
    ("`walk`'s first piece isn't followed by the rest", "WalkedInPieces", "late number = drop 1 (story number).versions", "late number = []", "in `ended`"),
    ("`begin` is told before `step` is done", "WalkedInPieces", "  before (suc zero) = [ step_id ]", "  before (suc zero) = []", "in `early_on`"),
    # The rules for `switch`, known variants and constants. With each of these, just the tests of its premise in Rules.antt have to come out the other way.
    ("an arm may be copied to one for other keys", "Copier", "same_keys keys keys' && is_whole depth old new && arms_whole olds news", "is_whole depth old new && arms_whole olds news", "in `arms_so`", ["copies_with_another_key", "copies_with_a_key_more"]),
    ("a copy may branch on another operand", "Copier", "cond (operands_match it a b && arms_whole arms arms')", "cond (arms_whole arms arms')", "in `switched_so`", ["copies_of_another_operand"]),
    ("a `switch` may go though an arm does something", "Copier", "arms_gone (arm _ old olds) = is_whole depth old skip && arms_gone olds", "arms_gone (arm _ old olds) = arms_gone olds", "in `gone_so`", ["drops_an_arm_that_returns"]),
    ("an arm for several keys knows the first", "Propagator", "in_arm_for b [ key ] = in_arm new_type_of known b key", "in_arm_for b (key ∷ _) = in_arm new_type_of known b key", "in `keys_known`", ["knows_one_of_two_keys"]),
    ("propagation may give an arm other keys", "Propagator", "if_so (same_keys keys keys')\n", "if_so true\n", "in `each_arm_so`", ["propagates_to_another_key"]),
    ("what held before a `switch` holds after it, whatever its arms did", "Propagator", "joined_in changed (some _) (some _) = some (forgetting_all changed known)", "joined_in changed (some _) (some _) = some known", "in `join`", ["keeps_what_the_first_arm_changes", "keeps_what_the_last_arm_changes"]),
    ("what the last arm assigns isn't counted", "Propagator", "assigned_of (otherwise body) others = assigned_in body others", "assigned_of (otherwise body) others = others", "in `own_of`", ["keeps_what_the_last_arm_changes", "knows_in_a_loop_what_an_arm_changes"]),
    ("a `switch` on a constant takes another's arm", "Propagator", "again known (arm_for arms bits) new", "again known (arm_for arms (suc bits)) new", "in `switched_so`", ["takes_the_arm", "takes_the_wrong_arm"]),
    ("a known variant may be another", "Propagator", "has_variant variant' ↦ eqb variant variant'", "has_variant variant' ↦ true", "in `simpler_so`", ["knows_another_variant"]),
    ("a known variant may be past what a `u32` holds", "Propagator", "is_equal ty (int u32) && ltb variant (2 ^ 32)", "is_equal ty (int u32) && true", "in `simpler_so`", ["knows_a_variant_past_u32"]),
    ("a known variant may have another type than `u32`", "Propagator", "is_equal ty (int u32) && ltb variant (2 ^ 32)", "true && ltb variant (2 ^ 32)", "in `simpler_so`", ["knows_the_variant_in_another_type"]),
    ("a shift may be by the whole width", "Folds", "worked_out it (shl _) a b = cond (ltb b it.width)", "worked_out it (shl _) a b = cond true", "in `works_so`", ["none_folds"]),
    ("a signed division is computed like an unsigned one", "Folds", "worked_out it (div strict) a b = cond (eqb it.sign 0)", "worked_out it (div strict) a b = cond true", "in `works_so`", ["none_folds"]),
    ("integers of more than 64 bits are computed too", "Folds", "cond (leb (width ty) 64) (some (scalar_of ty)) none", "cond true (some (scalar_of ty)) none", "in `scalar_so`", ["none_folds"]),
    ("signed numbers have the order of unsigned ones", "Propagator", "compared operator (rank it left) (rank it right)", "compared operator left right", "in `simpler_so`", ["all_fold", "none_folds"]),
    ("adding any constant changes nothing", "Propagator", "is_identity operator right && is_replaced a b", "true && is_replaced a b", "in `simpler_so`", ["none_folds"]),
    ("a cast keeps all bits", "Propagator", "is_constant b to (some (extended it other bits))", "is_constant b to (some bits)", "in `converted_so`", ["all_fold", "none_folds"]),
    # Programs that declare more than the file
    ("a program may declare the file's types otherwise", "Wider", "types id ≡ some definition → here.types id ≡ some definition) → depth", "types id ≡ some definition → types id ≡ some definition) → depth", "in `of_file`"),
    ("a program may allow types to nest less deep", "Wider", "→ depth ≤ here.limits.max_type_depth", "→ depth ≤ depth", "in `of_file`"),
    ("a program may be for another target", "Wider", "    → here.target ≡ x86_64 →", "    → here.target ≡ here.target →", "in `of_file`"),
    ("a term without a value in the file has none in the program", "Wider", "≡ some one → all is_some one ≡ true → instantiate here", "≡ some one → one ≡ one → instantiate here", "in `of_file`"),
    # Generic constants, sizes, steps of a pointer, instances, and upstream's last three relations. The tests are in MoreRules.antt.
    ("a place may be reached from inside another storage", "Rearranger", "(eqb m n && leads_on", "(true && leads_on", "in `leads_so`"),
    ("a branch may be on another test", "Rearranger", "same_branch (Statement.cond a _ _) (Statement.cond b _ _) = is_same compare_operands a b", "same_branch (Statement.cond a _ _) (Statement.cond b _ _) = true", "in `rebuilt`", ["rearranges_wrongly"]),
    ("a loop's round may end elsewhere than at its top", "Rearranger", "if_so (all_arrive found.0 (top_here here) && all_arrive", "if_so (true && all_arrive", "in `around_so`", ["rearranges_wrongly"]),
    ("the new body may end where the old one goes on", "Rearranger", "↦ all_arrive ends outside && all_arrive", "↦ true && all_arrive", "in `rearranged_so`", ["rearranges_wrongly"]),
    ("rearranged storage may have another type", "Rearranger", "if_so (eqb x y && is_same compare_types s t) (again (suc n)", "if_so (eqb x y && true) (again (suc n)", "in `around_so`", ["rearranges_wrongly"]),
    ("a rearranged assignment may have another value", "Rearranger", "same_plain (assign x e) (assign y f) = eqb x y && is_same compare_rvalues e f", "same_plain (assign x e) (assign y f) = eqb x y && true", "in `plain_so`", ["rearranges_wrongly"]),
    ("a part may be in one of the old locals", "Splitter", "is_slot x slot y = leb count y && ltb", "is_slot x slot y = true && ltb", "in `is_new_slot`", ["wrong_plans"]),
    ("two split locals may share a part's local", "Splitter", "↦ eqb x x' && same_slot slot slot' | none", "↦ true && same_slot slot slot' | none", "in `is_new_slot`", ["wrong_plans"]),
    ("an enum's parts need no local for the variant", "Splitter", "| none ↦ eqb (length part.fields) 1\n", "| none ↦ true\n", "in `part_so`", ["wrong_plans"]),
    ("a part may have another type than its field", "Splitter", "is_same_value (bind (new_type_of y) (concrete context)) (some own) && fields_fit", "true && fields_fit", "in `fields_so`", ["wrong_plans"]),
    ("a split local may be read though it has no value any more", "Splitter", "some temporary ↦ eqb temporary y | none ↦ false ] | none", "some temporary ↦ eqb temporary y | none ↦ eqb x y ] | none", "in `whole_so`"),
    ("a value may be put together in any way", "Splitter", "if_so (same_short s t) (without_front", "if_so true (without_front", "in `front_so`", ["splits_wrongly"]),
    ("a temporary may have another type", "Splitter", "        if_so (elim (new_type_of next) [ some ty ↦ is_equal ty part.ty | none ↦ false ])\n", "        if_so true\n", "in `gathered_so`"),
    ("a split copy to itself is done field by field", "Splitter", "if_so (not (eqb x y) && is_equal to.ty from.ty)", "if_so (true && is_equal to.ty from.ty)", "in `fields_code`"),
    ("a split parameter may stay as it is", "Stories", "is_split_by (in_terms terms) count first_temporary parameter_count", "is_split_by (in_terms terms) count first_temporary 0", "in `chain`"),
    ("the address of a variable in locals may go elsewhere", "Promoter", "is_kept_by count variable_at x = ltb x count && not (is_some (variable_at x))", "is_kept_by count variable_at x = ltb x count && true", "in `kept_same`", ["promotes_rightly", "promotes_wrongly"]),
    ("a variable may be read where its storage is gone", "Promoter", "if_so (any (eqb p) pointers && is_same_value", "if_so (true && is_same_value", "in `found_so`", ["promotes_wrongly"]),
    ("a variable may be inside of itself", "Promoter", "&& not (any (eqb x) pointers) && again", "&& true && again", "in `first_goes`", ["promotes_wrongly"]),
    ("a variable may be read before anything is stored", "Promoter", "has_type x ty && has_no_blank context.declarations ty) (some (suc x))", "has_type x ty && true) (some (suc x))", "in `kept_so`", ["keeps_a_blank"]),
    ("two variables may be in one local", "Promoter", "if_so (leb next x && has_type x ty && has_no_blank", "if_so (true && has_type x ty && has_no_blank", "in `kept_so`", ["keeps_wrongly"]),
    ("a read may take another field", "Promoter", "eqb variant 0 && is_same compare_rvalues (extract (copy value) 0 index) e && leb scratch value", "eqb variant 0 && true && leb scratch value", "in `taken_so`", ["promotes_wrongly"]),
    ("an enum may be kept like a struct", "Promoter", "  | some (types ∷ []) ↦", "  | some (types ∷ _) ↦", "in `struct_so`", ["keeps_wrongly"]),
    ("a scratch local may be a variable's", "Promoter", "↦ leb next scratch && promoted", "↦ true && promoted", "in `promotes_so`", ["keeps_wrongly"]),
    ("a variable may be read at another type", "Promoter", "any (eqb p) pointers && is_same_value (concrete context ty) (some own.0)) (some", "any (eqb p) pointers && true) (some", "in `found_so`", ["promotes_wrongly"]),
    ("a pointer may be stepped by elements of another size", "Propagator", "some layout ↦ eqb layout.size size | none", "some layout ↦ true | none", "in `scaled_so`", ["steps_another_way"]),
    ("another pointer may be stepped", "Propagator", "is_replaced a pointer && is_same compare_places (further (deref pointer ty) count) q", "true && is_same compare_places (further (deref pointer ty) count) q", "in `simpler_so`"),
    ("a generic constant may be another", "Propagator", "is_simpler (const_value i) (const_value j) = eqb i j", "is_simpler (const_value i) (const_value j) = true", "in `simpler_so`", ["wrong_constants_and_sizes"]),
    ("a type may have any size", "Propagator", "is_word context.declarations.target b (size_in (type_layout context ty))", "true", "in `simpler_so`", ["wrong_constants_and_sizes"]),
    ("an intrinsic may be another", "Propagator", "is_same compare_intrinsics name name' && are_pairs is_replaced olds news", "true && are_pairs is_replaced olds news", "in `simpler_so`"),
    ("rearranging may add locals that no rule speaks of", "Stories", "rearranging count new_count old new = eqb count new_count && is_rearranged", "rearranging count new_count old new = true && is_rearranged", "in `chain`"),
    ("an instance needn't be listed", "Assembled", "all_listed ((id, _) ∷ rest) ids = is_among ids id && all_listed", "all_listed ((id, _) ∷ rest) ids = true && all_listed", "in `no_instance`"),
    ("an array may have no elements", "Propagator", "ltb 0 count && is_same_value (some element)", "true && is_same_value (some element)", "in `array_so`", ["reads_another"]),
    ("what an exit leads to may go", "Propagator", "cond (is_some after || leaves found.0 0)", "cond (is_some after)", "in `first_so`", ["drops_what_an_exit_leads_to"]),
    ("an instance may be of another function", "Resolves", "[ some other ↦ is_same compare_callees callee other | none ↦ false ]\n  | none ↦ false\n]\n\n-- ## Terms", "[ some other ↦ true | none ↦ false ]\n  | none ↦ false\n]\n\n-- ## Terms", "in `instance_so`"),
    ("a call may be resolved by the file's impls though the program has others", "Resolves", "→ ((id : ImplId) (impl : Impl) → impls id ≡ some impl → here.impls id ≡ some impl) → depth", "→ ((id : ImplId) (impl : Impl) → impls id ≡ some impl → impls id ≡ some impl) → depth", "in `of_impls`"),
    ("the PTX's proof may be about other bytes", "Shared", "all_in ((id, bytes) ∷ rest) many = has_bytes many id bytes && all_in rest many", "all_in ((id, bytes) ∷ rest) many = all_in rest many", "in `there_too`", ["finds_no_others"]),
    ("the PTX's proof may be about bytes under another id", "Shared", "cond (eqb own id) (same_keys bytes wanted) (has_bytes rest id wanted)", "cond (same_keys bytes wanted) true (has_bytes rest id wanted)", "in `found`", ["finds_no_others"]),
    ("the PTX's proof may be about a function that isn't listed", "Shared", "all_among ((id, _) ∷ rest) ids = is_among ids id && all_among rest ids", "all_among ((id, _) ∷ rest) ids = all_among rest ids", "in `listed`", ["finds_no_others"]),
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


def is_about(report, about):
    """Whether it was refused for what is wrong in it: the types don't fit, there. A change that leaves a text without sense, as one with an argument too many, tests nothing."""
    mismatch = any(about in line and ("AxiomNotAccepted" in line or ": TypeMismatch: " in line) for line in report.split("\n"))
    return mismatch and not any(f": {kind}: " in report for kind in ("Scope", "Parse", "Layout", "ExpectedFunctionType", "ExpectedRecord", "CannotInfer"))


def flipped_tests(report):
    """The tests of Rules.antt and MoreRules.antt that don't give what they say. That can only be the checker's answer: AnTT computes it, and it is another one."""
    return set(re.findall(r"/\w*Rules\.antt:.*: TypeMismatch: in `(\w+)`", report))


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
    tell("the two checkers are right, and what the optimizer wrote for `walk` is `AreDerived` and `IsProved`, for every context, index and answer, in one test and in pieces", refinement.accepted(code, report, "Derive"), report)
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        tries = pool.map(lambda k: check(out, mounts, given, f"wrong_{k}", *WRONG[k][1:4], leave_out=("Refusals", "InAnyProgram")), range(len(WRONG)))
        for (what, _, _, _, about, *flipped), (code, report) in zip(WRONG, tries):
            tell(f"refused, {what}", code == 1 and is_about(report, about) and flipped_tests(report) == set(*flipped), f"{sorted(flipped_tests(report))}\n{report}")
    print("ALL PASS" if all_fine else "FAILED")
    sys.exit(not all_fine)


if __name__ == "__main__":
    main()
