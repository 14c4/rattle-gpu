# Claims

The single record of what this project has shown. Every statement of progress, in the README, an issue, a
commit message or a write-up, cites a row here, and a row changes only with evidence.

- **shown**: an experiment demonstrates it. The Evidence column names the experiment in [EVIDENCE.md](EVIDENCE.md)
  and the command that reruns it.
- **assumed**: relied on, and not yet tested.
- **open**: not done.

Where a claim needs more than a line, its table has a short form, and the number links to the full statement below. The
full statement is the one that counts.

## rattle-ptx and the pixel kernel

| # | Claim | Status | Evidence |
|---|---|---|---|
| C1 | rattle-ptx compiles `plain::pixel` and everything it calls (88 function instances, 89 PTX functions with the entry, 2 statics) with nothing refused | shown | E5, `scripts/check.sh` |
| C2 | ptxas 12.9 accepts the PTX, whose target is sm_75, for sm_75 and sm_89 without warnings | shown | E5, `scripts/check.sh` |
| C3 | The PTX computes the CPU's exact bytes under PTX semantics as `tools/ptxsim.py` models them: 9 pixels of `stairs` at 64×48 | shown | E6 |
| C4 | Same, for `f64::sin_cos` at 8 angles from 0.5 to 1e300, which runs the 128-bit argument reduction | shown | E7, `scripts/check.sh` |
| C5 | Every one of the 89 generated functions runs in some test: pixel 2285 runs 73, and the angle test runs the other 16 | shown | E7 |
| C6 | A deliberately wrong instruction makes the simulated pixel differ | shown | E6 |
| C7 | A fresh setup rebuilds `golden/pixel.ptx` byte for byte | shown on three machines, the last without rattleup, which is gone (E63), and in CI for every push to `main`, every pull request that changes more than docs, and a push to another branch unless a pull request covers it or a newer push replaces it ([CI.md](CI.md)) | E8, E63 |
| [C8](#c8-the-simulator) | `tools/ptxsim.py` models every PTX instruction rattle-ptx emits as the PTX ISA defines it | shown by reading the ISA, not proven | E12, E16, E27 |
| [C9](#c9-the-gpu-runs) | **An NVIDIA GPU produces the CPU's bytes** for the ray tracer, the image filter, all 54 small kernels and the 45 proved ones | shown on one GPU, an RTX 4080 SUPER | E65, E133, `scripts/gpu_test.sh` |
| [C10](#c10-the-mir-is-the-proved-one) | The MIR compiled is the MIR the ray tracer's proof covers | shown | E19, `scripts/check.sh` |
| C11 | rattle-ptx handles programs beyond this kernel | **open**. Of 296 upstream programs, 80 pass in the simulator, 2 more pass but check nothing themselves, 214 are refused, and none gives a wrong result | E90, E132, `tests/upstream/run.py`. Refused: the heap, printing, files and threads, and `dyn`, indirect calls, SIMD, atomics, statics that a thread can write or that lead back to themselves, coroutines, 128-bit division, float remainders and a few more (E91). Each program outside E10, E13 to E15, E17 and E90 is untested |
| C12 | rattle-ptx is correct in general | **open** (Level 0: rattle-ptx is trusted, not verified). The functions of C20 and C24 are proved | ROADMAP.md, Levels 1–2 |
| C13 | Wrapping shifts equal the CPU at every integer width, amounts at or above the width included, in the simulator | shown | E9, `scripts/check.sh` |
| C14 | On the 54 small kernels of `tests/kernels`, the CPU, Rattle's interpreter and the simulated PTX agree | shown | E10, E26, E32, E34, E36, E130, E131, `scripts/check.sh` |
| C15 | rattle-ptx handles or refuses every mode and marker of the operators, casts and places it accepts | shown by review against upstream's `Operators.antt`, not proven | E11 |
| C16 | `launcher/gpu_run` reads both forms of dump, passes equal results and any NaN for another, and finds a wrong value | shown on a fake driver | E10, `scripts/check.sh` |
| C17 | On the 13 kernels of `tests/kernels/panics.rs`, the simulated PTX traps for exactly the indices at which the CPU panics | shown. On a GPU, one kernel that panics makes its launch fail (E16) | E13, `scripts/check.sh` |
| C18 | On an image filter in ordinary Rust (`kernels/filter`: `f32`, `exp`, closures, a `Vec` behind a pointer), the simulated PTX gives the CPU's bytes for all 3,072 pixels of a 64×48 picture | shown | E14; `scripts/check.sh` runs 64 of them |
| C19 | A kernel that writes through its context traps, and leaves the context as it was: 9 kernels, by a `Cell`, a cast, `&mut`, an unaligned write, a call, a struct, two bulk copies and a fill | shown in the simulator. On an RTX 4080 SUPER, `write_cell` and `write_copied` make their launches fail | E17, E18, E130, E133, `scripts/check.sh` |
| C35 | **An `f32` pixel kernel gives a color that upstream's spec allows,** with a slack of 3/100,000 and the 289 throws of the `f64` kernel, for every scene and pixel, and it ends and doesn't panic | **proven** by Rattle, in a program whose verdict rests on no axioms. rattle-ptx compiles that verdict's MIR, and is trusted for it. On an RTX 4080 SUPER that PTX, and the PTX of what upstream's MIR optimizer makes of the MIR, give the CPU's bytes for `stairs` at 64×48 and 320×240 | E104 to E108, `kernels/f32_pixel/check.py`, `experiments/f32_speed/run.sh` |
| C36 | **The optimized `f32` pixel kernel's PTX does what its optimized MIR says,** for its 5 functions, with all calls, and for the `.entry` around them. Its whole `.ptx` file is accounted for, as in C34 | **proven** in AnTT with no axioms, by the proof that rattle-ptx writes, under the assumptions of C20, C34 and C25 with `.f32` too. **No proof connects the optimized MIR to that of C35's verdict.** Upstream's theorem about its optimizer, and its proofs of the optimizer's code, pass here. But the build that wrote this MIR is unproved, and the theorem is about whole programs, not a kernel's call. P16 goes from there to a kernel's result, if the functions are derived. That is shown for `walk` (P17) and not for this kernel. On an RTX 4080 SUPER this PTX gives the CPU's bytes for `stairs` at 64×48 and 320×240 | E108, E109, E140, E151, E190, `kernels/f32_pixel/prove_ptx.py` |
| C37 | **An `f32` pixel kernel with a tree has the contract of C35,** word for word, for every scene, every pixel and whatever tree is proposed for it. A proved check takes a tree or rejects it, and without a tree each ray tries every thing | **proven** by Rattle, in a program whose verdict rests on no axioms. The builder is unproved, and nothing rests on it. That the trees of `stairs` and `town` are taken is shown on the CPU | E117, `kernels/bvh_pixel/check.py` |
| C38 | **The optimized PTX of the kernel of C37 does what its optimized MIR says,** for its 6 functions, with all calls, and for the `.entry` around them. Its whole `.ptx` file is accounted for, as in C34 | **proven** in AnTT with no axioms, under the assumptions of C36. **No proof connects the optimized MIR to that of C37's verdict,** as C36 says of its own. On an RTX 4080 SUPER this PTX gives the CPU's bytes for `stairs` and `town` at 64×48 and 320×240 | E118, E119, E120, E190, `kernels/bvh_pixel/prove_ptx.py`, `experiments/bvh_speed/run.sh` |
| C39 | **The proved kernel with a tree takes 3.5 to 3.9 times as long as a CUDA baseline** that samples the same paths and isn't proved, and 2.7 to 2.9 times as long as its own algorithm in CUDA C++, which gives the same bytes. At 1280×720, for `stairs` and `town`: the kernel's time alone, by CUDA events | shown on one RTX 4080 SUPER with driver 621.47 under WSL2, in two runs of 10 rounds. `stairs` at 320×240 was inconclusive in both. The baseline's pictures are within limits that were set before, and that is a test. It says nothing of OptiX, of other scenes or GPUs, or of what a proof costs | E121 to E125, `experiments/cuda_baseline/run.py final` |
| C48 | **The optimized PTX of both `f32` kernels gives the CPU's bytes in the simulator** for 3 pixels each at 64×48, of `stairs` and, for the one with a tree, `town`. No proof connects that PTX's MIR to the verdict's (C36, C38), and a mistake of the optimizer would have a proof too. So each run of `scripts/check.sh` tests it, and finds a kernel with one path less for each pixel | shown. Of their functions the two that compute a sine or cosine in `f64` don't run in these pixels | E126, `tests/f32_pixels/run.py`, `scripts/check.sh` |
| C40 | **`sum_bytes` and `sum_words` of `kernels/sums` give the exact sum of an index's chunk,** up to 256 elements from `256 * index` on, for every slice and index, and they end and don't panic. `sum_words` asks that all elements of its slice together are below 2^64. P20 and P21 have launches of them | **proven** by Rattle, in a program whose verdict rests on no axioms. C20 and C34 have their PTX. Both ran on a GPU as launches of one sum (E166). In the simulator, launches of them on what the one before left give the CPU's sum for 15 inputs of up to 65,537 bytes, by up to three launches. That is a test | E160, `kernels/sums/check.py`, `kernels/sums/prove_ptx.py`, `scripts/check.sh` |
| C45 | **The two kernels of a blur in integers meet their contracts:** `rows` gives the sum of 5 pixels along the row, with the weights 1 4 6 4 1 and the nearest pixel past an edge, and `columns` that along the column, divided by 256 to the nearest. For every picture whose slice has width × height elements, and every index in it. They end, don't panic, and no number overflows. `columns` asks that no sum is above 4,080 | **proven** by Rattle, in a program whose verdict rests on no axioms. The PTX of that verdict's MIR is C47. In the simulator both, one after the other, give the reference's bytes for 32 pictures, and for 45 pixels of four with up to 2^32 - 128. Not run on a GPU | E180, `kernels/blur/check.py` |
| C46 | **The two passes together are the blur:** if `columns` gets a list with what `rows`'s contract says for each pixel, its contract gives the weighted mean over 5 × 5 pixels, rounded once. For every width, height and picture, empty ones too, and what it asks of the sums holds. Rounded after each pass it would be another picture, up to 1 off | **proven** by AnTT with no axioms, in the same step. It is about lists of numbers. That a launch leaves such a list, and that the next one finds it, is M12's own claim and **open** | E180, `kernels/blur/check.py` |
| C23 | In the machine code that ptxas 12.9 writes for sm_89, no loop with a call in it changes a uniform register, for the pixel kernel, the filter and the small kernels | shown. A driver has its own compiler, which this doesn't cover | E27, `scripts/check.sh` |

## The proofs from MIR to PTX

AnTT accepts the proofs with no axioms. They hold under the PTX semantics of `refinement/src/Machine.antt`, which is an
assumption about ptxas, the driver and the GPU.

| # | Claim | Status | Evidence |
|---|---|---|---|
| [C24](#c24-the-pixel-kernel) | **The PTX of all 88 functions of the pixel kernel does what their proved MIR says.** The `.entry` is C34, and the launch isn't covered | **proven**, under the assumptions below | E30 to E58, `scripts/check.sh` |
| [C20](#c20-the-proved-small-kernels) | **The PTX of forty-seven small kernels does what their MIR says**, for all arguments and memory for which the MIR is defined | **proven**, under the assumptions below | E20 to E58, E160, `scripts/check.sh` |
| [C34](#c34-the-entry) | **Each thread that starts at the `.entry` of the pixel kernel or of those forty-seven computes the result for its index**, stores it in its own element of the array and changes nothing else, or ends if there is none to compute. **Nothing in the `.ptx` file is unaccounted for:** it is the proved tables, functions and entry, a named header, a prototype of each function, empty lines and `//` comments | **proven** for one thread, under the assumptions below | E64, E66, E150, E151, E160, `scripts/check.sh` |
| C47 | **The PTX of the blur's two kernels, `rows` and `columns`, does what their MIR says,** with `near`, which both call, and the `.entry` around each. Each whole `.ptx` file is accounted for, as in C34. The MIR is that of C45's verdict | **proven** in AnTT with no axioms, by the proof that rattle-ptx writes, under the assumptions of C20 and C34. It is about one thread, and says nothing of a launch | E181, E190, `kernels/blur/prove_ptx.py` |
| [C22](#c22-what-the-checker-accepts) | Any set of PTX functions that the checker of `refinement/` accepts implements its MIR | **proven**, under the assumptions below | E23 to E58, `scripts/check.sh` |
| [C28](#c28-the-tables-in-the-file) | The tables in the `.ptx` file have the bytes, the size and the alignment of MIR's statics | **proven** | E37, `scripts/check.sh` |
| [C21](#c21-the-model-against-the-simulator) | The PTX semantics that the proofs assume does what `tools/ptxsim.py` does, on 400 random programs, and what one GPU does, step by step, on the 314 of them that ptxas accepts | shown | E21 to E62, E80, E81, `scripts/check.sh`, `tests/gpu_model/run.sh` |

## What the proofs assume of a GPU

"Tested" is on one GPU, the RTX 4080 SUPER of C9.

| # | Claim | Status | Evidence |
|---|---|---|---|
| [C25](#c25-floats) | `f64` arithmetic follows IEEE 754 | shown for the inputs tested, else assumed | E32, E33 |
| [C26](#c26-integers-comparisons-and-conversions) | Integer operations, `f64` comparisons and conversions do what the PTX ISA says | shown for the inputs tested, else assumed. **One sequence is wrong on that GPU** (T7) | E34, E35, E102 |
| [C27](#c27-tables-on-the-gpu) | A table's name gives its address, and the driver has put the table's bytes there | shown for the tables tested, else assumed | E36 to E38 |
| [C29](#c29-128-bit-arithmetic) | The instructions of 128-bit arithmetic do what the PTX ISA says | shown for the inputs tested, else assumed | E43, E47 |
| [C30](#c30-frames-and-the-stack) | Frames overlap no other and are aligned, and every call finds room on the stack | the first two shown for the calls tested, else assumed. The room is assumed | E44, E47, E53, E56 |
| [C31](#c31-the-threads-number) | `%tid.x` gives a number that never changes, and `mad.lo.u32` the low 32 bits | assumed | E27, E49, E52, E56, E59 |
| [C32](#c32-enums) | The instructions that enums need do what the PTX ISA says | assumed | E50, E52, E56 |
| [C33](#c33-checks-for-the-stack) | Each check that a pointer leads to the stack says yes | shown for `filled`, else assumed | E51, E52 |

## The launch, as Rattle sees it

Where a row says that `antt-core` accepts a theorem (P8, P13 to P15, P20 to P22), it ran with `--kernel new`. That is AnTT's main kernel, which `antt check` uses too. So it is a second check of the terms, without the elaborator, and not one by another kernel.
AnTT's other kernel, whose rules its authors have proved sound, accepts what P13 to P15 rest on (R3), and what P21 and P22 do (R4). The launches of P20 are part of that.

| # | Claim | Status | Evidence |
|---|---|---|---|
| P1 | An `extern "C"` launch contract becomes a printed axiom, and a caller's contract is proven from it in a proved build | shown | E4, `experiments/axioms.sh` |
| P2 | A caller's contract about a `&Scene` (not `repr(C)`, owns a `Vec`) is proven from an import that takes the scene as numbers and slices, and the program gets a verdict. An import that takes `&Scene` itself passes the theorem step, and the verdict refuses it, with `repr(C)` too | shown | E4, `experiments/axioms.sh` |
| P3 | A proved, dynamically linked executable runs with that axiom (needed for `libcuda`) | shown | E4, `experiments/axioms.sh` |
| [P4](#p4-render_gpu) | **`render_gpu` gives a picture that the spec allows**: `plain::render`'s contract, for every scene, if it returns and its two axioms hold | **proven from two axioms**, the launch's contract and excluded middle | E70, `gpu/test.py` |
| [P5](#p5-the-launcher) | The launcher gives the kernel the scene that `render_gpu` got, and reports each failure of the driver | tested without a GPU | E71, `gpu/test.py` |
| P6 | On an NVIDIA GPU, `render_gpu` gives the CPU's picture, byte for byte: `stairs` at 64×48 and 320×240 | shown on one GPU, an RTX 4080 SUPER under WSL2. This is a test: no proof says that the bytes are equal | E72, E84, `gpu/gpu_test.sh` |
| P7 | If a run of `double`'s MIR gives `v` for a context and an index, `v` meets the contract that Rattle proves of it. The premise is the goal that the compiler proves. Nothing here is about PTX or a launch | **proven** for `double` | E67, `launch/check.py` |
| P8 | If a run of the MIR of a program that calls `pixel_kernel` gives 1, the color that it asked about is one that the kernel's contract allows, for every scene of fewer than 2^31 things whose numbers fit their types, every pixel and every color. The program starts, and no run does anything undefined. Its only statics are the scene's and the kernel's two tables. In that program the four methods of `alloc`'s `Global` have replacement bodies, which refuse or do nothing, proved against `alloc`'s own contracts. The kernel calls none of them, and its own functions are the compiler's. Nothing here is about PTX or a launch, and no run was computed that gives 1 | **proven**, on no axioms. `antt-core` was run by hand | E68, E69, `launch/ray_tracer/check.py`, `launch/ray_tracer/unfinished/README.md` |
| P9 | If one thread of `double.ptx`, started as `launch/thread/Statement.antt` says and running by itself, has ended, and its index is below the launch's count, its element of the array holds the context times its index. Two premises are what P7 proves, in the same words. It assumes that the context and the stack lie from 4096 up to 4096 below 2^47, and that a call finds room on the stack. It doesn't say that the thread ends, that it changes nothing else, or anything of other threads | **proven** for `double`, under the model of PTX | E73, `launch/thread/check.py` |
| P10 | When a whole launch of `double.ptx` has ended, in whatever order its threads' instructions went, each element of the array holds the context times its index, and nothing else in shared memory has changed. On the way no thread traps or does what PTX leaves undefined, and each reads only the context and its own stack, and writes only its own stack and its own element. It assumes the start that `launch/thread/Launches.antt` lists, what P9 assumes, and that a GPU behaves like `launch/thread/Model.antt` when no thread touches what another writes. It doesn't say that the threads end | **proven** for `double`, under the model of PTX and of a launch | E74, `launch/thread/check.py` |
| P11 | A thread of any kernel, however it calls, loops, stores and uses its stack, leaves MIR's memory well-formed and all of it that isn't on its own stack as it was. In MIR's memory it reads only what was there at the start and its stack, and writes only its stack. It asks for no atomic access, fence or exposed pointer if a test of its program's MIR says so. It assumes that all that isn't on the stack is only read, and that the program has no thread locals and no foreign code. It isn't applied to `pixel_kernel` yet | **proven**, for MIR's side of a thread | E75, `launch/thread/check.py` |
| P12 | A thread that the driver starts at the `.entry` of `pixel.ptx`, as `launch/thread/Starting.antt` says (`IsLaunched`), meets all that C34 and P11 ask of a start, for every scene, index and color. MIR's side is a program that calls the kernel once, up to that call. Of that program it takes a list of closed facts (`IsLinked`), which hold of the linked program of E69 (E78). What the thread does then is P13 | **proven**, for the start | E76, `launch/ray_tracer/thread/check.py` |
| P13 | If such a thread of `pixel.ptx` has ended, and its index is below the launch's count, the three bytes of its element are a color that `pixel_kernel`'s contract allows for that index. The launch's count is no more than the picture has pixels, and the scene fits (E69). Rattle's proof about the program for one call and the facts of P12 are those of E69's linked program, joined in `antt-core`. It is one thread by itself, and says nothing of whether it ends | **proven**, for one thread | E77, E78, `launch/ray_tracer/thread/check.py`, `launch/ray_tracer/unfinished` |
| P14 | When a whole launch of `pixel.ptx` has ended, in whatever order its threads' instructions went, each pixel's three bytes are a color that `pixel_kernel`'s contract allows for it, and nothing else in shared memory has changed. On the way no thread touches what another writes, or does what PTX leaves undefined. **That none traps rests on two assumptions of the model of PTX:** each check that a pointer leads to the stack says yes (C33), of which `pixel.ptx` has two, in `dice::shifted` and in `Iter::next`, and each call finds room on the stack (C30). Where a check says no the thread traps, and where there is no room nothing is known. The model has no step there, so this says nothing from there on. It also assumes that the driver does its part (`IsALaunch` in `launch/thread/Launching.antt`), that the scene fits (E69), and the model of a launch (`Model.antt`). It says nothing of whether a launch ends, and P15 joins it with P4's axiom | **proven**, under the model of PTX and of a launch | E79, `launch/thread/check.py`, `launch/ray_tracer/thread/check.py`, `launch/ray_tracer/unfinished` |
| P15 | What P4's axiom ensures of `launch_pixels` holds for all arguments, if it gives 0 only when `MayGiveZero` holds (`launch/ray_tracer/thread/Promises.antt`): the picture has no pixels, or the kernel ran for all of them on the scene's bits, as P14 has it, and `out` is a copy of the array. That the launcher and the driver see to this is assumed, and tested for the launcher | **proven**, from excluded middle | E82, E83, E153, `launch/ray_tracer/unfinished/link.sh`, `gpu/launch.py`, `gpu/test.py`, `launch/ray_tracer/given.py` |
| P16 | **If** the functions of an optimized program are `AreDerived` from the old one's, in the sense of upstream's theorem about its optimizer, then what M6 asks of a program that calls the kernel (`IsProved`) carries over from the old program to the new one. For any kernel, if the old program also gives bytes, has no system calls, and has a contract that can hold in one way only. That is so for `walk` of `kernels/calls`. P17 has `AreDerived` for `walk` | **proven** in AnTT with no axioms, with `AreDerived` as a premise | E141, `launch/optimized/check.py` |
| P17 | **What `tools/mir_optimize` wrote for `walk` of `kernels/calls` is `AreDerived`** from the verdict's MIR, in the program that asks about any index and any answer, for any context. So by P16 a run of that program with the optimized functions that says yes shows what `walk`'s contract asks for, and no run does anything undefined. Nothing is assumed of the optimizer: AnTT checks the bytes that it wrote, by two checkers that are proved right. It covers `walk`, `begin` and `step`, and says nothing of PTX, of a launch, or of the `f32` kernel | **proven** in AnTT with no axioms, for `AreDerived`. The rest is from Rattle's proof of the program with the verdict's MIR, as in P16 | E142, E143, `launch/optimized/derive/check.py` |
| P18 | **107 of the 159 functions of the `f32` pixel kernel, and 109 of the 179 of the one with a tree, are `Derived`** from the verdict's MIR to what `tools/mir_optimize` wrote for them, with all that they inline, in each program for x86-64 that has the kernel's functions and the types of the verdict's file, whatever else it declares, and lets types nest at least 32 deep. They are the small ones: neither kernel itself, nor any other function that is left after the optimizer, is among them. So nothing follows for either kernel's result. That a program has these functions and types is a premise, and that the bytes are those of the verdict's file is compared by a script. Nothing is assumed of the optimizer. It says nothing of PTX | **proven** in AnTT with no axioms, under that premise | E145, E146, E148, E149, `launch/optimized/derive/coverage.py` |
| P19 | **Launches of any kernels can be put together:** if each one leaves in memory what the next one asks for, all of them together leave what the last one does. That a launch finds its input is proved from what the launches before it left, and not assumed. It holds for any number of launches that have ended, one after another, as `launch/chain/Chain.antt` says (`Chain`). That file is trusted. What it assumes beyond M6 is that the program's own memory stays as it was between two launches and that the next one sees it, that each starts only when the one before has ended, and that no stack lies on any of that memory. It doesn't say that a launch ends, and only `launcher/sum_launch.c` is written to see to a `Chain` (P22) | **proven** in AnTT with no axioms, under the model of PTX and of a launch. For two launches of `double`, and for one of a small kernel and then one of `double`, it is used, and for the second pair there is a chain with all its runs | E161, `launch/chain/check.py`, `scripts/check.sh` |
| P20 | **A launch of `sum_bytes` or `sum_words` leaves the sum of each chunk, for any slice:** element `i` of its array is the sum of the up to 256 elements from `256 * i` on, and nothing else in shared memory has changed. The slice may be any that lies where upstream's memory has room. For `sum_words` all its elements together have to be below 2^64. The launch has to have ended, and memory has to hold the slice when it starts. It is about the PTX in `golden/proved`. It says nothing of several launches | **proven** in AnTT with no axioms, under the model of PTX and of a launch. It takes from Rattle's proof that each kernel meets its contract. `antt-core` checked both as one, for what P21 says | E162, E164, `launch/sums/check.py`, `scripts/check.sh` |
| P21 | **Several launches leave the sum of a slice of bytes:** `sum_bytes` first, and then `sum_words` on what the launch before left, until one number is left. That number is the sum of all bytes, for every slice that fits. That no sum overflows, that each launch finds what the one before it left, and that it is a finite number of launches, are proved. For up to 2^40 - 2^15 bytes there are at most five launches, and that is the largest length for which each chunk has a thread with a number of its own. **That each launch ends is assumed,** as in M6, and so is what `launch/chain/Chain.antt` says of the time between two. P22 has the program | **proven** in AnTT with no axioms, under the model of PTX and of a launch. `antt-core` accepts it together with the compiler's proofs of both kernels, with nothing assumed of them, and so does AnTT's proved kernel (R4). `scripts/weekly.sh sums` does that again each week, and `scripts/check.sh` compares the files with those that were accepted. P22 has the runs on a GPU | E163, E164, E167, `launch/sums/check.py`, `scripts/check.sh`, `launch/sums/link.sh` |
| P22 | **If `launch_sum` of `launcher/sum_launch.c` gives 0 only when `launch/sums/Promises.antt` allows it, the number that it leaves is the sum of the bytes that it got.** That it does so is trusted, and tested on a fake driver. `Promises` asks for at most 2^40 - 2^15 bytes, that all was written before the first launch, that the launches ran one after another and that each has ended. Both files were read and approved by the project's owner. On one GPU it gives the CPU's sum for 81 slices, by up to five launches (E166), which is a test | **proven** in AnTT with no axioms, but for the promise itself, and joined with the compiler's half by `antt-core`, as P21. The launcher is C, and no theorem is about it | E165, E166, E167, `launch/sums/check.py`, `launch/sums/link.sh`, `tests/sum_launch/run.py`, `scripts/check.sh`, `scripts/gpu_sum.sh` |

## What was made again

For M11b, which isn't done. All of it was made by this project's own agents, and no one else has. [TRUST.md](TRUST.md) lists what the results still rest on.

| # | Claim | Status | Evidence |
|---|---|---|---|
| R1 | The CPU's results that the simulator and the GPU runs are compared with come out again: the pixels and the scene of `stairs` at 64×48 and 320×240, but for the addresses in the file, and `sin_cos` at 8 angles | shown on one CPU, with the unofficial compiler of E63 | E170, `tests/scene_dump/check.py` |
| R2 | In a container with a bare Ubuntu, `scripts/setup.sh` works, `scripts/check.sh --full` is GREEN, and `antt-core` accepts `Final.launch_pixels` with the library proved from source | shown once, at `11e717f`, with the unofficial compiler of E63, and not in one go | E171, `scripts/reproduce.sh` |
| R3 | **AnTT's proved kernel accepts what P13 to P15 rest on:** the eleven theorems of `link.sh`, with the same statements and the same axioms, and it refuses the seven wrong versions. For P14, which has no axiom, its authors' theorem then gives a model. For P15 it doesn't, since that has one | shown | E172, `launch/ray_tracer/unfinished/proved_kernel.sh` |
| R4 | **AnTT's proved kernel accepts what P21 and P22 rest on:** `Final.sum` and `Final.launch_sum`, on no axioms, from the same terms that the main kernel gets, and it refuses the two wrong joins. So its authors' theorem gives a model for both | shown | E167, `launch/sums/link.sh` |

## Facts about the target

| # | Claim | Status | Evidence |
|---|---|---|---|
| T1 | Under the PTX ABI, a function with several results disables the ABI, and recursion then fails; 8/16-bit and predicate results are refused | shown (ptxas 12.9) | E2 |
| T2 | `mul.rn.f64` then `add.rn.f64` stay separate (`DMUL`, `DADD`) in sm_89 machine code | shown (ptxas 12.9, nvdisasm 13.5) | E3 |
| T3 | `radiance`'s frame is 536 bytes, from 1,320 before small structs were kept in registers, so a thread needs about 5 KB of stack | the frame is shown, as ptxas 12.9 reports it for sm_89. The stack is a sum of such figures, not measured | E26 |
| T4 | `cvt.rzi.sat` from `f64` saturates on real hardware. What it gives for a NaN no longer matters (E11) | shown on an RTX 4080 SUPER, for the inputs of `saturating_casts` | E16 |
| T5 | HMM lets the kernel read a Rattle host's own `&Scene` | **assumed** | — |
| T6 | ptxas 12.9 optimizes `abs.f32` of a number, compared with -1 by `setp.ge.f32`, to "true", which is wrong for a NaN. With the sign bit cleared by `and.b32`, as rattle-ptx writes `abs`, the comparison stays | shown by reading the machine code for sm_89. Driver 621.47 does the same on an RTX 4080 SUPER | E101, E102 |
| T7 | Driver 621.47 optimizes `(x \| 1) * (x \| 1) & 1`, by `or.b32`, `mul.lo.u32` and `and.b32`, to 0, which is always wrong | shown on an RTX 4080 SUPER. Without the driver's optimizer it is right | E102 |
| T8 | ptxas 12.9 inlines none of the functions that rattle-ptx writes, at its default level | shown for two kernels, by reading the machine code for sm_89 | E106 |

## Not claimed

- That the PTX of the `f32` kernel of C35 does what the verdict's MIR says: C36 is about the MIR after upstream's optimizer. Nor anything of its launch.
- The same of the kernel with a tree of C37, for which C38 stands in place of C36.
- Anything of the kernels in `experiments/f32_speed` but their times (E102, E107, E109). They are unproven.
- Anything of the other `tree_` kernels in `experiments/bvh_speed` but their times (E112, E114, E116), and that a proof covers the step from `tree_2`'s and `tree_4`'s optimized MIR to PTX, and that of `tree_4`'s variants (E113, E115). Their contract is unproven.
- That an optimized kernel's PTX rests on a proof all the way. The verdict covers the MIR before upstream's optimizer (E106), and E140 lists what is missing from there to the MIR after it. P16 and P17 close that for the MIR of `walk`, and not for the `f32` kernels: the checkers cover two of the five relations that they need, and take 724 of 803 steps and 799 of 929 (E149). P18 has the functions for which that is enough.
- That a launch of the sum (M13) ends, or that the sum comes out right on every GPU. P21 is about launches that have ended, and P22 trusts the launcher and the driver. [M13_DESIGN.md](M13_DESIGN.md) says what stays assumed.
- That it is as fast as CUDA. It isn't: C39 has by how much, for one kernel and two scenes. All other timings in EVIDENCE.md compare rattle-ptx with its own output. Those of E102 to E119 come from `launcher/gpu_run.c`. The baseline's launcher gives up to 3.9 times shorter times for the same PTX (E119, E124), and why wasn't tested, so their factors may not hold there.
- Anything of the CUDA kernels in `experiments/cuda_baseline` but their times, and that their pictures passed. They are unproven.

## Full statements

### P4. render_gpu

**`render_gpu` in `gpu/src/lib.rt` has the contract of `plain::render`**: for every scene, the picture that it returns is one that the spec allows, with a tolerance of 1e-9. It panics if the launch fails.

**Status:** **proven** by Rattle, in a program whose verdict rests on exactly two axioms, which `gpu/axioms.txt` has as the verdict prints them:

1. **`gpu::launch_pixels`, the launch's contract.** The caller gives room for width × height pixels, and that many threads, rounded up to whole blocks of 128, are fewer than 2³², so no index wraps around. If the launch then returns 0, each pixel is one that `pixel_kernel`'s contract allows for its index, in the scene that the numbers stand for. What it says of each pixel is that contract by name, in `gpu/specs/Launch.antt`, which rattle-ptx writes (E83). Rattle also takes from it that the call is safe, gives valid values and doesn't end the process. For Rattle this stays an assumption. It covers `launcher/pixel_launch.c`, the kernel's PTX and its `.entry`, ptxas, the driver, the GPU, and that each thread has enough stack. **Outside Rattle, what it ensures is proved (P15),** from what the launcher and the driver have to see to, and the models of PTX and of a launch.
2. **`Prim.Axiom.lem`, excluded middle**, which is AnTT's own. Rattle allows an import's contract only in `Type 0`, and the spec of a pixel is in `Type 1`. Excluded middle gives each such claim an equivalent one in `Type 0`. AnTT's authors expect it to be consistent with their logic, and haven't proved that.

`render_gpu` is proved to meet what the launch asks for, and that the numbers which it passes stand for its scene.

**Not covered:**

- That the picture is the CPU's. The spec allows many pictures, so equal bytes can only be tested (P6).
- What the program does around `render_gpu`: its `main` promises nothing about the file that it writes.
- Launches at the same time. An axiom speaks of every call, but the launcher handles one at a time. The program makes one.
- What each verdict with foreign code trusts: Rattle's backend, the link, libc and all other code in the executable.

**The launch asks for no more than the kernel's own contract gives:** `one_by_one` in the same file calls `pixel_kernel` for each index in turn, and is proved to give what the launch promises. That a launch gives what this loop gives is P15.

Evidence: E70, `gpu/test.py`.

### P5. The launcher

`launcher/pixel_launch.c` rebuilds the `Scene` in memory that the GPU reads, with Rattle's layout, which C isn't promised. For a scene with balls and blocks, each field has Rattle's own bytes, and so has every byte that the kernel reads in the simulator. There the kernel's PTX gives the CPU's pixels from that memory. The comparison fails if two neighboring fields change places in C, or two fields in Rattle.

It gives an error if any function of the driver that it calls fails, refuses a PTX file whose SHA-256 isn't the recorded one, and refuses a scene of 2^31 things or throws of noise. With that last check it has run on a GPU too (E84), for a scene that passes it. The refusals are tested on a fake driver.

**The file that it loads is the one in the proof.** The recorded SHA-256 is that of `golden/pixel.ptx`, and of the text that the pixel kernel's proof is about, as AnTT gives it. `gpu/ptx_hash.py` compares the three, and finds one changed byte in any of them. This is a tested check in a trusted launcher, and not a proof.

**Status:** **tested**, with a driver that runs nothing, for one small scene and the same without its things. No proof covers it. If it were wrong, the launch's axiom would be false. It handles one call at a time.

Evidence: E71, E82, E151, `gpu/test.py`, `gpu/ptx_hash.py`.

### C8. The simulator

`tools/ptxsim.py` models every PTX instruction rattle-ptx emits as the PTX ISA defines it.

**Status:** shown by reading PTX ISA 9.5, not proven. The two cases that it leaves open, `div` and `rem` of negative numbers, round toward zero on an RTX 4080 SUPER for the inputs of `signed_division`. It runs one thread at a time, so it can't show what goes wrong between threads, and that has happened (E27).

Evidence: E12, E16, E27.

### C9. The GPU runs

**An NVIDIA GPU produces the CPU's bytes**: the ray tracer's `stairs` at 64×48 and 320×240, the image filter at both sizes, and all 54 small kernels, `sin_cos` at large angles among them, any NaN equal to any other. So do the 45 kernels whose PTX is proved (C20), for 1,024 indices and one context each.

**Status:** shown on one GPU, an RTX 4080 SUPER (sm_89) under WSL2, from managed memory.

The last run covers the PTX in `golden/` as it is now, with bulk copies and statics that point to statics (E133), **but for `sum_bytes` and `sum_words`** (E160) **and the blur's `rows` and `columns`** (E181). The first two ran by themselves, as the launches of 81 sums (E166). The blur's haven't run on a GPU. An earlier one failed on the ray tracer, because ptxas shared a loop's counter between threads, and led to a fix (E27).

Evidence: E16, E18, E22, E24, E27, E28, E31, E33, E35, E38, E40, E47, E52, E56, E59, E65, E133, `scripts/gpu_test.sh`.

### C10. The MIR is the proved one

The MIR compiled is the MIR the ray tracer's proof covers: `golden/pixel.ptx` is what rattle-ptx gives for the MIR of a verdict with no axioms. The kernel's contract there is that its color is one the spec allows for its pixel.

**Status:** shown for the present `golden/pixel.ptx`, which is also what the GPU ran (E28, E31), with an unofficial build of the compiler, whose SHA-256 is the one that five people report from their own bootstraps (E63). That the file holds the verdict's MIR is trusted, as upstream says.

Evidence: E19, `scripts/check.sh`.

### C24. The pixel kernel

**The PTX of all 88 functions of the pixel kernel does what their proved MIR says.**

So a call of `pixel_kernel` goes as its MIR allows, through all that it calls and until it returns, for every scene and index for which the MIR is defined, under what the status below names. Rattle's verdict says that it is where the kernel's contract is met.

Among them are `Vec3`'s `dot`, `add`, `sub`, `mul`, `div`, `unit` and `mirrored`, `sqrt` and `mul_add`, `small_sin` and `small_cos`, `split_at`, `point`, `color`, `develop`, `sine::mark` and `quarter_turns::word`, which read tables, and `quarter_turns::digits` and `quarter_turns::part`, which give and take a `u128`, and `slab`, `nonzero` and `double::to_bits`, which have an `if`, and `max` and `min`, which also have `|` on `bool`, and `turns_of`, `reduce_large` and `reduce`, which have 128-bit arithmetic or call what does, `split_further`, which has a frame, `sin_cos` with all that it needs, `Iter`'s `drop`, which has no result, `chord`, `hit_block`, `hit_ball` and `hit`, which say what a ray meets, `Iter::next`, `dice::shifted`, which has a loop, `first_hit`, which finds the nearest thing that a ray meets, `sunlight`, `radiance`, which calls itself, `sample`, which gives one of the 289 samples of a pixel, and `pixel`, which takes their mean.

`golden/pixel_proofs.txt` has all of them.

**Status:** **proven**, as C20. The text is that of `golden/pixel.ptx`, and the MIR that of the ray tracer's verdict (C10).

**Not covered:** the launch. The `.entry`, which picks the index, passes the scene and stores the color, is C34. This statement alone says nothing of the kernel's contract. P13 and P14 join it to Rattle's proof of that (C10), for a thread and for a launch.

`pixel_kernel` leads to all the others, so it rests on all of this: that the tables are where the proof has them, with their bytes (C27, nineteen functions), 128-bit arithmetic (C29, ten), frames and stores, and that every call finds room on the stack, with what ptxas adds (C30), the number of the thread (C31, seven), the instructions that enums need (C32, ten functions), and that each check for the stack passes (C33, eight). For the four that lead to `radiance`, itself among them, the stack matters more (C30). A NaN may be another than the CPU's.

Evidence: E30, E32, E34, E36, E39, E41, E42, E43, E44, E45, E46, E50, E51, E55, E57, E58, `scripts/check.sh`.

### C20. The proved small kernels

**The PTX of forty-seven small kernels does what their MIR says**: `kernels/double`, the five of `kernels/integers`, `mirror` of `kernels/structs`, whose structs are in registers, `walk` of `kernels/calls`, `blend` and `slope` of `kernels/floats`, which compute with `f64`, `narrow` and `signed` of `kernels/numbers`, `rounded`, `clamped` and `ordered` of `kernels/conversions`, `looked_up` and `entered` of `kernels/tables`, `carried`, `added` and `shifted` of `kernels/wide`, which pass `u128`s through calls, add, multiply and shift them, `sorted`, `graded` and `limited` of `kernels/branches`, `kept`, `nested`, `copied` and `ignored` of `kernels/frames`, which keep structs in memory, and `divisor`, `halved`, `rounds`, `stored` and `called` of `kernels/loops`, `asked`, `enclosed`, `picked`, `loaded`, `moved` and `joined` of `kernels/enums`, `filled`, `drawn`, `sliced` and `given` of `kernels/arrays`, `folded`, `layered` and `traded` of `kernels/recursion`, whose functions call themselves or each other, and `sum_bytes` and `sum_words` of `kernels/sums`, which go through a slice, each with all that it calls.

A call of each goes as the MIR in its verdict's file allows, through all that it calls and until it returns, for all arguments and memory. rattle-ptx wrote each proof, and doesn't have to be trusted for it. That the proof under a kernel's name is about that kernel, and no other one of the file, isn't part of the theorem. `tests/refinement/whose.py` has AnTT accept it too, by the function's id in the verdict's file (E190).

**Status:** **proven** in AnTT with no axioms, under the PTX semantics of `refinement/src/Machine.antt`, which is assumed of ptxas, the driver and the GPU.

It agrees with the simulator (C21). The five with tables and `drawn` also rest on C27, `added` and `shifted` on C29, and `kept`, `nested`, `copied`, `ignored`, `stored`, `called`, `layered`, `traded` and those with enums or arrays on C30, `called`, `filled`, `sliced`, `given`, `moved` and `joined` on C31, the six with enums on C32, and `filled` on C33.

On hardware each but the two of `kernels/sums` has been tested as a whole, for one context (E24, E31, E33, E35, E38, E40, E47, E52, E56, E59, E65), and not each instruction.

That the GPU's stack doesn't overflow is assumed (C30). The `.entry` around the function is C34. AnTT was rattleup's unofficial build up to E60, and is built from upstream's source since (E63).

Evidence: E20, E23, E29, E30, E32, E34, E36, E39, E41, E42, E43, E44, E45, E46, E48, E49, E50, E51, E53, E54, E55, E57, E58, E160, E190, `scripts/check.sh`.

### C34. The entry

**Each thread that starts at the `.entry` of the pixel kernel (C24) or of one of the forty-seven kernels of C20 does its part of the launch.** Its index is `%ctaid.x * %ntid.x + %tid.x` in 32 bits. If that isn't below the launch's count, the thread ends and has changed nothing. Else it calls the kernel with the context and the index, which goes as C24 or C20 says. When the kernel has returned, the thread writes the bytes that MIR would store for the result to its own element of the array, and nothing anywhere else, and ends.

**This is about the complete `.ptx` file.** From its first character to its last it is, in this order: the header, which is `.version 8.5`, `.target sm_75` and `.address_size 64`; the proved tables; a prototype of each proved function; the proved functions; and the entry. Between them are only empty lines and `//` comments of
letters, digits, spaces and `_ $ , - . / :`, each up to the end of its line. So no proved function and no entry is in a comment, and the file has no code that the proof doesn't cover.

`refinement/src/Thread.antt` is the exact statement. It says that the entry calls one of the file's functions, and not which. That it is the kernel's own is what `tests/refinement/whose.py` has AnTT accept beside it, for each of these kernels (E190). With both, rattle-ptx, which wrote each proof, doesn't have to be trusted for it. The id that the kernel has in MIR comes from the verdict's file, as that script reads it.

**Status:** **proven** in AnTT with no axioms, on what C24 and C20 rest on. It also assumes:

- **of ptxas and the driver,** that they read the text so: comments and empty lines are white space, as the PTX ISA says (4.2), and a prototype adds nothing to its function;
- **of the driver,** what `Starts` lists: the thread begins at the entry's first instruction with the launch's parameters and nothing on its stack, and finds memory as MIR has it;
- **of the launch,** that the array is aligned for a result and ends below 2⁶⁴;
- **of the GPU,** that `%ctaid.x`, `%ntid.x` and `%tid.x` stay the same while a thread runs.

**Not covered:** that each index has one thread, and that threads don't disturb each other. Both are about the launch (M6). Nor that the file which is loaded is this one: for the pixel kernel that is tested (P5), and the optimized `f32` kernel has no launcher of its own yet.

**The first line of the `.ptx` files is out of date.** It says "Proofs cover functions, not the whole file: see docs/CLAIMS.md". For a kernel with a proof that was right until E151. It is a comment that rattle-ptx writes, and changing it would change `golden/pixel.ptx` and its hash. It stays until the PTX is next changed on purpose.

rattle-ptx writes the proof for a kernel that gives an integer of 32 or 64 bits, an `f64`, or a struct of integers without a sign, `bool`s and pointers. Other kernels have no proof of their entry.

On hardware the entries have been tested in launches of 1,024 results for the small kernels, but for the two of `kernels/sums`, and of up to 76,800 for the ray tracer (C9).

Evidence: E61, E62, E64, E65, E66, E150, E151, E160, E190, `scripts/check.sh`.

### C22. What the checker accepts

Any set of PTX functions that the checker of `refinement/` accepts implements its MIR, calls among them included, and with nothing assumed of a callee.

**Status:** **proven** in AnTT with no axioms, under the same assumptions as C20.

It accepts only integers up to 64 bits, `u128`s with `+`, `*` and shifts, `i128`s inside a function, `bool` with `|`, `&` and `!`, `f64`s, `f32`s, pointers, structs of them in registers, loads of one of these, elements of arrays, constant tables, calls by name, `if`s, blocks, loops, returns, memory in a frame, stores of what is in registers, loads of whole structs, enums in a frame of which at most two variants have a number, `switch`, whole arrays of scalars in a frame, those as slices and, but for floats, as a call's answer, and loads and moves of whole values there, and values made of others there: no other 128-bit arithmetic.

A NaN may come out as any other. Functions may call themselves and each other.

What it refuses may still be right.

Evidence: E23, E29, E30, E32, E34, E36, E39, E41, E42, E43, E44, E45, E46, E48, E49, E50, E51, E53, E54, E55, E57, E58, `scripts/check.sh`.

### C28. The tables in the file

The `.global` of each table that a proved function reads has the bytes, the size and the alignment of MIR's static, in upstream's own semantics of constants. No thread may write that static. The table's name is a PTX name and stands in no other `.global` of the file, and no name or static is listed twice. So rattle-ptx isn't trusted for a table's numbers, nor for which table is which.

**Status:** **proven** in AnTT with no axioms, for the two tables of the pixel kernel, 2,560 and 168 bytes, the three of `kernels/tables`, and those that `limited`, `added` and `shifted` read. It covers the text of the `.ptx` file. What ptxas and the driver make of it is C27.

Evidence: E37, `scripts/check.sh`.

### C21. The model against the simulator

The PTX semantics that C20 assumes does what `tools/ptxsim.py` does, for each of its instructions, on 400 random programs of up to three functions that branch, store, have frames, give something or nothing and call each other, and 118 broken versions of it don't.

Frames are put below their caller's, above it and elsewhere, and sometimes where the model has no room, and then both stop. Integers are often at the ends of their range, and conversions get NaNs and values out of range.

For each operation of floats these reach NaNs, infinities, zeros and subnormals, with any NaN in place of the simulator's (a root is never subnormal).

**On a GPU:** ptxas accepts 314 of these programs, and an RTX 4080 SUPER gave the model's value in all 17,384 places compared (E81). Each instruction started from the model's values, so this tests them one by one. It covers each kind of instruction that writes a register, and stores, jumps and calls. It adds inputs to what C25, C26, C29, C30, C31 and C32 have from whole kernels.

**Status:** shown, on one GPU and driver, for the inputs of these programs. The simulator and the model are both this project's, so there a misreading that they share would pass. The GPU is the check on that.

**Not covered on the GPU:** loads and stores through a table (C27), addresses but for how they are used, threads that run together (E27), and ptxas on code without the records. E80 says more.

Where the model stops and a GPU might not, as at a parameter that nobody wrote, the programs don't go.

Evidence: E21, E23, E30, E32, E34, E36, E39, E41, E43, E44, E46, E49, E50, E51, E62, E80, E81, `scripts/check.sh`, `tests/gpu_model/run.sh`.

### C25. Floats

A GPU's `add`, `sub`, `mul`, `div`, `sqrt` and `fma` with `.rn.f64` follow IEEE 754, subnormals included, up to which NaN they give, and its moves, loads and calls keep every bit of an `f64`. The proofs with floats rest on it. That of the `f32` kernel (C36) rests on the same for `.f32`, and on `cvt.f64.f32` and `cvt.rn.f32.f64`.

**Status:** **shown on one GPU** (C9) for the inputs of `float_edges`, `fused_edges` and `float_bits`, which run each operation by itself on edge values. For `.f32`, shown on the same GPU by the random programs of E109. **Assumed** for all other inputs and GPUs.

Evidence: E32, E33, E109, `scripts/gpu_test.sh`.

### C26. Integers, comparisons and conversions

A GPU's operations on integers of 8 to 64 bits are those of two's complement, and `f64` comparisons and conversions between integers and `f64` do what the PTX ISA says. The proofs of E34 rest on it.

**It isn't true of every program.** On the GPU of C9, driver 621.47 gives 0 for the last bit of an odd number's square, by three instructions that the proofs' model has (T7). A proof can't see such a fault of NVIDIA's compiler, so a proved kernel still needs its run on a GPU. In the committed PTX the only integer multiplications of a register by itself are in the zero of C31, the last bit of n * n + n for the thread's number n: 53 in `golden/` and 5 in the PTX of the `f32` kernels. That bit is 0 for every n, so there the fault would give the right number.

**Status:** **Shown on one GPU** (C9) for the inputs of `unsigned_edges`, `signed_edges`, `rounded_edges`, `clamped_edges`, `ordered_edges` and `narrow_edges`, which run each operation by itself on edge values. **Assumed** for all other inputs and GPUs, from the PTX ISA 9.5. Nothing is assumed of a signed remainder, whose sign the ISA leaves to the machine, so no proof has one.

Evidence: E34, E35, E102, `scripts/gpu_test.sh`.

### C27. Tables on the GPU

For each table that a proved function reads, the address that a GPU gives for its name, by `mov.u64` and `cvta.global.u64`, is where the proof has MIR's static, and the driver has put the bytes of the file's `.global` there. `mad.lo.u64` gives the low 64 bits of the product and sum.

**Status:** **Shown on one GPU** (C9) for the seven tables of `table_edges`, each element of them, and the three of `kernels/tables`, and `mad.lo.u64` for the inputs of `index_edges`. **Assumed** for all other tables, inputs and GPUs.

The proofs with tables rest on it. The theorem says the first as `has_tables` in `refinement/src/Statement.antt`, and the second is part of what it asks of memory when a call starts.

The ray tracer's bytes on a GPU, which depend on both of its tables, were right (C9).

Evidence: E36, E37, E38, `scripts/gpu_test.sh`.

### C29. 128-bit arithmetic

A GPU's `mul.hi.u64`, `mad.lo.u64` of three registers, `sub.u32` from a constant and `selp.b64` do what the PTX ISA says, and `add.cc.u64` with the `addc.u64` on the next line adds 128 bits. The proofs of E43 rest on it.

**Status:** **Shown on one GPU** (C9) for the inputs of `wide_edges` and `wide_shift_edges`, as whole kernels. **Assumed** for all other inputs and GPUs, from the PTX ISA 9.5.

`wide_edges` runs sums and products on 4,096 pairs of edge values, and `wide_shift_edges` every shift amount on 32 numbers. They gave the CPU's bytes on a GPU (E47) and in the simulator. `wide_integers` and `sines`, which have such sums and products too, gave the CPU's bytes on one (E40), for 64 and 16 inputs.

Evidence: E43, E47, `scripts/gpu_test.sh`.

### C30. Frames and the stack

What the proofs with frames and stores take of a GPU: `st`, `mov.u64` of `__frame` and `cvta.local.u64` do what the PTX ISA says.

A call's frame is inside of the thread's stack and overlaps none of a call that is still under way, and its generic address is a multiple of 16.

Every call finds such a place. For one that doesn't, the theorem says nothing from there on. The model counts only the frame that the PTX declares, and not what ptxas adds to it, so the stack also has to be large enough for that.

**With recursion this matters more:** the theorem gives no limit for the depth, and where only what ptxas adds overflows, it says that the code goes on, and a GPU may not.

When the first proved function is called, MIR has nothing on the stack outside of the frames of the calls under way.

**Status:** **Shown on one GPU** (C9) for the calls of `frames_apart` and `frames_in_recursion`: no frame overlapped another's, and each was at a multiple of 16. **Assumed** for all other calls and GPUs, and all the rest of it.

The ISA says only that `.local` variables are on the stack, and gives their alignment only in the `.local` space. In ptxas 12.9's machine code for `golden/pixel.ptx`, frames are above their caller's and apart from it, by reading some of it. The `.entry` has no such memory, by reading rattle-ptx.

`kept`, `nested`, `copied` and `ignored` gave the CPU's bytes on a GPU, and so did `folded`, `layered` and `traded`, whose functions are up to eight calls deep.

**For `radiance`, by counting and not proved:** its contract allows 4 bounces, so 5 of its calls at once. Its frame is 192 bytes in the PTX, and 536 with what ptxas 12.9 adds for sm_89, so the five take 2,680 of the 16,384 bytes that `launcher/gpu_run.c` gives each thread, and the calls around and inside of them come on top.

The ray tracer gave the CPU's bytes on one (C9), and most of its functions have frames or call what does.

Evidence: E44, E47, E53, E56, `scripts/gpu_test.sh`.

### C31. The thread's number

What the proofs with calls in loops take of a GPU: `mov.u32` from `%tid.x` gives some number, the same each time, and `mad.lo.u32` the low 32 bits of the product and sum. The proofs show that the zero that rattle-ptx makes of these is one for every number, and that adding it changes nothing.

**Status:** **Assumed**, from the PTX ISA 9.5. These proofs assume nothing of which number it is. The entry's do (C34). The ray tracer, `called`, `filled`, `sliced`, `given`, `moved` and `joined`, whose loops have this zero, gave the CPU's bytes on a GPU (C9). That it keeps ptxas from sharing a loop's counter between threads is C23, and no proof says it.

Evidence: E27, E49, E52, E56, E59, `scripts/gpu_test.sh`.

### C32. Enums

What the proofs with enums take of a GPU, and of the `.entry`: `selp.b32` gives 1 or its register, `setp.eq.b32` compares all bits, and `@%p bra` jumps if the predicate holds. An enum that the first proved function takes or gives crosses as the bytes that it has in memory, in numbers as large as its alignment (`Abi.antt`). Between proved functions that is proved on both sides.

**Status:** **Assumed**, from the PTX ISA 9.5. The simulator agrees (C21). The `.entry` passes no enum in any kernel here, so nothing rests on the second part yet. The six kernels of `kernels/enums`, and the ray tracer, which has all of this, gave the CPU's bytes on a GPU (C9).

Evidence: E50, E52, E56, `scripts/gpu_test.sh`.

### C33. Checks for the stack

What the proofs with a store through any pointer take of a GPU: each `isspacep.local` before such a store says yes. If one says no, the code traps where MIR would store, and the theorem says nothing from there on.

**Status:** **Shown on one GPU** (C9) for `filled`, at 1,024 indices: it would have trapped otherwise. **Assumed** for all else, and no proof rests on which addresses pass. Rattle's proof of the kernel doesn't rule it out either. The simulator agrees on what the check does (C21), and no kernel in `golden/` that ought to go on has trapped on a GPU (C9).

Evidence: E51, E52, `scripts/gpu_test.sh`.
