#!/usr/bin/env python3
"""How far the checkers of this folder get with a renderer: with each step that the optimizer made of its kernel, and with each function's whole way.

usage: coverage.py KERNEL OUT_DIR [--changed] [--long]        (KERNEL is f32_pixel or bvh_pixel, after check.py here, which leaves out/launch_derive, and kernels/KERNEL/check.py, which leaves
                                                      out/KERNEL; two to four minutes on 4 cores)

It takes the MIR of the kernel's verdict, follows build/mir-optimize over it (record.py) and writes AnTT modules: one for each function, with a declaration for each step and, if
no step is of a kind that has no checker, `done`, which joins them (Pieces.antt). AnTT decides. Five things are told apart, and none stands for another:

  1. steps       which steps the checkers take, each by itself. This says nothing of a function
  2. functions   which functions are `Derived` all the way from the verdict's bytes to the optimizer's, in any program that has the kernel's functions, types and impls,
                 whatever else it declares. For some that may rest on functions that they inline and that aren't done. Those are counted apart. If all are done, also that the program
                 with the optimizer's functions in place of its own is `AreDerived`, which is what upstream's theorem asks for
  3. the verdict that the bytes which AnTT starts from are the verdict's. Compared by this script. In AnTT that a program has these functions is a premise (`HasThese`)
  4. the PTX     that rattle-ptx makes the committed .ptx file of the optimizer's output, byte for byte. A test
  5. both        that the proof which rattle-ptx writes of that file is about the functions of 2, for its functions and the `.entry`. AnTT checks that proof here too

A refused step isn't wrong for that: the checker doesn't see why it is right. For each it prints the function, the step, upstream's relation, and what stands in it that the checkers
don't cover. That last is this script's guess, from the text. With --changed it also tries wrong versions of the largest functions' steps, which AnTT has to refuse. With --long, for
f32_pixel, it checks a way that is too long for one declaration of AnTT, in pieces.
Exits with 1 if the counts aren't those in KNOWN, if something refused has no explanation, or if a wrong version passes.
"""
import concurrent.futures
import json
import os
import random
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(os.path.dirname(here)))
sys.path.insert(0, here)
import check
import cut
import record
from record import lines, numbers, renames

KERNEL = "single::pixel_kernel"
# The verdict's MIR, and the committed PTX with its entry
KERNELS = {"f32_pixel": ("out/f32_program.mir", "optimized_f32", "pixel_f32"), "bvh_pixel": ("out/tree_program.mir", "tree_proved", "tree_proved")}
# The steps that are taken, all steps, the functions that are done, and those that only wait for others
KNOWN = {"f32_pixel": (803, 803, 159, 0), "bvh_pixel": (929, 929, 179, 0)}
RELATIONS = {"specialize": "CopiesAt", "inline": "CopiesAt", "sweep": "CopiesAt", "finish": "CopiesAt", "propagate": "IsPropagation", "separate": "IsPropagation", "pick": "IsPropagation",
             "split": "IsSplit", "promote": "IsPromotion", "thread": "Rearranges", "tidy": "Rearranges", "devirtualize": "IsDevirtualized"}
COVERED = {"CopiesAt", "IsPromotion", "IsPropagation", "IsSplit", "Rearranges"}

with open(f"{here}/Walked.antt") as file:
    TEXT = file.read()
OPEN = re.search(r"unfolding Parser\.return.*?Constants\.constants_of", TEXT, re.S)[0]
# `walk` has no impls.
OPEN += " " + " ".join(f"{module}.{name}" for module in ("Grammar", "Shapes") for name in ("impl", "impl_constant", "method"))
PARSER = "\n".join(re.findall(r"^use Rattle\.mir\..*$", TEXT, re.M))
TYPES = """from RattleIeee.Float use binary32, binary64
from RattleLanguage.Syntax use
    FunctionId, Ty, bool, float, generic, i128, i16, i32, i64, i8, int, isize, maybe_nan, non_null, raw_pointer, u128, u16, u32, u64, u8, unit, usize"""


def common(sources, made, types, instances):
    of = lambda items: lines([f"({id}, {numbers(data)})" for id, data in items])
    return f"""-- What all the functions' modules use: the verdict's MIR and the optimizer's, as bytes. Written by coverage.py.

mod Kernel where
from Derive.Resolves use Resolves, decode_impls, of_impls, resolving
from Derive.Stories use in_list
from Derive.Wider use Extends, of_file
from Prim.Native.Nat use ℕ, ◌≤◌
from RattleDenotation.Program use Program
from RattleLanguage.Syntax use Function, FunctionId, Impl, ImplId, TypeDefinition, TypeId, bool, i32, i64, int, non_null, raw_pointer, u16, u32, u64, u8, unit
from RattleLanguage.Target use x86_64
from RattleLanguage.Types use Declarations, a_const, array_of, instance_of, next_arg, no_args, scalar, witness_of
from RattleLanguage.Value use Callee
from RattleMirOptimizer.Copying use Instances
from RattleMirOptimizer.Inlined use Functions
from RattlePtx.Statement use declaring, decode_function, decode_types, depth
from std.List use List, [], ◌∷◌
from std.Option use some
from std.Path use ◌≡◌

abbrev pub source_bytes : List (ℕ × List ℕ)
source_bytes = {of(sources)}

abbrev pub made_bytes : List (ℕ × List ℕ)
made_bytes = {of(made)}

abbrev pub type_bytes : List (ℕ × List ℕ)
type_bytes = {of(types)}

abbrev pub source : Functions
source = decode_function source_bytes

abbrev pub made : Functions
made = decode_function made_bytes

-- What the checkers compute with: the verdict's types and nothing else
abbrev pub its : Declarations
its = declaring (decode_types type_bytes)

-- With its impls, which only the step from a source function to its first version asks for
abbrev pub own : Declarations
own = resolving (decode_types type_bytes) (decode_impls type_bytes)

-- The instances of generic functions that the optimizer made, by the ids that it gave them. Nothing is assumed of this list: the checkers compare each call with it.
abbrev pub instance_list : List (ℕ × Callee)
instance_list = {instances}

abbrev pub instances : Instances
instances = in_list instance_list

-- The premises of all that follows: the program has the verdict's functions, its types and its impls. What else it has or declares is left open.
pub record HasThese (p : Program) : Type 0 where
  pub functions : (id : FunctionId) (f : Function) → source id ≡ some f → p.functions id ≡ some f
  pub types : (id : TypeId) (definition : TypeDefinition) → decode_types type_bytes id ≡ some definition → p.declarations.types id ≡ some definition
  pub impls : (id : ImplId) (impl : Impl) → decode_impls type_bytes id ≡ some impl → p.declarations.impls id ≡ some impl
  pub is_x86 : p.declarations.target ≡ x86_64
  pub is_deeper : depth ≤ p.declarations.limits.max_type_depth

pub wider : (p : Program) → HasThese p → Extends its p.declarations
wider p has = of_file (decode_types type_bytes) p.declarations has.is_x86 has.types has.is_deeper

pub resolves : (p : Program) → HasThese p → Resolves own p.declarations
resolves p has = of_impls (decode_types type_bytes) (decode_impls type_bytes) p.declarations has.is_x86 has.impls has.is_deeper
"""


HEAD = f"""{PARSER}
from Derive.Assembled use IsDone, ends_there, is_made, only, only_so
from Derive.Pieces use Point, can_begin, ended_wider, goes_on, is_ended, is_specialized, on_wider, point_of, specialized_so
from Derive.Stories use Version, copying, promoting, propagating, rearranging, splitting, stepping
from Prim.Native.Nat use suc, zero, ℕ, ◌%◌, ◌+◌
from RattleDenotation.Program use Program
from RattleLanguage.Options use is_some
from RattleLanguage.Proofs.Options use All
from RattlePtx.Statement use decode
from Renderer.Kernel use HasThese, instances, its, made, own, resolves, source, wider
from std.Bool use Bool, false, true
from std.List use List, [], ◌∷◌
from std.Path use refl, ◌≡◌
"""
# A list with one more at one place
CHANGED = """
abbrev changed_at : ℕ → List ℕ → List ℕ
changed_at _ [] = []
changed_at zero (byte ∷ rest) = (byte + 1) % 256 ∷ rest
changed_at (suc at) (byte ∷ rest) = byte ∷ changed_at at rest
"""


# Twice the longest way of the two renderers, that of `path` in the one with a tree, which has 28,917 statements over all of its steps
LONG = 2 * 28917
# So many versions in a piece of a long way
PIECE = 4
# A label in upstream's format of MIR (`statement` in compiler/mir/specs/Internal/Grammar.antt)
LABEL = 14
CHANGED_KINDS = ("inline", "propagate", "separate", "sweep", "split", "promote", "thread", "tidy")


def missing(name, plan):
    """What stands in a step that the checkers don't cover, if that is known. They take all steps of both renderers, so anything else that is refused is news."""
    return ["a variable with an enum or an array in locals of its own"] if name == "promote" and plan is None else []


class Step:
    def __init__(self, story, module, name, label, size, why):
        self.story, self.module, self.name, self.label, self.size, self.why = story, module, name, label, size, why
        self.relation, self.taken = RELATIONS[name], False


def size(text):
    return len(re.findall(r"^\s+[A-Z]\w+", text, re.M))


def steps_in(before, after):
    """The types by which pointers are stepped where the step before took the pointer's address and put it back. A hint."""
    olds = set(re.findall(r"^\s*Assign\((\d+), Intrinsic\(WithAddr", before, re.M))
    return sorted({f"generic {term}" for local, term in re.findall(r"^\s*Assign\((\d+), AddressOf\(Place \{ pointer: \S+ ty: Term\((\d+)\), projections: \[Further", after, re.M) if local in olds})


def callee_of(story):
    """The source's function, with the generic arguments of this instance of it"""
    return f"record {{ id = {story.source}; generic_args = {lines(list(map(record.concrete, story.arguments)))} }}"


def modules_of(number, story, is_source, done):
    """Two modules for a function: its versions as bytes, and the tests, with `done` if there is one for each step. Also its steps, and whether it has `done`."""
    first, last, count = story.versions[0], story.versions[-1], len(story.versions)
    names, last_names = renames(*story.specializing()), renames(*story.renaming(last.text, story.finished, story.terms, story.last_terms))
    inlined = lines([f"({id}, {lines([f'({x}, {y})' for x, y in sorted(types.items())])})" for id, types in story.inlined.items()])
    data = f"""-- {story.name}: its versions, as bytes. Written by coverage.py.

mod Way_{number} where
from Derive.Pieces use Point
from Derive.Stories use Renames, Version, copying, promoting, propagating, rearranging, splitting, stepping
from Prim.Native.Nat use ℕ
{TYPES}
from Derive.Promoter use by_field, in_one, no_more, then_kept
from RattleLanguage.Types use a_const, array_of, instance_of, next_arg, no_args, scalar, witness_of
from RattleLanguage.Value use Callee
from std.List use List, [], ◌∷◌
from std.Option use none, some

abbrev pub id : FunctionId
id = {story.id}

abbrev pub callee : Callee
callee = {callee_of(story)}

abbrev pub header : List ℕ
header = {story.header}

abbrev pub names : Renames
names = {names}

abbrev pub last_names : Renames
last_names = {last_names}

abbrev pub inlined : List (FunctionId × List (ℕ × Ty))
inlined = {inlined}

-- The functions that it inlines
abbrev pub below : List FunctionId
below = {lines(story.inlined)}

abbrev pub version_0 : Point
version_0 = ({first.count}, {first.data})
"""
    text = f"""-- {story.name}: whether the checkers take its steps. Written by coverage.py.

mod Function_{number} where
{HEAD}
from Renderer.Way_{number} use {names_in(story)}

begins : can_begin its header ≡ true
{OPEN}
begins = refl
"""
    module = f"Function_{number}"
    steps, joined, whole = [], "", is_source
    if is_source:
        text += f"\nbegun : is_specialized own its instances header callee names version_0 (source callee.id) ≡ true\n{OPEN}\nbegun = refl\n"
        steps.append(Step(story, module, "specialize", "begun", size(first.text), []))
    else:
        steps.append(Step(story, module, "specialize", None, size(first.text), ["its source isn't in the verdict's file"]))
    for k, (old, new) in enumerate(zip(story.versions, story.versions[1:]), 1):
        largest = max(size(old.text), size(new.text))
        if RELATIONS[new.name] not in COVERED:
            steps.append(Step(story, module, new.name, None, largest, ["no checker for this relation"]))
            # What comes after is tried all the same, from the version that this one gives.
            data += f"\nabbrev pub version_{k} : Point\nversion_{k} = ({new.count}, {new.data})\n"
            whole = False
            continue
        dead = sorted(record.assigned_in(old.text) - record.read_in(new.text)) if new.name == "sweep" else []
        how = f"copying {numbers(dead)}" if RELATIONS[new.name] == "CopiesAt" else "rearranging" if RELATIONS[new.name] == "Rearranges" else f"splitting {new.plan[0]} {record.written_plan(new.plan[1])}" if RELATIONS[new.name] == "IsSplit" else (f"promoting {new.plan[0]} {record.written_variables(new.plan[1], story.terms)}" if new.plan else "promoting 0 []") if RELATIONS[new.name] == "IsPromotion" else f"stepping {lines(steps_in(old.text, new.text))}" if steps_in(old.text, new.text) else "propagating"
        data += f"\nabbrev pub version_{k} : Version\nversion_{k} = record {{ step = {how}; count = {new.count}; bytes = {new.data} }}\n"
        at = point_at(story, k - 1)
        text += f"\nstep_{k} : goes_on its (only made below) header inlined {at} [ version_{k} ] ≡ true\n{OPEN}\nstep_{k} = refl\n"
        steps.append(Step(story, module, new.name, f"step_{k}", largest, missing(new.name, new.plan)))
        joined += f"    let reached_{k} = on_wider p instances (wider p has) (only made below) known header begins inlined {at} [ version_{k} ] callee step_{k} reached_{k - 1} in\n"
    text += f"\nended : is_ended its header last_names {point_at(story, count - 1)} (made id) ≡ true\n{OPEN}\nended = refl\n"
    steps.append(Step(story, module, "finish", "ended", size(last.text), []))
    if whole:
        text += f"""
-- **All of its way,** if the functions that it inlines are done
pub done : (p : Program) → HasThese p → All (IsDone p instances made) below → IsDone p instances made id
done p has others =
    let known = only_so p instances made below others in
    let reached_0 = specialized_so p instances (wider p has) (resolves p has) header begins callee names version_0 _ (has.functions callee.id) begun in
{joined}    ended_wider p instances (wider p has) header begins last_names {point_at(story, count - 1)} callee _ ended reached_{count - 1}

pub is_there : (p : Program) → is_made p instances made (made id) ≡ true
is_there p = ends_there p instances made its header last_names {point_at(story, count - 1)} (made id) ended
"""
    return data, text, steps, whole


def names_in(story):
    return ", ".join(["below", "callee", "header", "id", "inlined", "last_names", "names", *(f"version_{k}" for k in range(len(story.versions)))])


def point_at(story, number):
    """This version in the function's module: a point if no checker takes the step to it, and else a `Version`."""
    return f"version_{number}" if number == 0 or RELATIONS[story.versions[number].name] not in COVERED else f"(point_of version_{number})"


def together(closed):
    """The functions that are done with nothing left open, callees first, in one declaration for each."""
    text = "-- The functions whose whole way is proved, with all that they inline. Written by coverage.py.\n\nmod Together where\nfrom Derive.Assembled use IsDone\nfrom RattleDenotation.Program use Program\nfrom RattleLanguage.Syntax use FunctionId\nfrom Renderer.Kernel use HasThese, instances, made\n"
    text += "".join(f"from Renderer.{module} use done as done_{module}\n" for module, _ in closed) + "\nmod _ (p : Program) (has : HasThese p) where\n  abbrev Done : FunctionId → Type 0\n  Done = IsDone p instances made\n"
    for module, story in closed:
        below = "tt"
        for id in reversed(list(story.inlined)):
            below = f"(is_done_{id}, {below})"
        text += f"\n  -- {story.name}\n  pub is_done_{story.id} : Done {story.id}\n  is_done_{story.id} = done_{module} p has {below}\n"
    return text


def whole_program(closed):
    """If all functions are done: upstream's `AreDerived`, for any program that has the verdict's functions, types and impls"""
    done = there = "tt"
    for module, story in reversed(closed):
        done, there = f"(is_done_{story.id} p has, {done})", f"(there_{module} p, {there})"
    return "\n".join([
        "-- **All that the optimizer wrote, in one program.** Written by coverage.py.", "", "mod Whole where", PARSER,
        "from Derive.Assembled use IsOpenFor, all_listed, alone, are_free, open_alone, replaced, replaced_so", "from RattleDenotation.Program use Program", "from RattleLanguage.Syntax use FunctionId",
        "from RattleMirOptimizer.Optimized use AreDerived", "from Renderer.Kernel use HasThese, instance_list, instances, made, own, source",
        *(f"from Renderer.{module} use is_there as there_{module}" for module, _ in closed),
        "from Renderer.Together use", "    " + ", ".join(f"is_done_{story.id}" for _, story in closed),
        "from std.Bool use true", "from std.List use List, [], ◌∷◌", "from std.Path use refl, ◌≡◌", "",
        "abbrev pub changed : List FunctionId", f"changed = {lines([story.id for _, story in closed])}", "",
        "listed : all_listed instance_list changed ≡ true", "listed = refl", "",
        "pub are_derived : (p : Program) → HasThese p → IsOpenFor p instances → AreDerived p (replaced p.functions made changed)",
        f"are_derived p has is_open = replaced_so p instance_list made changed {done} {there} listed is_open", "",
        "-- **There is such a program:** the verdict's functions, types and impls and nothing else. So the premises don't contradict each other.",
        "none_taken : are_free instance_list source ≡ true", OPEN, "none_taken = refl", "",
        "has_all : HasThese (alone own source)", "has_all = record { functions = λ _ _ there. there; types = λ _ _ there. there; impls = λ _ _ there. there; is_x86 = refl; is_deeper = omega }", "",
        "pub alone_is_derived : AreDerived (alone own source) (replaced source made changed)", "alone_is_derived = are_derived (alone own source) has_all (open_alone own source instance_list none_taken)", ""])


JOINED = f"""-- **The optimizer's output and the proof of the PTX, joined.** Written by coverage.py. `Given` has the bytes that the proof of the `.ptx` file is about.

mod Joined where
{PARSER}
from Derive.Assembled use IsOpenFor, replaced
from Derive.Shared use all_among, all_in, same_functions, same_types
from Prim.Native.Nat use ℕ
from RattleDenotation.Program use Program
from RattleLanguage.Syntax use TypeDefinition, TypeId
from RattleMirOptimizer.Optimized use AreDerived
from RattlePtx.Statement use Part, Refines, decode_types
from Renderer.Kernel use HasThese, instances, made, made_bytes, type_bytes
from Renderer.Whole use are_derived, changed
use OptimizedFiles as Given
use OptimizedProof as Proof
from native.List use get_elem?
from std.Bool use true
from std.Option use some
from std.Path use refl, ◌≡◌

same_bytes : all_in Given.functions made_bytes ≡ true
same_bytes = refl

all_changed : all_among Given.functions changed ≡ true
all_changed = refl

same_declarations : all_in Given.types type_bytes ≡ true
same_declarations = refl

-- In each program that has what the verdict has, the optimizer's functions are derived, and they are those that the proof of the `.ptx` file and its `.entry` is about. It asks for types that the program has.
pub ptx_is_of_these : (p : Program) → HasThese p → IsOpenFor p instances
    → AreDerived p (replaced p.functions made changed)
      × ((index : ℕ) (part : Part) → get_elem? Proof.entry_theorem.has_functions.parts index ≡ some part → replaced p.functions made changed part.id ≡ some part.mir)
      × ((id : TypeId) (definition : TypeDefinition) → decode_types Given.types id ≡ some definition → p.declarations.types id ≡ some definition)
ptx_is_of_these p has is_open =
    (are_derived p has is_open, same_functions Proof.entry_theorem.has_functions made_bytes same_bytes changed all_changed p.functions, same_types Given.types type_bytes same_declarations p.declarations.types has.types)
"""


def join(kernel, out, entry, mounts, run):
    """The proof that rattle-ptx writes of this output's PTX, checked by AnTT beside the optimizer's, and joined with it."""
    name = KERNELS[kernel][1]
    os.makedirs(f"{out}/ptx/mir")
    shutil.copyfile(f"{out}/recorded/usual.mir", f"{out}/ptx/mir/usual.mir")
    subprocess.run([os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx"), "--verdict", f"{out}/recorded/usual.mir", "--kernel", KERNEL, "--entry", entry,
                    "--output", f"{out}/ptx/{name}.ptx", "--proof", f"{out}/ptx/proof.antt"], check=True, capture_output=True)
    check.refinement.MOUNTS.update(mounts)
    check.refinement.Proof(f"{out}/ptx", "proof", "mir/usual", name).lay_out(f"{out}/ptx/right")
    # Under names of their own, since the launch's libraries have others of the usual ones
    text = open(f"{out}/ptx/right/src/Lib.antt").read()
    assert text.count("use RattlePtxFiles as Given") == 1
    with open(f"{out}/ptx/right/src/Lib.antt", "w") as file:
        file.write(text.replace("use RattlePtxFiles as Given", "use OptimizedFiles as Given"))
    with open(f"{out}/ptx/{name}.ptx", "rb") as one, open(f"{root}/kernels/{kernel}/gpu/{name}.ptx", "rb") as other:
        is_kept = one.read() == other.read()
    check.refinement.project(f"{out}/ptx/right/files", "OptimizedFiles", {name: mounts[name] for name in ("std", "native")})
    check.refinement.project(f"{out}/ptx/right", "OptimizedProof", {**mounts, "OptimizedFiles": f"{out}/ptx/right/files"})
    check.refinement.project(out, "Renderer", {**mounts, "OptimizedFiles": f"{out}/ptx/right/files", "OptimizedProof": f"{out}/ptx/right"})
    with open(f"{out}/src/Joined.antt", "w") as file:
        file.write(JOINED)
    _, report = run("Joined")
    found = {it["name"]: it for it in report["declarations"]}
    good = is_kept and report["verdict"] == "accepted" and found.get("ptx_is_of_these", {}).get("status") == "admitted"
    print("5. Both: the functions that the proof of the committed PTX is about are those of the program that is `AreDerived`: "
          + ("yes, by AnTT, without axioms" if good else f"NO: the committed file {is_kept}, {report['verdict']} {[it['errors'][:1] for it in report['declarations'] if it['errors']]}"[:1500]))
    return good


def report_steps(steps, found):
    kinds = [kind for kind in RELATIONS if any(step.name == kind for step in steps)]
    print("1. Steps that the checkers take, each by itself")
    for kind in kinds:
        mine = [step for step in steps if step.name == kind]
        taken = [found[step.module][step.label] for step in mine if step.taken]
        cost = sum(it["steps"]["kernel"] for it in taken) / 1e6
        seconds = sum(it["counters"]["kernel_micros"] for it in taken) / 1e6
        print(f"   {kind:12} {RELATIONS[kind]:14} {len(taken):4} of {len(mine):4}" + (f", {sum(step.size for step in mine if step.taken)} statements, {cost:.0f} million steps of AnTT, {seconds:.0f} s" if taken else ""))
    print(f"   together {sum(step.taken for step in steps)} of {len(steps)}")
    print("   refused:")
    for step in sorted((step for step in steps if not step.taken), key=lambda step: (step.relation, step.name, step.story.name)):
        which = "" if step.label is None else f", {step.label}"
        print(f"     {step.relation}: {step.story.name}, {step.name}{which}: {'; '.join(step.why) or 'NO EXPLANATION'}")


def report_functions(out, stories, whole, steps, fine, run):
    """What is `Derived`, by AnTT: `done` for one function, and `Together` for those with nothing open."""
    joined = [module for module in stories if whole[module] and fine(module, "done")]
    closed, ids = [], set()
    for module, story in stories.items():  # callees first
        if module in joined and set(story.inlined) <= ids:
            closed.append((module, story))
            ids.add(story.id)
    with open(f"{out}/src/Together.antt", "w") as file:
        file.write(together(closed))
    _, report = run("Together")
    good = report["verdict"] == "accepted"
    # Only what AnTT admitted counts.
    ids = {it["name"].removeprefix("is_done_") for it in report["declarations"] if it["name"].startswith("is_done_") and it["status"] == "admitted"}
    good &= ids == {story.id for _, story in closed}
    print(f"2. Functions that are `Derived` from the verdict's bytes to the optimizer's, in any program that has the kernel's functions and types: {len(ids)} of {len(stories)}"
          + ("" if good else f"\n   WRONG: {report['verdict']}: " + str([it["errors"][:1] for it in report["declarations"] if it["errors"]])[:2000]))
    waiting = [stories[module] for module in joined if stories[module].id not in ids]
    print(f"   All steps are taken for {len(waiting)} more, which inline functions that aren't done: {', '.join(story.name for story in waiting) or 'none'}")
    unexplained = [step for step in steps if not step.taken and not step.why]
    print(f"   Refused steps without an explanation: {len(unexplained)}")
    if ids == {story.id for story in stories.values()}:
        with open(f"{out}/src/Whole.antt", "w") as file:
            file.write(whole_program(closed))
        _, report = run("Whole")
        found = {it["name"]: it for it in report["declarations"]}
        is_whole = report["verdict"] == "accepted" and all(found.get(name, {}).get("status") == "admitted" for name in ("are_derived", "alone_is_derived"))
        good &= is_whole
        print("   The program with all of them in place of its own is `AreDerived`, if it has the kernel's functions, types and impls, the instances' ids are new to it and its foreign code is tame. One that has just these is: "
              + ("yes, without axioms" if is_whole else f"NO: {report['verdict']} {[it['errors'][:1] for it in report['declarations'] if it['errors']]}"[:1500]))
    return good and not unexplained, (sum(step.taken for step in steps), len(steps), len(ids), len(waiting)), ids


def report_rest(kernel, out, stories, verdict, output, kept, entry, ids):
    """The two ends. Both are comparisons that this script makes, and neither is a theorem."""
    with open(f"{out}/src/Kernel.antt") as file:
        text = file.read()
    def held(name):
        part = re.search(rf"^{name} = (.*)$", text, re.M)[1]
        return {int(id): bytes(map(int, data.split(", "))) for id, data in re.findall(r"\((\d+), \[ ([\d, ]+) \]\)", part)}
    same = all(dict(file.functions.values())[id] == data for name, file in (("source_bytes", verdict), ("made_bytes", output)) for id, data in held(name).items())
    same &= held("type_bytes") == dict(verdict.declarations.values())
    print(f"3. The verdict: the {len(held('source_bytes'))} functions and {len(held('type_bytes'))} declarations in AnTT have the bytes of the verdict's file: {'yes, by this script' if same else 'NO'}\n"
          f"   Not in AnTT: that a program has them is a premise (`HasThese`). {sum('#' in story.name for story in stories.values())} of the functions are instances of generic ones")
    ptx = f"{out}/again.ptx"
    subprocess.run([os.environ.get("RATTLE_PTX", f"{root}/build/rattle-ptx"), "--verdict", f"{out}/recorded/usual.mir", "--kernel", KERNEL, "--entry", entry, "--output", ptx], check=True, capture_output=True)
    committed = f"{root}/kernels/{kernel}/gpu/{kept}.ptx"
    with open(ptx, "rb") as one, open(committed, "rb") as other:
        is_kept = one.read() == other.read()
    names = {id: name for name, (id, _) in output.functions.items()}
    last, left = [], [output.functions[KERNEL][0]]
    by_id = {int(story.id): story for story in stories.values()}
    while left:
        id = left.pop()
        if id not in last:
            last.append(id)
            left += map(int, record.calls_in(by_id[id].finished))
    print(f"4. The PTX: rattle-ptx makes the committed {os.path.relpath(committed, root)} of this output, byte for byte: {'yes, a test' if is_kept else 'NO'}\n"
          "   The functions that are left in the end, and whether they are done: "
          + ", ".join(f"{names[id]}: {'done' if str(id) in ids else 'no'}" for id in last))
    return same and is_kept


BODIES = """
-- One statement changed, counted from the first with those inside others. So what comes out is a body, and only the step can be wrong.
abbrev mutual
  in_body : (Statement → Body → Body) → Option ℕ → Body → Body × Option ℕ
  in_body _ none body = (body, none)
  in_body _ (some n) skip = (skip, some n)
  in_body change (some zero) (s ⨾ rest) = (change s rest, none)
  in_body change (some (suc n)) (s ⨾ rest) = let (s, left) = in_statement change n s in let (rest, left) = in_body change left rest in (s ⨾ rest, left)

  in_statement : (Statement → Body → Body) → ℕ → Statement → Statement × Option ℕ
  in_statement change n (block body) = let (body, left) = in_body change (some n) body in (block body, left)
  in_statement change n (loop body) = let (body, left) = in_body change (some n) body in (loop body, left)
  in_statement change n (with_storage x ty body) = let (body, left) = in_body change (some n) body in (with_storage x ty body, left)
  in_statement change n (Statement.cond a one other) =
      let (one, left) = in_body change (some n) one in let (other, left) = in_body change left other in (Statement.cond a one other, left)
  in_statement change n (switch a arms) = let (arms, left) = in_arms change (some n) arms in (switch a arms, left)
  in_statement _ n s = (s, some n)

  in_arms : (Statement → Body → Body) → Option ℕ → Arms → Arms × Option ℕ
  in_arms change n (arm keys body rest) = let (body, left) = in_body change n body in let (rest, left) = in_arms change left rest in (arm keys body rest, left)
  in_arms change n (otherwise body) = let (body, left) = in_body change n body in (otherwise body, left)

abbrev dropping : Statement → Body → Body
dropping _ rest = rest

abbrev exchanging : Statement → Body → Body
exchanging s (t ⨾ rest) = t ⨾ s ⨾ rest
exchanging s skip = s ⨾ skip

abbrev changed_body : (Statement → Body → Body) → ℕ → Body → Body
changed_body change n body = (in_body change (some n) body).0

"""


def try_changed(out, stories, steps, run):
    """Wrong versions of the largest steps that are taken. AnTT has to compute `false` for each."""
    rng = random.Random(145)
    tried = []
    for kind in CHANGED_KINDS:
        step = max((step for step in steps if step.name == kind and step.taken), key=lambda step: step.size)
        tried.append(step)
    texts, wanted = {}, {}
    for step in tried:
        k, story = int(step.label.split("_")[1]), step.story
        new = story.versions[k]
        name = f"Changed_{step.name}"
        at = point_at(story, k - 1)
        rows = [row for row in new.text.split("\n") if row.strip()]
        body = [(at, row) for at, row in enumerate(rows) if re.match(r"\s+[A-Z]\w+", row)]
        number = {row: n for n, (row, _) in enumerate(body)}
        indent = lambda row: len(row) - len(row.lstrip())
        # Two neighbours in one body that differ. Exchanged, they are the same statements in another order.
        pairs = [number[at] for at, row in body if at + 1 in number and indent(rows[at + 1]) == indent(row) and rows[at + 1] != row]
        some = lambda many, count: sorted(rng.sample(many, min(count, len(many))))
        tests = {}
        size_of = len(new.data.split(","))
        for at_byte in some(range(16, size_of), 12):  # The first ones are of a function that has nothing but this body.
            tests[f"byte_{at_byte}"] = f"goes_on its (only made below) header inlined {at} [ record version_{k} {{ bytes = changed_at {at_byte} version_{k}.bytes }} ] ≡ false"
            tests[f"is_mir_{at_byte}"] = f"is_some (decode (changed_at {at_byte} version_{k}.bytes)) ≡ true"
        for n in some(range(len(body)), 8):
            tests[f"without_{n}"] = f"with_body (changed_body dropping {n}) ≡ false"
        for n in some(pairs, 8):
            tests[f"exchanged_{n}"] = f"with_body (changed_body exchanging {n}) ≡ false"
        tests["as_it_is"] = "with_body (λ body. body) ≡ true"
        other = "copying []" if RELATIONS[step.name] == "IsPropagation" else "propagating"
        tests["another_relation"] = f"goes_on its (only made below) header inlined {at} [ record version_{k} {{ step = {other} }} ] ≡ false"
        if new.plan:
            # The first local that holds a part is the one after it.
            first, parts = new.plan
            where, text = ("splitting", record.written_plan(parts)) if step.name == "split" else ("promoting", record.written_variables(parts, story.terms))
            pattern = r"(?<=fields = \[ \[ )(\d+)" if step.name == "split" and re.search(r"fields = \[ \[ \d", text) else r"(?<=some )(\d+)" if step.name == "split" else r"(?<=in_one )(\d+)"
            tests["another_plan"] = f"goes_on its (only made below) header inlined {at} [ record version_{k} {{ step = {where} {first} {re.sub(pattern, lambda found: str(int(found[1]) + 1), text, count=1)} }} ] ≡ false"
            tests["part_left_out"] = f"goes_on its (only made below) header inlined {at} [ record version_{k} {{ step = {where} {first} [] }} ] ≡ false"
        if step.name == "inline":
            tests["not_done"] = f"goes_on its (only made []) header inlined {at} [ version_{k} ] ≡ false"
        after = story.versions[k + 1] if k + 1 < len(story.versions) and RELATIONS[story.versions[k + 1].name] in COVERED else None
        if after:
            tests["left_out"] = f"goes_on its (only made below) header inlined {at} [ version_{k + 1} ] ≡ false"
        other_id = next(one.id for one in stories.values() if one.id != story.id)
        tests["another_output"] = f"is_ended its header last_names {point_at(story, len(story.versions) - 1)} (made {other_id}) ≡ false"
        text = f"""-- Wrong versions of a step of {story.name}. Written by coverage.py.

mod {name} where
{HEAD}
from Derive.Promoter use by_field, in_one, no_more, then_kept
from Derive.Stories use in_terms, is_step, local_in
{TYPES}, Arms, Body, Statement, arm, block, local_types, loop, otherwise, skip, switch, with_storage, ◌⨾◌
from RattleLanguage.Types use a_const, array_of, instance_of, instantiate, next_arg, no_args, scalar
from Renderer.{step.module.replace("Function", "Way")} use {names_in(story)}
from native.List use length
from std.Option use Option, none, some
{CHANGED}{BODIES}
-- The step, to the new body with this change
abbrev with_body : (Body → Body) → Bool
with_body change = elim (decode header) [
  | some it ↦ elim (decode {at}.1) [
    | some old ↦ elim (decode version_{k}.bytes) [
      | some new ↦ elim (instantiate its it.generics []) [
        | some terms ↦ is_step its (only made below) terms (local_in (local_types it)) (length it.parameters) inlined version_{k}.step {at}.0 version_{k}.count old.body (change new.body)
        | none ↦ true
      ]
      | none ↦ true
    ]
    | none ↦ true
  ]
  | none ↦ true
]
"""
        for test, claim in tests.items():
            text += f"\n{test} : {claim}\n{OPEN}\n{test} = refl\n"
        with open(f"{out}/src/{name}.antt", "w") as file:
            file.write(text)
        texts[name], wanted[name] = step, tests
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        reports = dict(pool.map(run, texts))
    good = True
    print("Wrong versions of the largest steps that are taken, for each of which AnTT computes that the checker says no:")
    for name, step in texts.items():
        found = {it["name"]: it for it in reports[name]["declarations"]}
        is_fine = {test: found.get(test, {"status": "absent"})["status"] == "admitted" for test in wanted[name]}
        broken = [test for test, passes in is_fine.items() if not passes and not test.startswith("is_mir")]
        still = sum(is_fine[test] for test in is_fine if test.startswith("is_mir"))
        of = lambda what: sum(test.startswith(what) for test in is_fine)
        print(f"   {step.name} of {step.story.name}, {step.size} statements: {of('byte')} with a byte changed, {still} of them still MIR; {of('without')} without a statement; {of('exchanged')} with two in another order"
              + "".join(f"; {what}" for test, what in (("another_relation", "told as another relation"), ("not_done", "inlining what isn't done"), ("another_plan", "with a part in the next local"), ("part_left_out", "with no part in the plan"), ("left_out", "without this step"), ("another_output", "ended with another function's output")) if test in is_fine)
              + (": all refused" if not broken else "\n   NOT as expected: " + ", ".join(f"{test} ({found.get(test, {}).get('errors', ['absent'])[:1]})" for test in broken)[:1500]))
        good &= not broken
    return good


def with_labels(data, count):
    """The bytes of a version with `count` labels before its first statement, numbered down to 1. A label does nothing, and a copy may leave it out."""
    data = [int(byte) for byte in re.findall(r"\d+", data)]
    # A body stands last: how many statements, how many bytes, and these.
    for at in range(16):
        first = 1 if data[at] < 255 else 5
        many = data[at] if first == 1 else int.from_bytes(bytes(data[at + 1:at + 5]), "little")
        items = data[at + first + 4:]
        if many and int.from_bytes(bytes(data[at + first:at + first + 4]), "little") == len(items):
            labels = [byte for number in range(count, 0, -1) for byte in (LABEL, number)]
            return numbers([*data[:at], *cut.number(many + count), *(len(items) + len(labels)).to_bytes(4, "little"), *labels, *items])
    sys.exit("a version has another form than expected")


def try_long(out, stories, steps, run):
    """Whether a way that is too long for one declaration of AnTT goes in pieces, with the same claim. It takes the function that has the most statements in steps that the checkers take
    all from its first version to its last, of which one inlines. After that one come steps that each drop a label, until the way has LONG statements. So
    the versions are as large as real ones, and no two are the same, since AnTT computes the same only once."""
    taken = {(step.module, step.label) for step in steps if step.taken}
    ways = {}
    for module, story in stories.items():
        its = [step for step in steps if step.module == module and step.name != "specialize"]
        if len(its) > 2 and its[0].name == "inline" and all((module, step.label) in taken for step in its):
            ways[module] = sum(step.size for step in its[:-1])
    module = max(ways, key=ways.get)
    story, count = stories[module], len(stories[module].versions) - 1
    large = size(story.versions[1].text)
    more = -(-(LONG - ways[module]) // large)
    labelled = "".join(f"\nabbrev with_{number} : Version\nwith_{number} = record {{ step = copying []; count = {story.versions[1].count}; bytes = {with_labels(story.versions[1].data, number)} }}\n"
                       for number in range(more, 0, -1))
    versions = [*(f"with_{number}" for number in range(more, 0, -1)), "record version_1 { step = copying [] }", *(f"version_{k}" for k in range(2, count + 1))]
    pieces = [versions[at:at + PIECE] for at in range(0, len(versions), PIECE)]
    end = f"(point_of version_{count})"
    text = f"""-- {story.name}, on a way of {ways[module] + more * large} statements. Written by coverage.py.

mod Long where
{HEAD}
from Derive.Pieces use Reached
from Renderer.{module.replace("Function", "Way")} use {names_in(story)}

-- The first version, and the one after inlining, with labels in front
abbrev start : Point
start = ({story.versions[0].count}, {with_labels(story.versions[0].data, more)})
{labelled}
begins : can_begin its header ≡ true
{OPEN}
begins = refl

ended : is_ended its header last_names {end} (made id) ≡ true
{OPEN}
ended = refl

in_one : goes_on its (only made below) header inlined start {lines(versions)} ≡ true
{OPEN}
in_one = refl
"""
    joined, at = "", "start"
    for number, piece in enumerate(pieces):
        text += f"\npiece_{number} : goes_on its (only made below) header inlined {at} {lines(piece)} ≡ true\n{OPEN}\npiece_{number} = refl\n"
        joined += f"    let reached_{number + 1} = on_wider p instances (wider p has) (only made below) known header begins inlined {at} {lines(piece)} callee piece_{number} reached_{number} in\n"
        at = f"(point_of {piece[-1] if ' ' not in piece[-1] else 'version_1'})"
    # The claim says nothing of pieces.
    text += f"""
in_pieces : (p : Program) → HasThese p → All (IsDone p instances made) below → Reached p instances header callee start → IsDone p instances made id
in_pieces p has others reached_0 =
    let known = only_so p instances made below others in
{joined}    ended_wider p instances (wider p has) header begins last_names {end} callee _ ended reached_{len(pieces)}
"""
    with open(f"{out}/src/Long.antt", "w") as file:
        file.write(text)
    found = {it["name"]: it for it in run("Long")[1]["declarations"]}
    refused = {name: it["errors"][:1] for name, it in found.items() if it["status"] != "admitted"}
    limit = "in_one" in refused and refused["in_one"][0]["kind"] == "ResourceLimit"
    good = limit and set(refused) == {"in_one"}
    cost = [found[f"piece_{number}"]["steps"]["kernel"] / 1e6 for number in range(len(pieces)) if f"piece_{number}" not in refused]
    print(f"A way too long for one declaration: {story.name}, its {count} steps and {more} that each drop a label, {ways[module] + more * large} statements\n"
          f"   in one declaration: {'past the limit of steps' if limit else 'NOT refused by the limit: ' + str(refused.get('in_one', found['in_one']['steps']))[:500]}\n"
          f"   in {len(pieces)} pieces: {'accepted' if set(refused) <= {'in_one'} else 'WRONG: ' + str(refused)[:1500]}, {sum(cost):.0f} million steps, at most {max(cost, default=0):.0f} million in one declaration")
    return good


def main():
    options, words = [word for word in sys.argv[1:] if word.startswith("--")], [word for word in sys.argv[1:] if not word.startswith("--")]
    if len(words) != 2 or words[0] not in KERNELS or set(options) - {"--changed", "--long"} or ("--long" in options and words[0] != "f32_pixel"):
        sys.exit(__doc__)
    kernel, out = words[0], os.path.abspath(words[1])
    given_path, kept, entry = KERNELS[kernel]
    given_path, checked = f"{root}/out/{kernel}/{given_path}", f"{root}/out/launch_derive"
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(f"{out}/src")
    told = record.stories(given_path, f"{out}/recorded", KERNEL)
    verdict, output = cut.File(given_path), cut.File(f"{out}/recorded/usual.mir")
    given, made = ({str(id): data for id, data in file.functions.values()} for file in (verdict, output))
    with open(f"{checked}/right/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    mounts["Derive"] = f"{checked}/right"
    check.refinement.project(out, "Renderer", mounts)
    ours, sources = {story.id for story in told}, {story.source for story in told}
    with open(f"{out}/src/Kernel.antt", "w") as file:
        file.write(common([(id, given[id]) for id in given if id in sources], [(id, made[id]) for id in made if id in ours], verdict.declarations.values(), lines([f"({story.id}, {callee_of(story)})" for story in told if story.id != story.source])))
    done, steps, whole, stories = {story.id: story for story in told}, [], {}, {}
    for number, story in enumerate(told):
        data, text, its_steps, is_whole = modules_of(number, story, story.source in given, done)
        for module, its_text in ((f"Way_{number}", data), (f"Function_{number}", text)):
            with open(f"{out}/src/{module}.antt", "w") as file:
                file.write(its_text)
        steps += its_steps
        whole[f"Function_{number}"], stories[f"Function_{number}"] = is_whole, story

    with open(f"{out}/src/Lib.antt", "w") as file:
        file.write("mod Renderer where\n\n" + "".join(f"pub mod {module}\n" for module in
                                                      ["Kernel", *(f"Way_{number}" for number in range(len(told))), *stories, "Together", "Whole", "Joined", "Long", *(f"Changed_{kind}" for kind in CHANGED_KINDS)]))
    # A cache of its own, which has the checkers and no step.
    shutil.copytree(f"{checked}/cache", f"{out}/cache")

    def run(module):
        said = subprocess.run(["antt", "report", f"{out}/src/{module}.antt"], capture_output=True, text=True, env={**os.environ, "ANTT_CACHE_DIR": f"{out}/cache"})
        try:
            return module, json.loads(said.stdout)
        except ValueError:
            sys.exit(f"{module}: AnTT gave no report\n{said.stderr[-2000:]}")

    run("Kernel")
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        # The longest first
        reports = dict(pool.map(run, sorted(stories, key=lambda module: -os.path.getsize(f"{out}/src/{module}.antt"))))
    found = {module: {it["name"]: it for it in report["declarations"]} for module, report in reports.items()}

    # A refusal has to be the checker's no: that `refl` doesn't show the test to give `true`. Nothing else may be wrong.
    tests = {(step.module, step.label) for step in steps if step.label}
    fine = lambda module, name: found[module].get(name, {"status": "absent"})["status"] == "admitted"
    wrong = [f"{module}.{name}: {it['status']} {it['errors'][:1]}" for module, names in found.items() for name, it in names.items()
             if it["status"] != "admitted" and not ((module, name) in tests and it["errors"][0]["kind"] == "TypeMismatch") and not (name == "done" and it["errors"][0]["kind"] == "DependsOnUnadmitted" and any(step.module == module and not fine(module, step.label) for step in steps))]
    # A test that AnTT didn't compute to its end says nothing of the step.
    wrong += [f"{module}.{name}: not computed to the end: {it['errors'][0]['message'][:300]}" for module, names in found.items() for name, it in names.items()
              if it["status"] != "admitted" and it["errors"] and "write the line `unfolding" in it["errors"][0]["message"]]
    wrong += [f"{module}.{name}: not there" for module, name in tests if name not in found[module]]
    wrong += [f"{module}: rests on an axiom" for module, report in reports.items() if report["verdict"] == "accepted:with-axioms"]
    if wrong:
        sys.exit("\n".join(["what this script wrote doesn't check:", *wrong[:10]])[:4000])

    for step in steps:
        step.taken = step.label is not None and fine(step.module, step.label)
    report_steps(steps, found)
    good, counts, ids = report_functions(out, stories, whole, steps, fine, run)
    good &= report_rest(kernel, out, stories, verdict, output, kept, entry, ids)
    if ids == {story.id for story in told}:
        good &= join(kernel, out, entry, mounts, run)
    if counts != KNOWN[kernel]:
        print(f"NOT the counts that are known, {KNOWN[kernel]}: {counts}. If they are better, put them in KNOWN")
        good = False
    if "--changed" in options:
        good &= try_changed(out, stories, steps, run)
    if "--long" in options:
        good &= try_long(out, stories, steps, run)
    sys.exit(0 if good else 1)


if __name__ == "__main__":
    main()
