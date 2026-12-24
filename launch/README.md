# From Rattle's proof to a kernel's results

A test for M6, on `double`, and then most of the same for the ray tracer. It isn't the launch proof, and M6 is paused: see [what is left](#what-is-left).

Rattle proves a kernel's contract in its own logic. Its theorem about what a program really does covers only `main`. So nothing upstream says directly:
if the MIR of `double` gives `v` for a context and an index, then `v` meets `double`'s contract. This folder gets that from the compiler's proof, with
upstream as it is.

## How

It makes a small program for one call, in MIR:

```rust
static CONTEXT: u32 = c;

fn main() -> u8 {
    (double(&CONTEXT, i) == v) as u8
}
```

`main`'s contract is: if it gives 1, then `v` is what `double`'s contract asks for. Its proof uses that contract, and nothing about `double`'s body.
Upstream's linker joins it with what the compiler proves of `double`, and gives a theorem about each run of the whole program. That holds for every
`c`, `i` and `v`. So for a result that a thread gives, take the program that asks about that result.

The context is in read-only memory, as a thread on the GPU finds it.

| File | What it has |
|---|---|
| `double/proofs/Code.antt` | the MIR of `main` and of `double`. AnTT compares `double`'s with the compiler's |
| `double/proofs/Launch.antt` | `main`'s proof, the program, and `gives_the_contract` and `never_faults` about its runs |
| `runs/Runs.antt` | two runs of the program: 1 for the right result, and 0 for another |
| `scene/` | a `Vec` can be shared from memory that is only read, the first step for the ray tracer's scene |
| `check.py` | checks all of this, and that nine changed versions are refused |

`gives_the_contract` starts from the compiler's goal for `double`, `goals.double`, word for word. The compiler proves that goal in the same step in which it
checks this file. It doesn't let a file in `proofs/` name its proof, so the goal is a premise here.

## Run it

```bash
source ~/rattle-gpu-env/env.sh
python3 launch/check.py out/launch
```

It takes half a minute on 4 cores and ends with `ALL PASS`. It isn't part of `scripts/check.sh`.

## The ray tracer

`ray_tracer/` does the same for `pixel_kernel`, up to the link. The context is a scene with any number of things and any noise.

| Part | What it has |
|---|---|
| `ask/` | `ask(&scene, at, red, green, blue)`, in Rattle: 1 if the kernel gives that color. The compiler proves its contract from the kernel's |
| `one_call/src` | a program that calls `ask`, only so that the compiler states what `main` may use |
| `one_call/proofs/Sharing.antt`, `Arrays.antt` | structs, `Vec`s and arrays in memory that is only read can be shared |
| `one_call/proofs/Scene.antt`, `Whole.antt` | the same for the scene and each of its parts |
| `one_call/proofs/Numbers.antt`, `Lending.antt` | a scene as numbers, the three statics that hold it, and what a thread gets from them |
| `one_call/proofs/Launch.antt` | the MIR of `main`, its proof, and `caller_is_proved`: the crate is proved, for any scene, index and color |
| `one_call/proofs/Closing.antt` | `closing`: if the linker's checks and loading hold, a run that gives 1 shows a color that the contract allows, and no run does anything undefined |
| `one_call/proofs/Example.antt` | a scene that meets the assumptions about its size and the index |
| `check.py` | has the compiler check all of these. It needs `out/proved/pixel`, which `scripts/check.sh` leaves |
| `statics/`, `statics.py` | the program with an allocator that refuses each request, and the statics that its verdict still has |
| `unfinished/` | the last step's scripts, Bazel rules and commands. AnTT hasn't accepted what they lead to |

```bash
source ~/rattle-gpu-env/env.sh
python3 launch/ray_tracer/check.py out/proved/pixel out/launch_ray_tracer
```

It takes 15 seconds and ends with `ALL PASS`. So does `statics.py`, with the same first argument and a folder of its own, in half a minute.

## What is left

M6 stopped in step 1, at its stop point: one static remains that no GPU has (finding 2). The goal is `specs.Launched` in `gpu/specs/Lib.antt`, which M5 takes from an axiom written by hand: each pixel is one that `pixel_kernel`'s contract allows for its index. M6 is done when no hand-written axiom remains in M5
([the roadmap](../docs/ROADMAP.md)).

### Three findings

1. **Why the last link step failed.** `unfinished/closure.py` also collected the library's `typing` caches, which the run that passed didn't have. `Rattle-os-crate-link`, from the verdict's cache, imports `Rattle-os-crate-slice`. That module is in both caches with
   different contents, and `closure.py` took the library's. `antt-core` then refused `Rattle-os-crate-link.has_ids` with a `TypeMismatch`, before it came to the new term. So the attempt says nothing about that term. The files show the mix. The fix, to leave those caches out, hasn't been run.
2. **The heap's statics aren't on a GPU.** `Starts.in_sync` in `refinement/src/Thread.antt` asks that the GPU's memory agree with all of the MIR program's memory. The linked program has 16 statics besides the scene's: the kernel's 2 tables, 1 of `alloc`'s, and 13 that come with the default heap.
   No launch puts those 13 there, so a theorem about this program would say nothing about a real launch.
   **A refusing `#[global_allocator]` isn't enough (E69).** The `heap` crate goes, with its 12 statics and all thread locals. Besides the two tables, two statics remain:
   - `alloc::alloc::LEDGER`, one writable byte that is 0. No GPU has it.
   - The allocator's own static. It has no bytes, so `in_sync` asks nothing about it.

   No program that calls this kernel gets rid of `LEDGER` by its own code. The scene has a `Vec<Thing>`, whose type names `impl Allocator for Global`. The verdict links that impl's four methods, though none is among the kernel's 88 functions, and each of them starts with `&LEDGER`.
   `statics/lent.rt` never owns a scene, and its verdict takes only what it reaches of each crate. It has the same two.
3. **Linux's loader adds three statics to each run,** for the program's arguments and environment (upstream's `logic/linux/inputs/src/Inputs.antt`). `final.py` uses that loader. `double` has a host of its own without them, `known_gpu`, which proves three facts about its target. With the refusing
   allocator, the crates' link modules name no facts but those three, so that host should do here too. That is from a search of their text. Nobody has linked them with it.

### Ways past `LEDGER`

None is tested. They are for the project's owner to choose from.

- **Other bodies for those four methods, by hand in AnTT.** The linker takes a function by its id and its contract. An `allocate` that gives an error keeps that contract, and doesn't need `LEDGER`. Upstream's file for `alloc` has a proof for each item, so a smaller crate could be put together from
  the two methods of `Vec` that the kernel calls, the types, and these four. Upstream stays as it is, and so do the kernel's 88 functions. The allocator's static would go too.
- **A launch that has the byte.** The launcher would put a 0 where the model has `LEDGER`. It's one more assumption about the launch. Step 3 also gets harder: it uses that all of MIR's shared memory is read-only, and `LEDGER` is writable.

### The steps

The risky parts come first. At each **stop**, report before going on.

1. **Finish the link.**
   - Fix `closure.py` as above, and have `antt-core` check what `final.py` writes. Still to be accepted there: `Links`, the five checks about the new crate, for any scene.
   - The refusing allocator is tested (finding 2). `LEDGER` has to go before the rest is worth doing. The statics have to be the kernel's tables and the scene's three.
   - Loading is a premise of `closing`. Run the three computations that `loads_if` in `Example.antt` leaves for one scene. Then prove that a scene of any size loads, if it fits. A list of unknown length doesn't compute, so that needs a lemma.
   - Changed versions that have to be refused: another count, the two lists exchanged, another pixel, a `main` that doesn't ask, an axiom. The ray tracer has no such tests yet.
   - **Stop.** If heap statics remain, the launch has no true starting point.
2. **From a thread to a run, on `double` first.** This is the biggest risk. The lemma: if a PTX thread that `RunsThread` covers ends, some run of the MIR program ends with the value that it stored.
   - By induction on upstream's `Reaches` (`compiler/backend/refinement/function/src/Simulation.antt`). Our own proofs use only `by_instruction`, `by_step`, `by_memory`, `assumes` and `faults`. The other cases have to be ruled out, or answered with "no other thread changed anything". `never_faults` rules out `faults`.
   - MIR's steps before and after the kernel's call, in `main` and `ask`, are run in AnTT.
   - Upstream's `compiler/backend/refinement/threads/src/Theorem.antt` proves the like for a Linux process. It wants every function of the program implemented, so it can't be used whole. Its lemmas on a thread's own memory accesses may help.
   - **Stop.** On `double` this either works or shows what is missing.
3. **The launch model and its lemma.** Blocks of 128 threads over shared memory, in any order, each thread with a stack of its own. Write the statement first, **for the project's owner to review**.
   - Each index below the count has exactly one thread. M5's `no_wrap` gives that.
   - Threads don't disturb each other. A thread may write only its own stack, or what MIR wrote (`is_writable`), and all that MIR has in shared memory is read-only. The store at the end goes to the thread's own element.
4. **Join them,** for `double` and then for the ray tracer. The numbers that `launch_pixels` gets stand for the scene in memory (`scene_of` against `SceneBits`), and the conclusion is `specs.Launched` itself.
5. **The axiom's text.** rattle-ptx writes the import's `requires` and `ensures` from the kernel's signature and clauses, and `scripts/check.sh` fails if `gpu/src/lib.rt` or `gpu/axioms.txt` differs. For Rattle it stays an axiom, since a verdict can't see into C code. What changes is that its text
   is generated, and that AnTT proves it from the list below.

Each theorem needs an example that meets all that it assumes, as `refinement/src/EntryExample.antt` does. If `Thread.antt` has to say more, ask first, since it is a trusted statement. E69 is free for step 1, and E73 to E79 for the others.

### What stays assumed

Of the driver and the GPU, even when M6 is done:
- It starts each thread once, with the right parameters and thread numbers, and returns 0 only when all have ended.
- When it starts, memory holds the scene's bytes and the tables. The array is aligned, writable and apart from both.
- Each thread has enough stack, and nobody else writes to it.
- ptxas and the hardware do what the PTX model says, `launcher/pixel_launch.c` does its part, and other programs leave this memory alone.

### What M5 and M8 give

- `gpu/specs/Lib.antt` has the conclusion, `Launched`, and `scene_of` and `threads`, so there is no statement to invent for it.
- `gpu/test.py` compares the scene's layout in `launcher/pixel_launch.c` with Rattle's own bytes. That backs the assumption about the scene in memory, as a test.
- E81 compares the model of PTX with a GPU, on 314 random programs.

### What was tried for the link

The commands are in [`ray_tracer/unfinished/`](ray_tracer/unfinished/README.md).

- **The proofs in the installed toolchain can't be used for it.** Its library files hold statements without their proofs, which upstream's `antt-core` doesn't read. `antt check` reads such files only from its own build of AnTT.
- **So the library was proved again from source,** in a copy of upstream. That took 12 minutes on 4 cores, and all of it passed.
- **`antt-core` accepted all of these together:** the logic, the seven library crates, `optics`, `lemmas`, `plain_gpu`, and the verdict of `pixel_program`. That took 9.5 minutes.
- **The program linked with those crates was tried once, and refused,** for the reason above.
- `reads_array` of upstream's checker does what `Arrays.antt` does, but takes facts that only a generated proof has. A `Vec` can't go through its `ReadsAs`, which also asks that the value can be owned.
