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
first: 45 small kernels and all 88 functions of the pixel kernel have a proof from MIR to PTX (CLAIMS.md, C20 and C24). So
has the `.entry` around each of them (C34). The launch is proved for the pixel kernel and for `double` (P10, P14).

## Milestones

Each milestone ends on its completion criterion. Record what it shows in CLAIMS.md and EVIDENCE.md. The numbers are names,
not a sequence.

| Milestone | Status |
|---|---|
| M1. First light on the GPU | done (E16, E18) |
| M2. Compile from proven MIR | done (E19) |
| M3. Smaller frames | done (E25 to E28) |
| M4. A test suite beyond one kernel | done (E90, E91): 74 of 296 upstream programs passed in the simulator and none was wrong. The 222 that were refused are listed, and M9 is about them |
| M5. The proven GPU ray tracer | done (E70 to E72) |
| M6. Level 1 | done (E67 to E69, E73 to E79, E82 and E83) |
| M7. Fast | open |
| M8. Level 2: translation validation | done: the proofs, functions and `.entry` (E66), and the model against a GPU (E81) |
| M9. More of upstream's programs | open. Bulk copies and statics that point to statics are done (E130, E131), and 82 of 296 programs pass in the simulator (E132) |

### What comes next

After M2 there are two tracks, **proof** (M8) and **demo** (M5, then M6). M4, M5, M6 and M8 are done. The order:

1. M9. It depends on none of the others, so it can go at any point.
2. M7. It comes last: its new kernel needs a proof of its own.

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

### M7. Fast
- An f32 kernel proven against the same spec with a wider tolerance (upstream `fast` has the rounding lemmas),
  and BVH traversal on the GPU reusing `fast`'s traversal spec, without recursion.
- So far: an unproven `f32` kernel with `fast`'s formulas, and no BVH, is 62 times as fast as the proved one at 320×240, and the same source in `f64` 12 times (E102).
  `fast`'s proofs of where a ray meets a shape hold for one lane, which rattle-ptx can compile (E103).
  `kernels/f32_pixel` is a whole `f32` kernel with a proved contract, without a BVH (E104), and 24 times as fast as the `f64` one at 320×240 (E105). Upstream's MIR optimizer, as a step before rattle-ptx, inlines what ptxas doesn't (E106), and with it the `f32` kernel is 393 times as fast as the `f64` one at 320×240 (E109). The optimized kernel's PTX has a proof from its optimized MIR (E108), and a GPU agrees with the model's rules for `f32` (E109). Next: the BVH. At 320×240 an unproven kernel with a tree is 31 times as fast as the optimized `f32` one on `town`, 6,251 things, and 1.1 times on `stairs`, 27 things (E114). The proof that rattle-ptx writes covers the PTX of two of its three trees (E113). `kernels/bvh_pixel` is the fastest of them, `tree_4`, with a proved contract (E117) and a proof of its optimized PTX (E118). On a GPU it is 33 times as fast as the `f32` kernel without a tree on `town` at 320×240, and as fast on `stairs` (E119). Next: the baseline.
- **Done when** it's timed against a CUDA or OptiX baseline on upstream's scenes, with the method recorded.

### M8. Level 2: translation validation (done, E66 and E81)
- A formal semantics in AnTT for the PTX subset rattle-ptx emits, validated by running random instruction
  sequences on a GPU and comparing.
- rattle-ptx emits, with each kernel, an AnTT proof that the PTX simulates the MIR, modeled on upstream's
  `Implements` (`compiler/backend/refinement/function/`).
- So far: rattle-ptx writes the proof for the pixel kernel and for 45 small kernels, with their `.entry`.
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
- **Done when** rattle-ptx compiles all five, the new pass rate is in EVIDENCE.md with no wrong result, and the passing programs
  gave the CPU's answer on a GPU.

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
| Building and proving with a compiler that someone else bootstrapped | `scripts/setup.sh` takes only the bytes that five people report from their own bootstraps (E63). Bootstrap upstream from source before claiming results that matter |
| HMM needs native Linux with NVIDIA's open kernel modules | Managed memory fallback (in `gpu_run`); explicit copies later |
| The stack overflows with recursion | `cuCtxSetLimit`, measured with `ptxas -v`; M3; removing recursion in M7 |
| f64 is slow on consumer GPUs | M7 |
