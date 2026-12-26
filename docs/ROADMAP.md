# Roadmap

Run proven Rattle kernels on GPUs, with a precise and shrinking statement of what is trusted.

## The trust ladder

The project's progress is measured on this ladder, not by features.

| Level | Proven | Trusted |
|---|---|---|
| **0** | The kernel's MIR (safety and contract), by Rattle | rattle-ptx, ptxas, the driver, the GPU, the CUDA host API, one hand-written axiom per kernel |
| **1** | Plus: the launch lemma (n independent calls = a loop) in AnTT, and the axiom generated from the kernel's own contract | The same minus the hand-written axioms |
| **2** | Plus: **the PTX refines the kernel's MIR**, checked per kernel in AnTT against a formal semantics of single-thread PTX | That PTX semantics (validated on hardware by differential testing), ptxas, the driver, the GPU |
| **3** | Down to machine code | The GPU only. Blocked on NVIDIA (SASS is undocumented), possible on AMD (published ISA) |

Map kernels keep Level 2 within reach: each thread is sequential, so the PTX semantics needs no memory model.

**Current level: 1, for the pixel kernel.** What the launch's axiom promises is the kernel's own contract by name, and AnTT proves it (P15). The work went to Level 2
first: 47 small kernels and all 88 functions of the pixel kernel have a proof from MIR to PTX (CLAIMS.md, C20 and C24). So
has the `.entry` around each of them (C34). The launch is proved for the pixel kernel and for `double` (P10, P14).

## Milestones

Each milestone ends on its completion criterion. Record what it shows in CLAIMS.md and EVIDENCE.md. The numbers are names,
not a sequence.

The trusted parts that M10 to M16 name are only the likely ones until a first step has shown what is feasible. **A change to a trusted file needs the project owner's OK first.** Those are the six files that
[refinement/README.md](../refinement/README.md#what-is-trusted) lists, and those in `launch/` whose first lines say that they are trusted.

| Milestone | Status |
|---|---|
| M1. First light on the GPU | done (E16, E18) |
| M2. Compile from proven MIR | done (E19) |
| M3. Smaller frames | done (E25 to E28) |
| M4. A test suite beyond one kernel | done (E90, E91): 74 of 296 upstream programs passed in the simulator and none was wrong. The 222 that were refused are listed, and M9 is about them |
| M5. The proven GPU ray tracer | done (E70 to E72) |
| M6. Level 1 | done (E67 to E69, E73 to E79, E82 and E83) |
| M7. Fast | done. The `f32` kernel is proved (C35), and so is one with a BVH (C37, C38). It takes 3.5 to 3.9 times as long as a CUDA baseline (C39, E125) |
| M8. Level 2: translation validation | done: the proofs, functions and `.entry` (E66), and the model against a GPU (E81) |
| M9. More of upstream's programs | open. Bulk copies and statics that point to statics are done (E130, E131), and 82 of 296 programs pass in the simulator (E132) |
| M10. The optimized kernel, from the verdict to the launch | open. M10a is done (E140), and the gap is closed for `walk` (E143). Next: the same for both `f32` kernels (E145 to E147), then M10b |
| M11. Let others check it | open. M11a, the complete file, is done (E150 to E152). Next: M11b |
| M12. A two-pass image blur | open. The two kernels and their PTX are proved, and that both passes together are the blur (E180, E181). Nothing is proved of a launch yet, which waits for M13 |
| M13. Reductions over several launches | open. The two kernels of the sum are proved, and so is their PTX (E160). So are the theorem that puts launches together (E161), what one launch of each kernel leaves (E162), and that several launches leave the sum (E163). The two halves of that proof aren't put together yet, and there is no launcher and no run on a GPU |
| M14. Shared memory and barriers | planned, to be decided after M12 |
| M15. Atomics | planned, to be decided after M12 |
| M16. Other GPUs | an idea to explore |

### What comes next

After M2 there were two tracks, **proof** (M8) and **demo** (M5, then M6). M4 to M8 are done. The order now:

1. M7's speed test of a BVH on a GPU, which is done (E114), and beside it M10a, the investigation of upstream's optimizer.
2. The rest of M7, which is the baseline and is done (E125), and in parallel M13.
3. The rest of M10: close any gap that M10a finds, then M10b, the launch of the kernel that M7 ends with.
4. The rest of M11.
5. M12, then the project's first release.
6. M14, then M15. Whether to start them is decided after M12.

M9 depends on none of the others. Its first part is done (E130 to E133), and the rest goes on beside them as time allows. M16 has no place in the order yet.

These are priorities. Each open milestone lists what it really depends on under **Needs**. The mathematics of M13 depends on no open milestone, so it can begin earlier.

### How M8 got here

The proofs grew one kind of instruction at a time. The last column counts the pixel kernel's functions with a proof.

| Step | What it added | Evidence | Of 88 |
|---|---|---|---|
| Batch 6 | rattle-ptx writes the proof itself, for integers without branches | E23 | |
| | Structs in registers, and calls | E29, E30 | 8 |
| | `f64` arithmetic | E32 | 38 |
| 1a | The other integers up to 64 bits, comparisons, conversions | E34 | 50 |
| 1b | Constant tables, and 128-bit values | E36, E37, E39 | 57 |
| 2 | Branches, `\|` on `bool`, 128-bit arithmetic | E41 to E43 | 67 |
| 3a | Frames, stores, whole structs, functions with no result, enums, `switch` | E44 to E46, E50 | 80 |
| 3b | Loops, recursion, whole arrays | E48, E49, E51, E53 to E55, E57, E58 | **88** |
| 4 | The `.entry`: a simpler one, its model and statement, then the proof, for numbers and for structs | E61, E62, E64, E66 | **88**, and the `.entry` |

### M1. First light on the GPU (done, E16 and E18)
- `scripts/gpu_test.sh`: the small kernels, the image filter, then the ray tracer at 64×48 and 320×240.
- **Done when** all of them print `PASS` on an NVIDIA GPU, `report.txt` is in EVIDENCE.md, and CLAIMS C9 is shown. A mismatch is triaged with the
  simulator: if the simulator agrees with the CPU, the PTX model (C8) or the hardware differs; otherwise
  rattle-ptx has a bug.

### M2. Compile from proven MIR (done, E19)
- Make a proved Rattle program that contains the kernel, have its verdict write the MIR it verified
  (`rattle verdict --mir`), and feed that MIR to rattle-ptx.
- **Done when** `golden/pixel.ptx` is regenerated from verified MIR and CLAIMS C10 is shown.

### M3. Smaller frames (done, E25 to E28)
- Free each statement's scratch slots when it ends. Then keep small aggregate locals, such as `Vec3` and `Ray`,
  in registers. MIR locals have no address, so this is sound; rattle-wasm's `parts.rs` is the model.
- Freeing the scratch slots shrank no frame in the pixel kernel, which has none. The registers took `radiance`'s from 1,320 bytes to 536, and the ray tracer from 55 s to 16 s on a GPU.
- **Done when** `radiance`'s frame in `ptxas.log` is well below 1,320 bytes and `scripts/check.sh --full` is
  green.

### M4. A test suite beyond one kernel (done, E90 and E91)
- Turn upstream programs (`tests/first_programs`, `tests/programs`, `tests/language`) into map kernels, and
  compare the simulator's results, and the GPU's where one is available, with the CPU's or with
  `rattle interpret`.
- Implement what they need. Done (E13): panics, traits with known types, f32, float `min`, `max` and rounding (E14), saturating arithmetic, rotates, bit operations. Bulk copies, 128-bit division and statics that point to statics were planned here too, and are now M9's.
- Measured (E90): of upstream's 296 programs in those three folders, 74 pass, 222 are refused and none gives a wrong result. E91 has the
  causes, by how many programs each one blocks.
- **Done when** a recorded pass rate over a named set of programs is in EVIDENCE.md, and every failure is
  either fixed or listed.

### M5. The proven GPU ray tracer (Level 0, end to end; done, E70 to E72)
- A Rattle host crate, `gpu`; the launch import whose contract is `pixel`'s `ensures` for every index; and `render_gpu`
  with `plain::render`'s `ensures`, proven. The import takes the scene as numbers and slices, since a verdict refuses
  `&Scene` (CLAIMS.md, P2). `launcher/pixel_launch.c` is behind it and calls libcuda.
- **Done when** a verdict prints exactly two axioms, the launch's contract and excluded middle (`Prim.Axiom.lem`), the
  program renders on the GPU, and the image is byte-identical to the CPU's (CLAIMS.md, P4 and P6).

### M6. Level 1 (done, E67 to E69, E73 to E79, E82 and E83)
- The launch lemma in AnTT, and rattle-ptx emitting the axiom text from the kernel's contract.
- **Done when** no hand-written axiom remains in M5. Rattle still takes the import's contract as an axiom, since a verdict can't see into C. What it says of each color is the kernel's own
  contract by name, and AnTT proves its `ensures` from what the launcher and the driver have to see to (CLAIMS.md, P15).

### M7. Fast (done, E117 to E125)
- An f32 kernel proven against the same spec with a wider tolerance (upstream `fast` has the rounding lemmas),
  and BVH traversal on the GPU reusing `fast`'s traversal spec, without recursion.
- So far: an unproven `f32` kernel with `fast`'s formulas, and no BVH, is 62 times as fast as the proved one at 320×240, and the same source in `f64` 12 times (E102).
  `fast`'s proofs of where a ray meets a shape hold for one lane, which rattle-ptx can compile (E103).
  `kernels/f32_pixel` is a whole `f32` kernel with a proved contract, without a BVH (E104), and 24 times as fast as the `f64` one at 320×240 (E105). Upstream's MIR optimizer, as a step before rattle-ptx, inlines what ptxas doesn't (E106), and with it the `f32` kernel is 393 times as fast as the `f64` one at 320×240 (E109). The optimized kernel's PTX has a proof from its optimized MIR (E108), and a GPU agrees with the model's rules for `f32` (E109). Next: the BVH. At 320×240 an unproven kernel with a tree is 31 times as fast as the optimized `f32` one on `town`, 6,251 things, and 1.1 times on `stairs`, 27 things (E114). The proof that rattle-ptx writes covers the PTX of two of its three trees (E113). `kernels/bvh_pixel` is the fastest of them, `tree_4`, with a proved contract (E117) and a proof of its optimized PTX (E118). On a GPU it is 33 times as fast as the `f32` kernel without a tree on `town` at 320×240, and as fast on `stairs` (E119).
- **The baseline** is a CUDA renderer that samples the same paths, tuned for the same two scenes (`experiments/cuda_baseline`). At 1280×720 the proved kernel takes 3.9 times as long on `stairs` and 3.5 to 3.6 times on `town` (E124, E125).
  Against its own algorithm in CUDA C++ it's 2.7 to 2.9 times already, which is the larger part. Which part is rattle-ptx's and which the source's shape isn't known. OptiX wasn't compared: it uses hardware that no PTX of ours reaches.
- **Needs** no open milestone. The baseline needs an NVIDIA GPU. M10b waits for the kernel that this milestone ends with, `kernels/bvh_pixel`.
- **Checked by** a verdict with no axioms, AnTT on the proof that rattle-ptx writes, wrong versions of both that are refused, and a GPU run that gives the CPU's bytes.
- **Done when** Rattle proves the BVH kernel's contract, with a verdict that rests on no axioms, its PTX has a proof from its optimized MIR, and it's timed against a CUDA or OptiX baseline on upstream's scenes,
  with the method recorded. Connecting the optimized MIR to the verdict's is part of M10.

### M8. Level 2: translation validation (done, E66 and E81)
- A formal semantics in AnTT for the PTX subset rattle-ptx emits, validated by running random instruction
  sequences on a GPU and comparing.
- rattle-ptx emits, with each kernel, an AnTT proof that the PTX simulates the MIR, modeled on upstream's
  `Implements` (`compiler/backend/refinement/function/`).
- So far: rattle-ptx writes the proof for the pixel kernel and for 47 small kernels, with their `.entry`.
  [refinement/README.md](../refinement/README.md) says what the proofs cover. The model agrees with
  an RTX 4080 SUPER on 314 random programs, compared step by step (C21).
- **Done when** AnTT checks that proof for the pixel kernel, and the remaining axiom is "ptxas, the driver and the
  GPU implement the PTX semantics".

### M9. More of upstream's programs
- Implement what most of the 222 refused programs of E91 need: bulk copies, statics that point to statics, the heap, and
  printing. All four together free 71 programs, and the first two alone 8, by the causes in `tests/upstream/results.tsv`. Then 128-bit division.
- Done: bulk copies, with fills and comparisons (E130), and statics that point to statics (E131). Their test kernels passed on a GPU (E133). They freed those 8 programs, so 82 of 296 pass
  in the simulator and none is wrong (E132). The heap, printing and 128-bit division are left. So is a proof from MIR to PTX of functions that use either.
- Measure again with `tests/upstream/run.py`, and run the programs that pass on a GPU. So far they ran in the simulator only.
- **Needs** no open milestone.
- **Done when** rattle-ptx compiles all five, the new pass rate is in EVIDENCE.md with no wrong result, and the passing programs
  gave the CPU's answer on a GPU.

### M10. The optimized kernel, from the verdict to the launch
- C36 is about the MIR that upstream's optimizer writes, and the verdict covers the MIR before it. That the optimized MIR does only what the verdict's allows rests on upstream's theorem, which passes
  here (E140), and on an unproved build of the optimizer (E106, E108), so on nothing that speaks of the file. Nothing is proved of a launch of the `f32` kernel (E110).
- **M10a. Investigate.** Follow one small kernel with a call, such as `walk`, through `tools/mir_optimize`. List each step from the verdict's MIR to the optimized one, with what upstream's theorem covers and what is
  only trusted. The tool also folds loads from statics after the optimizer has run, so that belongs on the list. M10a ends with the list in EVIDENCE.md. It doesn't connect the two by itself.
- **Close the gap,** if M10a finds one. This is a step of its own, before M10b, and the list says what it has to prove. If it needs a change upstream, that goes to the fork.
- **M10b. The launch.** Reuse M6's launch proof for the final `f32` kernel. What `launch/thread/` proves for any kernel carries over. What M6 proved about the scene in memory has to be done for `World`, which also has
  boxes, surfaces and a table of sines. `launcher/pixel_launch.c` builds only a `Scene`. The launcher for this kernel also takes only the PTX file that AnTT checked, by its hash, as in M11a.
- **Needs:** M10a needs no open milestone. Closing the gap needs M10a. M10b needs that step, the final kernel of M7, and M11a, so that the launch's proof is made only once.
- **Likely trusted:** the statement of how a `World` lies in memory, the statement of when the launcher may report success, and the launcher.
- **Checked by** AnTT, and `antt-core` for the final theorem, as `link.sh` does for the `f64` kernel, with wrong versions that are refused. Then a GPU run that gives the CPU's bytes.
- **Done when** AnTT proves for the final `f32` kernel what P14 and P15 say of the `f64` one, for the contract that the verdict covers, and a proof checked here connects the optimized MIR to the verdict's.
  It isn't done while that connection is only trusted, unless the project's owner accepts that and CLAIMS.md says so.

### M11. Let others check it
- **M11a. The complete file (done, E150 to E152).** The theorem said that the `.ptx` file has the text of the proved tables and functions, with any other text around them. So a proved function inside a comment passed (E150), and the file that
  is loaded wouldn't have had it. Now each piece of a kernel's file is proved text or something that the claim names: the header, a prototype of each function, empty lines and `//` comments ([the whole file](../refinement/README.md#the-whole-file)). AnTT
  refuses a file with a proved function or the `.entry` in a comment, or with code that no proof covers (E151).
  - **The file that is loaded** has to be exactly the one that AnTT checked. `launcher/pixel_launch.c` refuses a file whose SHA-256 isn't the recorded one, and `gpu/ptx_hash.py` checks that the file in the proof and
    `golden/pixel.ptx` have the same hash. This is a tested check in a trusted launcher, and not a proof. The final `f32` kernel gets the same in M10b.
  - **Needs** no open milestone. **Likely trusted:** the theorem's statement, how PTX is written as text, and the launcher, as today.
  - **Checked by** `tests/refinement/run.py`, with new wrong files: a proved function in a comment, the `.entry` in one, and code that no proof covers. The check of the hash has to fail if one
    byte differs in the proof's file.
  - **Done when** AnTT accepts the new theorem for the pixel kernel, the 45 small kernels and the optimized `f32` kernel, and refuses those files, the launch's proof has been made again on top of it, and
    the pixel kernel's file has one hash in the proof, in `golden/` and in the launcher.
- **M11b. Reproduction and audit.** Make all proofs again on a clean machine with one command, with the compiler bootstrapped from upstream's source. Today `scripts/setup.sh` takes an unofficial build (E63), and the launch's proof is checked
  by hand and needs 25 GB of disk. Then audit what is still assumed, and compare it with the ladder's Level 2. That row doesn't name the launcher, the model of a launch or excluded middle, and P15 rests on all three.
  - **Needs** M11a, and M10 for the launch of the `f32` kernel to be part of it. **Likely trusted:** nothing new.
  - **Checked by** a run on a machine that has none of the project's files, if possible by someone who hasn't worked on the project.
  - **Done when** that run is in EVIDENCE.md with its command, CLAIMS.md lists every assumption that is left, and this page says which level the pixel kernel is at and why.

## Beyond map kernels

M6 covers one launch, whose threads work independently. M12 and M13 run several such launches, one after another. From M14 on, the threads of one launch work together.

### M12. A two-pass image blur
- [The design](M12_DESIGN.md) has the blur, why it is rounded only once, the size up to which it is to be proved, and what it needs from M13.
- An integer blur in two launches, first along the rows and then along the columns. The second reads what the first wrote. With integers the contract is exact, rounding and edges included.
  `kernels/filter` is another filter: `f32`, one launch, and tested without a proof (C18).
- The proof of the `.entry` doesn't cover a result of 8 or 16 bits yet. So each pass gives a `u32` or a struct of bytes, as the ray tracer does, or that proof has to grow.
- **Needs** M13's composition of launches.
- **Likely trusted:** what M13 adds to the model of a launch, and a launcher for this program.
- **Checked by** Rattle's verdict, AnTT, wrong versions that are refused, such as a wrong weight or a wrong edge, and a GPU run that gives the CPU's bytes.
- **Done when** AnTT proves that the two launches leave the picture that the blur's contract asks for, for every picture that fits a launch, by M13's composition and not by a proof of its own.

### M13. Reductions over several launches
- [The design](M13_DESIGN.md) has the program, the length up to which it is to be proved, and what will stay assumed.
- First the sum of a slice of bytes, as a `u64`. In the first launch each thread sums its own part. Each later launch sums the results of the one before, until one is left. All are map kernels, so this needs no shared memory and no barrier.
- **To prove:** each byte is in exactly one part. The rounds come to an end. No sum overflows, which holds up to 2^56 bytes. Each launch finds what the one before left, as a lemma for any two kernels.
- M6's theorems speak of a launch that has ended, and don't say that it ends. The first step settles whether M13 can prove that too, or only that the number of launches is finite.
- **Needs** no open milestone. It builds on M6.
- **Likely trusted:** the model of a launch, for what stays in memory between two, and the launcher.
- **Checked by** Rattle's verdict, AnTT, wrong versions that are refused, such as parts that overlap or miss a byte, and a GPU run against the CPU: for no bytes, for one byte, with a last part that isn't full, and with more than two rounds.
- **Done when** AnTT proves that the launches give the sum of the bytes, for every slice up to a stated length, the lemma stands by itself so that M12 can use it, and CLAIMS.md says what is proved and what is assumed about launches ending.

### M14. Shared memory and barriers
- A block's threads sum their part together, in shared memory, and wait for each other at `bar.sync`. What a thread reads then depends on the others. So M6's argument, that no thread touches what another writes, holds
  at most between two barriers.
- **The first step is feasibility:** how a kernel says this in Rattle, since `fn(&Context, u32) -> T` can't, and what upstream's semantics of MIR gives for it. Report before going on.
- **Needs** M13, for what a reduction's contract says and to join the blocks' sums, and the decision after M12.
- **To prove,** besides the sum: two separate claims about waiting.
  - **No deadlock.** Until all threads have ended, some thread can always go on. This should need no assumption about fairness.
  - **Termination.** Every thread ends, under an assumption about scheduling or fairness that is stated explicitly and listed as trusted. A lemma of its own comes first: each thread runs a bounded number of instructions
    between two barriers, and reaches a bounded number of barriers. That lemma may not assume that any thread ends.
- **Likely trusted:** the model of PTX, with shared memory and barriers, the model of a launch, in which threads now wait, and the assumption about scheduling. The simulator needs shared memory and barriers too, and runs
  one thread at a time today.
- **Checked by** random programs with both features, on a GPU against the model, broken models, which these tests have to find, AnTT, and a GPU run against the CPU.
- **Done when** AnTT proves for every order of the threads that a block gives the sum of its part, that no two threads race and that there is no deadlock, and proves termination under the stated assumption, which CLAIMS.md
  lists. And a GPU gives the CPU's sums.

### M15. Atomics
- A histogram with a fixed number of bins, which all threads add to at the same time. The input is bounded, so no bin overflows. rattle-ptx refuses atomics today.
- PTX gives each atomic operation a scope and an order, and promises no more than those say. The model takes only the operations and scopes that the histogram needs.
- **The first step is the model.** In today's model of a launch (`launch/thread/Model.antt`) the threads' instructions go one at a time, and each is done at once. PTX's memory model allows more executions than that, so
  today's model may not be enough. Settle this before any proof, and report. The histogram has to be right in every execution that the modeled PTX memory semantics allows, and so does the read of the bins after the launch.
- **Needs** M14's model of threads that affect each other, and the decision after M12.
- **Likely trusted:** the model of PTX, now with a part of its memory model, and the model of a launch, with what a read after the launch may see.
- **Checked by** small programs that test the order of memory operations on a GPU, AnTT, wrong versions that are refused, such as a load and a store in place of the atomic, and a GPU run against the CPU, also with every input in one bin.
- **Done when** AnTT proves, for every input up to the bound and every execution that the modeled memory semantics allows, that a read after the launch finds in each bin the number of inputs that belong in it, and a GPU gives
  the CPU's bins. A proof only for instructions that go one at a time isn't enough.

### M16. Other GPUs
- To explore, with no promise to build it. **SPIR-V/Vulkan** would run on more GPUs. Its float precision is looser, so error bounds have to be proved again. **AMD** has a published ISA, so its machine code could be checked. That is
  the route to Level 3.
- **Needs** no open milestone. M11b's audit would show what rests on NVIDIA.
- **Likely trusted:** a model of the other instructions, and one of its launch.
- **Checked by** one small kernel, such as `double`, written by hand for each and run on that hardware or a simulator of it. That is a test and proves nothing.
- **Done when** EVIDENCE.md says for each what a proof would cover, what would stay trusted and what it would cost, and the project's owner has decided whether one becomes a milestone.

## Risks

| Risk | Mitigation |
|---|---|
| The simulator and rattle-ptx share misreadings of the PTX ISA | M1 makes the GPU the arbiter; M8's semantics is validated on hardware |
| ptxas shares registers between threads that have come apart (E27), which no proof about one thread rules out | `tools/uniform.py` on the machine code, and the GPU run. M8's PTX semantics assumes that this doesn't happen |
| Upstream is unmaintained, and its compiler crates are not a stable API | Pin `3237c1496`; keep the MIR reader small |
| Building and proving with a compiler that someone else bootstrapped | `scripts/setup.sh` takes only the bytes that five people report from their own bootstraps (E63). Bootstrap upstream from source before claiming results that matter |
| HMM needs native Linux with NVIDIA's open kernel modules | Managed memory fallback (in `gpu_run`); explicit copies later |
| The stack overflows with recursion | `cuCtxSetLimit`, measured with `ptxas -v`; M3; removing recursion in M7 |
| f64 is slow on consumer GPUs | M7 |
| The fast kernel rests on an unproved build of an optimizer | Its theorem passes here, and M10a lists what is only trusted (E140). M10 isn't done until that is proved or accepted |
| Threads that work together may need more than Rattle's contracts and MIR can say | M14 begins with that question, and nothing before it depends on the answer |
