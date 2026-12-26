#!/usr/bin/env python3
"""Checks launch/optimized: from upstream's `AreDerived`, which is what its theorem asks of an optimizer, to `IsProved`, which is what M6 asks of a program, for `walk` of kernels/calls.

usage: check.py REFINEMENT_DIR OUT_DIR        (REFINEMENT_DIR is out/refinement, which scripts/check.sh leaves; about a minute)

  - the Rattle compiler proves kernels/calls, and in the same step what walk/proofs/ says of the program that asks about a result of `walk`
  - AnTT accepts the join, with no axioms and from an empty cache, an example that meets all of its premises, and the proof that two wrong versions aren't `AreDerived`
  - changed versions of both are refused, each for the reason named here

**That the functions of tools/mir_optimize are `AreDerived` isn't checked here.** For `walk` derive/check.py does. Needs scripts/setup.sh's environment. scripts/check.sh runs it, as `m10-join`.
"""
import concurrent.futures
import importlib.util
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


launch = load("launch_check", f"{root}/launch/check.py")
thread = load("thread_check", f"{root}/launch/thread/check.py")
refinement = thread.refinement

CODE, LAUNCH, SOURCE = "proofs/Code.antt", "proofs/Launch.antt", "src/main.rt"
# As in launch/check.py: what is wrong, the file, the text and what takes its place, and what an error has to be about.
WRONG_IN_RATTLE = [
    ("the claim is another number", CODE, "walked c i = c / 2 + c / 2 / 2", "walked c i = c / 2 + 1 + c / 2 / 2", "facts.1.lower"),
    ("the claim is about 0, not 1", LAUNCH, "status ≡ 1 → v ≡ walked c i;", "status ≡ 0 → v ≡ walked c i;", "never. absurd (grind only never)"),
    ("`main` says yes without comparing", CODE, "constant (Ty.int u8) 0", "constant (Ty.int u8) 1", "Value.int u8 (pos 0)"),
    ("other MIR than the compiler's", CODE, "(copy 6) (copy 1)", "(copy 1) (copy 6)", "same_code"),
    ("`begin` isn't in the program", LAUNCH, "(contracts.begin-contract.id, src.begin), ", "", "}) refl"),
    ("a contract that says nothing", SOURCE, "        ≡ context.now / 2 + context.now / 2 / 2 + bit_xor (bit_xor index 5) index", "        ≡ result", "facts.1.lower"),
]

MODULES = ["Code", "Finished", "Join", "Walk", "Inlined", "AllRuns", "Example", "Refused"]
FILES = {module: f"{here}/walk/proofs/Code.antt" if module == "Code" else f"{here}/{module}.antt" for module in MODULES}
# The same for AnTT.
WRONG = [
    ("nothing says that the new functions are derived", "Join", "      → AreDerived (asks q index (q.read bytes at)) (functions index (q.read bytes at))", "      → Unit {0}", "in `composed`"),
    ("they are derived from another program", "Join", "→ AreDerived (asks q index (q.read bytes at)) (functions", "→ AreDerived (asks q 0 (q.read bytes at)) (functions", "in `composed`"),
    ("nothing says that the old program is proved to be right", "Join", "pub was_proved : IsProved q index Allowed", "pub was_proved : IsProved {ℓ} q index (λ _. Unit {ℓ})", "in `still_right`"),
    ("nothing says that the old program gives bytes", "Join", "    → ∥ ((code : ℕ) × (int u8 (pos code) ≡ value)) ∥₁", "    → ∥ ((code : ℕ) × (value ≡ value)) ∥₁", "in `was_safe`"),
    ("the program may have system calls", "Join", "q.system_calls name ≡ none", "q.system_calls name ≡ q.system_calls name", "in `ignores_ids`"),
    ("the contract may hold in more than one way", "Join", "pub is_a_claim : (answer : q.Answer) → IsProp (Allowed answer)", "pub is_a_claim : (answer : q.Answer) → IsProp (Unit {0})", "in `still_right`"),
    ("the exit code 2 passes for a yes", "Finished", "      → (behavior time).status ≡ exited 1\n", "      → (behavior time).status ≡ exited 2\n", "in `ended_so`"),
    ("a finished run has an end one step early", "Finished", "        since = suc it.since;", "        since = it.since;", "in `as_a_run`"),
    ("the example's `begin` gives `step` a 6", "Inlined", "assign 15 (operand (constant (int u32) 5))", "assign 15 (operand (constant (int u32) 6))", "in `copies`"),
    ("the example's copy of `step` takes its operands from `begin`", "Inlined", "      ⨾ assign 20 (extract (copy 14) 0 1)\n      ⨾ assign 18 (binary bit_xor (int u32) (copy 20) (copy 15))\n      ⨾ assign 16 (construct (generic 0) 0 [ copy 17, copy 18 ])\n      ⨾ assign 2",
     "      ⨾ assign 20 (extract (copy 3) 0 1)\n      ⨾ assign 18 (binary bit_xor (int u32) (copy 20) (copy 15))\n      ⨾ assign 16 (construct (generic 0) 0 [ copy 17, copy 18 ])\n      ⨾ assign 2", "in `copies`"),
    ("the example changes `step` and doesn't say so", "Inlined", "(cond (eqb step_id id) (some step-mir) none))", "(cond (eqb step_id id) (some inlined-mir) none))", "in `are_derived`"),
    ("the right answer is 36", "Example", "MayEnd (new 35) (main_call 104) yes []\nsays_yes = may_end (new 35)", "MayEnd (new 36) (main_call 104) yes []\nsays_yes = may_end (new 36)", "in `says_yes`"),
    ("the right `begin` can't be derived either", "Refused", "[ copy 3, constant (int u32) 6 ]", "[ copy 3, constant (int u32) 5 ]", "in `says_36`"),
    ("an axiom", "Join", """  pub keeps_proof : IsProved (with_these q functions) index Allowed
  keeps_proof = record { gives_the_contract = still_right; never_faults = still_fine }""", "  axiom pub keeps_proof : IsProved (with_these q functions) index Allowed",
     "AxiomNotAccepted: this check does not accept the axiom `OptimizedLaunch.Join.keeps_proof`"),
]


def crate_at(folder, file="", old="", new=""):
    os.makedirs(folder)
    shutil.copytree(f"{root}/kernels/calls/src", f"{folder}/src")
    shutil.copytree(f"{here}/walk/proofs", f"{folder}/proofs")
    if file:
        with open(f"{folder}/{file}") as source:
            text = source.read()
        assert text.count(old) == 1, (old, text.count(old))
        with open(f"{folder}/{file}", "w") as target:
            target.write(text.replace(old, new))
    return folder


def lay_out_thread(refined, out):
    """launch/thread as a library, which these files build on."""
    with open(f"{refined}/double/antt-project.json") as file:
        mounts = json.load(file)["mounts"]
    os.makedirs(f"{out}/thread/src")
    refinement.project(f"{out}/thread", "LaunchThread", mounts)
    for module, path in thread.FILES.items():
        shutil.copyfile(path, f"{out}/thread/src/{module}.antt")
    with open(f"{out}/thread/src/Lib.antt", "w") as file:
        file.write("mod LaunchThread where\n\n" + "".join(f"pub mod {module}\n" for module in thread.FILES))
    # Upstream's way to run a program, for the example's runs.
    tests = {name: f"{refinement.upstream}/{place}" for name, place in (
        ("RattleContractsTests", "logic/contracts/tests"), ("RattleMachineTests", "logic/semantics/machine/tests"), ("RattleLanguageTests", "logic/semantics/language/tests"))}
    return {**mounts, **tests, "LaunchThread": f"{out}/thread"}


def check(out, mounts, name, changed="", old="", new=""):
    folder = f"{out}/{name}"
    os.makedirs(f"{folder}/src")
    refinement.project(folder, "OptimizedLaunch", mounts)
    for module, path in FILES.items():
        with open(path) as file:
            text = file.read()
        if module == changed:
            assert text.count(old) == 1, (old, text.count(old))
            text = text.replace(old, new)
        with open(f"{folder}/src/{module}.antt", "w") as file:
            file.write(text)
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("mod OptimizedLaunch where\n\n" + "".join(f"pub mod {module}\n" for module in FILES))
    return refinement.antt(f"{folder}/src", f"{out}/cache")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    refined, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    all_fine = True

    def tell(what, fine, said):
        nonlocal all_fine
        all_fine = all_fine and fine
        print(f"  {what}: " + ("ok" if fine else f"WRONG\n{said[:3000]}"), flush=True)

    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        said = launch.theorem(crate_at(f"{out}/walk"), "calls")
        tell("the contract of `walk` holds of the runs of the program that asks about it, from what the compiler proves", not said, said)
        for number, said in enumerate(pool.map(lambda k: launch.theorem(crate_at(f"{out}/walk_{k}", *WRONG_IN_RATTLE[k][1:4]), "calls"), range(len(WRONG_IN_RATTLE)))):
            what, *_, about = WRONG_IN_RATTLE[number]
            tell(f"refused, {what}", "error" in said and about in said and "is not in scope" not in said.split("\n")[0], said)

        mounts = lay_out_thread(refined, out)
        code, report = check(out, mounts, "right")
        tell("the join, for any kernel and for `walk`, an example with every premise, and two wrong versions that can't be derived", refinement.accepted(code, report, "OptimizedLaunch"), report)
        for number, (code, report) in enumerate(pool.map(lambda k: check(out, mounts, f"wrong_{k}", *WRONG[k][1:4]), range(len(WRONG)))):
            what, *_, about = WRONG[number]
            tell(f"refused, {what}", code == 1 and about in report and ": Scope: " not in report and ": Parse: " not in report, report)
    print("ALL PASS" if all_fine else "FAILED")
    sys.exit(not all_fine)


if __name__ == "__main__":
    main()
