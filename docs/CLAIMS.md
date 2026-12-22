# Claims

The single record of what this project has shown. Every statement of progress, in the README, an issue, a
commit message or a write-up, cites a row here, and a row changes only with evidence.

- **shown**: an experiment demonstrates it. The Evidence column names the experiment in [EVIDENCE.md](EVIDENCE.md)
  and the command that reruns it.
- **assumed**: relied on, and not yet tested.
- **open**: not done.

## rattle-ptx and the pixel kernel

| # | Claim | Status | Evidence |
|---|---|---|---|
| C1 | rattle-ptx compiles `plain::pixel` and everything it calls (88 function instances, 89 PTX functions with the entry, 2 statics) with nothing refused | shown | E5, `scripts/check.sh` |
| C2 | ptxas 12.9 accepts the PTX, whose target is sm_75, for sm_75 and sm_89 without warnings | shown | E5, `scripts/check.sh` |
| C3 | The PTX computes the CPU's exact bytes under PTX semantics as `tools/ptxsim.py` models them: 9 pixels of `stairs` at 64×48 | shown | E6 |
| C4 | Same, for `f64::sin_cos` at 8 angles from 0.5 to 1e300, which runs the 128-bit argument reduction | shown | E7, `scripts/check.sh` |
| C5 | Every one of the 89 generated functions runs in some test: pixel 2285 runs 73, and the angle test runs the other 16 | shown | E7 |
| C6 | A deliberately wrong instruction makes the simulated pixel differ | shown | E6 |
| C7 | A fresh setup rebuilds `golden/pixel.ptx` byte for byte | shown on two machines, and in CI on every push | E8 |
| C8 | `tools/ptxsim.py` models every PTX instruction rattle-ptx emits as the PTX ISA defines it | shown by reading PTX ISA 9.5, not proven. The two cases that it leaves open, `div` and `rem` of negative numbers, round toward zero on an RTX 4080 SUPER for the inputs of `signed_division`. It runs one thread at a time, so it can't show what goes wrong between threads, and that has happened (E27) | E12, E16, E27 |
| C9 | **An NVIDIA GPU produces the CPU's bytes**: the ray tracer's `stairs` at 64×48 and 320×240, the image filter at both sizes, and the 45 small kernels, `sin_cos` at large angles among them, any NaN equal to any other. So do the eighteen kernels whose PTX is proved (C20), for 1,024 indices and one context each | shown on one GPU, an RTX 4080 SUPER (sm_89) under WSL2, from managed memory. The last run covers the PTX in `golden/` as it is now (E40). One before it failed on the ray tracer, because ptxas shared a loop's counter between threads, and led to a fix (E27) | E16, E18, E22, E24, E27, E28, E31, E33, E35, E38, E40, `scripts/gpu_test.sh` |
| C10 | The MIR compiled is the MIR the ray tracer's proof covers: `golden/pixel.ptx` is what rattle-ptx gives for the MIR of a verdict with no axioms. The kernel's contract there is that its color is one the spec allows for its pixel | shown for the present `golden/pixel.ptx`, which is also what the GPU ran (E28, E31), with rattleup's unofficial build of the compiler. That the file holds the verdict's MIR is trusted, as upstream says | E19, `scripts/check.sh` |
| C11 | rattle-ptx handles programs beyond this kernel | **open** | refused: `dyn`, indirect calls, bulk copies, SIMD, atomics, statics that a thread can write, coroutines, 128-bit division and float remainders. Not every one has a test (E10). Each program outside E10, E13 to E15 and E17 is untested |
| C12 | rattle-ptx is correct in general | **open** (Level 0: rattle-ptx is trusted, not verified). The functions of C20 and C24 are proved | ROADMAP.md, Levels 1–2 |
| C13 | Wrapping shifts equal the CPU at every integer width, amounts at or above the width included, in the simulator | shown | E9, `scripts/check.sh` |
| C14 | On the 45 small kernels of `tests/kernels`, the CPU, Rattle's interpreter and the simulated PTX agree | shown | E10, E26, E32, E34, E36, `scripts/check.sh` |
| C15 | rattle-ptx handles or refuses every mode and marker of the operators, casts and places it accepts | shown by review against upstream's `Operators.antt`, not proven | E11 |
| C16 | `launcher/gpu_run` reads both forms of dump, passes equal results and any NaN for another, and finds a wrong value | shown on a fake driver | E10, `scripts/check.sh` |
| C17 | On the 13 kernels of `tests/kernels/panics.rs`, the simulated PTX traps for exactly the indices at which the CPU panics | shown. On a GPU, one kernel that panics makes its launch fail (E16) | E13, `scripts/check.sh` |
| C18 | On an image filter in ordinary Rust (`kernels/filter`: `f32`, `exp`, closures, a `Vec` behind a pointer), the simulated PTX gives the CPU's bytes for all 3,072 pixels of a 64×48 picture | shown | E14; `scripts/check.sh` runs 64 of them |
| C19 | A kernel that writes through its context traps, and leaves the context as it was: 6 kernels, by a `Cell`, a cast, `&mut`, an unaligned write, a call and a struct | shown in the simulator. On an RTX 4080 SUPER, `write_cell` makes its launch fail | E17, E18, `scripts/check.sh` |
| C20 | **The PTX of eighteen small kernels does what their MIR says**: `kernels/double`, the five of `kernels/integers`, `mirror` of `kernels/structs`, whose structs are in registers, `walk` of `kernels/calls`, `blend` and `slope` of `kernels/floats`, which compute with `f64`, `narrow` and `signed` of `kernels/numbers`, `rounded`, `clamped` and `ordered` of `kernels/conversions`, `looked_up` and `entered` of `kernels/tables`, and `carried` of `kernels/wide`, which passes `u128`s through calls, each with all that it calls. A call of each goes as the MIR in its verdict's file allows, through all that it calls and until it returns, for all arguments and memory. rattle-ptx wrote each proof, and doesn't have to be trusted for it | **proven** in AnTT with no axioms, under the PTX semantics of `refinement/src/Machine.antt`, which is assumed of ptxas, the driver and the GPU. It agrees with the simulator (C21). The two with tables also rest on C27. On hardware each has been tested as a whole, for one context (E24, E31, E33, E35, E38, E40), and not each instruction. That the GPU's stack doesn't overflow is assumed, since the model's has no end. The `.entry` around the function isn't covered. AnTT is rattleup's unofficial build | E20, E23, E29, E30, E32, E34, E36, E39, `scripts/check.sh` |
| C21 | The PTX semantics that C20 assumes does what `tools/ptxsim.py` does, for each of its instructions, on 300 random programs of up to three functions that call each other, and 64 broken versions of it don't. Integers are often at the ends of their range, and conversions get NaNs and values out of range. For each operation of floats these reach NaNs, infinities, zeros and subnormals, with any NaN in place of the simulator's (a root is never subnormal) | shown. Both are this project's models, so a misreading that they share would pass. Where the model stops and a GPU might not, as at a parameter that nobody wrote, the programs don't go. No GPU has been compared with it instruction by instruction | E21, E23, E30, E32, E34, E36, E39, `scripts/check.sh` |
| C22 | Any set of PTX functions that the checker of `refinement/` accepts implements its MIR, calls among them included, and with nothing assumed of a callee | **proven** in AnTT with no axioms, under the same assumptions as C20. It accepts only integers up to 64 bits, `u128`s that nothing computes with, `bool`, `f64`s, pointers, structs of them in registers, loads of one of these, elements of arrays, constant tables, calls by name, and a return: no branches, stores, frames, `f32` or 128-bit arithmetic. A NaN may come out as any other. The theorem holds for a function that calls itself, but none can be accepted without branches that would also end. What it refuses may still be right | E23, E29, E30, E32, E34, E36, E39, `scripts/check.sh` |
| C24 | **The PTX of 57 of the pixel kernel's 88 functions does what their proved MIR says**, with all that they call. Among them are `Vec3`'s `dot`, `add`, `sub`, `mul`, `div`, `unit` and `mirrored`, `sqrt` and `mul_add`, `small_sin` and `small_cos`, `split_at`, `point`, `color`, `develop`, `sine::mark` and `quarter_turns::word`, which read tables, and `quarter_turns::digits` and `quarter_turns::part`, which give and take a `u128`. `golden/pixel_proofs.txt` has all of them, and what stops the others | **proven**, as C20. The text is that of `golden/pixel.ptx`, and the MIR that of the ray tracer's verdict (C10). Nothing of the other 31, so nothing of the pixel kernel as a whole. The six with tables also rest on C27. A NaN may be another than the CPU's | E30, E32, E34, E36, E39, `scripts/check.sh` |
| C25 | A GPU's `add`, `sub`, `mul`, `div`, `sqrt` and `fma` with `.rn.f64` follow IEEE 754, subnormals included, up to which NaN they give, and its moves, loads and calls keep every bit of an `f64`. The proofs with floats rest on it | **shown on one GPU** (C9) for the inputs of `float_edges`, `fused_edges` and `float_bits`, which run each operation by itself on edge values. **Assumed** for all other inputs and GPUs | E32, E33, `scripts/gpu_test.sh` |
| C26 | A GPU's operations on integers of 8 to 64 bits are those of two's complement, and `f64` comparisons and conversions between integers and `f64` do what the PTX ISA says. The proofs of E34 rest on it | **Shown on one GPU** (C9) for the inputs of `unsigned_edges`, `signed_edges`, `rounded_edges`, `clamped_edges`, `ordered_edges` and `narrow_edges`, which run each operation by itself on edge values. **Assumed** for all other inputs and GPUs, from the PTX ISA 9.5. Nothing is assumed of a signed remainder, whose sign the ISA leaves to the machine, so no proof has one | E34, E35, `scripts/gpu_test.sh` |
| C27 | For each table that a proved function reads, the address that a GPU gives for its name, by `mov.u64` and `cvta.global.u64`, is where the proof has MIR's static, and the driver has put the bytes of the file's `.global` there. `mad.lo.u64` gives the low 64 bits of the product and sum | **Shown on one GPU** (C9) for the seven tables of `table_edges`, each element of them, and the three of `kernels/tables`, and `mad.lo.u64` for the inputs of `index_edges`. **Assumed** for all other tables, inputs and GPUs. The proofs with tables rest on it. The theorem says the first as `has_tables` in `refinement/src/Statement.antt`, and the second is part of what it asks of memory when a call starts. The ray tracer's bytes on a GPU, which depend on both of its tables, were right (C9) | E36, E37, E38, `scripts/gpu_test.sh` |
| C28 | The `.global` of each table that a proved function reads has the bytes, the size and the alignment of MIR's static, in upstream's own semantics of constants. No thread may write that static. The table's name is a PTX name and stands in no other `.global` of the file, and no name or static is listed twice. So rattle-ptx isn't trusted for a table's numbers, nor for which table is which | **proven** in AnTT with no axioms, for the two tables of the pixel kernel, 2,560 and 168 bytes, and the three of `kernels/tables`. It covers the text of the `.ptx` file. What ptxas and the driver make of it is C27 | E37, `scripts/check.sh` |
| C23 | In the machine code that ptxas 12.9 writes for sm_89, no loop with a call in it changes a uniform register, for the pixel kernel, the filter and the small kernels | shown. A driver has its own compiler, which this doesn't cover | E27, `scripts/check.sh` |

## The proof side

| # | Claim | Status | Evidence |
|---|---|---|---|
| P1 | An `extern "C"` launch contract becomes a printed axiom, and a caller's contract is proven from it in a proved build | shown | E4, `experiments/axioms.sh` |
| P2 | A caller's contract about a `&Scene` (not `repr(C)`, owns a `Vec`) is proven from an import that takes the scene as numbers and slices, and the program gets a verdict. An import that takes `&Scene` itself passes the theorem step, and the verdict refuses it, with `repr(C)` too | shown | E4, `experiments/axioms.sh` |
| P3 | A proved, dynamically linked executable runs with that axiom (needed for `libcuda`) | shown | E4, `experiments/axioms.sh` |
| P4 | `render_gpu` with the real pixel axiom (using `optics`'s and `plain`'s specs) proves | **open**. The import can't take `&Scene` (P2) | — |

## Facts about the target

| # | Claim | Status | Evidence |
|---|---|---|---|
| T1 | Under the PTX ABI, a function with several results disables the ABI, and recursion then fails; 8/16-bit and predicate results are refused | shown (ptxas 12.9) | E2 |
| T2 | `mul.rn.f64` then `add.rn.f64` stay separate (`DMUL`, `DADD`) in sm_89 machine code | shown (ptxas 12.9, nvdisasm 13.5) | E3 |
| T3 | `radiance`'s frame is 536 bytes, from 1,320 before small structs were kept in registers, so a thread needs about 5 KB of stack | the frame is shown, as ptxas 12.9 reports it for sm_89. The stack is a sum of such figures, not measured | E26 |
| T4 | `cvt.rzi.sat` from `f64` saturates on real hardware. What it gives for a NaN no longer matters (E11) | shown on an RTX 4080 SUPER, for the inputs of `saturating_casts` | E16 |
| T5 | HMM lets the kernel read a Rattle host's own `&Scene` | **assumed** | — |

## Not claimed

- That it is fast. The timings in EVIDENCE.md compare rattle-ptx with its own earlier output (E28), and not with another ray tracer.
- Novelty as research. A MIR-to-PTX backend under a trusted compiler is engineering. See ROADMAP.md, "Research
  directions", for what would be new.
