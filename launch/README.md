# From Rattle's proof to a kernel's results

A test for M6, on `double`, and then most of the same for the ray tracer. It isn't the launch proof yet: see [what is left](#what-is-left).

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
| `thread/` | [the next part](#a-thread-of-double-and-a-launch): what one PTX thread stores, and a whole launch, for `double` |

`gives_the_contract` starts from the compiler's goal for `double`, `goals.double`, word for word. The compiler proves that goal in the same step in which it
checks this file. It doesn't let a file in `proofs/` name its proof, so the goal is a premise here.

## Run it

```bash
source ~/rattle-gpu-env/env.sh
python3 launch/check.py out/launch
```

It takes half a minute on 4 cores and ends with `ALL PASS`. It isn't part of `scripts/check.sh`.

## A thread of `double`, and a launch

`thread/` goes from the PTX to those runs (E73): if a thread of `double.ptx` that the driver started has ended, its element holds the context times its index. Then it goes from one thread to all of them (E74): when a whole launch has ended,
in whatever order its threads went, each element holds that, and nothing else in shared memory has changed.

| File | What it has |
|---|---|
| `thread/Statement.antt` | the claim, and all that it assumes |
| `thread/Example.antt` | a thread that meets all of that, with its whole run |
| `thread/Following.antt` | **for any kernel:** what is proved of a thread (C34) is followed along one run of it, and MIR's moves are gathered as a run of MIR's machine. `Keeps` and `Stays` are what a program has to show for that |
| `thread/Quiet.antt` | `Keeps` and `Stays`, for a thread that calls nothing and only loads |
| `thread/Memory.antt`, `Main.antt`, `Double.antt` | what the program for one call does in MIR, before and after the kernel's code runs, and in it |
| `thread/Start.antt` | the thread meets what C34 asks, with that program on MIR's side |
| `thread/Ending.antt` | nothing changes after the end, and the result is the number in the element |
| `thread/Ready.antt` | all of that put together, for a thread before it starts |
| `thread/Theorem.antt` | `is_a_run_of` and `is_right`, the claim |
| `thread/Model.antt` | **for any kernel:** the model of a launch: threads whose instructions go in any order, shared memory, and a stack for each |
| `thread/Launches.antt` | the two claims about a launch of `double`, and all that they assume |
| `thread/Touching.antt` | **for any kernel:** an instruction depends only on the registers and the bytes that it reads, and changes only those that it writes |
| `thread/Together.antt` | **for any kernel:** if each thread alone may always go on and keeps to its places, and the places are apart, each thread of a launch is where it would be alone |
| `thread/Entering.antt` | **for any kernel** with an entry of C34's: each thread alone may always go on, and keeps to its places |
| `thread/LaunchTheorem.antt` | `gives_all` and `is_fine`, the two claims |
| `thread/LaunchExample.antt` | a launch of four threads, in turns, that meets all that step 3 assumes, with its whole run |
| `thread/Calling.antt` | **for any kernel:** `Keeps` and `Stays` for a thread that calls functions, stores and has blocks on its stack. Three claims (E75) |
| `thread/Blocks.antt`, `Kept.antt` | the proof of the first two: what one operation does to memory, and where it reads and writes |
| `thread/Asking.antt`, `Trees.antt` | the proof of the third: what each statement of MIR may ask for, and what a whole tree of them may |
| `thread/CallingExample.antt` | a small kernel with a call and two blocks that meets all that they assume, and what they say of it |
| `thread/Starting.antt` | **for any kernel:** how a thread starts when its context is a static of Rattle's program. `IsLaunched` is what the driver sees to |
| `thread/Placed.antt`, `Started.antt` | the proof: what upstream's `initial_memory` leaves, and all that a thread then has (E76) |
| `thread/Reaching.antt` | **for any kernel:** what `main` does up to the kernel's call, as steps of MIR's machine |
| `thread/Naming.antt` | **for any kernel:** from the proof that rattle-ptx writes to what `Starting.antt` takes |
| `thread/StartingExample.antt` | a thread of a small kernel, for which what the claim says is shown without it, and handed to the theorem behind C34 |
| `thread/Stored.antt` | **for any kernel:** what a thread leaves in its element of the array, the claim |
| `thread/Resting.antt`, `Answered.antt` | the proof: nothing changes after a thread's end, and the claim for any kernel (E77) |
| `thread/StoredExample.antt`, `AnsweredExample.antt` | a thread of a small kernel with its whole run of 67 instructions, and the theorem applied to it |
| `thread/Prepared.antt` | what following one thread takes, for `Answered` and `Launched` |
| `thread/Launching.antt`, `Launched.antt` | **for any kernel:** what a whole launch leaves in memory, and what its threads touch. The claims, and the proof (E79) |
| `thread/LaunchingExample.antt`, `LaunchedExample.antt` | a launch of a small kernel with its whole run, 4 threads, 3 results and 211 instructions, and the theorem applied to it |
| `thread/check.py` | checks all of it, and that sixty-seven changed versions are refused |

```bash
python3 launch/thread/check.py out/refinement out/launch_thread
```

It takes half a minute and needs `out/refinement`, which `scripts/check.sh` leaves.

## The ray tracer

`ray_tracer/` does the same for `pixel_kernel`. The context is a scene with any number of things and any noise.

| Part | What it has |
|---|---|
| `ask/` | `ask(&scene, at, red, green, blue)`, in Rattle: 1 if the kernel gives that color. The compiler proves its contract from the kernel's |
| `one_call/src` | a program that calls `ask` on a scene that it is lent, only so that the compiler states what `main` may use. Its allocator has no state and refuses each request |
| `one_call/proofs/Refusing.antt`, `Replacing.antt` | that allocator, and other bodies for the methods of `Global`, which use no static |
| `one_call/proofs/Statics.antt` | a host for a thread on a GPU, as `double` has it, and what a program's statics are |
| `one_call/proofs/Sharing.antt`, `Arrays.antt` | structs, `Vec`s and arrays in memory that is only read can be shared |
| `one_call/proofs/Scene.antt`, `Whole.antt` | the same for the scene and each of its parts |
| `one_call/proofs/Numbers.antt`, `Lending.antt` | a scene as numbers, the three statics that hold it, and what a thread gets from them |
| `one_call/proofs/Launch.antt` | the MIR of `main`, its proof, and `caller_is_proved`: the crate is proved, for any scene, index and color |
| `one_call/proofs/Closing.antt` | `closing`: if the linker's checks and loading hold, a run that gives 1 shows a color that the contract allows, and no run does anything undefined |
| `one_call/proofs/Loads.antt` | the program loads for any scene whose numbers fit their types, and `alone`: the same as `closing`, with loading proved |
| `one_call/proofs/Example.antt` | a scene that meets the assumptions about its size and the index |
| `one_call/proofs/Given.antt` | the bits of a `Scene`, and the proof that Rattle reads the scene back from them |
| `given.py` | has `launcher/pixel_launch.c` put a scene in memory, on a fake driver, and compares its bytes with AnTT's |
| `check.py` | has the compiler check all of these. It needs `out/proved/pixel`, which `scripts/check.sh` leaves |
| `thread/` | how a thread of the real kernel starts, for every scene, index and color (`Linked.antt`), and a thread for one pixel that does (`Example.antt`). `Stores.antt` has the claim about what it stores, and `Answers.antt` the proof. `thread/check.py` checks all of it, and refuses twenty-six changed versions. `Joined.antt` takes the linker's program to it (E78). `Pictures.antt` has the claim about a whole launch, and `Painted.antt` the proof (E79) |
| `quiet.py` | checks that no function of this program asks for an atomic access, a fence or an exposed pointer, on what `statics.py` left |
| `statics/`, `statics.py` | the statics that a verdict has of this program, and of one that owns a scene |
| `unfinished/` | the scripts, Bazel rules and commands for the link, which `antt-core` accepts. It isn't part of `check.py`, since it needs the library proved from source |

```bash
source ~/rattle-gpu-env/env.sh
python3 launch/ray_tracer/check.py out/proved/pixel out/launch_ray_tracer
```

It takes 20 seconds and ends with `ALL PASS`. It also checks that nine changed versions are refused. `statics.py`, with the same first argument and a folder of its own, takes half a minute.

## What is left

Steps 1 to 4 are done (E69, E73, E74, E79, E82), and step 5 is left. The goal is `specs.Launched` in `gpu/specs/Lib.antt`, which M5 takes from an axiom written by hand: each pixel is one that `pixel_kernel`'s contract allows for its index. M6 is done when no hand-written axiom remains in M5
([the roadmap](../docs/ROADMAP.md)).

### Four findings

1. **Why the last link step failed.** `unfinished/closure.py` also collected the library's `typing` caches, which hold other versions of modules that the verdict has. Without them `antt-core` accepts all the modules that the term reaches (E69).
2. **The heap's statics aren't on a GPU.** `Starts.in_sync` in `refinement/src/Thread.antt` asks that the GPU's memory agree with all of the MIR program's memory. The linked program has 16 statics besides the scene's: the kernel's 2 tables, 1 of `alloc`'s, and 13 that come with the default heap.
   No launch puts those 13 there, so a theorem about this program would say nothing about a real launch.
   **A refusing `#[global_allocator]` isn't enough (E69).** The `heap` crate goes, with its 12 statics and all thread locals. Besides the two tables, two statics remain:
   - `alloc::alloc::LEDGER`, one writable byte that is 0. No GPU has it.
   - The allocator's own static. It has no bytes, so `in_sync` asks nothing about it.

   No program that calls this kernel gets rid of `LEDGER` by its own code. The scene has a `Vec<Thing>`, whose type names `impl Allocator for Global`. The verdict links that impl's four methods, though none is among the kernel's 88 functions, and each of them starts with `&LEDGER`.
   **So those four have other bodies here, and then both statics are gone.** The linker takes a function by its id and its contract. `Replacing.antt` has bodies that refuse, with proofs of `alloc`'s own contracts. `unfinished/trim.py` takes upstream's `alloc` without the four, their four helpers and `LEDGER`,
   and `antt-core` accepts what is left. Upstream isn't changed, and nor are the kernel's 88 functions.
3. **Linux's loader adds three statics to each run,** for the program's arguments and environment (upstream's `logic/linux/inputs/src/Inputs.antt`). Without the heap no crate needs Linux, so the crates are linked on the host that `double` has, whose loader adds nothing.

4. **The scene has to load.** A static's list of types may name only earlier ones. The scene's named later ones, so the program never started, and nothing noticed until loading was computed. A theorem that assumes loading, or a start, needs an example for which that is proved.

### The steps

The risky parts come first. At each **stop**, report before going on.

1. **Finish the link.** Done (E69): `Final.alone`, for every scene that fits, with the kernel's tables and the scene's three as the only statics.
2. **From a thread to a run, on `double` first.** Done for `double` (E73). This was the biggest risk. The lemma: if a PTX thread that `RunsThread` covers ends, some run of the MIR program ends with the value that it stored.
   - It goes as planned, by [`thread/`](#a-thread-of-double-and-a-launch). None of it needed a change upstream or in `Thread.antt`.
   - **What `pixel_kernel` needs beyond it** is `Keeps` for a thread that calls functions and has blocks on its stack: that MIR's memory stays well-formed through each call, store and stack block, and that no function of the program makes an atomic access or looks for an exposed pointer. `Quiet.antt` is only for a thread that loads. Also the start with the scene's three statics and two tables in memory, and a result that is a struct.
   - **The `Keeps` and `Stays` that it needs are proved for any kernel** (`thread/Calling.antt`, E75). So is the start (E76). So is what a thread stores, the struct included (E77). See [below](#a-thread-that-calls-stores-and-has-blocks).
   - By induction on upstream's `Reaches` (`compiler/backend/refinement/function/src/Simulation.antt`). Our own proofs use only `by_instruction`, `by_step`, `by_memory`, `assumes` and `faults`. The other cases have to be ruled out, or answered with "no other thread changed anything". `never_faults` rules out `faults`.
   - MIR's steps before and after the kernel's call, in `main` and `ask`, are run in AnTT.
   - Upstream's `compiler/backend/refinement/threads/src/Theorem.antt` proves the like for a Linux process. It wants every function of the program implemented, so it can't be used whole. Its lemmas on a thread's own memory accesses may help.
3. **The launch model and its lemma.** Done for `double` (E74). Blocks of 128 threads over shared memory, in any order, each thread with a stack of its own.
   - `thread/Launches.antt` has it, for `double`: `GivesAll`, what comes out, and `IsFine`, that no thread traps or touches what another writes. `thread/Model.antt` is the model. The project's owner reviewed both before the proof.
   - `Touching`, `Together` and `Entering` say nothing of `double`. **What `pixel_kernel` needs beyond them** is what step 2 lists, with `Stays` beside `Keeps`: where it reads, and that it writes nothing of MIR's memory but blocks on its own stack.
   - Each index below the count has exactly one thread. M5's `no_wrap` gives that.
   - Threads don't disturb each other. A thread may write only its own stack, or what MIR wrote (`is_writable`), and all that MIR has in shared memory is read-only. The store at the end goes to the thread's own element.
4. **Join them,** for `double` and then for the ray tracer. The numbers that `launch_pixels` gets stand for the scene in memory (`scene_of` against `SceneBits`), and the conclusion is `specs.Launched` itself.
5. **The axiom's text.** rattle-ptx writes the import's `requires` and `ensures` from the kernel's signature and clauses, and `scripts/check.sh` fails if `gpu/src/lib.rt` or `gpu/axioms.txt` differs. For Rattle it stays an axiom, since a verdict can't see into C code. What changes is that its text
   is generated, and that AnTT proves it from the list below.

Each theorem needs an example that meets all that it assumes, as `refinement/src/EntryExample.antt` does. If `Thread.antt` has to say more, ask first, since it is a trusted statement. The numbers from E83 to E89 are free for the steps that are left.

### A thread that calls, stores and has blocks

`thread/Calling.antt` has three claims. `IsKept` is what holds at each moment: MIR's memory is well-formed, all of it that isn't on the thread's own stack is as it was at the start, and the thread will ask for nothing but plain accesses.

1. **`KeepsMemory`:** if that holds, it still does after a choice, a call, a return, a load, a store, or a stack block that comes or goes.
2. **`StaysInside`:** the thread reads only its stack and what MIR had at the start, and writes only its stack.
3. **`AsksForNothing`:** a program asks for no atomic access, no fence and no exposed pointer if none of its functions has an intrinsic for that. A test of its MIR's text says so (`is_quiet`). All 122 functions that a verdict links for `one_call` pass (`ray_tracer/quiet.py`).

They assume that memory is well-formed at the start, that everything in it that isn't on the stack is read-only, and that the program has no foreign code and no thread locals.

- **The first two follow no code.** They look at what one operation does to memory, so the 88 functions, their calls and their loops need no proof of their own.
- **`Stays` had to change.** MIR may put a stack block in the stack's *shadow*, at addresses from 2^63 up, for a proof that keeps it in registers. `Stays` asked that a thread may write wherever MIR does, and no launch allows that there. It now asks this only of addresses below 2^47, and says that a new block lies on the stack.
  The proofs for `double` use the new one, and what they claim is as it was.
- **None of this is trusted.** It is what `Following.antt` and `Entering.antt` ask for.

`thread/CallingExample.antt` tries them on `outer` of `refinement/src/Example.antt`, which keeps its index in a block and calls `line`, which has a block of its own. Its MIR is run up to the moment when both are there.
What the first claim says of memory then is also shown without it.

### How a thread of the ray tracer starts

`thread/Starting.antt` states it for any kernel, and `thread/Started.antt` proves it (E76). `ray_tracer/thread/Linked.antt` has it for `pixel_kernel`.

- **`IsLaunched` will be assumed by the final theorem,** as what the driver and `launcher/pixel_launch.c` see to. It says nothing of structs. The scene in memory is `initial_memory` of Rattle's own program: a block for each static, where the driver put it, with the bytes that Rattle's layout gives. So no layout is written by hand in what is trusted.
- **`OneCall` and `HasCalled` are about the program for one call.** For the ray tracer they follow from a list of closed facts, `IsLinked`, that step 4 has to show of the linked program: it has the kernel's functions, types and tables, its statics are only read, and `main` gets to the kernel's call.
- **`HasStarted` is what follows:** all that C34, `Following.antt` and `Calling.antt` ask of a start.

`ask` calls the kernel before anything else, so no block is on the stack then, and memory is the five statics.

`ray_tracer/thread/Example.antt` has the scene of `one_call/proofs/Example.antt` in memory, with the bytes as the C structs of `launcher/pixel_launch.c` give them. AnTT finds that Rattle's layout has the same, for all 172 bytes of the scene and the 2,728 of the tables.
**rattle-ptx's proof of a kernel says which function its entry calls** (`entry_names`). It used to say only that there is an entry for one of them.

```bash
python3 launch/ray_tracer/thread/check.py out/refinement out/launch_statics out/launch_thread out/pixel_thread
```

It takes a few seconds, after `launch/thread/check.py` and `launch/ray_tracer/statics.py`.

### What a thread of the ray tracer stores

`thread/Stored.antt` states it for any kernel, and `ray_tracer/thread/Stores.antt` for `pixel_kernel`, and the project's owner reviewed it. `thread/Answered.antt` proves it for any kernel, and `ray_tracer/thread/Answers.antt` for `pixel_kernel` (E77).

**The claim, `IsRight`:** if a thread that the driver started has ended, and its index is below the launch's count, then the kernel's contract allows what its element of the array holds. Its two premises are Rattle's proof about the program for one call (`IsProved`, which E69 has for the ray tracer) and that the thread is done (`IsDone`).

- **A question** is a program that calls the kernel once and asks whether it gives one answer. The answer is read from the thread's own bytes at its end. For `double` it was a number, and here it is a color: three bytes, red first (`color_at`).
- **Trusted** are how an answer is read, what a run of a thread is, and `IsLaunched`. What a proof needs of a kernel besides (`HasProof`, `Asks`) isn't.
- **How the proof goes:** as for `double`. MIR keeps up with the thread by C34, along the thread's own run, and that is a run of the program that asks about the very color that the thread stored. It can't fault, so it says yes.
- **A kernel's entry has to end at its `ret`** (`ends_at_ret`), which AnTT finds by running it. The model of PTX has a step after the last `ret`, so the proof shows that nothing changes there.
- A thread of `pixel_kernel` runs for tens of millions of instructions, too many for AnTT. So the example with a whole run is `outer`, a small kernel with a call, two stack blocks and a table. It stores 164.
- For `pixel_kernel`, `Example.antt` shows that Rattle lays a color out as `color_at` reads it, and `Reaches.antt` that `ask` says yes to a color exactly when it is the one that `main` asked about. `Colors.antt` goes the other way: whatever has bytes as a color is a color with those parts.

### The linked program

`ray_tracer/thread/Joined.antt` and `ray_tracer/unfinished/join.py` join this with `Final.alone` (E78). `Final.threads` has no premise left about the program or its proof: only the scene's size, the driver's part and the thread's run.

- **The kernel's proof stands beside the MIR of the program that is linked.** It first stood beside another program's, whose list of types is larger, and then the linked one doesn't have all that the proof is about. The PTX and the proof's text are the same.
- `check.py` has AnTT decode the kernel's MIR once and writes it down as `Decoded`, since `antt-core` can't open the decoder. AnTT checks that it is that MIR.

Step 4 ends with the promise of `launch_pixels`, [below](#the-promise-of-launch_pixels).

### A launch of the ray tracer

`thread/Launching.antt` states it for any kernel, and `ray_tracer/thread/Pictures.antt` for `pixel_kernel`, and the project's owner reviewed it. `thread/Launched.antt` proves it for any kernel, and `ray_tracer/thread/Painted.antt` for `pixel_kernel` (E79). It says of any kernel what `Launches.antt` says of `double`, over the same `Model.antt`.

- **What comes out (`GivesAll`):** when all threads have ended, in whatever order they went, each element holds an answer that the contract allows for its index, and nothing else in shared memory has changed.
- **What happens on the way (`IsFine`):** no thread traps, and each touches only its own stack, the program's statics and its own element. So none touches what another writes.
- **`IsALaunch` is trusted.** Besides each thread's `IsLaunched` it asks that the threads have their own numbers, that there are enough and at most 2^32, and that the array is apart from the statics and the stacks.
- `LaunchingExample.antt` runs a launch of `outer`. Its first version had the scene of `StartingExample`, for which `outer` is defined at the index 21 only. Its threads read outside the table, and the test of what they touch found that.
- `PictureExample.antt` has a launch of 128 threads for the four pixels of the example's scene, which meets `IsALaunch`. `antt-core` accepts that for the linked program (`Final.example_launch`), and the claim for every scene that fits (`Final.pictures`).

### The promise of `launch_pixels`

`Final.LaunchPixels` in `ray_tracer/unfinished/join.py` states it, and the project's owner reviewed it. `Final.launch_pixels` there is the proof, which `antt-core` accepts (E82).

**The claim:** if `launch_pixels` gives 0 only when `MayGiveZero` holds, then `specs.Launched (specs.scene_of things noise view) out` holds, for all arguments whose numbers fit their types. Both are M5's own, from `gpu/specs/Lib.antt`, so this is what the axiom in `gpu/src/lib.rt` ensures.

- **`MayGiveZero` is trusted** (`ray_tracer/thread/Promises.antt`): the picture has no pixels, or the kernel was launched for all of them as `IsALaunch` says, the launch has ended, and `out` is a copy of the array. A launch is for fewer than 2^31 things and throws of noise, as Rattle's proof is (E69).
- **`scene_bits` is trusted** (`ray_tracer/one_call/proofs/Given.antt`): that `launcher/pixel_launch.c` puts these bits of the scene in memory. `reads_the_scene` there proves that Rattle reads the same scene back, so `scene_bits` can't be about another one.
- **`pixel_launch.c` refuses a larger scene,** where it would launch. The axiom has no such limit, and the launcher didn't refuse one before.
- `ray_tracer/thread/Promised.antt` goes from the launch's picture to the copy of it.
- It rests on excluded middle, as `Launched` itself does since M5 (`Holds`).
- `ray_tracer/given.py` runs `pixel_launch.c` on a fake driver, for the scene of `Example.antt`, and finds the bytes that AnTT has. `antt-core` accepts that those arguments stand for that scene (`Final.example_given`), and that the launch of `PictureExample.antt` is about its bits (`Final.example_given_launch`).

### What stays assumed

Of the driver and the GPU, even when M6 is done:
- It starts each thread once, with the right parameters and thread numbers, and returns 0 only when all have ended.
- When it starts, memory holds the scene's bytes and the tables. The array is aligned, writable and apart from both.
- Each thread has enough stack, and nobody else writes to it.
- **The context and the stacks lie from 4096 up to 4096 below 2^47.** Upstream's model of memory asks that. Nobody has checked where a real driver puts them.
- **A GPU behaves like `thread/Model.antt` when no thread touches what another writes.** In the model an instruction is done at once and each thread sees what it stored, which PTX doesn't promise. That no thread touches what another writes is proved for `double` (`is_fine`), and that this is enough is assumed.
- ptxas and the hardware do what the PTX model says, `launcher/pixel_launch.c` does its part, and other programs leave this memory alone.

### What M5 and M8 give

- `gpu/specs/Lib.antt` has the conclusion, `Launched`, and `scene_of` and `threads`, so there is no statement to invent for it.
- `gpu/test.py` compares the scene's layout in `launcher/pixel_launch.c` with Rattle's own bytes. That backs the assumption about the scene in memory, as a test.
- E81 compares the model of PTX with a GPU, on 314 random programs.

### The link

The commands are in [`ray_tracer/unfinished/`](ray_tracer/unfinished/README.md).

- **The proofs in the installed toolchain can't be used for it.** Its library files hold statements without their proofs, which upstream's `antt-core` doesn't read. `antt check` reads such files only from its own build of AnTT.
- **So the library is proved again from source,** in a copy of upstream. That takes 17 minutes with one job, and then the link 1 minute.
