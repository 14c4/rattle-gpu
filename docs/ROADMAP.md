# Roadmap

## Goal

Run proven Rattle kernels on GPUs, with a precise and shrinking statement of what is trusted. The first target
is NVIDIA through PTX, and the first kernel is the pixel function of upstream's verified ray tracer, whose
contract places every pixel in a picture that converges to the rendering equation.

## The trust ladder

The project's progress is measured on this ladder, not by features.

| Level | Proven | Trusted |
|---|---|---|
| **0** | The kernel's MIR (safety and contract), by Rattle | rattle-ptx, ptxas, the driver, the GPU, the CUDA host API, one hand-written axiom per kernel |
| **1** | Plus: the launch lemma (n independent calls = a loop) in AnTT, and the axiom generated from the kernel's own contract | The same minus the hand-written axioms |
| **2** | Plus: **the PTX refines the kernel's MIR**, checked per kernel in AnTT against a formal semantics of single-thread PTX | That PTX semantics (validated on hardware by differential testing), ptxas, the driver, the GPU |
| **3** | Down to machine code | The GPU only. Blocked on NVIDIA (SASS is undocumented), possible on AMD (published ISA) |

Map kernels keep Level 2 within reach: each thread is sequential, so the PTX semantics needs no memory model.

**Current level: 0**, with the kernels run on one GPU (CLAIMS.md, C9). Twenty-three small kernels and 67 of the pixel kernel's 88 functions have a Level 2 proof (C20, C24).

## Milestones

Each milestone ends on its completion criterion. Record what it shows in CLAIMS.md and EVIDENCE.md.

### Order of work

The numbers are names, not a sequence. After M2 there are two tracks. **Proof** is M8, and **demo** is M5 and then M6.
We are on the proof track. The order:

| Step | Work | Why there |
|---|---|---|
| 1 | M8, batch 6: rattle-ptx writes the proof, for functions with no branches and only integers | **Done, E23.** Such functions need nothing by hand now |
| 2 | M3 | **Done, E26 to E28.** It changed how frames are laid out, so it came before any proof about them |
| 3 | M8: structs in registers | **Done, E29 and E30.** A local that is a small struct has one register for each scalar since M3, and 59 of the pixel kernel's 88 functions take or return a struct. Calls need it first |
| 4 | M8: calls | **Done, E30.** 51 of the 88 functions call another. Memory writes and recursion fit in later without redoing them (`refinement/README.md`) |
| 5 | M8: floats | **`f64` arithmetic done, E32 and E33.** 66 of the 88 functions have floats. 40 have no other kind of instruction, and 38 of those have a proof |
| 6 | M8, step 1a: integers and float conversions that follow the same pattern | **Done, E34 and E35.** 8-bit, 16-bit and signed integers, more operations on 32 and 64 bits, float comparisons, and conversions between integers and floats. 52 within reach, and 50 of those have a proof |
| 7 | M8, step 1b: constant tables, then 128-bit values | **Done, E36, E37 and E39.** Tables brought five functions: `SINES`, `TWO_OVER_PI`, `sine::row`, `sine::mark` and `quarter_turns::word`. 128-bit values brought two: `quarter_turns::digits` returns a `u128` and `quarter_turns::part` takes one, and neither computes with it. 58 were within reach, and **57 have a proof**: `Iter`'s `drop` has no result, which the PTX model doesn't have. Overflow checks are left out, since no function of the pixel kernel has one |
| 8 | M8, step 2: branches, and 128-bit arithmetic with them | **Branches done, E41.** They brought five functions: `aim`, `nonzero`, `slab`, `reduce_small` and `double::to_bits`, so 62 had a proof. **`\|` on `bool` done, E42.** It brought `max` and `min`, so 64 had one. **128-bit arithmetic done, E43.** It brought `turns_of`, `reduce_large` and `reduce`, so **67 have a proof**. The 68th that was within reach is `Iter`'s `drop`. It has no result, which the PTX model doesn't have, and no step has that yet |
| 9 | M8, step 3a: `.local` frames, and stores with them | **Done, with 76 proved (E44 to E46):** frames, stores, loads of whole structs, and a function with no result, `Iter`'s `drop`. Enums and `switch` come next, for 80. At first, eight functions needed only frames, stores and loads of whole structs: `split_further`, `split`, `sine`, `RangeFrom::index`, and `cosine`, `signed_sine`, `sin_cos` and `on_sphere`, which wait for those. In a trial the checker took all eight. The 81 that stood here counted six more, which need other things as well. `chord`, `hit_block`, `hit_ball` and `hit` need enums, which `Abi.antt` can't pass through a call yet, and the last two also `switch`. `Iter::next` needs an enum, `further`, and an answer for its `trap`, which it runs if its caller's pointer isn't to the stack. That is decided: the model will have no step after a failed `isspacep.local` check, so the theorem says nothing from there on, and a `trap` anywhere else stays forbidden |
| 10 | M8, step 3b: loops and recursion | **Loops without calls done, E48.** All 88 are within reach, once the six that 3a leaves over have a proof too. Those make 81, and the last seven come here: `shifted`, `first_hit` and `pixel` have a loop, `radiance` is the only recursive one, and `sunlight`, `sample` and `pixel_kernel` wait for one of these. All seven need frames, and all but `shifted` need enums, by themselves or in what they call. A loop with a call also reads `%tid.x` (E27), which the PTX model doesn't have |
| 11 | M8, step 4: the `.entry` around the function | |
| 12 | M4: the recorded pass rate | Depends on none of the others. Done in pieces during the steps before |
| 13 | M5 | Needs only M2, so the switch to the demo track is possible at any point, as when a step shows that the proofs don't scale |
| 14 | M6 | Needs M5, whose axioms it replaces |
| 15 | M7 | Last. Its new kernel needs a proof of its own, and M5's host program to be timed in |

"Within reach" is an upper bound: functions whose instructions, and those of all that they call, are covered. The checker may still say no to
one. The names 1a to 4 are M8's own steps after `f64`.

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

### M4. A test suite beyond one kernel
- Turn upstream programs (`tests/first_programs`, `tests/programs`, `tests/language`) into map kernels, and
  compare the simulator's results, and the GPU's where one is available, with the CPU's or with
  `rattle interpret`.
- Implement what they need: bulk copies, 128-bit division, statics that point to
  statics. Done so far (E13): panics, traits with known types, f32, float `min`, `max` and rounding (E14), saturating arithmetic, rotates, bit operations.
- **Done when** a recorded pass rate over a named set of programs is in EVIDENCE.md, and every failure is
  either fixed or listed.

### M5. The proven GPU ray tracer (Level 0, end to end)
- A Rattle host crate, `gpu`, that calls libcuda; the launch import whose contract is `pixel`'s `ensures` for
  every index; and `render_gpu` with `plain::render`'s `ensures`, proven. The import has to take the scene as numbers
  and slices, since a verdict refuses `&Scene` (CLAIMS.md, P2).
- **Done when** a verdict prints exactly the GPU axioms (and `libcuda`'s), the program renders on the GPU, and
  the image is byte-identical to the CPU's. CLAIMS P4 is then shown.

### M6. Level 1
- The launch lemma in AnTT, and rattle-ptx emitting the axiom text from the kernel's contract.
- **Done when** no hand-written axiom remains in M5.

### M7. Fast
- An f32 kernel proven against the same spec with a wider tolerance (upstream `fast` has the rounding lemmas),
  and BVH traversal on the GPU reusing `fast`'s traversal spec, without recursion.
- **Done when** it's timed against a CUDA or OptiX baseline on upstream's scenes, with the method recorded.

### M8. Level 2: translation validation (research, begun: E20, E23)
- A formal semantics in AnTT for the PTX subset rattle-ptx emits, validated by running random instruction
  sequences on a GPU and comparing.
- rattle-ptx emits, with each kernel, an AnTT proof that the PTX simulates the MIR, modeled on upstream's
  `Implements` (`compiler/backend/refinement/function/`).
- So far: rattle-ptx writes the proof for functions with integers up to 64 bits, `u128` with sums, products and shifts, `f64`, constant tables, and structs in `.local` memory with stores and loads of them, loops with no call in them, and with all that they call. Thirty-one small kernels have
  one, and 76 functions of the pixel kernel (`refinement/`). What it needs beyond that, in order: enums and `switch`, loops with calls and recursion (3b), and the entry
  around the function (4).
- **Done when** AnTT checks that proof for the pixel kernel, and the remaining axiom is "ptxas, the driver and the
  GPU implement the PTX semantics".

## Research directions

What would count as new, in order of feasibility:

1. **Translation validation from MIR to PTX for map kernels (M8).** No end-to-end verified GPU compilation exists.
   A per-kernel proof against a hardware-validated PTX semantics would be a contribution at a verification
   venue (CPP, ITP, CAV).
2. **A proven ray tracer that is fast on a GPU (M5 + M7).** Proven against a physics spec, in f32, competitive
   with production GPU ray tracing. Strong as a demonstration once M8 backs it.
3. **Barriers, shared memory and atomics in Rattle's logic.** Where GPU verification research lives
   (GPUVerify, Faial, VerCors, PTX's memory model). Large.
4. **The cost of verification on GPUs**: measured performance of proven kernels against unverified ones.

Not new on their own: compiling a Rust-like IR to PTX (rust-gpu, Rust-CUDA, Slang), simulating PTX
(GPGPU-Sim), and the PTX ABI rules. Levels 0 and 1 are engineering that makes the research possible.

## Beyond map kernels

In order of difficulty: reductions (a fold contract with per-block partials), then shared memory and
`bar.sync`, then atomics under PTX's scoped memory model, then SPIR-V/Vulkan (looser float precision, so
re-proven error bounds), then AMD (the route to Level 3).

## Risks

| Risk | Mitigation |
|---|---|
| The simulator and rattle-ptx share misreadings of the PTX ISA | M1 makes the GPU the arbiter; M8's semantics is validated on hardware |
| ptxas shares registers between threads that have come apart (E27), which no proof about one thread rules out | `tools/uniform.py` on the machine code, and the GPU run. M8's PTX semantics assumes that this doesn't happen |
| Upstream is unmaintained, and its compiler crates are not a stable API | Pin `3237c1496`; keep the MIR reader small |
| Building and proving with rattleup's unofficial compiler | Bootstrap upstream from source before claiming results that matter |
| HMM needs native Linux with NVIDIA's open kernel modules | Managed memory fallback (in `gpu_run`); explicit copies later |
| The stack overflows with recursion | `cuCtxSetLimit`, measured with `ptxas -v`; M3; removing recursion in M7 |
| f64 is slow on consumer GPUs | M7 |
