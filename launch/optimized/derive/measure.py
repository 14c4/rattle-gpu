#!/usr/bin/env python3
"""How long the checkers of this folder take on the steps that the optimizer makes of the `f32` pixel kernel, and which of the steps they take.

usage: measure.py CHECKED_DIR WORK_DIR OUT_DIR        (what check.py left, and kernels/f32_pixel/check.py: out/launch_derive, out/f32_pixel; about a minute on 4 cores)

Each step is tried by itself: AnTT decodes the version before and the one after, and runs the checker. So a yes says that this step is right by upstream's rules. It isn't a proof
about the kernel: the steps of the other three relations are missing, and nothing joins the steps here. The times are AnTT's own, for its kernel's part, and need an empty cache.

  - the program's own steps by kind: how many are taken, the kernel's steps and time, and the largest
  - for each refusal, what is in the step that the checkers don't cover
  - that all locals have layouts, which a proof needs once for each function
  - for the largest inlining, propagation and sweep: versions with one byte changed, which have to be refused
"""
import collections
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
from record import numbers

KERNEL = "single::pixel_kernel"
OURS = {"inline", "sweep", "propagate", "separate"}

with open(f"{here}/Walked.antt") as file:
    TEXT = file.read()
OPEN = re.search(r"unfolding Parser\.return.*?Constants\.constants_of", TEXT, re.S)[0]
PARSER = "\n".join(re.findall(r"^use Rattle\.mir\..*$", TEXT, re.M))

HEAD = f"""{PARSER}
from Derive.Stories use Renames, Step, copying, in_terms, in_version, is_renamed, is_step, local_in, propagating
from Prim.Native.Nat use suc, zero, ℕ, ◌%◌, ◌+◌
from RattleDenotation.Denotation use can_start
from RattleLanguage.Syntax use Function, Ty, bool, generic, local_types
from RattleLanguage.Target use x86_64
from RattleLanguage.Types use Declarations, instantiate
from RattlePtx.Statement use decode, decode_function, decode_types
from native.Bool use eqb
from std.Bool use Bool, cond, false, true
from std.List use List, [], ◌∷◌
from std.Option use Option, none, some
from std.Path use refl, ◌≡◌
use Steps.Types

abbrev its : Declarations
its = record {{ target = x86_64; limits = record {{ max_type_depth = 128 }}; types = decode_types Types.bytes; impls = λ _. none; any_trait = 0; thread_locals = λ _. none }}

abbrev as_version : ℕ → Option Function → Option Function → Option Function
as_version count (some header) (some f) = some (in_version header count f.body)
as_version _ _ _ = none

abbrev same_but_for_names : Option Function → Option Function → Renames → Bool
same_but_for_names (some old) (some new) names = elim (instantiate its old.generics []) [
  | some one ↦ elim (instantiate its new.generics []) [ some other ↦ is_renamed its one other names old new | none ↦ false ]
  | none ↦ false
]
same_but_for_names _ _ _ = false

abbrev starts : Option Function → Bool
starts (some f) = elim (instantiate its f.generics []) [ some terms ↦ can_start (in_terms its terms) f | none ↦ false ]
starts _ = false

abbrev changed_at : ℕ → List ℕ → List ℕ
changed_at _ [] = []
changed_at zero (byte ∷ rest) = (byte + 1) % 256 ∷ rest
changed_at (suc at) (byte ∷ rest) = byte ∷ changed_at at rest
"""


def reason(story, before, after, done):
    """What stands in a step that the checkers don't cover."""
    if re.search(r"Call\(\d+, Function\(ItemId \{ hash: \d+ \}, \[[^\]]", before):
        return "calls with generic arguments"
    called = [done[id].finished for id in re.findall(r"Call\(\d+, Function\(ItemId \{ hash: (\d+) \}, \[\]\)", before) if id in done]
    if "Switch" in before + after or any("Switch" in text for text in called):
        return "a `switch`"
    if any(re.search("Binary|Cast", x) and "Operand(Constant" in y for x, y in zip(before.split("\n"), after.split("\n"))):
        return "a computation on constants, done"
    return "?"


class Try:
    def __init__(self, module, name, kind, size, test, why="", wanted="true"):
        self.module, self.name, self.kind, self.size, self.test, self.why, self.wanted = module, name, kind, size, test, why, wanted


def tries_of(module, story, given, made, done, rng, only_changed=None):
    """The text of a module with each of the story's steps, or with changed versions after one of them, and what is tried in it."""
    size = lambda text: len(re.findall(r"^\s+[A-Z]\w+", text, re.M))
    functions = record.lines([f"({id}, {numbers(made[id])})" for id in story.inlined])
    inlined = record.lines([f"({id}, {record.lines([f'({x}, {y})' for x, y in types.items()])})" for id, types in story.inlined.items()])
    text = f"mod {module} where\n{HEAD}\nabbrev inlined : List (ℕ × List ℕ)\ninlined = {functions}\n\nabbrev header : List ℕ\nheader = {story.header}\n"
    for k, version in enumerate(story.versions):
        text += f"\nabbrev body_{k} : List ℕ\nbody_{k} = {version.data}\n"
    text += f"""
abbrev one_step : Option Function → Option Function → Option Function → Step → (count new_count : ℕ) → Bool
one_step (some header) (some old) (some new) step count new_count = elim (instantiate its header.generics []) [
  | some terms ↦ is_step its (decode_function inlined) terms (local_in (local_types header)) {inlined} step count new_count old.body new.body
  | none ↦ false
]
one_step _ _ _ _ _ _ = false
"""
    tries, others = [Try(module, "layouts", "layouts", 0, "starts (decode header)")], collections.Counter()
    first, last = story.versions[0], story.versions[-1]
    if story.id in given:
        names = record.renames(*story.renaming(story.given, first.text, story.first_terms, story.terms))
        tries.append(Try(module, "specialized", "specialize", size(first.text),
                         f"same_but_for_names (decode {numbers(given[story.id])}) (as_version {first.count} (decode header) (decode body_0)) ({names})", reason(story, story.given, first.text, {})))
    else:
        others["specialize, of a generic function"] += 1
    for k, (old, new) in enumerate(zip(story.versions, story.versions[1:])):
        if new.name not in OURS:
            others[new.name] += 1
            continue
        dead = sorted(record.assigned_in(old.text) - record.read_in(new.text)) if new.name == "sweep" else []
        how = "propagating" if new.name in ("propagate", "separate") else f"(copying {numbers(dead)})"
        test = lambda after: f"one_step (decode header) (decode body_{k}) (decode {after}) {how} {old.count} {new.count}"
        tries.append(Try(module, f"step_{k + 1}", new.name, max(size(old.text), size(new.text)), test(f"body_{k + 1}"), reason(story, old.text, new.text, done if new.name == "inline" else {})))
        if only_changed == k:
            count = len(new.data.split(","))
            # The first bytes are of a function that has nothing but this body.
            tries = [Try(module, f"changed_{at}", "changed", 0, test(f"(changed_at {at} body_{k + 1})"), wanted="false") for at in sorted(rng.sample(range(16, count), 12))]
            break
    if only_changed is None:
        names = record.renames(*story.renaming(last.text, story.finished, story.terms, story.last_terms))
        tries.append(Try(module, "finished", "finish", size(last.text),
                         f"same_but_for_names (as_version {last.count} (decode header) (decode body_{len(story.versions) - 1})) (decode {numbers(made[story.id])}) ({names})", reason(story, last.text, story.finished, {})))
    for one in tries:
        text += f"\n{one.name} : {one.test} ≡ {one.wanted}\n{OPEN}\n{one.name} = refl\n"
    return text, tries, others


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    checked, work, out = map(os.path.abspath, sys.argv[1:])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(f"{out}/src")
    program = f"{work}/out/f32_program.mir"
    told = record.stories(program, f"{out}/recorded", KERNEL)
    given = {str(id): data for id, data in cut.File(program).functions.values()}
    made = {str(id): data for id, data in cut.File(f"{out}/recorded/usual.mir").functions.values()}
    with open(f"{checked}/right/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    check.refinement.project(out, "Steps", {**mounts, "Derive": f"{checked}/right"})
    types = record.lines([f"({id}, {numbers(data)})" for id, data in cut.File(program).declarations.values()])
    with open(f"{out}/src/Types.antt", "w") as file:
        file.write(f"mod Types where\nfrom Prim.Native.Nat use ℕ\nfrom std.List use List, [], ◌∷◌\n\nabbrev pub bytes : List (ℕ × List ℕ)\nbytes = {types}\n")
    done, tries, others, rng = {story.id: story for story in told}, [], collections.Counter(), random.Random(142)
    for number, story in enumerate(told):
        modules = {f"Function_{number}": None, **({f"Changed_{k}": k for k in range(3)} if story.name == KERNEL else {})}
        for module, only_changed in modules.items():
            text, new, left = tries_of(module, story, given, made, done, rng, only_changed)
            tries += new
            others += left if only_changed is None else {}
            with open(f"{out}/src/{module}.antt", "w") as file:
                file.write(text)
    with open(f"{out}/src/Lib.antt", "w") as file:
        file.write("mod Steps where\n\npub mod Types\n" + "".join(f"pub mod {module}\n" for module in sorted({one.module for one in tries})))

    # A cache of its own, which has the checkers and no step.
    shutil.copytree(f"{checked}/cache", f"{out}/cache")
    environment = {**os.environ, "ANTT_CACHE_DIR": f"{out}/cache"}

    def run(module):
        said = subprocess.run(["antt", "report", f"{out}/src/{module}.antt"], capture_output=True, text=True, env=environment)
        return module, {it["name"]: it for it in json.loads(said.stdout)["declarations"]}

    run("Types")
    with concurrent.futures.ThreadPoolExecutor(os.cpu_count()) as pool:
        # The longest first
        found = dict(pool.map(run, sorted({one.module for one in tries}, key=lambda module: -os.path.getsize(f"{out}/src/{module}.antt") - 10**9 * module.startswith("Changed"))))

    # A refusal has to be the checker's no, and not a mistake in what this script writes.
    tried = {(one.module, one.name) for one in tries}
    broken = [f"{module}.{name}: {it['status']}" for module, names in found.items() for name, it in names.items()
              if it["status"] != "admitted" and ((module, name) not in tried or it["errors"][0]["kind"] != "TypeMismatch")]
    if broken or tried - {(module, name) for module, names in found.items() for name in names}:
        sys.exit("\n".join(["what this script wrote doesn't check:", *broken[:10]]))

    taken, refused, steps, seconds, sizes, whole, largest, unseen = (collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), {}, [])
    for one in tries:
        it = found[one.module][one.name]
        fine = it["status"] == "admitted"
        if one.kind == "changed":
            taken["changed"] += fine
            if not fine:
                unseen.append(f"{one.module}.{one.name}")
            continue
        if not fine:
            refused[one.kind, one.why] += 1
            continue
        taken[one.kind] += 1
        steps[one.kind] += it["steps"]["kernel"]
        seconds[one.kind] += it["counters"]["kernel_micros"] / 1e6
        sizes[one.kind] += one.size
        whole[told[int(one.module.split("_")[1])].name] += it["steps"]["kernel"]
        largest[one.kind] = max(largest.get(one.kind, (0,)), (one.size, it["steps"]["kernel"], it["counters"]["kernel_micros"] / 1e6))
    kinds = ["specialize", "inline", "propagate", "separate", "sweep", "finish"]
    print(f"{KERNEL} and the {len(told) - 1} functions that it leads to")
    for kind in kinds:
        of_kind = sum(count for (other, _), count in refused.items() if other == kind)
        size, cost, time = largest[kind]
        print(f"  {kind}: {taken[kind]} of {taken[kind] + of_kind} taken, {sizes[kind]} statements, {steps[kind] / 1e6:.1f} million steps, {seconds[kind]:.1f} s; the largest has {size} statements: {cost / 1e6:.1f} million, {time:.2f} s")
    print(f"  together {sum(taken[kind] for kind in kinds)} of {sum(taken[kind] for kind in kinds) + sum(refused.values())}, {sum(sizes[kind] for kind in kinds)} statements, "
          f"{sum(steps[kind] for kind in kinds) / 1e6:.0f} million steps, {sum(seconds[kind] for kind in kinds):.0f} s")
    print(f"  layouts of all locals: {taken['layouts']} functions, {steps['layouts'] / 1e6:.0f} million steps, {seconds['layouts']:.0f} s")
    print("  most for one function: " + ", ".join(f"{name} {cost / 1e6:.0f} million" for name, cost in whole.most_common(2)))
    print("  refused: " + "; ".join(f"{kind}, {why}: {count}" for (kind, why), count in sorted(refused.items())))
    print("  not tried: " + "; ".join(f"{kind}: {count}" for kind, count in sorted(others.items())))
    print(f"  the kernel's own versions with one byte changed: {taken['changed']} of {taken['changed'] + len(unseen)} refused" + "".join(f"\n    NOT refused: {name}" for name in unseen))


if __name__ == "__main__":
    main()
