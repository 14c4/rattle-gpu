#!/usr/bin/env python3
"""Checks launch/thread: what one thread of a launch of `double` stores (M6, step 2), with its proof, and a thread that meets all that it assumes.
The same for a whole launch (step 3), and what a thread of any kernel keeps to when it calls, stores and has
blocks on its stack, with a small kernel for which it is used.

usage: check.py REFINEMENT_DIR OUT_DIR        (REFINEMENT_DIR is out/refinement, which scripts/check.sh leaves; about 20 seconds)

The whole proof has to be accepted, with no axioms. Changed versions have to be refused, each at the changed place or where the proof needs it.
"""
import concurrent.futures
import json
import os
import shutil
import sys

sys.dont_write_bytecode = True
here = os.path.dirname(os.path.abspath(__file__))
root = os.path.dirname(os.path.dirname(here))
sys.path[:0] = [f"{root}/tests/refinement", f"{root}/tools"]
import run as refinement

MODULES = ["Code", "Statement", "Example", "Following", "Memory", "Main", "Double", "Start", "Quiet", "Ending", "Ready", "Theorem", "Touching",
           "Entering", "Model", "Together", "Launches", "LaunchExample", "LaunchTheorem", "Calling", "Blocks", "Kept", "Asking", "Trees",
           "CallingExample", "Starting", "Reaching", "Placed", "Started", "Naming", "StartingExample", "Resting", "Stored", "Prepared", "Answered", "StoredExample", "AnsweredExample", "Launching", "Launched", "LaunchingExample", "LaunchedExample"]
FILES = {module: f"{root}/launch/double/proofs/Code.antt" if module == "Code" else f"{here}/{module}.antt" for module in MODULES}
# What is wrong, the file, the text in it, what takes its place, and what an error has to be about.
WRONG = [
    ("it stores 43", "Example", "(stored globals launch ended ≡ 42)", "(stored globals launch ended ≡ 43)", "in `stores_42`"),
    ("it has another index", "Example", "(index_of globals ≡ 21)", "(index_of globals ≡ 22)", "in `stores_42`"),
    ("the context is on its stack", "Example", "stack = range 65536 4096;", "stack = range 4096 65536;", "in `is_launched`"),
    ("it stops after 30 instructions", "Example", "ended = after 31 start", "ended = after 30 start", "in `runs`"),
    ("the claim is another product", "Statement", "≡ c * index_of globals\n\n", "≡ c * index_of globals + 1\n\n", "in `follows`"),
    ("PTX that multiplies something else", "Statement", "binary (arithmetic mul_lo u64) 11 3 4", "binary (arithmetic mul_lo u64) 11 3 3", "in `accepted`"),
    ("PTX that stores before the product is there", "Statement", "    mov b64 2 11,\n    st_param (integer u64) 2 retval whole,\n",
     "    st_param (integer u64) 2 retval whole,\n    mov b64 2 11,\n", "in `accepted`"),
    ("MIR that multiplies something else", "Code", "(copy 3) (copy 4)", "(copy 3) (copy 3)", "in `accepted`"),
    ("nothing says that the context is aligned", "Statement", "it.context % 4 ≡ 0", "it.context % 4 ≡ it.context % 4", "in `callers`"),
    ("nothing says that the stack is apart", "Statement", "in_range globals.stack (it.context + at) ≡ false", "in_range globals.stack (it.context + at) ≡ in_range globals.stack (it.context + at)", "in `is_free`"),
    ("an axiom", "Theorem", """pub is_a_run_of : (c : ℕ) (globals : Globals) (it : Launch) (start ended : Cpu Registers) → IsARun c globals it start ended
is_a_run_of c globals it start ended proved it_did = is_a_run c globals it start ended proved it_did""",
     "axiom is_a_run_of : (c : ℕ) (globals : Globals) (it : Launch) (start ended : Cpu Registers) → IsARun c globals it start ended", "AxiomNotAccepted: this check does not accept the axiom `LaunchThread.Theorem.is_a_run_of`"),
    ("a launch leaves 5 for index 2", "LaunchExample", "last.shared 20496 ≡ 4", "last.shared 20496 ≡ 5", "in `leaves`"),
    ("two threads have one number", "LaunchExample", "thread = who % 2;", "thread = 0;", "in `is_a_launch`"),
    ("there are too few threads", "LaunchExample", "blocks = 2;", "blocks = 1;", "in `is_a_launch`"),
    ("the array is on the stacks", "LaunchExample", "stack = range 65536 4096;", "stack = range 20480 4096;", "in `is_a_launch`"),
    ("a launch stops one round early", "LaunchExample", "last = after (rounds 13", "last = after (rounds 12", "in `all_have_ended`"),
    ("a thread may not read the context", "Launches", "(range it.context 4)", "(range it.context 3)", "in `touch_only_theirs`"),
    ("the launch's claim is another product", "Launches", "≡ c * index)", "≡ c * index + 1)", "in `gives_all`"),
    ("a thread may not write its element", "Launches", " || ltb who it.count && in_range (element_of it who) address", " || false", "in `is_fine"),
    ("nothing says that the context is apart from the array", "Launches", "in_range (array_of it) (it.context + at) ≡ false",
     "in_range (array_of it) (it.context + at) ≡ in_range (array_of it) (it.context + at)", "in `free_so`"),
    ("nothing says that the stacks are apart from the array", "Launches", "      → in_range (grid.globals who).stack address ≡ false\n\n",
     "      → in_range (grid.globals who).stack address ≡ in_range (grid.globals who).stack address\n\n", "in `gives`"),
    ("there may be too many threads", "Launches", "threads_in grid ≤ 2 ^ 32", "threads_in grid ≤ 2 ^ 33", "in `index_is`"),
    ("a thread may go on after its end", "Model", "pub goes_on : HasEnded (seen_by before who) → ⊥", "pub goes_on : HasEnded (seen_by before who) → Unit {0}", "in `safe`"),
    ("an axiom about the launch", "LaunchTheorem", """pub is_fine : (c : ℕ) (grid : Grid) (it : Launch) (first : State) → IsFine c grid it first
is_fine c grid it first proved launched = fine_there c grid it first proved launched""",
     "axiom is_fine : (c : ℕ) (grid : Grid) (it : Launch) (first : State) → IsFine c grid it first",
     "AxiomNotAccepted: this check does not accept the axiom `LaunchThread.LaunchTheorem.is_fine`"),
    ("a kernel's scene can be written", "CallingExample", "no_provenance) { writable = false }", "no_provenance) { writable = true }", "in `is_constant`"),
    ("the callee stores another number", "CallingExample", "kept_there 67608 8 42 ]\n\n", "kept_there 67608 8 43 ]\n\n", "in `gets_there`"),
    ("the callee's block is on the caller's", "CallingExample", "    performs 67608 refl refl", "    performs 67584 refl refl", "in `gets_there`"),
    ("the caller's block is off the stack", "CallingExample", "in_shadow = 2 ^ 63 + 2 ^ 15 * 67584", "in_shadow = 32768", "in `gets_to_the_shadow`"),
    ("a kernel's thread may not read the table", "CallingExample", " || in_range (range 16384 16) address\n", " || false\n", "in `may_touch`"),
    ("a fence passes the test of a program's text", "Calling", "is_quiet_intrinsic Mir.fence = false", "is_quiet_intrinsic Mir.fence = true", "in `fine_intrinsic`"),
    ("a vector's lanes pass that test, whatever they do", "Calling", "is_quiet_vector (each_lane rvalue) = is_quiet_rvalue rvalue", "is_quiet_vector (each_lane rvalue) = true", "in `fine_plan`"),
    ("nothing says that what isn't on the stack is only read", "Calling", "(block.writable ≡ false) × (is_stack block.kind", "(block.writable ≡ block.writable) × (is_stack block.kind", "in `its_own`"),
    ("nothing says that the program has no foreign code", "Calling", "→ program.foreign id arguments result ≡ node fault", "→ program.foreign id arguments result ≡ program.foreign id arguments result", "in `plain_tree`"),
    ("an axiom about memory", "Kept", """pub keeps_memory : (setting : Setting) (globals : Globals) (file : File) (first : Memory) (start : Thread)
    → KeepsMemory setting globals file first start
keeps_memory setting globals file first start ready = its_keeps setting first start ready globals file""",
     """axiom pub keeps_memory : (setting : Setting) (globals : Globals) (file : File) (first : Memory) (start : Thread)
    → KeepsMemory setting globals file first start""",
     "AxiomNotAccepted: this check does not accept the axiom `LaunchThread.Kept.keeps_memory`"),
    ("memory holds another context", "StartingExample", "(scalar_constant (Ty.int u32) 2)", "(scalar_constant (Ty.int u32) 3)", "in `holds`"),
    ("the table is where its name doesn't lead", "StartingExample", "cond (eqb id 9) 16384 8192", "cond (eqb id 9) 16400 8192", "in `holds`"),
    ("the context is on the thread's stack", "StartingExample", "cond (eqb id 9) 16384 8192", "cond (eqb id 9) 16384 65536", "in `holds`"),
    ("the program calls the kernel for another index", "StartingExample", "(operand (constant (Ty.int u32) 21))", "(operand (constant (Ty.int u32) 22))", "in `three_is`"),
    ("the context can be written", "StartingExample", "(scalar_constant (Ty.int u32) 1) no_constants));\n  writable = false;", "(scalar_constant (Ty.int u32) 1) no_constants));\n  writable = true;", "in `one_call`"),
    ("nothing says that the statics are off the stack", "Starting", "→ in_range globals.stack address ≡ false", "→ in_range globals.stack address ≡ in_range globals.stack address", "in `lies_low`"),
    ("nothing says that memory holds the statics' bytes", "Starting", "has_bytes : Agree (λ _. Unit {0}) first bytes", "has_bytes : Agree (λ _. Unit {0}) first bytes → Unit {0}", "in `starts`"),
    ("nothing says that the statics are only read", "Starting", "≡ some static → static.writable ≡ false", "≡ some static → static.writable ≡ static.writable", "in `constants`"),
    ("nothing says that the file's functions are apart", "Starting", "find_part (part.id, part.generic_args) k.parts ≡ some index", "find_part (part.id, part.generic_args) k.parts ≡ find_part (part.id, part.generic_args) k.parts", "in `contains`"),
    ("a thread of the small kernel stores 165", "StoredExample", "start ended ≡ 164)", "start ended ≡ 165)", "in `stores_164`"),
    ("it stops one instruction early", "StoredExample", "ended = after 67 start", "ended = after 66 start", "in `runs`"),
    ("its element is read somewhere else", "Stored", "stored = q.read ended.bytes (it.results + index_of globals * k.layout.size)", "stored = q.read ended.bytes (it.results + index_of globals)", "in `stores_164`"),
    ("its program asks about another answer", "StoredExample", "says_yes : root (after_call (three 164)", "says_yes : root (after_call (three 163)", "in `says_yes`"),
    ("nothing says that the kernel's entry ends at its `ret`", "Stored", "→ ends_at_ret k.entry.body ≡ true", "→ ends_at_ret k.entry.body ≡ ends_at_ret k.entry.body", "in `stores_right`"),
    ("nothing says that the program can't fault", "Stored", "(main_call q.main) faulted trace\n      → ⊥", "(main_call q.main) faulted trace\n      → Unit {0}", "in `is_a_run`"),
    ("nothing says that the thread has a result to compute", "Stored", "has_work : index_of globals < it.count", "has_work : index_of globals ≡ index_of globals", "in `is_a_run`"),
    ("nothing says that the thread has ended", "Stored", "HasEnded cpu = (cpu.registers.callers ≡ []) × (fetched file cpu.registers.now ≡ some ret)", "HasEnded cpu = (cpu.registers.callers ≡ [])", "in `is_a_run`"),
    ("a thread may go on after its end", "Resting", "ends_at_ret (instruction ∷ rest) = cond (is_ret instruction) (all_idle rest) (ends_at_ret rest)", "ends_at_ret (instruction ∷ rest) = cond (is_ret instruction) true (ends_at_ret rest)", "in `idle_from`"),
    ("an axiom about what is stored", "Answered", """pub stores_right {ℓ} : (k : Kernel) (q : Question) (placement : Placement q.declarations.target) (globals : Globals) (it : Launch) (first : Memory)
    (start ended : Cpu Registers) (Allowed : q.Answer → Type ℓ) → StoresRight k q placement globals it first start ended Allowed
stores_right k q placement globals it first start ended Allowed has_proof is_kernel ends has_all proved done =
    follows k q placement globals it first start ended Allowed
      (are_bytes k q placement globals it first start ended Allowed has_proof is_kernel ends has_all proved done)
      (is_a_run k q placement globals it first start ended Allowed has_proof is_kernel ends has_all) proved done""",
     """axiom pub stores_right {ℓ} : (k : Kernel) (q : Question) (placement : Placement q.declarations.target) (globals : Globals) (it : Launch) (first : Memory)
    (start ended : Cpu Registers) (Allowed : q.Answer → Type ℓ) → StoresRight k q placement globals it first start ended Allowed""",
     "AxiomNotAccepted: this check does not accept the axiom `LaunchThread.Answered.stores_right`"),
    ("the array of a launch lies where a static is", "LaunchingExample", "it = record { context = 8192; results = 20480; count = 3 }", "it = record { context = 8192; results = 16376; count = 3 }", "in `is_a_launch`"),
    ("two threads of a launch have one number", "LaunchingExample", "thread = who % 2;", "thread = 0;", "in `is_a_launch`"),
    ("a launch has fewer threads than results", "LaunchingExample", "  blocks = 2;", "  blocks = 1;", "in `is_a_launch`"),
    ("a thread may read its stack only", "Launching", "in_range (grid.globals who).stack address || any (has_byte address) statics", "in_range (grid.globals who).stack address && any (has_byte address) statics", "in `touch_only_theirs`"),
    ("a thread may write only another's element", "Launching", "ltb who it.count && in_range (element who) address", "ltb who it.count && in_range (element (who + 1)) address", "in `touch_only_theirs`"),
    ("the launch stops one round early", "LaunchingExample", "rounds 57 [ 0, 1, 2 ]", "rounds 56 [ 0, 1, 2 ]", "in `all_have_ended`"),
    ("the launch leaves 52", "LaunchingExample", "20496 ≡ 51)", "20496 ≡ 52)", "in `leaves`"),
    ("nothing says that the array is apart from the statics", "Launching", "≡ true\n        → in_range array address ≡ false\n", "≡ true\n        → in_range array address ≡ in_range array address\n", "in `free_so`"),
    ("nothing says that the array is apart from the stacks", "Launching", "→ in_range (grid.globals who).stack address ≡ false", "→ in_range (grid.globals who).stack address ≡ in_range (grid.globals who).stack address", "in `gives`"),
    ("a launch may have so many threads that two get one index", "Launching", "threads_in grid ≤ 2 ^ 32", "threads_in grid ≤ 2 ^ 33", "in `index_is`"),
    ("a launch needn't have a thread for each result", "Launching", "are_enough : it.count ≤ threads_in grid", "are_enough : it.count ≤ it.count", "in `gives`"),
    ("nothing says that an answer is read from its own bytes", "Launching", "→ q.read one at ≡ q.read other at", "→ q.read one at ≡ q.read one at", "in `gives`"),
    ("an axiom about a launch", "Launched", """pub launches_right {ℓ} : (k : Kernel) (q : Question) (placement : Placement q.declarations.target) (statics : Memory) (grid : Grid) (it : Launch)
    (Allowed : (index : ℕ) → q.Answer → Type ℓ) (first : State) → LaunchesRight k q placement statics grid it Allowed first
launches_right k q placement statics grid it Allowed first has_proof is_kernel ends reads has_all =
    (λ proved launched last run ended.
        (gives k q placement statics grid it Allowed first has_proof is_kernel ends reads has_all proved launched last run ended,
          nothing_else k q placement statics grid it Allowed first has_proof is_kernel ends reads has_all proved launched last run ended),
      λ proved launched. fine_there k q placement statics grid it Allowed first has_proof is_kernel ends reads has_all proved launched)""",
     """axiom pub launches_right {ℓ} : (k : Kernel) (q : Question) (placement : Placement q.declarations.target) (statics : Memory) (grid : Grid) (it : Launch)
    (Allowed : (index : ℕ) → q.Answer → Type ℓ) (first : State) → LaunchesRight k q placement statics grid it Allowed first""",
     "AxiomNotAccepted: this check does not accept the axiom `LaunchThread.Launched.launches_right`"),
    ("an axiom about the start", "Started", """pub starts_well_so : (k : Kernel) (program : Program) (main : FunctionId) (placement : Placement program.declarations.target) (position : BlockId)
    (globals : Globals) (it : Launch) (first : Memory) (start : Cpu Registers)
    → StartsWell k program main placement position globals it first start
starts_well_so k program main placement position globals it first start is_kernel one_call launched called =
    has_started k program main placement position globals it first start is_kernel one_call launched called""",
     """axiom pub starts_well_so : (k : Kernel) (program : Program) (main : FunctionId) (placement : Placement program.declarations.target) (position : BlockId)
    (globals : Globals) (it : Launch) (first : Memory) (start : Cpu Registers)
    → StartsWell k program main placement position globals it first start""",
     "AxiomNotAccepted: this check does not accept the axiom `LaunchThread.Started.starts_well_so`"),
]


def check(out, name, changed="", old="", new=""):
    folder = f"{out}/{name}"
    os.makedirs(f"{folder}/src")
    with open(f"{sys.argv[1]}/double/antt-project.json") as file:
        refinement.project(folder, "LaunchThread", json.load(file)["mounts"])
    for module, path in FILES.items():
        with open(path) as file:
            text = file.read()
        if module == changed:
            assert text.count(old) == 1, (old, text.count(old))
            text = text.replace(old, new)
        with open(f"{folder}/src/{module}.antt", "w") as file:
            file.write(text)
    with open(f"{folder}/src/Lib.antt", "w") as file:
        file.write("mod LaunchThread where\n\n" + "".join(f"pub mod {module}\n" for module in FILES))
    return refinement.antt(f"{folder}/src", f"{out}/cache")


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    out = os.path.abspath(sys.argv[2])
    shutil.rmtree(out, ignore_errors=True)
    code, report = check(out, "right")
    fine = refinement.accepted(code, report, "LaunchThread")
    print("  a thread of `double` stores the context times its index, and a launch leaves that in the array, with an example of each. A thread of any kernel stores an answer that the contract allows, and a launch leaves one for each index: " + ("ok" if fine else f"WRONG\n{report[:3000]}"))
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for (what, _, _, _, about), (code, report) in zip(WRONG, pool.map(lambda k: check(out, f"wrong_{k}", *WRONG[k][1:4]), range(len(WRONG)))):
            right = code == 1 and about in report and ": Scope: " not in report
            fine = fine and right
            print(f"  refused, {what}: " + ("ok" if right else f"WRONG\n{report[:3000]}"))
    print("ALL PASS" if fine else "FAILED")
    sys.exit(not fine)


if __name__ == "__main__":
    main()
