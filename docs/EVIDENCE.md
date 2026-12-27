# Evidence

The experiments behind [CLAIMS.md](CLAIMS.md). Each one says what was run, what came out, and how to rerun it.
Commands run from the repository's root after `scripts/setup.sh`. Tools: Rattle at upstream `3237c1496`
(rattleup's build up to E60, and since then as E63 says), ptxas 12.9.86, nvdisasm 13.5.76, Python 3.13.

The entries are in the order in which they were made. The counts in an entry are those of its day. For today's, see
CLAIMS.md.

## Index

**The kernel, the backend and its reviews**

- [E1](#e1-the-pixel-kernels-mir). The pixel kernel's MIR
- [E2](#e2-ptx-abi-constraints-from-ptxas). PTX ABI constraints (from ptxas)
- [E3](#e3-unfused-ieee-arithmetic-in-machine-code). Unfused IEEE arithmetic in machine code
- [E5](#e5-rattle-ptx-on-the-pixel-kernel). rattle-ptx on the pixel kernel
- [E9](#e9-wrapping-shifts). Wrapping shifts
- [E11](#e11-an-audit-of-what-rattle-ptx-ignored). An audit of what rattle-ptx ignored
- [E15](#e15-an-independent-review-of-rattle-ptx). An independent review of rattle-ptx
- [E17](#e17-writes-to-the-context-pointers-in-dumps-and-a-second-review). Writes to the context, pointers in dumps, and a second review
- [E25](#e25-scratch-slots-are-freed-at-the-end-of-each-statement-m3-first-step). Scratch slots are freed at the end of each statement (M3, first step)
- [E26](#e26-small-structs-in-registers-m3-second-step). Small structs in registers (M3, second step)
- [E61](#e61-a-simpler-entry-m8-step-4-the-first-part). A simpler entry (M8, step 4, the first part)
- [E130](#e130-bulk-copies-fills-and-comparisons-m9). Bulk copies, fills and comparisons (M9)
- [E131](#e131-statics-that-point-to-statics-m9). Statics that point to statics (M9)

**The simulator, and tests without a GPU**

- [E6](#e6-simulated-pixels). Simulated pixels
- [E7](#e7-coverage-and-the-128-bit-path). Coverage, and the 128-bit path
- [E8](#e8-reproducibility). Reproducibility
- [E63](#e63-a-fresh-setup-without-rattleup). A fresh setup without rattleup
- [E10](#e10-small-kernels-and-the-launcher-without-a-gpu). Small kernels, and the launcher without a GPU
- [E12](#e12-the-simulator-against-the-ptx-isa). The simulator against the PTX ISA
- [E13](#e13-panics-ordinary-rust-and-f32). Panics, ordinary Rust and `f32`
- [E14](#e14-a-second-kernel-and-the-gpu-test-script). A second kernel, and the GPU test script
- [E90](#e90-upstreams-programs-the-pass-rate-m4). Upstream's programs: the pass rate (M4)
- [E91](#e91-what-rattle-ptx-refuses-in-upstreams-programs-m4). What rattle-ptx refuses in upstream's programs (M4)
- [E132](#e132-upstreams-programs-again-the-pass-rate-m9). Upstream's programs again: the pass rate (M9)

**Proved MIR, and the launch**

- [E4](#e4-the-launch-axiom-in-a-proved-build). The launch axiom in a proved build
- [E70](#e70-render_gpu-proved-from-two-axioms-m5). `render_gpu`, proved from two axioms (M5)
- [E71](#e71-the-launcher-of-render_gpu-without-a-gpu-m5). The launcher of `render_gpu`, without a GPU (M5)
- [E19](#e19-ptx-from-proved-mir). PTX from proved MIR

**Runs on a GPU**

- [E16](#e16-the-first-run-on-a-gpu). The first run on a GPU
- [E18](#e18-the-second-run-on-a-gpu). The second run on a GPU
- [E22](#e22-the-third-run-on-a-gpu-with-double). The third run on a GPU, with `double`
- [E24](#e24-the-fourth-run-on-a-gpu-with-all-six-proved-kernels). The fourth run on a GPU, with all six proved kernels
- [E27](#e27-the-fifth-run-on-a-gpu-the-ray-tracer-failed-and-why). The fifth run on a GPU: the ray tracer failed, and why
- [E28](#e28-the-sixth-run-on-a-gpu-all-47-tests-pass-and-the-ray-tracer-is-34-times-faster). The sixth run on a GPU: all 47 tests pass, and the ray tracer is 3.4 times faster
- [E31](#e31-the-seventh-run-on-a-gpu-all-49-tests-pass-with-the-two-new-proved-kernels). The seventh run on a GPU: all 49 tests pass, with the two new proved kernels
- [E33](#e33-the-eighth-run-on-a-gpu-all-54-tests-pass-with-each-float-operation-by-itself). The eighth run on a GPU: all 54 tests pass, with each float operation by itself
- [E35](#e35-the-ninth-run-on-a-gpu-all-65-tests-pass-with-the-integer-operations-comparisons-and-conversions-by-themselves). The ninth run on a GPU: all 65 tests pass, with the integer operations, comparisons and conversions by themselves
- [E38](#e38-the-tenth-run-on-a-gpu-all-69-tests-pass-with-the-tables). The tenth run on a GPU: all 69 tests pass, with the tables
- [E40](#e40-the-eleventh-run-on-a-gpu-all-70-tests-pass-with-128-bit-values). The eleventh run on a GPU: all 70 tests pass, with 128-bit values
- [E47](#e47-the-twelfth-run-on-a-gpu-all-83-tests-pass-with-branches-128-bit-arithmetic-and-frames). The twelfth run on a GPU: all 83 tests pass, with branches, 128-bit arithmetic and frames
- [E52](#e52-the-thirteenth-run-on-a-gpu-all-93-tests-pass-with-loops-enums-and-arrays). The thirteenth run on a GPU: all 93 tests pass, with loops, enums and arrays
- [E56](#e56-the-fourteenth-run-on-a-gpu-all-99-tests-pass-with-recursion-and-values-made-of-others). The fourteenth run on a GPU: all 99 tests pass, with recursion and values made of others
- [E59](#e59-the-fifteenth-run-on-a-gpu-all-101-tests-pass-with-sliced-and-given). The fifteenth run on a GPU: all 101 tests pass, with `sliced` and `given`
- [E65](#e65-the-sixteenth-run-on-a-gpu-all-101-tests-pass-with-the-simpler-entry). The sixteenth run on a GPU: all 101 tests pass, with the simpler entry
- [E72](#e72-render_gpu-on-a-gpu-m5). `render_gpu` on a GPU (M5)
- [E84](#e84-render_gpu-on-a-gpu-again-with-the-launchers-size-check-m6). `render_gpu` on a GPU again, with the launcher's size check (M6)
- [E133](#e133-the-seventeenth-run-on-a-gpu-all-107-tests-pass-with-bulk-copies-and-linked-tables-m9). The seventeenth run on a GPU: all 107 tests pass, with bulk copies and linked tables (M9)

**An `f32` kernel, for M7: a speed test, and the first proofs**

- [E100](#e100-an-unproven-f32-kernel-for-a-speed-test-m7). An unproven `f32` kernel for a speed test (M7)
- [E101](#e101-two-reported-faults-of-nvidias-compiler). Two reported faults of NVIDIA's compiler
- [E102](#e102-the-speed-test-on-a-gpu-the-unproven-f32-kernel-is-62-times-as-fast-m7). The speed test on a GPU: the unproven `f32` kernel is 62 times as fast (M7)
- [E103](#e103-upstreams-proofs-about-shapes-hold-for-one-lane-m7). Upstream's proofs about shapes hold for one lane (M7)
- [E104](#e104-an-f32-pixel-kernel-with-a-proof-of-its-contract-m7). An `f32` pixel kernel with a proof of its contract (M7)
- [E105](#e105-the-proved-f32-kernel-on-a-gpu-24-times-as-fast-m7). The proved `f32` kernel on a GPU: 24 times as fast (M7)
- [E106](#e106-ptxas-inlines-nothing-and-upstreams-optimizer-does-m7). ptxas inlines nothing, and upstream's optimizer does (M7)
- [E107](#e107-the-optimized-f32-kernel-on-a-gpu-324-times-as-fast-m7). The optimized `f32` kernel on a GPU: 324 times as fast (M7)
- [E108](#e108-f32-in-the-model-of-ptx-and-the-optimized-kernels-ptx-proved-m7). `f32` in the model of PTX, and the optimized kernel's PTX proved (M7)
- [E109](#e109-a-gpu-agrees-with-the-rules-for-f32-and-runs-the-proved-ptx-m7). A GPU agrees with the rules for `f32`, and runs the proved PTX (M7)
- [E110](#e110-the-launchs-proof-with-f32-in-the-model-m6-m7). The launch's proof with `f32` in the model (M6, M7)
- [E111](#e111-a-speed-test-for-a-tree-built-and-not-yet-run-on-a-gpu-m7). A speed test for a tree, built and not yet run on a GPU (M7)
- [E112](#e112-a-gpu-runs-the-trees-much-faster-on-a-big-scene-slower-on-a-small-one-m7). A GPU runs the trees: much faster on a big scene, slower on a small one (M7)
- [E113](#e113-the-proof-of-ptx-covers-a-tree-with-its-stack-in-the-frame-m7). The proof of PTX covers a tree, with its stack in the frame (M7)
- [E114](#e114-a-gpu-runs-the-changed-trees-31-times-as-fast-on-a-big-scene-and-no-slower-on-a-small-one-m7). A GPU runs the changed trees: 31 times as fast on a big scene, and no slower on a small one (M7)
- [E115](#e115-two-changes-to-tree_4-built-and-not-yet-run-on-a-gpu-m7). Two changes to `tree_4`, built and not yet run on a GPU (M7)
- [E116](#e116-a-gpu-times-the-two-changes-and-tree_4-stays-as-it-is-m7). A GPU times the two changes, and `tree_4` stays as it is (M7)
- [E117](#e117-the-f32-kernel-with-a-tree-has-a-proof-of-its-contract-m7). The `f32` kernel with a tree has a proof of its contract (M7)
- [E118](#e118-the-ptx-of-the-kernel-with-a-tree-has-a-proof-and-awaits-a-gpu-m7). The PTX of the kernel with a tree has a proof, and awaits a GPU (M7)
- [E119](#e119-a-gpu-runs-the-proved-kernel-with-a-tree-33-times-as-fast-as-the-loop-on-a-big-scene-m7). A GPU runs the proved kernel with a tree: 33 times as fast as the loop on a big scene (M7)
- [E120](#e120-both-f32-kernels-under-the-theorem-about-the-whole-file-m7-m11a). Both `f32` kernels under the theorem about the whole file (M7, M11a)
- [E121](#e121-a-cuda-baseline-built-and-not-yet-run-on-a-gpu-m7). A CUDA baseline, built and not yet run on a GPU (M7)
- [E122](#e122-the-baseline-runs-on-a-gpu-and-a-first-tune-of-its-design-m7). The baseline runs on a GPU, and a first tune of its design (M7)
- [E123](#e123-cubql-used-fairly-and-the-baseline-frozen-m7). cuBQL used fairly, and the baseline frozen (M7)
- [E124](#e124-the-benchmark-against-cuda-first-run-m7). The benchmark against CUDA, first run (M7)
- [E125](#e125-the-benchmark-again-the-proved-kernel-takes-35-to-39-times-as-long-as-cuda-m7). The benchmark again: the proved kernel takes 3.5 to 3.9 times as long as CUDA (M7)
- [E126](#e126-the-optimized-f32-kernels-in-the-simulator-in-every-run-of-the-checks-m7). The optimized `f32` kernels in the simulator, in every run of the checks (M7)
- [E150](#e150-a-proof-held-of-files-without-the-proved-code-m11a). A proof held of files without the proved code (M11a)
- [E151](#e151-a-kernels-proof-covers-its-complete-ptx-file-m11a). A kernel's proof covers its complete `.ptx` file (M11a)
- [E152](#e152-the-launchs-proof-on-top-of-it-m11a). The launch's proof on top of it (M11a)
- [E153](#e153-the-launchs-proof-made-again-on-githubs-machines). The launch's proof made again on GitHub's machines
- [E190](#e190-a-proof-held-of-another-kernel-under-a-kernels-name). A proof held of another kernel under a kernel's name
- [E170](#e170-the-cpus-results-made-again-m11b). The CPU's results, made again (M11b)
- [E171](#e171-the-proofs-made-again-in-a-container-with-a-bare-ubuntu-m11b). The proofs made again in a container with a bare Ubuntu (M11b)
- [E172](#e172-antts-proved-kernel-accepts-the-launchs-proof-m11b). AnTT's proved kernel accepts the launch's proof (M11b)
- [E180](#e180-the-two-kernels-of-a-blur-and-why-it-is-rounded-once-m12). The two kernels of a blur, and why it is rounded once (M12)
- [E181](#e181-the-ptx-of-the-blurs-two-kernels-m12). The PTX of the blur's two kernels (M12)

**Several launches, for M13 and M12**

- [E160](#e160-the-two-kernels-of-a-sum-over-several-launches-m13). The two kernels of a sum over several launches (M13)
- [E161](#e161-launches-one-after-another-for-any-kernels-m13). Launches one after another, for any kernels (M13)
- [E162](#e162-one-launch-of-each-kernel-of-the-sum-for-any-slice-m13). One launch of each kernel of the sum, for any slice (M13)
- [E163](#e163-the-sum-of-a-slice-by-several-launches-m13). The sum of a slice, by several launches (M13)
- [E164](#e164-the-sums-proof-with-the-compilers-proofs-of-its-kernels-m13). The sum's proof, with the compiler's proofs of its kernels (M13)
- [E165](#e165-the-launcher-of-the-sum-on-a-fake-driver-m13). The launcher of the sum, on a fake driver (M13)
- [E166](#e166-the-eighteenth-run-on-a-gpu-the-sum-over-up-to-five-launches-m13). The eighteenth run on a GPU: the sum, over up to five launches (M13)
- [E167](#e167-the-sums-proof-joined-again-by-both-kernels-and-each-week-m13). The sum's proof joined again, by both kernels, and each week (M13)

**The optimized kernel, for M10**

- [E140](#e140-from-the-verdicts-mir-to-the-optimized-mir-step-by-step-m10a). From the verdict's MIR to the optimized MIR, step by step (M10a)
- [E141](#e141-from-upstreams-optimizer-theorem-to-a-launchs-proof-for-walk-m10). From upstream's optimizer theorem to a launch's proof, for `walk` (M10)
- [E142](#e142-the-optimizer-on-a-kernel-without-its-main-m10). The optimizer on a kernel without its `main` (M10)
- [E143](#e143-what-the-optimizer-wrote-for-walk-is-derived-checked-in-antt-m10). What the optimizer wrote for `walk` is derived, checked in AnTT (M10)
- [E144](#e144-what-that-costs-for-the-f32-kernel-m10). What that costs for the `f32` kernel (M10)
- [E145](#e145-any-kernels-functions-one-by-one-and-in-pieces-m10). Any kernel's functions, one by one and in pieces (M10)
- [E146](#e146-how-far-the-checkers-get-with-both-renderers-m10). How far the checkers get with both renderers (M10)
- [E147](#e147-a-gate-for-ispromotion-m10). A gate for `IsPromotion` (M10)
- [E148](#e148-switch-known-variants-and-constants-in-any-program-with-the-kernels-types-m10). `switch`, known variants and constants, in any program with the kernel's types (M10)
- [E149](#e149-both-renderers-since-then-m10). Both renderers since then (M10)

**Proofs from MIR to PTX**

- [E20](#e20-a-toy-function-proved-from-mir-to-ptx). A toy function proved from MIR to PTX
- [E21](#e21-the-proofs-model-of-ptx-against-the-simulator). The proof's model of PTX against the simulator
- [E23](#e23-proofs-that-rattle-ptx-writes). Proofs that rattle-ptx writes
- [E29](#e29-proofs-with-structs-in-registers-m8). Proofs with structs in registers (M8)
- [E30](#e30-proofs-of-functions-that-call-each-other-m8). Proofs of functions that call each other (M8)
- [E32](#e32-proofs-with-f64-m8). Proofs with `f64` (M8)
- [E34](#e34-proofs-with-the-other-integers-comparisons-and-conversions-m8-step-1a). Proofs with the other integers, comparisons and conversions (M8, step 1a)
- [E36](#e36-proofs-with-constant-tables-m8-step-1b-the-addresses). Proofs with constant tables (M8, step 1b): the addresses
- [E37](#e37-proofs-with-constant-tables-m8-step-1b-the-numbers). Proofs with constant tables (M8, step 1b): the numbers
- [E39](#e39-proofs-with-128-bit-values-m8-step-1b). Proofs with 128-bit values (M8, step 1b)
- [E41](#e41-proofs-with-branches-m8-step-2-the-first-part). Proofs with branches (M8, step 2, the first part)
- [E42](#e42-proofs-with--on-bool-m8-step-2-the-second-part). Proofs with `|` on `bool` (M8, step 2, the second part)
- [E43](#e43-proofs-with-128-bit-arithmetic-m8-step-2-the-third-part). Proofs with 128-bit arithmetic (M8, step 2, the third part)
- [E44](#e44-proofs-with-frames-and-stores-m8-step-3a-the-first-part). Proofs with frames and stores (M8, step 3a, the first part)
- [E45](#e45-proofs-with-loads-of-whole-structs-m8-step-3a-the-second-part). Proofs with loads of whole structs (M8, step 3a, the second part)
- [E46](#e46-a-function-with-no-result-m8-step-3a-the-third-part). A function with no result (M8, step 3a, the third part)
- [E48](#e48-proofs-with-loops-m8-step-3b-the-first-part). Proofs with loops (M8, step 3b, the first part)
- [E49](#e49-proofs-with-calls-in-loops-m8-step-3b-the-second-part). Proofs with calls in loops (M8, step 3b, the second part)
- [E50](#e50-proofs-with-enums-and-switch-m8-step-3a-the-last-part). Proofs with enums and `switch` (M8, step 3a, the last part)
- [E51](#e51-diceshifted-whole-arrays-and-the-check-for-the-stack-m8-step-3b-the-third-part). `dice::shifted`: whole arrays, and the check for the stack (M8, step 3b, the third part)
- [E53](#e53-proofs-with-recursion-m8-step-3b-the-fourth-part). Proofs with recursion (M8, step 3b, the fourth part)
- [E54](#e54-proofs-with-loads-and-moves-of-whole-values-in-the-frame-m8-step-3b-the-fifth-part). Proofs with loads and moves of whole values in the frame (M8, step 3b, the fifth part)
- [E55](#e55-first_hit-sunlight-and-radiance-values-made-of-others-in-the-frame-m8-step-3b-the-sixth-part). `first_hit`, `sunlight` and `radiance`: values made of others in the frame (M8, step 3b, the sixth part)
- [E57](#e57-sample-an-arrays-length-from-its-type-m8-step-3b-the-seventh-part). `sample`: an array's length from its type (M8, step 3b, the seventh part)
- [E58](#e58-pixel-and-pixel_kernel-an-array-as-a-calls-answer-m8-step-3b-the-last-part). `pixel` and `pixel_kernel`: an array as a call's answer (M8, step 3b, the last part)
- [E60](#e60-double-with-one-wrong-instruction-and-a-new-header-for-the-ptx). `double` with one wrong instruction, and a new header for the PTX
- [E62](#e62-the-model-and-the-statement-for-the-entry-m8-step-4-the-second-part). The model and the statement for the entry (M8, step 4, the second part)
- [E64](#e64-the-entry-proved-for-kernels-that-give-one-number-m8-step-4-the-third-part). The entry, proved for kernels that give one number (M8, step 4, the third part)
- [E66](#e66-the-entry-proved-for-structs-and-so-for-the-ray-tracer-m8-step-4-the-last-part). The entry, proved for structs, and so for the ray tracer (M8, step 4, the last part)
- [E67](#e67-from-the-compilers-proof-of-double-to-the-runs-of-its-mir-m6-a-test-of-the-route). From the compiler's proof of `double` to the runs of its MIR (M6, a test of the route)
- [E68](#e68-the-ray-tracers-scene-in-memory-that-is-only-read-and-a-program-that-calls-the-kernel-on-it-m6). The ray tracer's scene in memory that is only read, and a program that calls the kernel on it (M6)
- [E69](#e69-the-runs-of-the-ray-tracers-program-one-that-gives-1-shows-a-color-that-the-contract-allows-m6-step-1). The runs of the ray tracer's program: one that gives 1 shows a color that the contract allows (M6, step 1)
- [E73](#e73-what-one-thread-of-double-stores-m6-step-2). What one thread of `double` stores (M6, step 2)
- [E74](#e74-what-a-whole-launch-of-double-leaves-in-memory-m6-step-3). What a whole launch of `double` leaves in memory (M6, step 3)
- [E75](#e75-what-a-thread-of-any-kernel-keeps-to-in-mirs-memory-m6-for-step-4). What a thread of any kernel keeps to in MIR's memory (M6, for step 4)
- [E76](#e76-how-a-thread-of-pixel_kernel-starts-m6-for-step-4). How a thread of `pixel_kernel` starts (M6, for step 4)
- [E77](#e77-what-a-thread-of-pixel_kernel-stores-m6-for-step-4). What a thread of `pixel_kernel` stores (M6, for step 4)
- [E78](#e78-the-linked-program-and-a-thread-of-pixel_kernel-joined-m6-for-step-4). The linked program and a thread of `pixel_kernel`, joined (M6, for step 4)
- [E79](#e79-what-a-whole-launch-of-pixel_kernel-leaves-in-memory-m6-for-step-4). What a whole launch of `pixel_kernel` leaves in memory (M6, for step 4)
- [E80](#e80-the-random-programs-made-ready-for-a-gpu-m8). The random programs, made ready for a GPU (M8)
- [E81](#e81-the-random-programs-on-a-gpu-all-314-agree-with-the-model-m8). The random programs on a GPU: all 314 agree with the model (M8)
- [E82](#e82-launch_pixels-keeps-its-promise-if-the-launcher-and-the-driver-do-their-part-m6-step-4). `launch_pixels` keeps its promise, if the launcher and the driver do their part (M6, step 4)
- [E83](#e83-the-axiom-of-launch_pixels-names-the-kernels-own-contract-m6-step-5). The axiom of `launch_pixels` names the kernel's own contract (M6, step 5)

## E1. The pixel kernel's MIR

`rattle mir` writes a crate's MIR. `tools/mirdump` (built on the compiler's `mir` crate) prints it as text, and
`tools/analysis/` walks the call graph from `plain_gpu::pixel_kernel` through `optics`, `core` and `alloc`.
Outputs are in `golden/mir/`.

- **86 functions** are reachable (48 in the ray tracer, 38 in `core`/`alloc`), and every body is available
  (`pixel_kernel_reach.txt`).
- **No** method calls through witnesses, no indirect calls, and no generic argument read from a table. Every
  generic call (`Vec` deref, slice index, slice iterator) has known types, so the kernel monomorphizes completely.
- **No** system calls, allocation, threads or atomics. The crate is `#![total]`, so no panic paths remain. Three
  `Unreachable` statements remain.
- **f64 only**: `+ − × ÷`, `sqrt`, one `mul_add`, `abs`, `neg`, comparisons, exact integer/float casts, and one
  saturating f64 → u8 cast (`pixel_kernel_ops.txt`).
- `core`'s `f64::min`/`max` are compare-and-select in MIR, not a min/max operation.
- **128-bit integers** appear only in `core`'s large-angle reduction for `sin_cos` (`quarter_turns::*`).
- **Two statics**: `core`'s `SINES` and `TWO_OVER_PI` tables.
- **One recursion cycle**: `radiance`, at most 4 bounces deep.

## E2. PTX ABI constraints (from ptxas)

Hand-written PTX (`experiments/toy_kernel/toy_kernel.ptx`, a line-by-line translation of `fraction`, `develop`
and a recursive function shaped like `radiance`) was refused twice by `ptxas -arch=sm_89`:

```
ptxas warning : Function 'mul_u128' with multiple return values found, disabling ABI
ptxas fatal   : Function 'bounce' is recursive
ptxas fatal   : In ABI compilation, returning predicate, 8-bit and 16-bit values from device functions is not supported
```

After returning aggregates as one `.param .b8` array and widening small values to 32 bits, it assembles, and the
recursive function gets a 40-byte stack frame with real `CALL`/`RET`. These are documented ABI rules that
NVIDIA's own compiler follows; rattle-ptx follows them too (DESIGN.md, 4.3).

Rerun: `ptxas -arch=sm_89 -v experiments/toy_kernel/toy_kernel.ptx -o /tmp/toy.cubin`

## E3. Unfused IEEE arithmetic in machine code

`nvdisasm -c` on the assembled toy kernel shows `develop`'s `255.0 * tone + 0.5` as separate instructions:

```
DMUL R2, R2, 255 ;
DADD R2, R2, 0.5 ;                 not fused into DFMA, so the rounding matches the CPU
F2I.U8.F64.TRUNC R2, R2 ;          the saturating cast: one instruction; its NaN/range behavior is the hardware's
```

`div.rn.f64` becomes a Newton–Raphson sequence with NVIDIA's slow path `__cuda_sm20_div_rn_f64_full`.

Rerun: `nvdisasm -c /tmp/toy.cubin | grep -E 'DMUL|DADD|DFMA|F2I'`

## E4. The launch axiom in a proved build

`experiments/axiom_test/` is a Rattle crate with:
- a kernel `double` and its contract
- `launch_double`, an `extern "C"` import whose contract says `out.new ≡ specs.doubled input.now`
  (`launch.c` stands in for the GPU)
- `run_on_gpu`, proven from that contract alone

It was built through the proved steps (`bodies`, `theorem`), then `object`, `imports`, `cc` to make the image,
and finally `verdict --image image --axiom app::launch_double`. The verdict is conditional and prints exactly
one axiom (`app.verdict.axioms`), and the executable exits 42 as `main` intends. It is a dynamically linked PIE
using glibc, which is how `libcuda.so` would be linked.

The real launch has to hand over a scene, a struct that isn't `repr(C)` and owns a `Vec`:

| The import takes | Theorem | Verdict |
|---|---|---|
| `&Scene` (`experiments/scene_by_reference`), with clauses that read `scene.now.width` and `length scene.now.things` | holds | **refused**: "its header reaches a tuple or a type with no `repr`, whose layout C doesn't know" |
| the same, with a `+ 3` in the import's clause changed to `+ 4` | fails: `goal launch_scene-requires ... length out.old ≡ length scene.now.things + 4` | |
| the same as the first, with `#[repr(C)]` on `Scene` | holds | **refused**: "a type in its header has an invariant, a `Model`, an `Owns` or another claim that its text doesn't show" |
| the width and a slice (`experiments/scene_by_slices`), under a caller whose contract still speaks of the `&Scene` | holds | passes, and the executable exits 42 |

This entry used to say that the first of these passes every step. It passes only the theorem step. The rule is
upstream's (`compiler/backend/abi/ffi/README.md`, "What is proved").

Rerun: `experiments/axioms.sh` (about 10 seconds). It runs the steps of `rattle-run --proved`, plus `--image` and
`--axiom` on the verdict, and checks how each of the five crates ends.

## E5. rattle-ptx on the pixel kernel

```
rattle-ptx: 88 functions, 2 statics, 0 unsupported
ptxas info : Compiling entry function 'pixel' for 'sm_89'          (no warnings)
ptxas info : Used 56 registers, 864 bytes cumulative stack size
ptxas info : Function properties for f_plain_gpu__light__impl_Tracer__radiance_21
    1320 bytes stack frame, 100 bytes spill stores, 100 bytes spill loads
```

The PTX is 8,370 lines (`golden/pixel.ptx`), and the full report is `golden/ptxas.log`. Because `radiance`
recurses up to 5 deep, a thread needs roughly 864 + 5 × 1,320 + 1,272 bytes plus small frames, about 9–10 KB.
CUDA's default stack is 1 KB, so `launcher/gpu_run` sets 16 KB. The frames are large because v0 gives every
aggregate local its own slot for the whole function.

The PTX's target is sm_75, and ptxas also accepts it for sm_75 without warnings. While the target was sm_89,
ptxas refused it for sm_75, sm_80 and sm_86 (`SM version specified by .target is higher than default SM version`).

Rerun: `scripts/check.sh` (rebuilds, compares with `golden/pixel.ptx`, assembles for both).

## E6. Simulated pixels

`tools/ptxsim.py` runs PTX one thread at a time, from the PTX ISA's definitions, with IEEE doubles (Python
floats, `math.sqrt` and `math.fma` all round to nearest). The scene's memory comes from `tests/scene_dump` at
its original addresses, as HMM would show it, and the expected bytes come from the CPU renderer in the same
process.

| Pixel (64×48 `stairs`) | What it sees | Simulated | CPU | Instructions |
|---|---|---|---|---|
| 0 | top-left corner | `cb9256` | `cb9256` | 33.6 M |
| 667 | red door | `292831` | `292831` | 32.8 M |
| 975 | lit wall | `cc9356` | `cc9356` | 33.9 M |
| 1290 | wall | `cb9255` | `cb9255` | 35.3 M |
| 1720 | shadowed wall | `1a222d` | `1a222d` | 34.7 M |
| 1945 | stairs | `332223` | `332223` | 45.0 M |
| 2285 | matte ball | `ce924d` | `ce924d` | 49.1 M |
| 2395 | mirror ball | `282025` | `282025` | 42.1 M |
| 2920 | floor reflection | `6c3e21` | `6c3e21` | 47.9 M |

**Mutation check.** Replacing one `add.rn.f64` in `develop` with a subtraction (`255*tone - 0.5`) made pixel 0
come out `ca9155`, one lower in every channel. So the comparison detects wrong code.

Rerun: `python3.13 tools/ptxsim.py golden/pixel.ptx pixel golden/stairs_64x48.dump 0 667 975 1290 1720 1945 2285 2395 2920`
(about 1.5 minutes per pixel)

## E7. Coverage, and the 128-bit path

`tools/coverage.py golden/pixel.ptx golden/stairs_64x48.dump 2285` reports that pixel 2285 executes 73 of the
89 functions. The 16 it misses are all in `sin_cos`'s large-angle reduction (`reduce_large`, `turns_of`,
`digits`, `part`, `word`, `Double::mul` and so on), because the ray tracer only takes sines of angles below 2π.

`tests/trig/` closes this gap. `main.rs`, built with Rattle, records the CPU's `f64::sin_cos` for 8 angles from
0.5 to 1e300 in `cpu.txt`. `sim_trig.py` runs the generated `sin_cos` on the same angles. All 16 sines and
cosines are bit-identical, and all 16 missed functions run. Together with pixel 2285, every generated function
has run.

Rerun: `python3.13 tests/trig/sim_trig.py golden/pixel.ptx` (seconds; part of `scripts/check.sh`)

## E8. Reproducibility

On two independent machines, a fresh Ubuntu 24.04 setup (`scripts/setup.sh`, then a rebuild of rattle-ptx and
the kernel) produced PTX byte-identical to `golden/pixel.ptx`. GitHub Actions (`.github/workflows/check.yml`)
does the same from a clean runner on every push; its first run was GREEN.

Rerun: `scripts/check.sh`

## E9. Wrapping shifts

MIR's `wrapping` shifts take the amount modulo the width (`Syntax.antt`, `BinaryOp`), and PTX's `shl` and `shr`
clamp it. rattle-ptx used to pass the amount through, so `5u32.wrapping_shl(32)` gave 0 instead of 5. The pixel
kernel has only `strict` shifts, so no other test saw it.

The kernel `wrapping_shifts` in `tests/kernels/main.rs` shifts 4 values by 16 amounts from 0 to 4294967295, left
and right, in every integer type from `u8` to `i128`. When the bug was found, with 3 of those values, 398 of
1,152 results differed from the CPU's. After the fix none do.

Rerun: `python3.13 tests/kernels/run.py` (after `scripts/make_kernel.sh`; part of `scripts/check.sh`)

## E10. Small kernels, and the launcher without a GPU

`tests/kernels/main.rs` has small map kernels, each for one part of rattle-ptx. `main` prints a dump for each: the
context's bytes, and the result for every index. `run.py` gets those results from the CPU (Rattle's x86 backend)
and from Rattle's interpreter, compiles each kernel with rattle-ptx, assembles it for sm_75 and sm_89, simulates
every index, and compares all three. It also checks that `refused.rs`'s kernels are refused.

The first nine kernels came with the audit (E11), sixteen with E13, two with E14 and three with E15. All 30 are
equal, and `refused.rs`'s eight are refused.

Any NaN counts as equal to any other. The rule is needed: for infinity minus infinity, the CPU gives a NaN with
the sign bit set, and the simulator one without.

`golden/kernels` holds the PTX and dumps, which `launcher/gpu_run` runs on a GPU. `tests/launcher/run.py` tests
`gpu_run` on a fake `libcuda` that copies given results into the output. It passes equal results, with and
without HMM, and other NaNs. It fails on one wrong channel of one pixel, on a NaN in place of a number, and on a
missing entry. The fake runs no PTX, so this shows nothing about a GPU.

Rerun: `python3.13 tests/kernels/run.py`, then `python3.13 tests/launcher/run.py build/gpu_run out/launcher`
(both part of `scripts/check.sh`)

## E11. An audit of what rattle-ptx ignored

After E9, every pattern in `emit.rs` that ignored part of an MIR construct was compared with upstream's
`logic/semantics/language/src/Operators.antt` and `Syntax.antt`. Three could give wrong code:

| Ignored | MIR | What rattle-ptx did | Now |
|---|---|---|---|
| A NaN in a saturating cast | gives 0 | relied on `cvt.rzi.sat`, which gives 0 only if the source isn't `.f64` and the result isn't 64 bits, and otherwise the result type's top bit alone: 128 for a `u8` (PTX ISA, `cvt`, "Integer Notes") | picks 0 itself |
| A NaN in `neg` and `abs` of a `float` | changes the sign bit only | used PTX's `neg.f64`, which gives an unspecified NaN, and `abs.f64`, which passes a NaN through with its sign | works on the bits |
| `unaligned` on a place | any address | a load or store that needs alignment | refused at first, and since E13 done a byte at a time |

The ray tracer's kernel uses both of the first two operations, but none of the tested pixels was wrong. Also:

- The modes of `add`, `sub`, `mul`, `div`, `sqrt`, `abs`, `min`, `max`, `mul_add` and the rounding cast were
  ignored. No wrong code came of it, but a saturating integer `abs` would have been wrong. Each is now matched by
  name, and any other is refused.
- Correct as they were: `bit_cast` (always between a float and an integer of its size), `choose_bits` (any NaN
  will do), an abort's kind (each traps), `black_box`, `prefetch` and `spin_loop` (hints), and `fence` (a map kernel
  shares nothing).
- Constant offsets in an address were written as unsigned 64-bit numbers, and PTX's are signed and have 32 bits.
  They are now written signed, and a longer one is added to the pointer first. `long_offsets` covers that: without
  the guard, the simulator traps on it.

The simulator was too lenient to notice. It now traps on a misaligned access and on an offset beyond 32 bits, and
treats NaNs in `cvt`, `neg` and `abs` as the PTX ISA says. Its `fma` also crashed on a NaN result and on
overflow, which is fixed. With the compiler from before the audit, `run.py` reports `saturating_casts` and
`sign_bits` wrong and both unaligned kernels not refused.

Rerun: `python3.13 tests/kernels/run.py`

## E12. The simulator against the PTX ISA

`tools/ptxsim.py` was read against NVIDIA's PTX ISA, release 9.5, for each instruction that rattle-ptx emits: the
integer, extended-precision, `f64`, comparison, selection, logic and shift instructions, `mov`, `ld`, `st`, `cvta`,
`cvt`, `bra`, `call`, `ret` and `trap`. The two agree, with these notes:

| Instruction | The PTX ISA | Here |
|---|---|---|
| `cvt` to an integer | clamps, with or without `.sat`. A NaN is as in E11 | modeled so |
| `ld`, `st` | a misaligned address is undefined behavior | the simulator traps |
| `shl`, `shr` | the amount is an unsigned 32-bit number, clamped to the width | modeled so |
| `add.rn` and the like | "treated conservatively by the code optimizer", which fuses only instructions without a rounding modifier | what E3 saw in machine code |
| `div`, `rem` by 0 | an unspecified value | the simulator traps. MIR's `strict` operators never divide by 0 |
| **`div` of negative numbers** | **only `d = a / b`; no direction is given for rounding** | **assumed to round toward zero** |
| **`rem` of negative numbers** | **machine-dependent, as `div` rounds** | **assumed to follow that `div`** |
| `abs`, `neg` of the least integer | not said | neither is emitted for it: `abs` is shifts and a subtraction, and MIR rules a strict `neg` out |
| `add.rn.f32` and the like | IEEE, with subnormals, and an unspecified NaN | modeled so, rounded once |

Both of these cases were open until a GPU ran `golden/kernels/signed_division.ptx` (E16). The pixel kernel divides no
signed integers.

This was a reading by the same author as the simulator, not a test.

## E13. Panics, ordinary Rust and `f32`

Before this, 7 of 12 small kernels written as ordinary Rust were refused, mostly for the code behind overflow and
bounds checks. `tests/kernels` now covers:

- **Panics** (`panics.rs`): overflow, shifts, division by zero, indexing, slicing, `unwrap`, `expect`, assertions,
  `unreachable!` and a formatted `panic!`. Each of the 13 kernels runs at 8 indices. The simulated PTX traps at exactly
  those where the CPU panics, and gives the same result at the others. Every kernel does both.
- **Integers:** saturating and overflowing arithmetic, rotations, bit counts, and byte and bit reversal at every width
  up to 64 bits, signed division, and 128-bit comparisons, products and overflow.
- **Ordinary code:** loops over arrays, a sort, traits with defaults and constants, closures and iterator chains,
  unaligned access, `transmute`.
- **`f32`:** arithmetic over 1,024 pairs of 32 chosen values (NaNs, infinities, zeros, subnormals and numbers near a
  tie), comparisons, and conversions, which round from 64-bit integers and doubles.

Rerun: `python3.13 tests/kernels/run.py` (part of `scripts/check.sh`)

## E14. A second kernel, and the GPU test script

`kernels/filter/main.rs` is a bilateral filter: each pixel becomes an average of its 5x5 neighbors, weighted by `exp`
of their distance and color difference, in `f32`. It was written as ordinary Rust before trying it. rattle-ptx refused
three functions of its 102, all for rounding a float to a whole number, in `round` and in the library's `exp`. With
rounding, `min`, `max` and `copysign` added, nothing is refused (`whole_doubles` and `whole_singles` in `tests/kernels`
test rounding and `copysign`; the library's `min` and `max` are comparisons, so MIR's own are untested), and ptxas
accepts it for sm_75 and sm_89.

| Input | Compared with the CPU |
|---|---|
| A made-up 16x12 image | Rattle's interpreter, all 192 pixels; simulated, 32 |
| The ray tracer's picture at 64x48 | simulated, all 3,072 pixels, once by hand; 64 in `scripts/check.sh`, 512 with `--full` |
| The same at 320x240 | a GPU, all 76,800 pixels (E16) |

A pixel takes about 79,000 PTX instructions in the simulator.

`scripts/gpu_test.sh` runs all of `golden/` on a GPU and writes a report. One kernel, `golden/panics`, has to make the
launch fail. `tests/launcher/run.py` tests the script on the fake driver: with every result right, and with one wrong.
That shows nothing about a GPU.

Rerun: `python3.13 tests/kernels/run.py --full` and `python3.13 tests/launcher/run.py build/gpu_run out/launcher`

## E15. An independent review of rattle-ptx

A reviewer that had no part in writing rattle-ptx, an AI agent given only the sources, the PTX ISA and Rattle's
semantics, looked for wrong code that is emitted in silence. It wrote down what each instruction should do before it
read the simulator, but after it had read `emit.rs`. Each finding was then reproduced with separately written kernels.

| Input | What rattle-ptx did | Now |
|---|---|---|
| `AtomicU32::store`, and any other intrinsic that gives `()` | dropped it: the kernel gave the value from before the store | refused. What may be dropped is listed by name |
| The address of a value with no size, in a function with no other use of its frame | read `%rd0`, which was never set. In sm_75 and sm_89 machine code it was 0, so `Some(&unit_struct)` could be `None` | the function gets a frame |
| A kernel whose index is a `u8`, `i8`, `u16`, `i16`, `i32` or `bool`, or whose context is a `u64` | accepted it, and gave a `u8` the value 300 | refused by type, not by register |
| A static that can be written, as through an `UnsafeCell` | shared it between all threads, so results depended on their order | refused |

The kernels `no_size_option`, `no_size_trait` and `no_size_address` cover the second, and `refused.rs` the others. The
simulator now names a register that is read before it is written, where it used to crash.

None of this changed `golden/pixel.ptx` or an earlier kernel in `golden/kernels`.

Rerun: `python3.13 tests/kernels/run.py` (part of `scripts/check.sh`)

## E16. The first run on a GPU

`scripts/gpu_test.sh` at commit `e7dac16`, on an RTX 4080 SUPER under WSL2. All 36 tests passed. The project's
owner ran it, and this is the report as they gave it.

What it settles:

- **`div` and `rem` of negative numbers** round toward zero here, which E12 had to assume: `signed_division` divides
  negative numbers at 8, 16, 32 and 64 bits.
- **`cvt.rzi.sat` from `f64`** saturates as the PTX ISA says, at each width in `saturating_casts`.

What it leaves open:

- **HMM.** The device has none under WSL2, so every test used managed memory, and the last test repeats the fourth.
- **The angle test (E7)** isn't in the script, so the functions that only it reaches have not run on a GPU.
- **Which index traps.** The kernel that panics shows only that the launch fails.
- **Other GPUs.** This is one card of one architecture.

The larger filter reports two pointers rewritten, and its context has one. Its `Vec`'s capacity, `0x20000`, equals the
address that the dump gives the buffer, so `gpu_run` took it for a pointer too. The result was still right. The
launcher or the dump's addresses should change so that a number can't pass for a pointer.

The ray tracer took 54 s for 76,800 pixels. Nothing here says how that compares with the CPU, or where the time goes.

```
rattle-gpu, GPU tests
date    2026-12-21T23:43Z
commit  e7dac16
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  assorted                     PASS  0.000 s
  bits_signed                  PASS  0.000 s
  bits_unsigned                PASS  0.000 s
  checked_code                 PASS  0.000 s
  edges                        PASS  0.000 s
  float_arithmetic             PASS  0.000 s
  float_comparisons            PASS  0.000 s
  long_offsets                 PASS  0.000 s
  negative_offsets             PASS  0.000 s
  negative_tags                PASS  0.000 s
  no_size_address              PASS  0.000 s
  no_size_option               PASS  0.000 s
  no_size_trait                PASS  0.000 s
  overflowing_signed           PASS  0.000 s
  overflowing_unsigned         PASS  0.000 s
  saturating_casts             PASS  0.000 s
  saturating_signed            PASS  0.000 s
  saturating_unsigned          PASS  0.000 s
  sign_bits                    PASS  0.000 s
  signed_division              PASS  0.000 s
  single_arithmetic            PASS  0.000 s
  single_comparisons           PASS  0.000 s
  single_conversions           PASS  0.000 s
  small_integers               PASS  0.000 s
  traits                       PASS  0.000 s
  unaligned                    PASS  0.000 s
  whole_doubles                PASS  0.000 s
  whole_singles                PASS  0.000 s
  wide_integers                PASS  0.000 s
  wrapping_shifts              PASS  0.000 s
  a kernel that panics         PASS
  filter 64x48                 PASS  0.000 s
  filter 320x240               PASS  0.003 s
  ray tracer 64x48             PASS  3.025 s
  ray tracer 320x240           PASS  54.527 s
  ray tracer 64x48, managed    PASS  3.355 s

== a kernel that panics (exit 0)
kernel: 8 results of 4 bytes
device: NVIDIA GeForce RTX 4080 SUPER, compute capability 8.9, HMM (pageable memory access): no
memory: CUDA managed memory
PTX loaded and compiled by the driver in 0.10 s
stack per thread: 16384 bytes
PASS: the kernel panics, and the launch gave: unspecified launch failure (719)

== filter 64x48 (exit 0)
image: 64x48, 3072 pixels
device: NVIDIA GeForce RTX 4080 SUPER, compute capability 8.9, HMM (pageable memory access): no
memory: CUDA managed memory
regions: 2, pointers in the scene rewritten: 1
PTX loaded and compiled by the driver in 0.28 s
stack per thread: 16384 bytes
run 1: 24 blocks of 128 threads, 0.035 s
run 2: 24 blocks of 128 threads, 0.000 s
PASS: all 9216 bytes equal the CPU's

== filter 320x240 (exit 0)
image: 320x240, 76800 pixels
device: NVIDIA GeForce RTX 4080 SUPER, compute capability 8.9, HMM (pageable memory access): no
memory: CUDA managed memory
regions: 2, pointers in the scene rewritten: 2
PTX loaded and compiled by the driver in 0.00 s
stack per thread: 16384 bytes
run 1: 600 blocks of 128 threads, 0.038 s
run 2: 600 blocks of 128 threads, 0.003 s
wrote out/gpu/filter.ppm
PASS: all 230400 bytes equal the CPU's

== ray tracer 64x48 (exit 0)
image: 64x48, 3072 pixels
device: NVIDIA GeForce RTX 4080 SUPER, compute capability 8.9, HMM (pageable memory access): no
memory: CUDA managed memory
regions: 3, pointers in the scene rewritten: 2
JIT: ptxas warning : Stack size for entry function 'pixel' cannot be statically determined

PTX loaded and compiled by the driver in 0.41 s
stack per thread: 16384 bytes
run 1: 24 blocks of 128 threads, 3.026 s
run 2: 24 blocks of 128 threads, 3.025 s
PASS: all 9216 bytes equal the CPU's

== ray tracer 320x240 (exit 0)
image: 320x240, 76800 pixels
device: NVIDIA GeForce RTX 4080 SUPER, compute capability 8.9, HMM (pageable memory access): no
memory: CUDA managed memory
regions: 3, pointers in the scene rewritten: 2
PTX loaded and compiled by the driver in 0.00 s
stack per thread: 16384 bytes
run 1: 600 blocks of 128 threads, 53.695 s
run 2: 600 blocks of 128 threads, 54.527 s
wrote out/gpu/ray_tracer.ppm
PASS: all 230400 bytes equal the CPU's

== ray tracer 64x48, managed (exit 0)
image: 64x48, 3072 pixels
device: NVIDIA GeForce RTX 4080 SUPER, compute capability 8.9, HMM (pageable memory access): no
memory: CUDA managed memory
regions: 3, pointers in the scene rewritten: 2
PTX loaded and compiled by the driver in 0.00 s
stack per thread: 16384 bytes
run 1: 24 blocks of 128 threads, 3.327 s
run 2: 24 blocks of 128 threads, 3.355 s
PASS: all 9216 bytes equal the CPU's
ALL 36 PASS
```

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E17. Writes to the context, pointers in dumps, and a second review

**Writes to the context.** Until now, a kernel that wrote through its context ran, and its threads raced. Such a store
now traps (DESIGN.md, 4.4). The six kernels of `tests/kernels/writes.rs` write by a `Cell`, a cast, `&mut`, an unaligned
write, a call and a struct that holds a local pointer too. Simulated, each traps for exactly the indices that write,
and the context stays as it was. With the check taken out of `write_cell`'s PTX, the context changes. `golden/pixel.ptx`
gained two checks, 0.2% more simulated instructions, and no stack.

**Pointers in dumps.** `gpu_run` took any number equal to a region's address for a pointer (E16). Dumps now list where
the context's pointers are, and it rewrites only those. The two scene dumps got that line by hand, from the addresses
in them, and nothing else in them changed.

**Large angles.** The small kernel `sines` takes `sin_cos` at 16 angles, up to `f64::MAX`, infinity and NaN. It runs
every function of its PTX but the one for an index out of bounds. `scripts/gpu_test.sh` runs it, which E7's test can't.

**A second review**, short and by an AI agent that had no part in the code, covered float rounding, `min`, `max`,
`copysign`, and the launcher. It read `emit.rs` against upstream's semantics and found no wrong code. It found that:

| `gpu_run` | Now |
|---|---|
| took any error for a panic, a timeout or a bad address included | only 719, which the traps of E16 gave |
| cleared the output to 0, so a zero that nobody wrote passed | fills it with other bytes, new ones for each run |
| compared only the second run | compares both |

It also found that MIR's own float `min`, `max` and `Canonical` are in no test: the library's `min` and `max` compile to
comparisons. It checked those by reading only.

Rerun: `scripts/check.sh`. The GPU run of E16 came before these changes, and E18's after.

## E18. The second run on a GPU

`scripts/gpu_test.sh` at commit `0560c5a`, with the changes of E17, on the machine of E16. The project's owner ran it.
All 38 tests passed: E16's 36, `sines`, and `write_cell`, which writes to its context. From the report, where each
kernel left out here says `PASS  0.000 s`:

```
rattle-gpu, GPU tests
date    2026-12-22T00:36Z
commit  0560c5a
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  sines                        PASS  0.000 s
  a kernel that panics         PASS
  a write to the context       PASS
  filter 64x48                 PASS  0.000 s
  filter 320x240               PASS  0.004 s
  ray tracer 64x48             PASS  3.595 s
  ray tracer 320x240           PASS  55.707 s
  ray tracer 64x48, managed    PASS  3.461 s

== a write to the context (exit 0)
PASS: the kernel has to trap, and the launch gave: unspecified launch failure (719)

== filter 320x240 (exit 0)
regions: 2, pointers in the context rewritten: 1
PASS: all 230400 bytes equal the CPU's

== ray tracer 320x240 (exit 0)
run 1: 600 blocks of 128 threads, 56.861 s
run 2: 600 blocks of 128 threads, 55.707 s
PASS: all 230400 bytes equal the CPU's
ALL 38 PASS
```

- **`isspacep.local`** lets every write to the stack through in these kernels, and stops one to managed memory. The run
  shows that the launch fails, not which index trapped or what the context held after.
- **Large angles:** the GPU runs the 128-bit argument reduction that E16 left out, and gives the CPU's bits.
- **Both runs** of each kernel are compared now, over an output filled with other bytes first.
- **Time:** the ray tracer at 320x240 took 55.7 s, against 54.5 s in E16. One run of each can't tell the checks' cost
  from noise.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E19. PTX from proved MIR

Until now the kernel's MIR came from `rattle mir`, which proves nothing. `rattle verdict --mir` writes the MIR of a whole
program that has a verdict, and `rattle-ptx --verdict` reads that file. `scripts/prove.py` runs the steps up to it.

**The toy.** `kernels/double` promises `context * index`. Its verdict has no axioms, and its PTX, simulated, gives that at
5 indices, with the largest numbers among them.

**The ray tracer.** `pixel_kernel` in upstream's `plain` crate has the contract of upstream's `pixel`:
`result ∈ spec.pixel ε scene.now lines.throws at`. Upstream's proofs are unchanged but for the crate's name, `plain_gpu`.
A small program, `kernels/plain_gpu/program`, calls the kernel.

| Step | Result |
|---|---|
| `optics`, `lemmas`, `plain_gpu` and the program, 18 steps | a verdict with no axioms, in 34 s on 4 cores |
| rattle-ptx on the verdict's MIR | 88 functions, nothing refused |
| that PTX against `golden/pixel.ptx` | **equal, byte for byte** |

`golden/pixel.ptx` is what the GPU ran in E18, so that run was of proved MIR too.

**Broken on purpose**, each at one place:

| Change | Result |
|---|---|
| `double` adds 1 | no verdict: `double` has a goal left |
| `pixel` leaves out its first sample | no verdict: the proof of the loop's start fails |
| the kernel's contract speaks of pixel `at + 1` | no verdict: `pixel_kernel` has a goal left |
| unproved MIR given as `--verdict` | rattle-ptx refuses it |

**What this doesn't show.** rattle-ptx is still trusted (C12). So are upstream's front end, which makes MIR from source,
and that `--mir` writes the MIR of the verdict. The compiler and the checked library are rattleup's unofficial build,
not bootstrapped here. The verdict is about MIR on x86-64, and a map launch's meaning is still an argument in DESIGN.md
(section 2), not a theorem (M5, M6). The image filter and the small kernels have no contracts and no proofs.

Rerun: `python3.13 tests/proved/run.py out/regen/pixel.ptx out/proved` (about a minute; part of `scripts/check.sh`)

## E20. A toy function proved from MIR to PTX

**E23 replaces this proof** by one that rattle-ptx writes. The files named here are in commit `8417bde`.

The first step of M8. AnTT proves that the `.func` that rattle-ptx writes for `kernels/double` implements the MIR of its
verdict. `refinement/README.md` says what the theorem means and what it leaves out.

| Step | How | Result |
|---|---|---|
| The PTX file has these instructions | AnTT prints them, and the text equals the file's | proven, by running it |
| The bytes in the verdict's file are this MIR | upstream's reference decoder, run in AnTT on `double`'s 80 bytes | proven, by running it |
| The MIR loads 4 bytes and returns the product, or faults | from upstream's `denotation` | proven |
| The PTX implements that MIR, for all arguments and memory | upstream's `Implements`, with PTX as its processor | proven |
| The PTX by itself returns `context * index` and leaves memory alone | the same semantics of PTX | proven |
| The theorem's assumptions can be met | the call `double(&2, 21)`: 42 on both sides | proven |

All of it is 108 declarations over 333 modules of upstream's and AnTT's libraries, checked from nothing (`--no-cache`) in
3 s on 4 cores, with no axioms and no holes.

**Broken on purpose.** In the first three, one file changes and the proof doesn't. In the next four, the proof's own copy
changes too, so that only the meaning is wrong:

| Change | Result |
|---|---|
| the `.ptx` file reads `%r1` for `%r0`, so it squares the context | the text differs |
| the `.ptx` file has `add.u64` for `mul.lo.u64` | the text differs |
| one byte of the MIR makes `mul` an `add` | the decoded MIR differs |
| PTX that squares the context, in both | the code runs to its `ret`, and the proof fails at the result |
| PTX that loads the 64-bit parameter as 32 bits, in both | that instruction isn't defined |
| PTX without its `st.param`, in both | the proof fails at the `ret` |
| MIR that adds, in both | the lemma about the MIR's product fails |
| the product in `%rd10` instead of `%rd11`, in both | **still proven**, since the meaning is the same |

A proof that fails doesn't show that the changed code is wrong, only that this proof doesn't cover it.

**What this doesn't show.** What each PTX instruction does, in `refinement/src/Machine.antt`, is an assumption about
ptxas, the driver and the GPU. It was compared by reading with `tools/ptxsim.py`, which was reviewed against the PTX ISA
(E12), and they agree on these instructions. Nothing has run the model against the simulator or a GPU. `double` itself has been assembled for sm_75 and sm_89 and simulated (E19), but not run on a GPU.
The entry around the function isn't covered, nor is any other function, and the proof was written by hand: rattle-ptx
is still trusted (C12). AnTT is rattleup's unofficial build.

Rerun, at that commit, after `scripts/check.sh`:
`python3.13 tests/refinement/run.py out/proved/double.ptx out/proved/double/double.mir out/refinement` (20 s)

## E21. The proof's model of PTX against the simulator

E20 assumes that a PTX instruction does what `refinement/src/Machine.antt` says, and nobody had run that file.
`tests/refinement/model.py` now does. It makes random functions out of all the instructions that the model has, with random
arguments and memory. `tools/ptxsim.py` runs each one and writes down every register, the result and the memory touched
after each instruction. AnTT then has to get the same rows by the rules of `Machine.antt`, for a function whose printed text
(`Text.antt`) is what the simulator read.

| Test | Result |
|---|---|
| 200 random functions, 2,529 instructions | the two agree at every step |
| Each of the model's 8 instructions, both widths of `ld.param` apart | each ran at least 20 times |
| 53 functions that reach a `trap` or a misaligned load | the two stop at the same instruction |
| 2,000 more functions, seeds 1 and 2, by hand | agree |
| 11 models with one thing wrong, such as bytes in the wrong order or a product that takes one factor twice | each one is found |

The script fails if `Syntax.antt` has an instruction that it doesn't test.

`double` also joined the tests for a GPU. `golden/proved/double.ptx` is what rattle-ptx makes of the verdict's MIR, and
`double.dump` has the CPU's results for 1,024 indices with a context of 0xfffffffe. `tests/proved/run.py` checks that
both are current and that the simulator gives the CPU's bytes. E22 has its run on a GPU.

**What this doesn't show.** This is agreement between two models that one project wrote, so a misreading of the PTX ISA
that both share would pass. Three parts of the model aren't compared, because the simulator has nothing like them: that a
register holds an unknown value before it is written (the simulator stops there), which memory a load may read, and how a
parameter holds a MIR value (`Represents`). The model also cuts a 32-bit register to 32 bits, and none of its
instructions can give more than that yet, so leaving out the cut would go unnoticed.

Rerun: `python3.13 tests/refinement/model.py out/model` (half a minute; part of `scripts/check.sh`). More functions:
`--count 1000 --seed 1 --no-mutants`

## E22. The third run on a GPU, with `double`

`scripts/gpu_test.sh` at commit `70dc870`, on the machine of E16. The project's owner ran it. All 39 tests passed: E18's 38,
and `double`. From the report, where each kernel left out here says `PASS  0.000 s`:

```
rattle-gpu, GPU tests
date    2026-12-22T02:22Z
commit  70dc870
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  double, proved               PASS  0.000 s
  a kernel that panics         PASS
  a write to the context       PASS
  filter 64x48                 PASS  0.000 s
  filter 320x240               PASS  0.005 s
  ray tracer 64x48             PASS  4.418 s
  ray tracer 320x240           PASS  80.452 s
  ray tracer 64x48, managed    PASS  4.721 s

== double, proved (exit 0)
kernel: 1024 results of 8 bytes
run 1: 8 blocks of 128 threads, 0.035 s
run 2: 8 blocks of 128 threads, 0.000 s
PASS: all 8192 bytes equal the CPU's

== ray tracer 320x240 (exit 0)
run 1: 600 blocks of 128 threads, 78.592 s
run 2: 600 blocks of 128 threads, 80.452 s
PASS: all 230400 bytes equal the CPU's
ALL 39 PASS
```

- **`double`** is the PTX that E20 proves, and it gives the CPU's bytes for 1,024 indices and one context, 0xfffffffe. Each
  instruction of the proof's model but `trap` is in the code that runs. This tests the function as a whole, after the
  driver has compiled it, and not each instruction by itself. So it is one point of agreement between the model and
  hardware, and doesn't validate the model.
- **Time:** the ray tracer at 320x240 took 80.5 s, against 55.7 s in E18, from the same `golden/pixel.ptx`, dump, launcher and
  driver version. Other applications were open during that run. A rerun five minutes later, at the same commit, passed all
  39 again and took 60.4 s, and 3.5 s at 64x48, as in E18. So the slowdown came from the machine, and the other
  applications are the likely cause. Times from this script are only good to compare on an idle GPU.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E23. Proofs that rattle-ptx writes

E20's proof was written by hand for one function. Now `rattle-ptx --proof` writes a file of AnTT for each kernel, and nobody
writes anything for a kernel by hand. A theorem proved once stands behind it: a checker, written in AnTT, runs the PTX
with unknown numbers against the MIR, and whatever it accepts implements that MIR, by upstream's `Implements`.
`refinement/README.md` says how, and what it covers.

| Kernel | What is new in it | Result |
|---|---|---|
| `double` | the one of E20, whose own proof is gone | proven |
| `add` | another operation | proven |
| `shift` | a constant, `%` and `>>` on `u32`, a 32-bit result | proven |
| `line` | two loads from a struct, the second one after arithmetic | proven |
| `mask` | `&` with a constant, and `^` | proven |
| `half` | a 64-bit load, and a division | proven |

The five new ones are in `kernels/integers`, each with a contract. Rattle proved those with no lemma by hand, and their
verdict has no axioms.

The theorem behind the proofs is 271 declarations, with no axioms and no holes. It and the libraries under it check from
nothing in 3 s, and each kernel's own file in 0.3 s more.

**Broken on purpose**, for each of the six:

| Change | Result |
|---|---|
| one digit of the `.ptx` file, and the proof as it is | no theorem: the text differs |
| one byte of the MIR, and the proof as it is | no theorem |
| one instruction, in the file and in the proof: left out, another operation of its kind, or another operand | the checker refuses all 373 that change what the function gives in the simulator |
| each byte of the MIR's statements, in three ways | the checker refuses all 975 |
| two registers exchanged that hold no local | **still accepted**, since the meaning is the same |

Of the changed instructions, 10 more made no difference on the 12 inputs that the test tries, and it says nothing of them. A changed byte in the types
that a function's header gives its locals can leave the theorem true, since MIR with a value of a wrong type is
undefined, and then there is nothing to prove. The verdict rules such MIR out.

**The assumptions can be met.** `src/Example.antt` has a program, a memory and a call of `line` that meet all of them. Its
MIR, step by step, and its PTX both give 43.

**The model grew** from 8 kinds of instruction to 9, and to 20 as `tests/refinement/terms.py` counts them, by width and operation.
E21's test runs all of them: 200 random functions agree with the simulator at every step, and 19 broken models don't. A register is
now cut to its width when it is read too, not only when it is written.

**The theorem asks for two more things** of the program than E20's: that it declares the structs that the function uses,
as the same file of MIR has them, and that its limit on nested types is at least 1, which `tests/refinement/run.py`
checks in the file.

**What this doesn't show.** The six functions have no branches, calls, stores, frames or floats, and neither has the
theorem. What the PTX instructions do is still an assumption (E21 has its limits), the entry around each function isn't
covered, and AnTT is rattleup's unofficial build. The five new kernels are assembled for sm_75 and sm_89 and simulated. E24
has their run on a GPU.

**What it says about scaling.** The work is per kind of operation and not per function: a function whose operations the checker
knows costs nothing. One more operation that is one instruction takes a line in each of about ten places. Of the
pixel kernel's 88 functions, 2 have only instructions that the model has, and nobody has tried those: a proof is written only for
a kernel's own function. Of its 94 kinds of instruction, the model has 16. The proof isn't there for what most of
the 88 need: 60 have a frame, which means stores, and this theorem uses that memory never changes. So this shows
that generated proofs work and that operations are cheap. Whether memory, calls and loops are is open, and frames are
the next test of it (ROADMAP.md).

Rerun, after `scripts/check.sh` or `tests/proved/run.py`: `python3.13 tests/refinement/run.py out/proved out/refinement` (6 s; part
of `scripts/check.sh`)

## E24. The fourth run on a GPU, with all six proved kernels

`scripts/gpu_test.sh` at commit `b01de77`, on the machine of E16. The project's owner ran it. All 44 tests passed: E22's 39,
and the five kernels of `kernels/integers`. From the report, where each kernel left out here says `PASS  0.000 s`:

```
rattle-gpu, GPU tests
date    2026-12-22T03:17Z
commit  b01de77
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  add, proved                  PASS  0.000 s
  double, proved               PASS  0.000 s
  half, proved                 PASS  0.000 s
  line, proved                 PASS  0.000 s
  mask, proved                 PASS  0.000 s
  shift, proved                PASS  0.000 s
  ray tracer 64x48             PASS  3.488 s
  ray tracer 320x240           PASS  55.247 s

== line, proved (exit 0)
kernel: 1024 results of 8 bytes
PASS: all 8192 bytes equal the CPU's

== shift, proved (exit 0)
kernel: 1024 results of 4 bytes
PASS: all 4096 bytes equal the CPU's

== ray tracer 320x240 (exit 0)
run 1: 600 blocks of 128 threads, 60.430 s
run 2: 600 blocks of 128 threads, 55.247 s
ALL 44 PASS
```

- **The proved kernels** give the CPU's bytes for 1,024 indices and one context each. Together they have every instruction
  of the proof's model but `trap`. As in E22, this tests each function as a whole, after the driver has compiled it, and
  not each instruction by itself. It doesn't validate the model: `shift`'s amounts are below 32, for one, and no address wraps.
- **Time:** the ray tracer's two runs at 320x240 took 60.4 s and 55.2 s, so 5 s either way is noise.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E25. Scratch slots are freed at the end of each statement (M3, first step)

A statement may need bytes in the frame beside the locals' own, as for a constant struct, a transmute or an unaligned
load. They used to stay taken until the function's end. Now the next statement uses the same bytes. Nothing reads them after
their statement: a local has its own slot, and no pointer to scratch bytes is ever given out.

**It makes no frame smaller in anything tested.** `golden/pixel.ptx` is unchanged, byte for byte, because the pixel kernel has
no scratch slots at all. So `radiance` still takes 1,320 bytes. The 31 small kernels are unchanged too. In
`golden/filter/filter.ptx`, 12 instructions of one function (`core::array::steps::step_through`) have lower offsets, its frame
rounds to the same size, and the simulated pixels still equal the CPU's.

**What fills the frames is the locals.** Of `radiance`'s 1,056 bytes in the PTX, 967 are its struct and enum locals, 80 are a
`WithStorage` slot, whose address is taken, and the rest is alignment. ptxas adds 264 bytes of its own, of
which it reports 100 as spilled registers. Of the 967, 865 are structs of 8 scalars or fewer, such as `Vec3`.

Checked with `scripts/check.sh`, and with its longer parts by themselves: all nine pixels of E6, and 512 of the filter's. The
changed `filter.ptx` hasn't run on a GPU.

Rerun: `scripts/check.sh --full`

## E26. Small structs in registers (M3, second step)

A struct of up to 8 scalars and 64 bytes, and a 128-bit integer, are now one register for each scalar
(`rattle-ptx/src/parts.rs`, DESIGN.md 4.2). Enums, arrays, larger structs and whatever has its address taken are in the frame as
before. From `golden/pixel.ptx` and `golden/ptxas.log`, for sm_89:

| Function | Frame in the PTX | ptxas's stack frame | of it, spilled |
|---|---|---|---|
| `radiance` | 1,056 → 192 | **1,320 → 536** | 100 → 180 |
| `first_hit` | 1,040 → 752 | 1,272 → 1,016 | 100 → 132 |
| `hit_block` | 752 → 112 | 840 → 264 | 68 → 132 |
| `hit_ball` | 624 → 240 | 712 → 376 | 64 → 108 |
| `sunlight` | 368 → 80 | 584 → 296 | 72 → 80 |

- **15 of the 88 functions have a frame**, where 60 had one. 14 of the 15 also make calls, and 12 have branches.
- **Stack:** the entry's cumulative size went from 864 to 320 bytes. By E5's sum, 320 + 5 × 536 + 1,016 bytes and small frames, a
  thread needs about 5 KB in place of 9 to 10. This is a sum of ptxas's figures, not a measurement. `gpu_run` still sets 16 KB.
- **ptxas uses more registers**: 98 for the entry, from 56. Part of what left the frame comes back as registers saved around calls, so
  `radiance` keeps 344 bytes beyond its own 192.
- The PTX is about 1,500 lines shorter, and the simulated pixels take 13% fewer instructions. Whether a GPU is faster is open.

**What tests it.** All that ran before still gives the CPU's bytes: nine pixels, the angles, the 31 kernels and the filter. Three new
kernels are for this alone: `small_structs` (every kind of register, narrow signed fields, padding, one scalar too many, structs in
arrays and options), `struct_loops` (structs that change places, with 128-bit fields) and `struct_bytes` (transmutes, unaligned
loads and stores, `MaybeUninit`).

**Broken on purpose**, one build of rattle-ptx each, on all the small kernels:

| Change | Kernels that notice |
|---|---|
| signed fields loaded as unsigned | 3 |
| the wrong half of a 128-bit constant | 1 |
| a struct's field taken from the wrong offset | 3 |
| one register left out of a copy | 8 |
| one register left out of a store | 11 |
| the low half of a 128-bit integer read as its high half | 6 |
| the high half of a 128-bit sum wrong | 1 |
| a `MaybeUninit` with padding kept in registers | 1 |

Allowing 9 scalars, or none, changes no result, as it should: where a struct is kept doesn't matter.

**Refused now:** a choice without a branch (MIR's `Select`) between two such structs. Only upstream's library can write one, and it does so
for numbers and pointers. So is a proof (`--proof`) for a function with such a struct, since the checker knows one
register for each local. The six proved kernels have none, and their PTX and proofs are unchanged.

**What this doesn't show.** Nothing here had run on a GPU: E24 ran the PTX from before. When it did, the ray tracer failed (E27), and with a fix it passed (E28). And rattle-ptx is still trusted. That a struct is
its fields' values, and that a local has no address, is read from upstream's semantics and not proved of this code.

Rerun: `scripts/check.sh --full`

## E27. The fifth run on a GPU: the ray tracer failed, and why

`scripts/gpu_test.sh` at commit `52b2002` (E26), on the machine of E16. The project's owner ran it. 44 tests passed: the 34 small
kernels, the six proved ones, the two that have to trap, and the filter at both sizes. **All three runs of the ray tracer failed:**

```
date    2026-12-22T04:08Z
commit  52b2002
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  ray tracer 64x48             FAIL
  ray tracer 320x240           FAIL
  ray tracer 64x48, managed    FAIL

== ray tracer 64x48 (exit 1)
run 1: 24 blocks of 128 threads, 0.755 s
  index 0, scalar 0 (u8): GPU 0x4f, CPU 0xcb
  index 0, scalar 1 (u8): GPU 0x22, CPU 0x92
  index 0, scalar 2 (u8): GPU 0xe, CPU 0x56
FAIL: 6919 of 9216 values differ from the CPU's

== ray tracer 320x240 (exit 1)
run 1: 600 blocks of 128 threads, 4.687 s
FAIL: 174607 of 230400 values differ from the CPU's

== ray tracer 64x48, managed (exit 1)
run 1: 24 blocks of 128 threads, 0.791 s
FAIL: 6764 of 9216 values differ from the CPU's
```

The simulator gives the CPU's bytes for the same PTX (E26). So this is what M1 calls a difference between the PTX model and the hardware.

**What went wrong:** ptxas kept the counter of the loop over a pixel's 289 samples in a *uniform register*, which is one for all 32 threads
of a warp:

```
UIADD3 UR46, UR46, 0x1, URZ
UISETP.GE.U32.AND UP0, UPT, UR46, 0x121, UPT
```

That is right while the threads go around the loop together. They follow different paths, though, and if some come back from `sample`
before others, each group adds to the same counter. The loop then ends early, and the sum is still divided by 289. Before E26 the
counter was in the frame, which each thread has for itself. PTX gives each thread its own registers, so this looks like a fault
of ptxas, and nothing in the PTX asked for it.

**The evidence for it:**

- The light that is left is the same share in each channel, once the tone curve is undone: 0.115, 0.115 and 0.114 for index 0 at
  64×48, which is 33 samples of 289, and 0.133, 0.131 and 0.132 for index 2 at 320×240. So the samples that ran were right.
- The runs were about 5 and 12 times faster than before, and two runs of the same kernel gave different results.
- In the machine code, this is the only loop of the pixel kernel that changes a uniform register, and the PTX of E24, which passed, has none.
- ptxas 12.9, 13.3, 13.4 and 13.5 all share the counter in this PTX, so the driver's own compiler probably does too.
- Filling the frames and parameters with random bytes in the simulator changes nothing, so it isn't something read before it is written.

`struct_bytes` had such a loop as well and passed. Its threads don't take paths of different lengths.

That the threads come apart, and where, hasn't been observed. Smaller kernels with a recursive call in a loop didn't make ptxas
do the same, so the ray tracer is the only test of it on a GPU.

**The fix** (`keep_per_thread()` in `emit.rs`): in a loop with a call, each integer that the loop assigns gets a zero added that
ptxas can't tell from a number of the thread's own: `(tid * tid + tid) & 1`. The machine code of `golden/pixel.ptx` now has no such loop, from any
of those four versions, and its only uniform registers that last across calls hold one constant. The simulator runs 0.6% more instructions.
`radiance`'s frame is still 536 bytes.

**So that it can't come back unseen:** `tools/uniform.py` looks for such loops in the machine code of every kernel, and is part of
`scripts/check.sh`. It finds the two instructions above in the PTX that failed, the loop in `struct_bytes`, and none in the PTX of E24. It reads what
ptxas 12.9 writes and not what a driver does, so it is no proof about a GPU.

The PTX with the fix has since passed on the same GPU (E28).

Rerun: `python3.13 tools/uniform.py golden/pixel.ptx`, and on a machine with an NVIDIA GPU `scripts/gpu_test.sh`

## E28. The sixth run on a GPU: all 47 tests pass, and the ray tracer is 3.4 times faster

`scripts/gpu_test.sh` at commit `b657b72`, with the fix of E27, on the machine of E16. The project's owner ran it. All 47 tests passed:
the 34 small kernels, the six proved ones, the two that have to trap, the filter and the ray tracer. From the report, where each
kernel left out here says `PASS  0.000 s`:

```
rattle-gpu, GPU tests
date    2026-12-22T04:26Z
commit  b657b72
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  a kernel that panics         PASS
  a write to the context       PASS
  filter 320x240               PASS  0.001 s
  ray tracer 64x48             PASS  2.443 s
  ray tracer 320x240           PASS  16.141 s
  ray tracer 64x48, managed    PASS  2.418 s

== ray tracer 320x240 (exit 0)
run 1: 600 blocks of 128 threads, 15.151 s
run 2: 600 blocks of 128 threads, 16.141 s
PASS: all 230400 bytes equal the CPU's
ALL 47 PASS
```

- **It bears out E27's cause.** Between the run that failed and this one, rattle-ptx changed only by the zeros that it adds in loops with calls.
  The dumps, the launcher and the driver are the same. That threads come apart is still inferred and not observed.
- **Time,** second runs: 16.1 s at 320×240, from 55.2 s in E24, so 3.4 times faster, and 2.4 s at 64×48, from 3.5 s. The simulated
  pixels take only about 12% fewer instructions (E26, E27), so most of the gain is something that the simulator doesn't count.
  Less traffic to the stack, which is in the GPU's memory, is the likely reason, and hasn't been measured. Two runs in this report differ by 1 s.
- This compares rattle-ptx with itself, and says nothing about how fast a ray tracer written for a GPU would be.
- The driver warns that it can't determine the stack size of `pixel`, because `radiance` recurses. `gpu_run` sets 16 KB.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E29. Proofs with structs in registers (M8)

Since M3 a small struct has one register for each scalar, and the checker of E23 knew only one register for each local. Now a local
has a tree of them, and one MIR statement may set several. `kernels/structs` is the test. `mirror` makes a struct, makes another from its
fields, puts both in a third, copies that, and takes it apart again. rattle-ptx writes its proof as it does for the others, and
AnTT accepts it: proven, with no axioms. Nobody wrote anything for it by hand.

- **The PTX model is the same.** `Syntax`, `Text` and `Machine` haven't changed. In `Statement`, the theorem now asks
  that the program let types nest 32 deep, from 1 before. `tests/refinement/run.py` checks that in the file of MIR.
- **The six earlier kernels** have the same PTX, and still pass.
- **The theorem behind the proofs** is 333 declarations, with no axioms and no holes.

**Broken on purpose,** as in E23. The checker refuses all 356 changed instructions of `mirror` that change what it gives in the
simulator, and all 522 changed bytes of its MIR. Another 76 changed instructions give the same results on the test's 12 inputs. A copy
of a struct leaves its numbers in two places, so many of those read the same number elsewhere.

At first the checker accepted 10 of the changed bytes. Each made the MIR build a struct of another type than its local's. That is undefined in
MIR, so the theorem was still true, with nothing to prove. The checker now compares the two types and refuses.

**Checking time grows about in proportion to a function's size.** For a function that makes, copies and takes apart structs again and
again, one run each on 4 cores, with the libraries checked before:

| Instructions | Locals | AnTT |
|---|---|---|
| 24 | 21 | 0.5 s |
| 108 | 63 | 0.4 s |
| 204 | 111 | 0.6 s |
| 396 | 207 | 0.7 s |
| 780 | 399 | 1.0 s |

About 0.4 s of each is AnTT starting. These functions were generated for the measurement and aren't in the repository.

**Not covered:** a struct that a function takes or gives, a load of a whole struct, enums and `u128`. The simulator gives the CPU's bytes for
`mirror` at 1,024 indices, and ptxas accepts it. It has since run on a GPU too (E31).

Rerun: `scripts/check.sh`, whose last lines have these results

## E30. Proofs of functions that call each other (M8)

rattle-ptx now writes a proof for a function together with all that it calls. AnTT accepts these three, with no axioms. Nobody wrote
anything for them by hand.

| Proof | Functions | What is in it |
|---|---|---|
| `walk`, of `kernels/calls` | 3 | a struct as an argument and as a result, a call in a function that is called, two calls of one function |
| `is_empty`, of the pixel kernel | 2 | a slice as an argument, a `bool` result, `==`, a generic function |
| `into_iter`, of the pixel kernel | 4 | two calls, one of a function that calls another, structs of three numbers, loads of a pointer and of a length |

The last two use the text of `golden/pixel.ptx` and the MIR of the ray tracer's verdict (E19). `is_empty` was chosen first, since it and `len`, which it calls,
have no floats, branches, frames or loads.

**What is proven** is about each set as a whole: a call of any of its functions goes as MIR allows until it returns, through all the calls that it
leads to. Nothing is assumed of the callees. `refinement/README.md` says it in full. The theorem behind the proofs is 546 declarations,
with no axioms and no holes.

**What is newly trusted.** The PTX model now has calls, `.param` variables and predicates, and how values cross a call (`Abi.antt`).
What has to be read grew from about 470 lines to about 890. The model has room for any number of calls, one in another, and a GPU's
stack doesn't. For the 200 random programs of `tests/refinement/model.py`, of up to three functions that call each other with numbers and structs, the model and the
simulator agree on every register after every step, and 30 broken models are all found out.

**Broken on purpose,** as in E23:

| Proof | Changed instructions refused | with the same results | Changed bytes of MIR refused |
|---|---|---|---|
| `walk` | 347 | 64 | 717 |
| `is_empty` | 68 | 20 | 195 |
| `into_iter` | 544 | 175 | 1,130 |

These include calls of another function, with another number of arguments, and with an argument or an answer in another place. "Same results" is on the test's 12
inputs, and nothing is said of those. Many of them change a number that nobody uses, or exchange registers that hold the same.

Four changed bytes in the MIR of `into_iter` are accepted, and have to be, since they don't change what the MIR means. Three change the type of a place in
`deref` of which only the address is taken. The fourth is another way to write a constant 0, and decodes to the same MIR.
`tests/refinement/run.py` lists them, so that any other fails the test.

**How far it goes.** Of the pixel kernel's 88 functions, 8 have a proof: those above, and the other instances of `deref` and `from_raw_parts`,
whose proof `scripts/check.sh` checks too, but without the changed instructions. Trying each of the
88 gives a proof for no other. Most of the rest take, give or compute floats, and four of those tried stop first at a `.local` frame. `element` gets a file but the checker says no: it
takes a pointer's address as a number and makes a pointer of another, which the checker doesn't know.

**It scales so far.** For generated chains of functions, in which each calls the one before it and another, one run each on 4 cores with the libraries
checked before:

| Functions | Instructions | AnTT |
|---|---|---|
| 5 | 133 | 0.5 s |
| 10 | 288 | 0.6 s |
| 20 | 598 | 0.6 s |
| 40 | 1,218 | 0.6 s |
| 80 | 2,458 | 1.0 s |

About 0.4 s of each is AnTT starting. They have one type and no loads, so this says little about larger types. They aren't in the repository.

**In the simulator** `walk` gives the CPU's bytes for 1,024 indices, and since then on a GPU too (E31). `golden/pixel.ptx` hasn't changed.

Rerun: `scripts/check.sh`, whose last lines have these results

## E31. The seventh run on a GPU: all 49 tests pass, with the two new proved kernels

`scripts/gpu_test.sh` at commit `037fd9b`, on the machine of E16. The project's owner ran it. All 49 tests passed: the 47 of E28, and `mirror` (E29) and
`walk` (E30), which are new. No other PTX in `golden/` has changed since E28. From the report:

```
rattle-gpu, GPU tests
date    2026-12-22T06:23Z
commit  037fd9b
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  mirror, proved               PASS  0.000 s
  walk, proved                 PASS  0.000 s
  ray tracer 64x48             PASS  2.303 s
  ray tracer 320x240           PASS  14.911 s
  ray tracer 64x48, managed    PASS  2.218 s

== walk, proved (exit 0)
kernel: 1024 results of 8 bytes
stack per thread: 16384 bytes
PASS: all 8192 bytes equal the CPU's
ALL 49 PASS
```

- **`walk` is the first proved kernel with calls to run on a GPU.** Its result is right for one context and 1,024 indices, so this GPU did what the PTX
  model says of its calls there. That is a test of the model on one small program, and not of each of its rules.
- `is_empty`, `into_iter` and the other proved functions of the pixel kernel ran only as parts of the ray tracer, whose bytes are all right.
- The ray tracer took 14.9 s at 320×240, from 16.1 s in E28, with the same PTX. So that is how much runs differ, and no gain.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E32. Proofs with `f64` (M8)

rattle-ptx now writes proofs for functions that compute with `f64`. AnTT accepts them, with no axioms, and nobody wrote anything for one by hand.
**38 of the pixel kernel's 88 functions have a proof now, from 8.** `golden/pixel_proofs.txt` lists them, and for the others the first thing
that stops each.

| Proof | Functions | What is in it |
|---|---|---|
| `blend`, of `kernels/floats` | 6 | `+`, `-`, `*`, a constant, loads, structs with both types of `f64` as arguments and results |
| `slope`, of `kernels/floats` | 8 | `/`, `sqrt`, `mul_add`, negation, `abs`, and the way to a float's bits and back |
| `Vec3::dot`, of the pixel kernel | 1 | three products and two sums, of structs' fields |
| `Vec3::unit`, of the pixel kernel | 6 | `dot`, `sqrt` and a division, by way of calls |
| `exact::product`, of the pixel kernel | 2 | negation and the fused operation |

**That is 38 of the 40 functions that have no other instruction**, in themselves or in what they call. The two left are `element`, which makes a pointer from
a number, and a `drop` that has no result. With `+`, `-`, `*`, moves, constants and loads alone it was 24, of 29. The other three needed only a move between a float's register and
an integer's.

**How a NaN is handled.** MIR lets an operation give any NaN, and a GPU may give another one than the CPU. In the model of PTX the register gets any
NaN, and a proof has to hold for each. Where MIR chooses a NaN's bits, the proof picks those that the register has. Every bit of a number, and of a NaN that is only moved or
gets another sign, has to be right. `refinement/README.md` says it in full.

**What is newly trusted.** That a GPU's `.rn.f64` instructions follow IEEE 754 with subnormals, up to which NaN they give, that moves, loads and stores keep every bit of a float, and
upstream's definitions of IEEE 754 for PTX too (CLAIMS.md, C25). What has to be read grew from about 890 lines to about 1,030. The theorem
behind the proofs is 638 declarations, with no axioms and no holes. The `f64` instructions were read in the PTX ISA for E12. For this experiment NVIDIA's
page couldn't be opened again. A web search's summary of it agrees: IEEE 754 for instructions with a rounding modifier, subnormals, and an unspecified NaN.

**The model against the simulator.** On 200 random programs both agree on every register after every step. Where an operation gives a NaN, the test puts a random one in place of the
simulator's, a signaling one too, so it also tests that the model allows any. The test fails if an operation doesn't reach NaNs, infinities, zeros, subnormals and other
numbers at least twice each. A root is never subnormal. All 43 broken models are found out, among them a fused product that is rounded before its sum, a root with a
single's digits, and a NaN that is always the same. AnTT computes hundreds of these operations in a fraction of a second.

**Broken on purpose,** as in E23:

| Proof | Changed instructions refused | with the same results | Changed bytes of MIR refused |
|---|---|---|---|
| `blend` | 659 | 141 | 1,423 |
| `slope` | 476 | 113 | 1,260 |
| `dot` | 929 | 45 | 705 |
| `unit` | 1,696 | 202 | 1,659 |
| `product` | 170 | 17 | 255 |

These include each float operation exchanged for each other one with as many operands, and its operands exchanged. At first the checker accepted some changed bytes that make the MIR undefined, so that
the theorem was true with nothing to prove: a negation or an `abs` of the other type of `f64`, and a load of a `maybe_nan` into a `float`. It now compares these types and refuses. Two
changed bytes in `blend` are accepted, since they mean the same. `tests/refinement/run.py` lists them with the reasons.

**It scales so far.** Functions of the pixel kernel put together in one theorem, on 4 cores with the libraries checked before, the slower of two runs:

| Functions | Instructions | AnTT |
|---|---|---|
| 5 | 131 | 0.4 s |
| 10 | 229 | 0.4 s |
| 20 | 542 | 0.5 s |
| 30 | 804 | 0.5 s |
| 38 | 960 | 0.5 s |

About 0.4 s of each is AnTT starting.

**For a run on a GPU.** `golden/kernels` has three new kernels, which test C25 with each operation by itself. They read 32 values from memory: NaNs of five patterns, infinities, zeros, subnormals, the largest and
least normal numbers, and others whose results have to be rounded. `float_edges` has `+`, `-`, `*`, `/` of all 1,024 pairs, and roots. `fused_edges` has `mul_add` of all 4,096 triples of the first 16. In
these two any NaN equals any other. `float_bits` gives bits, as `u64`, so a NaN's have to be kept: by a load, by calls that pass a float or a struct of two, by the way to bits and back, by
negation and by `abs`. The CPU, the interpreter and the simulator agree on all of them. They have since run on a GPU, and so have `blend` and `slope` (E33).

**Not covered:** `f32`, comparisons and conversions of floats, branches, loops, frames, stores and the `.entry`. `golden/pixel.ptx` hasn't changed.

Rerun: `scripts/check.sh`, whose last lines have these results, or `tests/refinement/survey.py` for the 88 functions alone

## E33. The eighth run on a GPU: all 54 tests pass, with each float operation by itself

`scripts/gpu_test.sh` at commit `f38cc89`, on the machine of E16. The project's owner ran it. All 54 tests passed: the 49 of E31, and the five that
E32 added. No other PTX in `golden/` has changed since E31. From the report:

```
rattle-gpu, GPU tests
date    2026-12-22T07:24Z
commit  f38cc89
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  float_bits                   PASS  0.000 s
  float_edges                  PASS  0.000 s
  fused_edges                  PASS  0.000 s
  blend, proved                PASS  0.000 s
  slope, proved                PASS  0.000 s
  ray tracer 64x48             PASS  2.477 s
  ray tracer 320x240           PASS  15.446 s
  ray tracer 64x48, managed    PASS  2.512 s

ALL 54 PASS
```

- **The float operations do what the PTX model says, on these inputs.** `+`, `-`, `*` and `/` of 1,024 pairs, 32 roots and `mul_add` of 4,096 triples gave the CPU's
  bits wherever the result is a number, among them subnormals, signed zeros and values that had to be rounded. Where it is a NaN, the GPU gave a NaN too. Which one
  isn't compared, and the proofs assume nothing of it.
- **A NaN's bits are kept,** for the five patterns of `float_bits`, signaling ones too: by a load, by calls, by the way to bits and back, and by negation and `abs`, which change
  only the sign. The driver compiles the PTX and may drop a call or a move, so this is about each kernel as a whole.
- **What it doesn't show.** It is a test on chosen values and one GPU, so C25 is still assumed for all others. No test here looks at the bits of a NaN that is written to memory as a float, by
  `st.f64`. The PTX model has no such instruction yet, so no proof rests on it.
- `blend` and `slope` gave the CPU's bytes for one context and 1,024 indices each. The proved functions of the pixel kernel ran only as parts of the ray tracer, whose bytes are all right.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E34. Proofs with the other integers, comparisons and conversions (M8, step 1a)

**50 of the pixel kernel's 88 functions have a proof now, from 38,** and fifteen small kernels, from ten. AnTT accepts them, with no axioms, and nobody wrote anything for one by
hand. New are integers of 8 and 16 bits and signed ones, the remaining operations and comparisons on 32 and 64 bits, comparisons of `f64`, conversions between integers and
`f64`, a `bool` in a struct, and `core::slice::element`, which makes a pointer from an address.

| Proof | What is new in it |
|---|---|
| `narrow`, `signed`, of `kernels/numbers` | integers of every size and sign, in structs and calls too |
| `rounded`, `clamped`, `ordered`, of `kernels/conversions` | integers to `f64`, `f64` to integers, and comparisons |
| `split_at`, `color`, `point`, `develop`, `across` and `dice::line`, of the pixel kernel | `element`, and what else the twelve new functions need |

**Two of the 52 functions within reach have no proof.** `Iter`'s `drop` has no result, which the PTX model doesn't have. `quarter_turns::part` takes a `u128`, which is in two registers, so it
belongs to step 1b. `golden/pixel_proofs.txt` has what stops each of the others.

**What is newly trusted.** What has to be read grew from about 1,030 lines to about 1,350. `refinement/README.md` lists what the model now assumes of a GPU (CLAIMS.md, C26). It was read in
the PTX ISA 9.5 on NVIDIA's site. The ISA leaves the sign of a remainder of negative numbers to the machine, so
the model can't run a signed `rem`, and the checker refuses `%` on signed integers. No function of the pixel kernel has one. The model leaves
open what `cvt.rzi.sat` gives for a NaN, though the ISA says it. The model of the ABI now goes by the type of each scalar and not only its width. The wording of the theorem hasn't changed.
The theorem behind the proofs is 805 declarations, from 638.

**The model against the simulator.** They agree on 300 random programs. Operands are often at or beside the ends of their type's range, and each conversion to an integer gets NaNs, values inside the
range, and values too large and too small. All 58 broken models are found out. `tools/ptxsim.py` now traps when a signed quotient doesn't fit, which the ISA doesn't define.

**Broken on purpose,** as in E23. The changed instructions include wrong widths, wrong signs and other comparisons:

| Proof | Changed instructions refused | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|
| `narrow` | 2,568 | 474 | 2,371 | 20 |
| `signed` | 1,356 | 223 | 1,390 | 17 |
| `rounded` | 783 | 148 | 1,277 | 7 |
| `clamped` | 1,805 | 350 | 2,549 | 10 |
| `ordered` | 1,682 | 413 | 2,022 | 12 |
| `split_at` | 598 | 191 | 699 | 3 |
| `color` | 198 | 47 | 501 | 0 |
| `point` | 201 | 44 | 501 | 0 |
| `develop` | 554 | 126 | 795 | 0 |
| `across` | 309 | 32 | 693 | 0 |
| `dice_line` | 777 | 106 | 505 | 5 |

A changed byte may leave the code right, as when a sum that may not wrap becomes one that may. `tests/refinement/Alike.antt` has a rule for these, and the checker accepts exactly those that it
names, and the few that `tests/refinement/run.py` lists with reasons.

**Checking time.** `tests/refinement/survey.py` tries all 88 functions, each with what it calls, in about 8 s on 4 cores. With 38 proved it took about 5 s. The table of E32, for all functions in one
theorem, hasn't been measured again.

**For a run on a GPU.** `golden/kernels` has six new kernels: `unsigned_edges` and `signed_edges` (each operation and comparison at each width, on 1,024 pairs), `rounded_edges` (integers to `f64`),
`clamped_edges` (`f64` to integers, at and beside the ends of each range), `ordered_edges` (comparisons of 1,024 pairs of floats) and `narrow_edges` (loads and calls with small integers). The CPU,
the interpreter and the simulator agree on them. `golden/proved` has the five new proved kernels. They have since run on a GPU (E35).

**Not covered:** constant tables, 128-bit integers, overflow checks, `f32`, branches, loops, frames, stores and the `.entry`. `golden/pixel.ptx` hasn't changed.

Rerun: `scripts/check.sh --full`, whose last lines have these results, or `tests/refinement/survey.py` for the 88 functions alone

## E35. The ninth run on a GPU: all 65 tests pass, with the integer operations, comparisons and conversions by themselves

`scripts/gpu_test.sh` at commit `ce2a492`, on the machine of E16. The project's owner ran it. All 65 tests passed: the 54 of E33, and the eleven that
E34 added. No other PTX in `golden/` has changed since E33. From the report:

```
rattle-gpu, GPU tests
date    2026-12-22T14:42Z
commit  ce2a492
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  clamped_edges                PASS  0.000 s
  narrow_edges                 PASS  0.000 s
  ordered_edges                PASS  0.000 s
  rounded_edges                PASS  0.000 s
  signed_edges                 PASS  0.000 s
  unsigned_edges               PASS  0.000 s
  clamped, proved              PASS  0.000 s
  narrow, proved               PASS  0.000 s
  ordered, proved              PASS  0.000 s
  rounded, proved              PASS  0.000 s
  signed, proved               PASS  0.000 s
  ray tracer 64x48             PASS  2.252 s
  ray tracer 320x240           PASS  14.010 s
  ray tracer 64x48, managed    PASS  2.349 s

ALL 65 PASS
```

- **The operations do what the PTX model says, on these inputs** (CLAIMS.md, C26): `+`, `-`, `*`, `/`, `&`, `|`, `^` and all comparisons of 1,024 pairs of integers for each of the eight types,
  40 integers of each type to `f64`, 48 floats to each type at and beside the ends of its range, and every comparison of 1,024 pairs of floats, NaNs and infinities among them.
- **A signed remainder had the dividend's sign** in `signed_edges`, as in `signed_division`. No proof rests on it.
- **What it doesn't show.** It is a test on chosen values and one GPU, so C26 is still assumed for all others. The driver compiles the PTX and may choose other instructions, so this is about each kernel
  as a whole. Shifts by less than the width have no kernel of their own among the new ones: `wrapping_shifts` tests them.
- `narrow`, `signed`, `rounded`, `clamped` and `ordered` gave the CPU's bytes for one context and 1,024 indices each. The proved functions of the pixel kernel ran only as parts of the ray tracer, whose
  bytes are all right.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E36. Proofs with constant tables (M8, step 1b): the addresses

**55 of the pixel kernel's 88 functions have a proof now, from 50,** and seventeen small kernels, from fifteen. New are `SINES`, `TWO_OVER_PI`, `sine::row`, `sine::mark` and
`quarter_turns::word`, and `looked_up` and `entered` of `kernels/tables`. AnTT accepts them, with no axioms, and nobody wrote anything for one by hand.

**What the proofs don't have yet: the tables' numbers.** They show that the code reads the right place in the right table. They don't compare the text of the `.global` with MIR's constants. Until then rattle-ptx is
trusted for that, and for which name is which static. (Done since, in E37.)

**The theorem says one thing more.** It assumes that a table's name gives the address where MIR's static is: `has_tables` in `Statement.antt`. With that, a load from a table is like any other load, by upstream's agreement
between the two memories. What has to be read grew from 1,346 lines to 1,400.

**Three instructions are newly trusted,** as read in the PTX ISA 9.5 on NVIDIA's site: `mov.u64` of a variable's name, which "places the non-generic address of the variable" in the register, `cvta.global.u64`, which converts such an
address to a generic one, and `mad.lo.u64`, the low half of the product and sum. The model doesn't say how the two kinds of addresses go together.

**The simulator is stricter.** Its generic addresses are now other numbers than those in the `.global` space, so code that forgets `cvta` goes wrong. All of `golden/` still gives the CPU's bytes.

**The model against the simulator.** They agree on 300 random programs, which now have tables' names, `cvta.global.u64` and `mad.lo.u64`. All 62 broken models are found out, four of them new: a name that gives the generic address, a `cvta`
that does nothing, and a `mad.lo` that keeps half of the product or adds first.

**Broken on purpose,** as in E23. The changed instructions include the name of another table, other element sizes and other offsets:

| Proof | Changed instructions refused | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|
| `looked_up` | 701 | 198 | 1,051 | 8 |
| `entered` | 739 | 157 | 1,236 | 9 |
| `mark` | 721 | 221 | 1,153 | 2 |
| `word` | 92 | 34 | 227 | 1 |

These are the counts after a correction, which E37 explains.

`tests/refinement/Alike.antt` has two new lines. The type of all that a pointer points to doesn't matter if only its address is taken, which was a list of single exceptions before. And the checker doesn't know a cast to `usize` that may lose bits, so it refuses that.

**One case that meets every assumption.** The function of `src/Example.antt` now reads a table too. Its memory is well-formed by upstream's definition, which the file proves for the first time, and both sides give 143.

**For a run on a GPU.** `golden/kernels` has two new kernels. `table_edges` reads the first, the last and every other element of seven tables, with elements of 1, 2, 4, 6, 8 and 16 bytes. `index_edges` multiplies indices of up to 63 bits by the sizes of six
types, for `mad.lo.u64`. The CPU, the interpreter and the simulator agree on them. `golden/proved` has `looked_up` and `entered`. All four have since run on a GPU (E38).

Rerun: `scripts/check.sh --full`, or `tests/refinement/survey.py` for the 88 functions alone

## E37. Proofs with constant tables (M8, step 1b): the numbers

**The theorem now checks the tables too, so rattle-ptx isn't trusted for their numbers.** For each table that the proved functions read, AnTT decodes MIR's static, works out its bytes by upstream's own semantics
(`value_of_constant` and the type's layout), and compares the text of the `.global` with them. The same 55 functions of the pixel kernel and seventeen small kernels have a proof, with no axioms. What a table has to pass (`IsTable` in
`Statement.antt`):

- every byte, the size and `.align` are those of MIR's static, for any program and any place that the linker finds for things. Bytes that no field uses have to be 0. A NaN
  whose bits MIR leaves open gets MIR's first choice, so a table with one may be refused. None here has any;
- its name is a PTX name: a letter, and then letters, digits, `_` and `$`;
- the name stands once in the file between a `.global` and the next semicolon. ptxas 12.9 refuses two plain declarations of a name itself, but it takes a second one inside a function, in a list (`.global .u32 T, U;`) or after `.extern`, as tried here.
  This finds all of those;
- MIR's static isn't one that a thread may write;
- no name and no static is listed twice.

**More is written with care now.** A name of a function or a table that isn't a PTX name is written as `?`, so that a term can't hide other PTX in a name. What has to be read grew from 1,400 lines to 1,566.

**It is fast.** AnTT's time for one proof, from a cache with the theorem and without the proof, median of six runs on one of these machines:

| Proof | Table | without the check (`62d3f54`) | with it |
|---|---|---|---|
| `SINES` | 2,560 bytes | 0.56 s | 0.77 s |
| `mark` | 2,560 bytes | 0.62 s | 0.81 s |
| `TWO_OVER_PI` | 168 bytes | 0.56 s | 0.55 s |
| `word` | 168 bytes | 0.58 s | 0.58 s |
| `looked_up` | 42 and 40 bytes | 0.51 s | 0.51 s |
| `unit` | none | 0.61 s | 0.61 s |

**Broken on purpose.** `tests/refinement/run.py` changes each table of `looked_up`, `entered`, `mark` and `word` in sixteen ways, and in three more where there are two tables. None gets a theorem, and the part of the theorem that fails is the one that has to.
Among them are one wrong number in the file alone, in the file and the proof together, and in MIR, the first and the last number, a byte too many or too few, half and twice the alignment, a static that can be written,
another static, three ways to declare the name again, a second name for one static, a name that isn't one, and code that reads the wrong table along with a proof that says so. Two changes that leave all of it right, another name
everywhere and longer names beside it, still have a proof.

**A mistake of the test, now corrected.** The test counts changed instructions that still give the same results, and fails if there are more of these than of the others. For tables there were: 576 against 323 in `looked_up`. In `62d3f54` that limit was
doubled, with the explanation that such code is mostly moves. That was wrong. The test gave the simulator an empty memory for each run, and the tables' numbers were lost with the old one. So each load from a table gave 0, and even a wrong table
went unnoticed. With the numbers in place there are 198 of these, and the limit is what it was. The other 378 are now among the changes that the checker has to refuse, and it refuses them all. In `entered` that is 313 more, in `mark` 366 and in `word` 28.
No proof was affected, only what the test showed. Of the 198, most are another way to write a move, such as a conversion of an integer to its own type, a register that holds the same number, an address that nobody uses, or adding, or-ing or
xor-ing 0. One gives another result on some of 120 more inputs: a load of `i16` for `u16`.

Rerun: `scripts/check.sh --full`

## E38. The tenth run on a GPU: all 69 tests pass, with the tables

`scripts/gpu_test.sh` at commit `c61ea6d`, on the machine of E16. The project's owner ran it. All 69 tests passed: the 65 of E35, and the four that
E36 added. No other PTX in `golden/` has changed since E35. From the report:

```
rattle-gpu, GPU tests
date    2026-12-22T16:27Z
commit  c61ea6d
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  index_edges                  PASS  0.000 s
  table_edges                  PASS  0.000 s
  entered, proved              PASS  0.000 s
  looked_up, proved            PASS  0.000 s
  ray tracer 64x48             PASS  2.514 s
  ray tracer 320x240           PASS  15.031 s
  ray tracer 64x48, managed    PASS  2.451 s

ALL 69 PASS
```

- **The tables are where their names say, and hold the file's bytes** (CLAIMS.md, C27), for the seven tables of `table_edges`: every element of each, the first and the last ones among them, with elements of 1 to 16 bytes.
- **`mad.lo.u64` does what the PTX model says** for 40 indices of up to 63 bits and six sizes.
- `looked_up` and `entered` gave the CPU's bytes for one context and 1,024 indices each. The five functions of the pixel kernel that E36 proved ran only as parts of the ray tracer, whose bytes are all right.
- **What it doesn't show.** It is a test on one GPU, so C27 is still assumed for all other tables and GPUs. The driver compiles the PTX and may choose other instructions, so this is about each kernel as a whole.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E39. Proofs with 128-bit values (M8, step 1b)

**57 of the pixel kernel's 88 functions have a proof now, from 55,** and eighteen small kernels, from seventeen. New are `quarter_turns::digits`, which returns a `u128`, `quarter_turns::part`, which takes one, and `carried` of `kernels/wide`.
AnTT accepts them, with no axioms, and nobody wrote anything for one by hand. This is about values, and not about arithmetic: nothing here adds, shifts or compares 128 bits.

**`carried`** makes two `u128`s from `u64`s, passes both in a struct of 48 bytes to a function that exchanges them, and takes their low halves. So they cross calls by themselves and at the offsets 0 and 16 of a struct. The high halves are
0 there, as they are in `digits`. The checker doesn't know that, except where a `u64` becomes a `u128`: for a value that comes from a call or a parameter it asks for whichever high half MIR has.

**What a `u128` is in a call** is new in `Abi.antt`, 17 lines (`HoldsHalves`): two `u64` in a `.param` array, the low half first and the high half 8 bytes on. Before, the theorem said nothing of a function that takes or gives one. For the calls between proved
functions nothing has to be trusted, since the proof shows it of both sides.

**One more form of an instruction is trusted.** rattle-ptx writes the high half as `mov.b64 %rd38, 0`, in decimal, and the model only had constants in base 16. Now a constant that a register gets has either form, as constant operands had before. The PTX ISA 9.5 (4.5.1)
says that an integer constant is converted to the size of the instruction's type where it is used. The model takes only constants that fit already. It no longer writes a decimal constant for an `f64` or a predicate, where it would mean something else. `golden/pixel.ptx`
is unchanged. What has to be read grew from 1,566 lines to 1,586. `Statement.antt` is as it was.

**The model against the simulator.** They agree on 300 random programs, which now also have decimal constants, arrays aligned to 16 bytes, and structs with two `u128`s. All 64 broken models are found out, two of them new: a decimal constant that keeps
only 32 bits, and a struct aligned to 16 bytes that no number can be read from.

**A weakness of that test, corrected.** At first two older broken models were no longer found: a NaN that equals itself, and one that is seen only on the left. The broken models run on the first 100 programs, and the new instructions had changed which programs those are. None of them
compared a NaN with `neu` any more, and before that some did only by chance. Comparisons of floats now get a NaN on the left, one on the right and any two numbers by turns.

**It is as fast as before.** AnTT checks the proof of `digits`, `part` or `carried` in about 0.4 s, from a cache with the theorem, and that of `word` and `unit` too.

**Broken on purpose,** as in E23, with one kind more. A wrong high half makes no difference in the simulator if nobody reads it, but a function has to hand on all of a value. So the test now also changes the halves by name, and the checker has to refuse each, whatever the
simulator says: the two exchanged, the low half in both places, the high half 8 bytes late or 4 bytes early, for each place where one is stored or loaded, and a high half of 1 or 2⁶³ where a `u64` becomes a `u128`.

| Proof | Changed instructions refused | of these, wrong halves | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `carried` | 1,160 | 58 | 539 | 1,391 | 7 |
| `digits` | 874 | 6 | 168 | 889 | 5 |
| `part` | 91 | 4 | 22 | 199 | 2 |

The many changes of `carried` with the same results are, by a sample, of high halves that nothing reads and other ways to write a move. The refused ones include those of the halves, by name. A constant written in the other base is accepted, as it should be.

**A gap of the test, closed.** In `looked_up`, a load of `i16` in place of `u16` gave the same results on the twelve inputs that the test tries, so the test never showed that it is refused (E37). Four more inputs now lead to the table's numbers above 32,767. The change is among
the refused ones, and the test fails if it isn't.

**What the changed MIR found.** One changed byte turns the cast of a `u64` to a `u128` into MIR's other cast, which gives the same number, and the checker refused that. It now takes both casts in both directions. That is only the checker, which nobody has to trust.

**Left out:** `Iter`'s `drop`, which has no result, and the 30 functions that have a branch or a `.local` frame, or that call one that does. A `u128` that is loaded from memory, a constant of that type, and `i128` have no proof either. No function that is without
branches and frames needs them.

**For a run on a GPU.** `golden/proved` has `carried`, which has since run on one (E40). No other PTX in `golden/` has changed. No new kernel was needed in `golden/kernels`: `wide_integers` passes `u128`s with both halves full through calls, and has the decimal constants.

Rerun: `scripts/check.sh --full`

## E40. The eleventh run on a GPU: all 70 tests pass, with 128-bit values

`scripts/gpu_test.sh` at commit `e1f7278`, on the machine of E16. The project's owner ran it. All 70 tests passed: the 69 of E38, and `carried`, which E39 added. No other PTX in `golden/` has changed since E38. From the report:

```
rattle-gpu, GPU tests
date    2026-12-22T17:51Z
commit  e1f7278
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  wide_integers                PASS  0.000 s
  carried, proved              PASS  0.000 s
  ray tracer 64x48             PASS  2.505 s
  ray tracer 320x240           PASS  15.457 s
  ray tracer 64x48, managed    PASS  2.435 s

ALL 70 PASS
```

- **`carried` gave the CPU's bytes** for one context and 1,024 indices. Its result depends only on the low halves of its `u128`s, so it says nothing of the high ones. `wide_integers`, which passed before too, has calls that pass both halves.
- **What it doesn't show.** It is a test on one GPU, of each kernel as a whole. `digits` and `part` ran only as parts of `sines`, whose large angles lead to them.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E41. Proofs with branches (M8, step 2, the first part)

**62 of the pixel kernel's 88 functions have a proof now, from 57,** and twenty small kernels, from eighteen. New are `Ray::aim`, `Ray::slab`, `nonzero`, `quarter_turns::reduce_small` and `double::to_bits`, and `sorted` and `graded` of `kernels/branches`.
AnTT accepts them, with no axioms, and nobody wrote anything for one by hand. The theorem now covers `if` with both arms, blocks, and exits from them, and calls inside of all these. Loops aren't covered.

**`Statement.antt` and `Abi.antt` are as they were.** So the theorem says the same in the same words, for more functions.

**Three instructions are newly trusted:** a label, `bra`, and `@!%p bra`. By the PTX ISA 9.5 (9.7.14.3), `bra` continues "execution at the target", which "must be a label", and "conditional branches are specified by using a guard predicate". In the model a guarded one jumps
if the predicate doesn't hold, and else goes on after it, and the function has to have the label exactly once, or the jump can't be run. What has to be read grew from 1,586 lines to 1,630. The model is of one thread, as before. That threads which have come apart
still each do this is assumed, and E27 shows that it can go wrong.

**The join.** Following each path by itself would double the work with each `if`. The checker looks at what comes after a join once, and `src/Joins.antt` proves it right once and uses that for both arms. A trial of a checker that carried something different along each path, on `if`s in
a row, took 3.0 s for 18, 6.7 s for 20, and went past AnTT's limit of steps at 24. This one, from a cache with the theorem, with about 0.3 s for starting:

| `if`s in a row | 1 | 8 | 32 | 64 | 128 | 256 |
|---|---|---|---|---|---|---|
| time | 0.34 s | 0.37 s | 0.45 s | 0.53 s | 0.65 s | 1.31 s |

It grows somewhat faster than the length, since each jump looks for its label in the whole function.

**The model against the simulator.** They agree on 300 random programs, which now have `if`s with both arms or an empty one, one in another, with calls in them, and jumps that go forward and back. Some jump to a label that is there twice or not at all, and there both stop. All 69 broken models are
found out, five of them new: a jump that goes one too far, one that goes nowhere, a guard that is upside down, a jump to the first label of any number, and one that may choose between two labels.

**Broken on purpose,** as in E23. The changed instructions now include other labels and jumps, and a changed function that goes round without end counts as one that gives nothing. Four changes to each branch have to be refused whatever the simulator says: its label twice or not at all, another
predicate, and the test turned round.

| Proof | Changed instructions refused | of these, a branch by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `sorted` | 1,404 | 16 | 406 | 1,743 | 6 |
| `graded` | 197 | 24 | 45 | 1,396 | 8 |
| `slab` | 2,515 | 4 | 156 | 1,676 | 1 |
| `nonzero` | 115 | 4 | 21 | 284 | 1 |
| `to_bits` | 89 | 4 | 23 | 305 | 1 |

`tests/refinement/Alike.antt` has two new rules for changed MIR that means the same, each read in the MIR. An exit to a block's end and one to the end of the block around it are the same if nothing stands between the two. And a constant that is a number may
have either type of `f64` on the right of an operation, which was a single exception before.

**Two mistakes on the way,** both in the checker, so neither could make a theorem wrong. At first it took MIR that had lost its `return`. That MIR is undefined, so the theorem was true and said nothing. The changed bytes of MIR showed it, and now every path has to return. Then it stopped at a
label that it had jumped to, and refused all five functions, though the lemma behind it was proved. Only trying it on them showed that.

**Left out:** `max` and `min`, which need `|` on `bool`; `turns_of`, `reduce_large` and `reduce`, which need 128-bit arithmetic or call what does; `Iter`'s `drop`; and the 20 functions that have a `.local` frame or call one that does. `switch`, loops and a branch to a panic aren't
covered either.

**For a run on a GPU.** `golden/proved` has `sorted` and `graded`, which haven't run on one yet. They compare the CPU's bytes for 1,024 indices, and neighboring threads take different arms. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E42. Proofs with `|` on `bool` (M8, step 2, the second part)

**64 of the pixel kernel's 88 functions have a proof now, from 62,** and twenty-one small kernels, from twenty. New are `f64::max` and `f64::min`, and `limited` of `kernels/branches`. AnTT accepts them, with no axioms, and nobody wrote anything for one by hand.

**Nothing new is trusted.** `Syntax.antt`, `Text.antt`, `Machine.antt`, `Abi.antt` and `Statement.antt` are as they were. `max` tests `(x > y) | y.is_nan()`, and rattle-ptx writes that `|` as `or.b32` of two registers that hold 0 or 1. The model already had that instruction, for integers.
Missing was only the checker's rule for it: `|` on `bool` is `or.b32` of the two operands' registers. The proof looks at each of the four cases.

**Only `|`.** `&`, `^`, `!` and comparisons on `bool` are still refused. The PTX of the pixel kernel has no `&`, `^` or `!` of a `bool`.

**`limited`** takes any two of 16 edge values from a table: zeros of both signs, subnormals, the largest numbers, infinities, and NaNs of both signs, one of them signaling. It gives their `max` and `min`, and `|` of two `bool`s by itself. The 1,024 indices reach all 256 pairs, and all four cases of that `|`.

**Broken on purpose,** as in E41. In `limited`, `and.b32` and `xor.b32` in place of its own `or.b32` are among the refused changes, and the test fails if they aren't.

| Proof | Changed instructions refused | of these, a branch by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `limited` | 1,275 | 8 | 245 | 1,824 | 3 |
| `max` | 114 | 4 | 23 | 180 | 0 |
| `min` | 114 | 4 | 23 | 180 | 0 |

In `max` and `min` alone, `xor.b32` for `or.b32` gives the same results: `x > y` never holds if `y` is a NaN, so the two are never both true. `limited` is there to tell them apart. 16 files and proofs with its table changed have no theorem either.

**The model against the simulator** has nothing new to cover. `or.b32` was in the random programs, and a model in which `or` is `xor` is among the 69 broken ones that are found out.

**Left out:** as in E41, without `max` and `min`.

**For a run on a GPU.** `golden/proved` has `limited`, which hasn't run on one yet, and neither have `sorted` and `graded` of E41. No other PTX in `golden/` has changed, and `golden/pixel.ptx` hasn't.

Rerun: `scripts/check.sh --full`

## E43. Proofs with 128-bit arithmetic (M8, step 2, the third part)

**67 of the pixel kernel's 88 functions have a proof now, from 64,** and twenty-three small kernels, from twenty-one. New are `quarter_turns::turns_of`, `reduce_large` and `reduce`, and `added` and `shifted` of `kernels/wide`. AnTT accepts them, with no axioms, and nobody wrote
anything for one by hand. The theorem now covers `+`, `*`, `<<` and `>>` on `u128`, `>>` on `i128`, the casts between them, and constants of type `u128`. `Statement.antt` and `Abi.antt` are as they were, and so is `golden/pixel.ptx`.

**The carry.** `add.cc.u64` leaves a carry in a condition code, and `addc.u64` adds it. In the model the two are one instruction, `add_u128`, which prints as those two lines, so nothing can stand between them in a proved function. rattle-ptx writes no other sum of 128 bits in the pixel kernel. For
one that asks whether it overflowed it writes `addc.cc.u64`, which the model doesn't have, so such a function has no proof.

**What is newly trusted,** each from the PTX ISA 9.5:

- `add.cc` and `addc` (9.7.2): "Performs integer addition and writes the carry-out value into the condition code register", and `d = a + b + CC.CF`. "No other instructions access the condition code". It is "not preserved across calls", and here no call can come between.
- `mul.hi.u64` (9.7.1.3): the upper half of the product. `mad.lo.u64` with a register as its factor, too, where only a constant was in the model before.
- `sub.u32` with the constant first, and `selp.b64` of two registers: `d = (c == 1) ? a : b`.
- Shifts by more than the width count as shifts by the width (9.7.9.8). That was in the model already, but now proofs rest on it: a shift of 128 bits uses it for one of its three amounts.

What has to be read grew from 1,630 lines to 1,718, more than the 50 lines that were planned. Half of the new ones are how the instructions are written.

**The proof.** `src/Wide.antt` has a lemma for each operation, of the same form: if the registers hold the halves of the operands, they hold those of MIR's result afterwards. The one for shifts holds for every amount below 128. An `i128` has an `i64` as its high half. It can't
cross a call, since the ABI here doesn't say how.

**It is about as fast as before.** From a cache with the theorem, AnTT checks the proof of `digits` in 0.48 s, that of `turns_of` with all that it calls in 0.53 s, and that of `reduce`, with 21 functions, in 0.66 s. The whole of `scripts/check.sh --full` took 22 minutes on 4 cores, from 15, most of it for the
broken versions of the new proofs.

**The model against the simulator.** They agree on 300 random programs, which now have the new instructions, with sums whose low halves add up to 2⁶⁴, to one less, and to anything. All 81 broken models are found out, twelve of them new: a carry that is lost, always there or one too early, an `addc` that reads a
source before the `add.cc` has written it, for each of its two sources, a low half in the high one's register, a `mul.hi` that gives the low half or takes its operands as signed, a `mad.lo` with a wrong factor or without its addend, a constant less a register the wrong way round, and a `selp` that is upside down.
The early carry wasn't found at first. It shows only if the low halves add up to exactly 2⁶⁴ - 1, and the first 100 programs never did that. Now these cases come by turns.

**Broken on purpose,** as in E41, with one kind more: each sum without its carry, with one each time, with the halves of its result exchanged, or with the high halves added first, and each product with the low half in place of the high one. The checker has to refuse those, whatever the simulator says.

| Proof | Changed instructions refused | of these, a carry or a half by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `added` | 3,105 | 5 | 1,028 | 2,273 | 10 |
| `shifted` | 2,880 | 4 | 957 | 1,858 | 11 |
| `turns_of` | 4,289 | 11 | 1,499 | 1,993 | 20 |
| `reduce` | 2,918 | 4 | 1,660 | 1,714 | 17 |

One reason why so many changes give the same results is that a shift has three parts, and one of them is 0 for every amount but 64. The proof of `reduce` has 21 functions, and here only `reduce` and `reduce_large` are broken. `turns_of` is broken in its own proof. Some of the others, such as `reduce_small`, aren't broken in any.

**Two corrections to the test.** For the number 0, MIR's two kinds of constant are written alike but for one byte, so a changed byte in `turns_of` decodes to the same MIR. The checker was right to accept it, and the test's list of such bytes now has it, as it had one for `into_iter`. And for a table that a proof
gives the wrong static, AnTT named another part of the theorem for `reduce` than the code, though the checker refuses it. The test now asks the checker by itself.

**What is tested, but not proved:** `golden/kernels` has two new kernels in ordinary Rust, `wide_edges` with sums and products of 4,096 pairs of edge values, and `wide_shift_edges` with all 128 amounts on 32 numbers, with a sign and without. The CPU, the interpreter and the simulator agree on them.

**Left out:** `Iter`'s `drop`, which has no result, and the 20 functions that have a `.local` frame or call one that does. Of 128 bits, differences, comparisons, quotients, negation, `&`, `|`, `^`, and sums that ask whether they overflowed. The pixel kernel has none of these.

**For a run on a GPU.** `wide_edges` and `wide_shift_edges` in `golden/kernels`, and `added` and `shifted` in `golden/proved`, haven't run on one yet. Neither have `sorted` and `graded` of E41 and `limited` of E42. No other PTX in `golden/` has changed. That makes 77 tests.

Rerun: `scripts/check.sh --full`

## E44. Proofs with frames and stores (M8, step 3a, the first part)

**69 of the pixel kernel's 88 functions have a proof now, from 67,** and twenty-five small kernels, from twenty-three. New are `Iter`'s `split_further` and the slice index `RangeFrom::index`, and `kept` and `nested` of `kernels/frames`. AnTT accepts them, with no axioms, and nobody wrote
anything for one by hand. The theorem now covers a `.local` frame, blocks of memory in it (MIR's `with_storage`), and stores. `Statement.antt` and `Abi.antt` are as they were, and so is `golden/pixel.ptx`.

**Two is few,** since most functions with a frame also load whole structs from it, which comes next. What frames needed is most of the work for those too.

**What is newly trusted,** each from the PTX ISA 9.5 where it says something. All of it is claim C30.

- `st.u8` to `.s64` and `.f64` write the register's low bytes, the least significant first, at the address and offset. "The address must be naturally aligned to a multiple of the access size" (6.4.1), so in the model a misaligned store can't be run.
- `mov.u64` of `__frame`: "mov places the non-generic address of the variable (i.e., the address of the variable in its state space) into the destination register", and the generic one is made "using the cvta instruction" (9.7.10.3). Nothing is assumed of how the two numbers go together.
- `.local` variables "are allocated on the stack" (5.1.5). That is all that the ISA says. The model adds that a call's frame is inside of the thread's stack and overlaps no frame of a call that is still under way.
- The generic address of a frame is a multiple of 16. rattle-ptx writes `.align 16`, and the ISA promises that only for the address in the `.local` space.
- Every call finds such a place. For one that doesn't, the model has no step, and the theorem says nothing from there on.
- When the first proved function is called, MIR has no block on the stack outside of the frames of the calls under way. The `.entry` has none. Between proved functions this is proved.

What has to be read grew from 1,718 lines to 1,805.

**Where ptxas puts frames.** An earlier trial had a callee's frame below its caller's, as on x86. That is false for ptxas 12.9. In `golden/pixel.ptx`, for sm_89, `pixel`'s frame is at 0x40 to 0x80 of the entry's stack, and `shifted` and `sample`, which it calls, both have theirs from 0x80 on: above it. Without
recursion, every frame that was looked at has a fixed place in the entry's, and wherever two of a caller and its callee could be compared, the callee's was above, for sm_89 and sm_75 alike. ptxas lowers the stack's pointer and rounds it to a multiple of 16 at a call only in functions that call themselves, and in what those call. So
the model says only that frames don't overlap. This is from reading machine code, not from a run, and a driver has its own compiler. To see it: `ptxas -arch=sm_89 golden/pixel.ptx -o p.cubin`, `nvdisasm -c p.cubin`, and look for `IADD3 ..., R1, 0x...` in those functions.

**The proof.** What a function has done to memory since it began, and that its callers' blocks and its own stay as they are through calls, `if`s and returns, is upstream's `Proofs/Frame.antt` and `Moves.antt`, changed for frames that may be anywhere (`src/Room.antt`). MIR stores all of a value at once, and the code one number after another.
`src/Storing.antt` proves that the bytes are the same in the end, by an induction over a struct's fields. Where MIR has a NaN with no bits, it stores any, and the proof picks those that the code stored. Two conditions turned up on the way. Every byte of memory has to be below 256, or a byte of padding could spill into such a NaN, and upstream
has that. And MIR may store a number for a struct's variant. The checker now tests that it doesn't (`has_no_tags`). rattle-ptx already keeps such types out of registers.

**The model isn't empty.** A call without room has no step in the model, so a mistake in that rule could leave the theorem with nothing to say. In `src/Example.antt` both functions now have a frame and store in it, the call finds room, with the callee's frame right above its caller's, and both sides give 164. Afterwards both frames still hold what was stored there.

**The model against the simulator.** They agree on 400 random programs, from 300, which now have frames, stores to them and to other memory, and calls in those. `tools/ptxsim.py` puts a frame below its caller's. In this test it also goes above it, below or above all others, far away, or to an end of the stack. Now and then it goes where the model has no
room, and then both have to stop: over its caller's or an outer caller's, past an end of the stack, or at 8 modulo 16. `Samples.antt` proves that its test for room says the same as the model's rule. All 98 broken models are found out, seventeen of them new: a store with its bytes reversed, of twice its size or half, without its offset, from the next
register, misaligned, or that counts as a load; an address of the frame that is generic at once or never; a callee's frame over its caller's or an outer caller's, outside of the stack at either end, at a multiple of 8, or too small; one that isn't given back; and a caller that goes on with its callee's. In `ptxsim.py` an address in the `.local` space is
now another number than the generic one, as it already was for `.global`, so code that mixes the two up goes wrong.

**Broken on purpose,** as in E41, with one kind more. For each store: left out, twice, moved by 8, from other registers, and after the next one. For each load in a function with a frame or a store: left out, and moved by 8. For each frame: too small, missing, its address never taken or never made generic, its register overwritten, and a block at a place
that isn't aligned, doesn't fit, or belongs to another one. The checker has to refuse all of those, whatever the simulator says.

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `kept` | 1,148 | 142 | 250 | 1,391 | 7 |
| `nested` | 2,255 | 148 | 400 | 1,840 | 11 |

Of `kept`, the other changes are to `turned` only, and of `nested` to `nested` itself. `Alike.antt` has a new rule for changed MIR: a block of memory for a value of another type is at the same place, and if it is too small for what is stored there, MIR is undefined. So the checker is right to accept that. The list of changed MIR is now checked in parts,
since it had become too long for AnTT's limit of steps, and a count that AnTT can't give is now a failure. Before, it would have been shown as 0.

**What it costs.** AnTT's time for a function that makes a struct in memory and calls another function with it, so many times in a row, from a cache with the theorem and with about 0.5 s for starting. The machine was busy with other tests:

| structs in a row | 1 | 16 | 64 | 128 | 256 |
|---|---|---|---|---|---|
| instructions | 29 | 314 | 1,226 | 2,442 | 4,874 |
| time | 0.57 s | 0.68 s | 1.25 s | 2.62 s | 7.25 s |

That grows faster than the length. It did before, too: the same calls with the struct in registers take 4.2 s for 3,848 instructions, now and with the checker of E43. The largest function of the pixel kernel that the checker was tried on has 319 instructions.

**What is tested, but not proved:** `golden/kernels` has two new kernels, `frames_apart` and `frames_in_recursion`. Each function in them notes where the memory of the calls under way is. It checks that its own overlaps none of that, is at a multiple of 16, and still holds its numbers after the calls that it makes. ptxas gives the first one fixed places, and in the
second it moves the stack's pointer. In the simulator, with frames below their caller's or above, both give the CPU's bytes. With a frame over that of a caller, or at 8 modulo 16, both differ or trap.

**Left out:** loads of whole structs, a function with no result, enums, `switch`, loops, a store through a pointer that may lead out of the function's frame, for which rattle-ptx writes `isspacep.local`, and the store of a constant: the checker takes a store only of what is in registers when the statement begins.

**For a run on a GPU.** `frames_apart` and `frames_in_recursion` in `golden/kernels`, and `kept` and `nested` in `golden/proved`, haven't run on one yet. With the seven of E41 to E43 that makes eleven, of 81 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E45. Proofs with loads of whole structs (M8, step 3a, the second part)

**75 of the pixel kernel's 88 functions have a proof now, from 69,** and twenty-six small kernels, from twenty-five. New are `sine`, `split`, `cosine`, `signed_sine`, `sin_cos` and `on_sphere`, and `copied` of `kernels/frames`. So the whole of `sin_cos` is proved, for every angle and with its tables and its 128-bit arithmetic. AnTT accepts them,
with no axioms, and nobody wrote anything for one by hand. `Statement.antt`, `Abi.antt`, `golden/pixel.ptx` and the model of PTX are as they were, so nothing is newly trusted.

**The load.** MIR loads all of a struct at once, and the code loads each of its numbers into a register of its own. `src/Loading.antt` proves that each register gets what MIR makes of those bytes, by an induction over the struct's fields. It mirrors the one for stores. What both need, that a struct's bytes are those of its fields at their
offsets, is now in `src/Structs.antt`. A part that has no register, such as a field with no size, isn't loaded, and then nothing is said of it. The checker takes structs, not arrays, `u128`s or enums, and any with fields that rattle-ptx keeps in registers.

**Broken on purpose,** as in E44. Loads are now broken by name in every function, with or without a frame, and there is one kind more: two loads beside each other, each into the other's register.

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `copied` | 1,367 | 53 | 340 | 2,118 | 18 |
| `split_further` | 580 | 37 | 112 | 698 | 4 |
| `sine` | 284 | 72 | 41 | 302 | 1 |

`split_further` is one of E44 that wasn't broken there. For `sine`, all kinds of changes to `sine` itself were tried once: 4,609 changed instructions and 2,026 changed bytes of MIR were refused, as they had to be, and 435 and 2 more made no difference. That takes four minutes, so `scripts/check.sh` breaks only its frame, stores and loads, and all of `mark`.

**A mistake in the test of E44.** It took a frame that is 8 bytes smaller than rattle-ptx makes it for too small. But rattle-ptx rounds the size up, and `copied` uses 24 bytes of 32, so the checker was right to accept that. The test now takes sizes below what the stores need.

**For a run on a GPU.** `copied` in `golden/proved` hasn't run on one yet. With the eleven of E44 that makes twelve, of 82 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E46. A function with no result (M8, step 3a, the third part)

**76 of the pixel kernel's 88 functions have a proof now, from 75,** and twenty-seven small kernels, from twenty-six. New are `Iter`'s `drop`, and `ignored` of `kernels/frames`, which calls such a function with a struct in memory, and again in an `if`. AnTT accepts them, with no axioms, and nobody wrote anything for one by hand.
`Statement.antt`, `Abi.antt` and `golden/pixel.ptx` are as they were.

**What changed.** rattle-ptx writes `.func NAME(...)` for a function whose MIR result is `()`, and `call NAME, (...);` for a call of it. In the model a function's result is now optional, and a call says whether it takes an answer. What has to be read about it, 26 lines:

- A call has to take an answer exactly if the function gives one. ptxas asks for the same.
- If the function gives none, what it returns has to be the value `()` of the type `()`. The theorem for a caller then has MIR's `()` as the result of the call.

The checker takes `return` of a local of the type `()`, or of its constant. MIR has no value for a constant of that type with a number other than 0. At first the checker took those too. The theorem was right about them, but it said nothing, so the checker now refuses them.

**The model against the simulator.** They agree on 400 random programs, in which one function in five gives nothing, and some calls take an answer that there isn't, or leave one. `tools/ptxsim.py` now stops at such a call, as ptxas refuses the file. All 100 broken models are found out, two of them new: a call that may take an answer that there isn't, and one with an answer of another kind.
At first an older one was missed, a carry that comes one too early. The broken models ran on the first 100 programs, and the rare sum that shows it had moved to a later one. They now also run on later programs, until each kind of result is there three times, if the 400 have it that often. That makes 162.

**Broken on purpose,** with one change more: each call without its answer, or with one that there isn't.

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `ignored` | 1,370 | 91 | 740 | 2,012 | 22 |

`drop` isn't broken like that: it loads a parameter that nothing uses, and returns, so few changes to it could be seen. `tests/refinement/survey.py` checks its proof.

**For a run on a GPU.** `ignored` in `golden/proved` hasn't run on one yet. That makes thirteen, of 83 tests. No other PTX in `golden/` has changed.

**What the other twelve functions need.** Enums: `chord` and `hit_block`, and with `switch` also `hit_ball` and `hit`. `Iter::next` has an enum too, and a `trap` for a pointer that doesn't lead to the stack. Loops: `shifted`, `first_hit` and `pixel`. Recursion: `radiance`. `sunlight`, `sample` and `pixel_kernel` call one of those.

Rerun: `scripts/check.sh --full`

## E47. The twelfth run on a GPU: all 83 tests pass, with branches, 128-bit arithmetic and frames

`scripts/gpu_test.sh` at commit `7fb1986`, on the machine of E16. The project's owner ran it. All 83 tests passed: the 70 of E40, and the thirteen that E41 to E46 added. No other PTX in `golden/` has changed since E40. From the report:

```
rattle-gpu, GPU tests
date    2026-12-23T01:06Z
commit  7fb1986
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  frames_apart                 PASS  0.000 s
  frames_in_recursion          PASS  0.000 s
  wide_edges                   PASS  0.000 s
  wide_shift_edges             PASS  0.000 s
  added, proved                PASS  0.000 s
  copied, proved               PASS  0.000 s
  graded, proved               PASS  0.000 s
  ignored, proved              PASS  0.000 s
  kept, proved                 PASS  0.000 s
  limited, proved              PASS  0.000 s
  nested, proved               PASS  0.000 s
  shifted, proved              PASS  0.000 s
  sorted, proved               PASS  0.000 s
  ray tracer 64x48             PASS  2.733 s
  ray tracer 320x240           PASS  15.240 s
  ray tracer 64x48, managed    PASS  2.521 s

ALL 83 PASS
```

- **No frame overlapped that of a call still under way, and each was at a multiple of 16** (CLAIMS.md, C30), in the nested calls of `frames_apart` and in those of `frames_in_recursion`, up to four calls of a function by itself. The kernels count each number of a frame that isn't as its call wrote it, and each frame that is misplaced, and the counts were 0, as on the CPU. They don't say whether a frame is above or below its caller's.
- **128-bit sums, products and shifts gave the CPU's bytes** on the edge values of `wide_edges` and `wide_shift_edges` (C29).
- **All twenty-seven kernels whose PTX is proved** have now run, each for one context and 1,024 indices.
- **What it doesn't show.** It is a test on one GPU, of each kernel as a whole. So C29 and C30 are still assumed for all other inputs, functions and GPUs. That a call finds room on the stack was so in these runs, with 16,384 bytes for each thread, and nothing more is known of it.

HMM and other GPUs are still open.

Rerun, on a machine with an NVIDIA GPU: `scripts/gpu_test.sh`

## E48. Proofs with loops (M8, step 3b, the first part)

**Thirty-one small kernels have a proof now, from twenty-seven.** New are the four of `kernels/loops`: `divisor`, `halved`, `rounds` and `stored`. They have loops in loops, ways out of two at once, to the next round and by a `return`, and a struct in memory around a loop, which each round reads and writes.
AnTT accepts them, with no axioms, and nobody wrote anything for one by hand. rattle-ptx is as it was, and so are the model of PTX, `Statement.antt`, `Abi.antt` and `golden/pixel.ptx`, so nothing is newly trusted. It is still 76 of the pixel kernel's 88 functions, since each loop there has a call in it.

**The rule.** A loop begins at a label, and the checker takes its body once, from there. Each end of the body, and each exit to the loop, has to lead back to that label. An exit further out goes on after the `block` that it leaves. Nothing has to be found out about the loop by hand: a local of MIR has the same registers all the time, so what holds at the
label is only that these have the locals' values, and that the frame is as it was.

**The proof.** Upstream's `Simulation` lets a proof stop at a loop's head, if both sides have moved since it last stopped. MIR takes a silent step before each new round, and the code goes past the label. What comes after the round is written down as data (`rounds` in `src/Joins.antt`, `AtHead` in `src/Sound.antt`), as it is for a call. So the theorem also holds for a loop that never ends: then neither side
does. It says nothing of whether one ends. Rattle's proof of the kernel can.

**Broken on purpose,** with two kinds of changes more: a jump back that is left out, and one that goes back to one instruction later.

| Proof | Changed instructions refused | of these, with a branch or a jump back by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `divisor` | 185 | 6 | 42 | 305 | 1 |
| `halved` | 287 | 6 | 40 | 389 | 1 |
| `rounds` | 1,417 | 32 | 315 | 1,408 | 2 |
| `stored` | 1,244 | 14 | 231 | 1,338 | 3 |

**Left out:** a loop with a call. rattle-ptx adds a zero to each integer that such a loop assigns, made from the thread's number (E27), and the model has neither `%tid.x` nor `mad.lo.u32`.

**For a run on a GPU.** `divisor`, `halved`, `rounds` and `stored` in `golden/proved` haven't run on one yet. That makes 87 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E49. Proofs with calls in loops (M8, step 3b, the second part)

**Thirty-two small kernels have a proof now, from thirty-one.** New is `called` of `kernels/loops`: a loop in a loop, with calls in both, of a function that has a loop and a frame of its own, and a `return` from inside. AnTT accepts it, with no axioms, and nobody wrote anything for it by hand.
`Statement.antt`, `Abi.antt` and `golden/pixel.ptx` are as they were. It is still 76 of the pixel kernel's 88 functions. Those with a loop need more: `shifted` has arrays in its frame, and `first_hit` and `pixel` have enums.

**The zero.** In a loop with a call, rattle-ptx adds a zero to each integer that the loop assigns, so that ptxas doesn't let threads share it (E27). It makes the zero from the thread's number n, as the lowest bit of n * n + n, which ptxas doesn't see through. The proof does: n * n + n is even, for each n.
So the two registers that keep the zero, one of 32 bits and one of 64, are 0 for the whole call. An addition of one of them to a register, back into that register, changes nothing, and the checker goes past it. Any other use of `%tid.x` or `mad.lo.u32` is refused.

**New in the model of PTX,** from the PTX ISA 9.5 (CLAIMS.md, C31): `mov.u32` from `%tid.x`, and `mad.lo.u32`. The model takes any number for `%tid.x`, and another at each read, so nothing is assumed of it but that it is a number. What has to be read grew from 1,831 lines to 1,859.

**The model against the simulator.** They agree on 400 random programs, in which `%tid.x` has a random number each time. All 105 broken models are found out, five of them new: `mad.lo.u32` with one factor twice, without its addend, or with the high half of its sum, a thread's number that is always 0, and one that goes to another register. In the first full run an older one was missed: an `addc` that reads its second source too early. It shows only where the sum's low half goes to that register, and by chance no program had that. The test now makes that case, and the one with the first source, on purpose, and fails without them.

**Broken on purpose,** with changes to the zero too: without its mask, with a mask of two bits, without the product, with the steps in another order, and with another register added in its place. The simulator runs one thread, whose number is 0, so it can't tell most of these from the right code. The checker refuses each. The regular check breaks only `shorter`, the function that `called` calls, in every way, and in `called` the zero, stores and loads. All of `called` was broken once: 3,089 changed instructions, each refused as it had to be.

| Proof | Changed instructions refused | of these, with a branch, a jump back or the zero by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `called` | 503 | 16 | 108 | 687 | 3 |

**For a run on a GPU.** `called` in `golden/proved` hasn't run on one yet, nor have the four of E48. That makes 88 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E50. Proofs with enums and `switch` (M8, step 3a, the last part)

**80 of the pixel kernel's 88 functions have a proof now, from 76, and thirty-five small kernels, from thirty-two.** New are `chord`, `hit_block`, `hit_ball` and `hit`, which make an `Option` in the frame, give it back, take one, and ask which variant it is, and the three of `kernels/enums`. AnTT accepts them, with no axioms, and nobody wrote anything for one by hand. `golden/pixel.ptx` and `Statement.antt` are as they were.

**How enums are in the PTX.** rattle-ptx keeps none in registers. Each has a place in the function's frame, and crosses a call as the bytes that it has there: numbers without a sign, one after another, each as large as the enum's alignment. MIR has an enum as a value like any other.

**The proof.**

- **A local in the frame.** For each, a proof keeps that the bytes at its place are some that MIR would store for its value. A byte that MIR never wrote, as behind a smaller variant, can be anything. These places overlap no other and no block that is open, so MIR has nothing there, and the code may write and read them at any time.
- **Making one** stores the fields of a variant and then its tag, if it has one. `variant_encodes` and `tag_encodes` in `src/Storing.antt` show that these are the enum's bytes.
- **Copies** go number by number, through a register each: from a `.param` variable to the frame, from there into a block, and from the frame to a `.param` variable. `src/Copies.antt` has one lemma for the first two, and `src/Pieces.antt` what the numbers have to do with the bytes.
- **Which variant** it is, the code finds by comparing the tag with the number of each variant that has one. `src/Variants.antt` shows that this gives what MIR reads.
- **A `switch`** compares with one key after another and jumps to the arm's body. What follows is checked once, as after an `if`. Where MIR has `unreachable`, as after the last variant, the checker wants a `trap`. MIR is undefined there, so the theorem would hold for any code, and would say nothing.

**New in the trusted files.** The text of `Abi.antt` for enums, and three instructions from the PTX ISA 9.5: `selp.b32` of 1 and a register, `setp.eq.b32` of a register and a constant, and `@%p bra` (CLAIMS.md, C32). What has to be read grew from 1,860 lines to 1,937.

**The model against the simulator.** They agree on 400 random programs, which now have jumps with either guard, and comparisons of bits where all are equal, where one differs, and where one of the upper half does. All 113 broken models are found out, eight of them new: a choice of 1 that is upside down or gives 2, a comparison of bits that is upside down, looks at half of them, or takes a larger number for equal, and a guard that is upside down, reads another predicate, or may have two labels to go to.

**Broken on purpose,** with changes to a tag, a question for a variant, a `switch` and a copy too: another variant's number or key, one left out, an arm that is reached from another key, a jump to the next arm, and a copy that stores before it loads.

| Proof | Changed instructions refused | of these, with an enum or a `switch` by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|
| `asked` | 1,629 | 66 | 348 | 2,086 | 8 |
| `enclosed` | 2,547 | 54 | 496 | 2,265 | 21 |
| `picked` | 901 | 23 | 174 | 1,129 | 8 |

These found one rule that was too generous. The checker took any code where MIR has `unreachable`, so a function whose last `return` was changed into that still had a theorem, which said nothing. It now wants the `trap`.

In the pixel kernel, `chord` (608 changed instructions and 1,793 bytes of MIR refused) and `hit` (2,420 and 373) are broken too, by themselves and not with what they call. 3 changed bytes are accepted, as they should be: they ask for a field of the other variant at the same place, where MIR is undefined, or change nothing.

**Left out:** an enum with more than two variants that have a number, since `selp.b32` is in the model only for 0 and 1; an enum in a struct that crosses a call; one that is loaded from memory as a whole, or moved from one local to another; and one with a `maybe_nan` in it, whose NaN has no bits yet when the code writes it. None of the four functions has one.

**For a run on a GPU.** `asked`, `enclosed` and `picked` in `golden/proved` haven't run on one yet, nor have the five of E48 and E49. That makes 91 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E51. `dice::shifted`: whole arrays, and the check for the stack (M8, step 3b, the third part)

**82 of the pixel kernel's 88 functions have a proof now, from 80, and thirty-seven small kernels, from thirty-five.** New are `dice::shifted`, which shifts the dice of one throw by a pixel's noise, `Iter::next`, and the two of `kernels/arrays`. AnTT accepts them, with no axioms, and nobody wrote anything for one by hand. `golden/pixel.ptx`, `Statement.antt` and `Abi.antt` are as they were.

**Arrays.** rattle-ptx keeps a local that is an array in the function's frame, as it does an enum. Four things are new, each one step in MIR and several in the code: an array with one value in every element, a load of a whole one, a store of one, and one as a function's result.

- Upstream lays out an array as it does a struct whose fields all have one type. So the lemmas about structs and enums now hold for all three (`is_struct`, `is_variant` and `is_enum` in `src/Structs.antt`), and most of the proof didn't change.
- The code computes each number and stores it before it goes on to the next. `turns_so` in `src/Copies.antt` shows that this leaves the same bytes as storing all at once, if what is still to be read is elsewhere. A load from MIR's memory is, since MIR has nothing where the locals are kept.
- An array crosses a call as a struct does, each element where it is in memory. `Abi.antt` said so already.
- An element of a slice is found as one of an array is (`at_further` in `src/Meaning.antt`). MIR's number of steps has no bound there, and the address is taken modulo 2⁶⁴ on both sides.

**The check for the stack.** Before a store through a pointer that may lead anywhere, the code has `isspacep.local` and `@!%p trap`. MIR has no such step, and would store. So the two aren't the same where the check fails. As decided, the model has no step there, and **the theorem says nothing of what happens after a check that fails**. It is one line in `GoesOn` (`src/Machine.antt`), next to the one about a call that finds no room. The model doesn't say which addresses pass. The checker takes the two lines only right before a store, and only for the address that is stored to. What has to be read grew from 1,937 lines to 1,954.

For `dice::shifted` and the two kernels every such store is to the frame of a call that is under way, so on a GPU none of them can trap there. But that is an argument, not a proof.

**The model against the simulator.** They agree on 400 random programs, which now have such checks too: 120 that pass and 9 that don't. All 116 broken models are found out, three of them new: a check that goes on where it fails, one that looks at another register, and one that leaves 0 in its predicate.

**Broken on purpose,** with a check of another register, one that is there twice, that comes after its store or at the function's start, and one with a second trap:

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with a check by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|---|
| `filled` | 4,861 | 177 | 8 | 844 | 2,176 | 35 |
| `drawn` | 1,603 | 108 | 0 | 302 | 1,103 | 4 |
| `next` | 175 | 36 | 8 | 40 | 561 | 6 |
| `dice_shifted` | 2,416 | 886 | 8 | 254 | 1,432 | 14 |

Of `dice_shifted` only its own function is broken, and not the ones that it calls. It has more than 300 instructions, so of the changes to one instruction or register only 1,500 are tried, picked by chance. Those by name, and those of MIR, are all tried.

**Left out:** an array in the frame that a function gets as a parameter, or as a call's answer, which `pixel` needs, since it calls `shifted`; one that becomes a slice; one of anything but scalars; and the store of a constant.

**For a run on a GPU.** `filled` and `drawn` in `golden/proved` haven't run on one yet, nor have the eight of E48 to E50. That makes 93 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E52. The thirteenth run on a GPU: all 93 tests pass, with loops, enums and arrays

`scripts/gpu_test.sh` at commit `9212708`, on the machine of E16. The project's owner ran it. All 93 tests passed: the 83 of E47, and the ten that E48 to E51 added. No other PTX in `golden/` has changed since E47. From the report:

```
rattle-gpu, GPU tests
date    2026-12-23T06:47Z
commit  9212708
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  asked, proved                PASS  0.000 s
  called, proved               PASS  0.000 s
  divisor, proved              PASS  0.000 s
  drawn, proved                PASS  0.000 s
  enclosed, proved             PASS  0.000 s
  filled, proved               PASS  0.000 s
  halved, proved               PASS  0.000 s
  picked, proved               PASS  0.000 s
  rounds, proved               PASS  0.000 s
  stored, proved               PASS  0.000 s
  ray tracer 64x48             PASS  2.287 s
  ray tracer 320x240           PASS  13.757 s
  ray tracer 64x48, managed    PASS  2.260 s

ALL 93 PASS
```

- **All 37 small kernels with a proof have now run on a GPU,** each for 1,024 indices and one context. Every byte equals the CPU's.
- `called` and `filled` have a loop with a call, and so the zero made from `%tid.x` (C31). `asked`, `enclosed` and `picked` have an enum and a `switch` (C32).
- `filled` has a check for the stack (C33). It would have trapped if the check had said no, so it said yes each time.
- These are runs of whole kernels. They don't show what a single instruction does for other inputs, nor on other GPUs.

Rerun: `scripts/gpu_test.sh`, on a machine with an NVIDIA GPU

## E53. Proofs with recursion (M8, step 3b, the fourth part)

**Forty small kernels have a proof now, from thirty-seven.** New are the three of `kernels/recursion`. AnTT accepts them, with no axioms, and nobody wrote anything for one by hand. **Nothing had to change for them:** `refinement/src`, rattle-ptx and `golden/pixel.ptx` are as they were, so nothing is newly trusted.
It is still 82 of the pixel kernel's 88 functions, since `radiance`, the only recursive one there, also loads an enum from memory.

- **`folded`** leads to a function that calls itself in both arms of an `if`, as `radiance` does, and in one of them again with the first call's result. It has no frame.
- **`layered`** has one with a struct in its frame. Each call reads its caller's, and its own again when the call inside comes back.
- **`traded`** has two that call each other. One has a frame, and the other returns early.

None goes deeper than eight calls. That is so by reading the kernels, and no contract or proof says it.

**Why it works.** Each function is proved by itself, with what upstream asks of its callees, and `functions_compose` joins them. A callee may be the function itself.

**What the stack has to do with it.** Three things are not in the theorem (CLAIMS.md, C30):

- It gives no limit for the depth, and doesn't say that a recursion ends.
- A call whose frame finds no room has no step in the model, and the theorem says nothing from there on.
- The model counts only the frame that the PTX declares. ptxas 12.9 adds to it. For sm_89 that makes 48 bytes of the 0 of `folded`'s function, 72 of the 16 of `layered`'s, 72 of 16 and 32 of 0 for the two of `traded`, and 536 of the 192 of `radiance`. If only that part overflows, the theorem says that the code goes on, and a GPU may not. That the launch sets a large enough stack was assumed before, too, but without recursion there is a limit to what a kernel can need.

**Broken on purpose,** in every function that each leads to. Among the changed instructions are calls of another function in place of the function itself, and a number of rounds that comes from another argument, so that the code calls itself on and on.

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with a branch by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|---|
| `folded` | 278 | 6 | 8 | 44 | 1,325 | 4 |
| `layered` | 674 | 58 | 4 | 140 | 1,732 | 8 |
| `traded` | 585 | 56 | 12 | 108 | 1,917 | 9 |

The simulator gives the CPU's bytes for each, for 1,024 indices.

**For a run on a GPU.** `folded`, `layered` and `traded` in `golden/proved` haven't run on one yet. That makes 96 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E54. Proofs with loads and moves of whole values in the frame (M8, step 3b, the fifth part)

**Forty-two small kernels have a proof now, from forty.** New are `loaded` and `moved` of `kernels/enums`. AnTT accepts them, with no axioms, and nobody wrote anything for one by hand. rattle-ptx is as it was, and so are the model of PTX, `Statement.antt`, `Abi.antt` and `golden/pixel.ptx`, so nothing is newly trusted. It is still 82 of the pixel kernel's 88 functions.

- **`loaded`** loads two enums and a struct from memory, each at once. The struct has nine numbers, too many for registers, so it is kept in the frame, too. In the pixel kernel `sample` loads one like that, and `first_hit` and `radiance` load enums and structs with one inside.
- **`moved`** moves an enum from one local to another and back, in a loop with calls. `first_hit` keeps the nearest hit so far in this way.

**The rules.** Both are one step in MIR and a copy in the code: numbers as large as the value's alignment, one after another. The checker asks that they come from where the value is, go to the local's place, and are all of it. It takes a move only between two different locals.

**The proof.** What is in the frame afterwards has to be bytes that MIR would store for the value (`IsKept` in `src/Sound.antt`). For a move they are the ones that were there before. For a load it is upstream's `copies_lose` that says so: bytes that are read as a value and stored again only lose something, as a pointer's block. `src/Kept.antt` has what follows for the frame, for any type that has a layout.
Both use one lemma about the copy (`copies_home`). The load covers arrays as well, so the rule that E51 had for those, with its proof, is gone. `filled`, `drawn` and `shifted` pass with the new one.

**Broken on purpose.** Only `again`, which `loaded` calls, and `moved` itself are broken, since `asked` and `enclosed` have most of the others. Each has almost 5,000 changes to one instruction or register, of which 1,500 are tried, picked by chance. Those by name, and those of MIR, are all tried.

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with an enum, a copy or a `switch` by name | with a branch, a jump back or the zero by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|---|---|
| `loaded` | 1,885 | 442 | 46 | 0 | 103 | 1,939 | 23 |
| `moved` | 1,757 | 299 | 74 | 20 | 136 | 1,195 | 2 |

Ten of the bytes that leave the code right had to be looked at by hand, since they are in a `switch` or a loop: casts that keep all bits, and sums and a product that may wrap, where none does.

The simulator gives the CPU's bytes for both, for 1,024 indices.

**Left out:** an enum or a struct that is made from others in the frame, which `first_hit` needs, an array as a parameter or a call's answer, and an array that becomes a slice.

**For a run on a GPU.** `loaded` and `moved` in `golden/proved` haven't run on one yet, nor have the three of E53. That makes 98 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E55. `first_hit`, `sunlight` and `radiance`: values made of others in the frame (M8, step 3b, the sixth part)

**85 of the pixel kernel's 88 functions have a proof now, from 82, and forty-three small kernels, from forty-two.** New are `first_hit`, which finds the nearest thing that a ray meets, `sunlight`, which calls it, `radiance`, which calls both and itself, and `joined` of `kernels/enums`. AnTT accepts them, each with all that it calls, with no axioms, and nobody wrote anything for one by hand.
rattle-ptx is as it was, and so are the model of PTX, `Statement.antt`, `Abi.antt` and `golden/pixel.ptx`, so nothing is newly trusted.

**The rule.** `first_hit` makes a pair of two `Option`s that are in the frame, a pair of a thing from the frame and a hit from registers, and `Some` of that. MIR does each at once. The code goes from part to part: it copies one that is in the frame, stores the numbers of one that is in registers, and then stores the number for the variant, if there is one.

**The proof.** What is in the frame afterwards has to be bytes that MIR would store for the whole value. Each part's place has such bytes for the part. That isn't enough by itself, since MIR picks the bits of all NaNs in a value with one number, and the parts come with NaNs of their own. So `src/Joined.antt` shows that MIR would read all of the bytes as the whole value, tag or niche included, and then `copies_lose` says that they are bytes that it would store (`src/Kept.antt`, E54).
Its lemmas are adapted from upstream's `Proofs/Layout.antt`, which has them for one number for all NaNs.

**`radiance` needed nothing of its own.** It loads a thing out of an `Option` in memory, which E54 covers, and calls itself, as in E53. Its proof has 75 functions, and AnTT checks it in 4 s. It isn't broken on purpose yet. For what it takes of the stack see CLAIMS.md, C30.

**Broken on purpose,** each function by itself. `first_hit` runs on small scenes of up to three things, picked by chance. Of `joined` and `first_hit`, 1,500 of the changes to one instruction or register are tried, picked by chance out of 13,807 and 24,890. Those by name, and those of MIR, are all tried. Those of a frame, a store or a load are tried in every function, so `sunlight` has those of `first_hit`, too.

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with an enum, a copy or a `switch` by name | with a branch, a jump back or the zero by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|---|---|
| `joined` | 2,053 | 565 | 151 | 20 | 183 | 2,865 | 18 |
| `first_hit` | 3,397 | 1,745 | 291 | 16 | 155 | 1,793 | 19 |
| `sunlight` | 2,345 | 1,822 | 30 | 10 | 623 | 734 | 1 |

26 of the bytes that leave the code right had to be looked at by hand. Most are of the kinds of E51 and E54. New are a block that becomes a loop whose body always leaves it, and a block of memory that is too small for what is stored there next, where MIR is undefined. Four more changes are refused though the code would be right for them: a block of memory for something larger.

These broken versions take AnTT up to 7 GB, so `tests/refinement/run.py` now checks only one such proof at a time.

**Left out:** an enum that is taken out of another local in the frame and kept there, an array as a parameter or a call's answer, and an array that becomes a slice. The last two are all that the pixel kernel still needs: `sample` makes a slice of an array, `pixel` gets one from `shifted`, and `pixel_kernel` calls `pixel`.

**For a run on a GPU.** `joined` in `golden/proved` hasn't run on one yet, nor have the five of E53 and E54. That makes 99 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E56. The fourteenth run on a GPU: all 99 tests pass, with recursion and values made of others

`scripts/gpu_test.sh` at commit `e4c703d`, on the machine of E16. The project's owner ran it. All 99 tests passed: the 93 of E52, and the six that E53 to E55 added. No other PTX in `golden/` has changed since E52. From the report:

```
rattle-gpu, GPU tests
date    2026-12-23T18:43Z
commit  e4c703d
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  folded, proved               PASS  0.000 s
  joined, proved               PASS  0.000 s
  layered, proved              PASS  0.000 s
  loaded, proved               PASS  0.000 s
  moved, proved                PASS  0.000 s
  traded, proved               PASS  0.000 s
  ray tracer 64x48             PASS  2.576 s
  ray tracer 320x240           PASS  15.541 s
  ray tracer 64x48, managed    PASS  2.399 s

ALL 99 PASS
```

- **All 43 small kernels with a proof have now run on a GPU,** each for 1,024 indices and one context. Every byte equals the CPU's.
- `folded`, `layered` and `traded` have recursion of up to eight calls (C30). The stack of 16,384 bytes for each thread was enough for it. That says nothing of deeper ones.
- The ray tracer has the same PTX as in E52, and took 2.6 s and 15.5 s, where it was 2.3 s and 13.8 s. Each time is one run on a desktop, so this is no measurement of its speed.
- These are runs of whole kernels. They don't show what a single instruction does for other inputs, nor on other GPUs.

Rerun: `scripts/gpu_test.sh`, on a machine with an NVIDIA GPU

## E57. `sample`: an array's length from its type (M8, step 3b, the seventh part)

**86 of the pixel kernel's 88 functions have a proof now, from 85, and forty-four small kernels, from forty-three.** New are `sample`, which follows one path of light for a pixel, and `sliced` of `kernels/arrays`. AnTT accepts them, each with all that it calls, with no axioms, and nobody wrote anything for one by hand. `sample` has 77 functions, and AnTT checks its proof in 3 s.
rattle-ptx is as it was, and so are the model of PTX, `Statement.antt`, `Abi.antt` and `golden/pixel.ptx`, so nothing is newly trusted.

**The rule.** An array that is passed as a slice becomes its address and its length. MIR takes the length from the array's type (`const_value`), and the code has it as a constant. The checker finds the number among the function's generic arguments, as MIR does.

**`radiance` is broken on purpose now, too,** which E55 left out.

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with an enum, a copy or a `switch` by name | with a branch, a jump back or the zero by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|---|---|
| `radiance` | 1,416 | 375 | 72 | 12 | 543 | 3,290 | 10 |
| `sample` | 1,716 | 166 | 24 | 0 | 582 | 2,705 | 4 |
| `sliced` | 3,815 | 151 | 12 | 32 | 1,301 | 2,364 | 30 |

Of `radiance` and `sample` 1,500 of the changes to one instruction or register are tried in each function that is broken, picked by chance. Of the functions that they call only `index` of a slice is broken with them, in `sample`. Their tables are changed only in `mark` and `word`, which have the same two.

**What isn't broken in full.** 29 of the 86 proved functions of the pixel kernel are in no proof whose regular test changes their instructions one by one, or their MIR:

- Ten that only `radiance` and `sample` lead to: `trig::split`, `f64::sin_cos`, `signed_sine`, `cosine`, `small_sin`, `small_cos`, `rounded`, `on_sphere`, `mirrored`, and `mul` of two `Vec3`s; with `trig::split` only its frame, its stores and its loads are changed, and the other nine have none.
- Nineteen in older proofs, where only frames, stores and loads are changed: `trig::sine`, `nearest_mark`, `CLOSE`, `bits_of_number`, `reduce_small`, `quarter_turn`, `WHOLE`, `exact::sum`, `sum`, `mul` and `normalized` of a `Double`, `hit_ball`, `hit_block`, `aim`, `ZERO`, `Iter`'s `drop`, and `add`, `sub` and `mul` by a number of a `Vec3`. All of `sine` was broken once (E45).

They are proved like the others, since no proof rests on these tests. The tests show that the checker says no where it should, and for these functions that hasn't been tried in full.

**Two gaps in the test itself.** `tests/refinement/run.py` tried changes to one instruction or register only up to a function's first `ret`. So where a function returns early, what comes after that was never changed in this way, though changes by name were tried there. And it broke nothing in a proof whose main function calls itself. Both are fixed. The first made more changes for thirteen older proofs: `graded`, `kept`, `copied`, `ignored`, `rounds`, `asked`, `folded`, `layered`, `traded`, `reduce`, `chord`, `next` and `sunlight`. **Each new change that alters a result is refused,** so nothing was wrong, but the numbers in E41 to E55 for these are for fewer changes than they seem to be.

**For a run on a GPU.** `sliced` in `golden/proved` hasn't run on one yet. That makes 100 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E58. `pixel` and `pixel_kernel`: an array as a call's answer (M8, step 3b, the last part)

**All 88 functions of the pixel kernel have a proof now, from 86, and forty-five small kernels, from forty-four.** New are `pixel`, which takes the mean of 289 samples, `pixel_kernel`, which calls it, and `given` of `kernels/arrays`. AnTT accepts them, each with all that it calls, with no axioms, and nobody wrote anything for one by hand. So the proof of `pixel_kernel` is about all 88 functions.
rattle-ptx is as it was, and so are the model of PTX, `Statement.antt`, `Abi.antt` and `golden/pixel.ptx`, so nothing is newly trusted.

**What it says.** For every scene and every index, a call of the pixel function in the PTX goes as its MIR allows, until it returns the pixel's color. Where MIR is undefined it says nothing, and Rattle's verdict rules that out if the kernel's contract is met. It holds if

- the model of PTX is right about ptxas, the driver and the GPU;
- every call finds room on the stack, also for what ptxas adds to it (C30);
- each check whether a pointer leads to the stack says yes (C33);
- the two tables are where the proof has them, with their bytes (C27);
- the `.entry` passes the scene and the index, and stores the color, as it should.

A NaN may have other bits than the CPU's. **It is no proof about the picture yet:** the `.entry` and the launch aren't covered, and no single theorem joins this to Rattle's proof that the MIR keeps the kernel's contract.

**The rule.** `pixel` gets sixteen numbers from `dice::shifted` and keeps them in its frame. The code loads each from the `.param` variable and stores it before it goes on to the next. MIR has the array already when the call returns. The checker takes this only for a call's answer, since that is all that the pixel kernel needs, and not for a parameter.

**The proof.** What the registers get is the value's numbers, by the ABI (`received_so` in `src/Crossing.antt`). Storing them one by one leaves the same as storing them all at once (`turns_so` in `src/Copies.antt`), since a store changes nothing of a `.param` variable. What is in the frame then is bytes that MIR would store for the array (`encodes_so` in `src/Storing.antt`). `numbers_land_so` in `src/Sound.antt` puts the three together. The theorem has 1,616 declarations, from 1,606.

**An array of `f64` as a call's answer is refused.** A kernel with one was tried, NaNs among its numbers. Its PTX gives the CPU's bytes in the simulator, but it has no proof, on either side of the call: rattle-ptx copies an array's numbers as integers (`st.param.u64`), and `Abi.antt` says that an `f64` crosses as one (`st.param.f64`). Such functions had no proof before, either. The pixel kernel has none, so neither file was changed for it, and the kernel isn't in `kernels/arrays`.

**Broken on purpose:**

| Proof | Changed instructions refused | of these, with a frame, a store or a load by name | with an enum, a copy or a `switch` by name | with a branch, a jump back or the zero by name | with the same results | Changed bytes of MIR refused | that leave the code right |
|---|---|---|---|---|---|---|---|
| `given` | 3,320 | 219 | 50 | 42 | 934 | 1,592 | 22 |
| `pixel` | 1,631 | 238 | 64 | 16 | 187 | 1,690 | 17 |
| `pixel_kernel` | 175 | 0 | 0 | 0 | 37 | 126 | 0 |

- Of `given` the kernel itself and `turned`, which gives the array, are broken in full, and in the other two proofs only `pixel` and `pixel_kernel` themselves. Of `pixel`, 1,500 of the 6,185 changes to one instruction or register are tried, picked by chance. Those by name, and those of MIR, are all tried. Their tables are changed only in `mark` and `word`, which have the same two.
- **In the simulator, `pixel` doesn't call the real `sample` and `shifted` here,** since one run would take a million instructions or more. Python code stands in for them, and gives numbers made from the arguments, in the right code and in the changed one alike. For `pixel_kernel` it stands in for `pixel`. The simulator only decides which changes alter a result. The proofs that have to be refused are about the real functions, and so are the simulated pixels of E6. `pixel` gets 2 inputs, not 12.
- 30 of the bytes that leave the code right had to be looked at by hand. They are of the kinds of E51, E54, E55 and E57, or change the type of what a pointer leads to where only its address is taken. Two more changes are refused though Alike.antt finds nothing wrong with them.

**What isn't broken in full** are the 29 functions that E57 lists, now of 88.

**The test takes less time.** It checks proofs as large as these one at a time, since AnTT takes several gigabytes for them. Now only AnTT's part waits for that, and the simulator's runs beside the others. No test was left out for it. `scripts/check.sh --full` took 36 minutes on a machine with 4 cores, `pixel` included, and 42 for E57 without it.

**For a run on a GPU.** `given` and `sliced` in `golden/proved` haven't run on one yet. That makes 101 tests. No other PTX in `golden/` has changed.

Rerun: `scripts/check.sh --full`

## E59. The fifteenth run on a GPU: all 101 tests pass, with `sliced` and `given`

`scripts/gpu_test.sh` at commit `a365e31`, on the machine of E16. The project's owner ran it. All 101 tests passed: the 99 of E56, and the two that E57 and E58 added. No other PTX in `golden/` has changed since E56. From the report:

```
rattle-gpu, GPU tests
date    2026-12-23T23:35Z
commit  a365e31
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  given, proved                PASS  0.000 s
  sliced, proved               PASS  0.000 s
  ray tracer 64x48             PASS  2.709 s
  ray tracer 320x240           PASS  15.572 s
  ray tracer 64x48, managed    PASS  2.832 s

ALL 101 PASS
```

- **All 45 small kernels with a proof have now run on a GPU,** each for 1,024 indices and one context. Every byte equals the CPU's.
- **The ray tracer has the same PTX as in E56,** and all 88 functions of its pixel kernel have a proof now (E58). So this is a run of proved functions, but it is no test of the proof's assumptions in general: it is one scene at two sizes, on one GPU, and the `.entry` and the launch have no proof.
- These are runs of whole kernels. They don't show what a single instruction does for other inputs, nor on other GPUs.

Rerun: `scripts/gpu_test.sh`, on a machine with an NVIDIA GPU

## E60. `double` with one wrong instruction, and a new header for the PTX

**The header.** Every `.ptx` file began with "Unverified: no theorem covers it", from before there were proofs. The line now says that proofs cover functions, and not the whole file.
In `golden/` that comment is all that changed, one line in each of the 98 files. At commit `a4e8fdb`, `scripts/check.sh` is GREEN in CI: rattle-ptx gives these files again, byte for byte, and AnTT accepts the proofs of
all 88 functions of the pixel kernel and of the 45 small kernels with them. The GPU run of E59 was with the old comment.

**The demo.** `tools/demo.py --proof` checks the proof of `double` three times, in the same CI run:

| `.ptx` file | Proof | AnTT |
|---|---|---|
| as it is | as it is | accepted: 4 declarations, no holes, 7 s with all that it rests on |
| `add.u64` for `mul.lo.u64` | as it is | refused, since the text differs |
| `add.u64` | with the sum too | refused, since the checker doesn't say `true` |

AnTT also proves that the checker's answer in the last row is `false`. This is one case of what `tests/refinement/run.py` does for each kernel, with AnTT's own words. [WALKTHROUGH.md](WALKTHROUGH.md) quotes them.

Rerun, after `scripts/check.sh`: `python3.13 tools/demo.py --proof`

## E61. A simpler entry (M8, step 4, the first part)

The `.entry` around each kernel has no proof yet. Before it gets one, its PTX is simpler, in rattle-ptx and in all 98 files of `golden/`. The functions are as they were.

- **It stores by a generic address,** as the functions do: `st.u8 [%rd4]` in place of `cvta.to.global.u64` and `st.global.u8`. The model of PTX has `st` already. For the old code it would have needed one more assumption, of how
  the addresses of the two spaces go together.
- **It is written as the functions are:** `p0`, `$L0`, `[r]`, the registers in the same order, and only those that it uses. So `refinement/src/Text.antt` can print it with few additions. Of its instructions the model lacks two, the reads of
  `%ctaid.x` and `%ntid.x`.

| Test, on the new files | Result |
|---|---|
| ptxas 12.9, for sm_75 and sm_89, all 98 | accepted, with no warnings. The registers and stack that it reports for the pixel kernel and its functions are the same |
| The simulator, on up to 65 indices each of the 94 small kernels | the CPU's bytes |
| The same, with an index that isn't below `n` | ends after 10 instructions, and stores nothing |
| The simulator, on pixels 0 and 2285 of the ray tracer, and 64 of the filter | the CPU's bytes |
| `index_out_of_bounds` and `write_cell` | trap at 3 and at 8 of their 8 indices, as before |
| `tools/uniform.py`, on 96 files | no loop with a call has a uniform counter |

**No GPU has run it yet.** The run of E59 was with the old entry.

Rerun: `scripts/check.sh`, which also has rattle-ptx write the files again and compares them. Then `scripts/gpu_test.sh`, on a machine with an NVIDIA GPU

## E62. The model and the statement for the entry (M8, step 4, the second part)

**Nothing is proved of the entry yet.** This is what a proof needs first.

**The model** has the two reads that it lacked, `mov.u32` from `%ctaid.x` and from `%ntid.x`. The numbers of a thread are now part of what stays the same while it runs (`Globals` in `refinement/src/Machine.antt`), and so is `%tid.x`,
which could be another number each time before. The PTX ISA has them as read-only registers that are set when the thread starts. So a little more is assumed of `%tid.x` than before (C31), and a statement can say which index a thread has.

**The statement** is in `refinement/src/Thread.antt`, a draft: what one thread does from the entry's first instruction to its end. `refinement/README.md` has it in words. AnTT accepts it as a definition, which says only that it makes sense.

| Test | Result |
|---|---|
| The theorem behind the proofs, with the changed model | 1,629 declarations, no axioms and no holes |
| `Text.entry`, on terms for the entries of `golden/proved/double.ptx` and `golden/pixel.ptx` | the text of both files, character for character |
| The model against the simulator (E21) | the same on 400 random programs, 33,515 instructions, now with the numbers of a random thread for each |
| Broken versions of the model | all 118 are found, two new ones among them: a thread's block has the thread's number, and a block has as many threads as there are before it |

The random programs come from another seed, 17 in place of 15. With 15 no program had a `gt` of floats that holds any more, and the test asks for each such case.

**With AnTT from upstream's own source.** All of this ran with AnTT built from `antt/` of upstream at `3237c1496` (`cargo build --release -p antt`, 17 minutes on 4 cores), not with rattleup's build. It accepts the theorem as it was before, too: 1,616
declarations, as in E58. The proofs of the kernels need files that the Rattle compiler writes, so only CI has checked those.

Rerun: `python3.13 tests/refinement/model.py out/model`, and `scripts/check.sh` for the rest

## E63. A fresh setup without rattleup

rattleup, which `scripts/setup.sh` took the Rattle compiler and AnTT from, was gone on 2026-12-24: its two install scripts, both releases and the
account's page gave 404, from a cloud session and from a second network. `rattlelang/rattleup` is another project with the same name: two commits by another
author from 2026-12-22, for AnTT on Apple Silicon, without a Rattle compiler. So `setup.sh` now has another source for each part:

- **The compiler** is a download from `suryarajendhran/rattle-builds`, whose SHA-256 has to be
  `f33002fbf311d44a0c1d4df229dbcbed5bdb06e401a992fb12f615fdc35747e0`. rattleup's release notes gave the same one. In
  [anthropics/rattle#13](https://github.com/anthropics/rattle/issues/13), five people report it from bootstraps that they ran themselves, and nobody reports another. The archive
  of `oh-meh/rattle-unofficial-build` has the same file.
- **The library's proof results**, upstream's `checked.tar.gz`, are from the same place, with SHA-256
  `5e7eba556b6e8ea40790132df99c77328b25a58ea0beb02f2bbf1f9613d0f785`. Scripts of others that used rattleup's archive name the same one for the file in it. It has fewer reports than the
  compiler, and nobody here has made it again.
- **What a proof reads** (`toolchain/` in `~/.rattle`, which was rattleup's own) comes from upstream's Bazel rules, by `tools/make_toolchain.py`.
- **AnTT** is built from upstream's source.

On Ubuntu 24.04 with 4 processors and 15 GB of memory, with none of `~/.rattle`, `~/.antt` and `~/rattle-gpu-env`, `scripts/setup.sh` took 21 minutes, 19 of
them for AnTT. Then `scripts/check.sh` printed GREEN, with nothing in `golden/` changed.

- **This doesn't make the compiler trusted less.** The hash says that it is what upstream's bootstrap gives, by the reports of others. No bootstrap was run here.
- Upstream calls `build/checked` trusted: with it, the standard library's proofs aren't checked again.

Rerun: `scripts/setup.sh` on a machine without those three folders, then `scripts/check.sh`

## E64. The entry, proved for kernels that give one number (M8, step 4, the third part)

**A thread of a launch does what `refinement/src/Thread.antt` says, for every kernel that gives a 32- or 64-bit integer or an `f64`.** AnTT accepts the theorem, `runs_entry` in `src/Entry.antt`, with no axioms and no holes. It takes the thread from the
entry's first instruction to the kernel, by the functions' own theorem through the kernel, and from its return to the thread's end. All 45 small kernels give such a number, `double` among them. The ray tracer's kernel gives a struct, so it isn't covered.

**How.** The entry is a template, `entry_of`, whose 23 instructions are run once in the proof, for any numbers. The functions' theorem had to hold in a file with more code after them. That took few changes, since only the search for a function by its name looks at the whole
file (`calls_there` in `src/Code.antt`). `Refines` says what it said.

**The statement changed in one place** since the draft of E62: MIR has to call the kernel for a result of the kernel's own type (`IsSite`). The draft allowed any type, and for another one the array's elements would have another size than the code's.

| Test | Result |
|---|---|
| The whole theorem, from an empty cache | 1,776 declarations, no axioms and no holes, in 10 s |
| `entry_of`, for the names and widths of the 45 kernels in `golden/proved` | the text of all 45 entries, character for character |
| The same for `double`, with one of 8 mistakes in the file: another register, comparison, size, label, address, guard or store | AnTT refuses each |
| `src/EntryExample.antt`: a thread that meets all that the theorem assumes, with 30 results and with 21 | it writes 164 to its element and nothing beside it, and with 21 ends after 10 instructions |
| The example with 165 | AnTT refuses it |

**For each kernel's own file** rattle-ptx now writes an `entry_theorem` too, and `tests/refinement/run.py` checks it, and that it is lost with each of six wrong entries while the functions' theorem stays. That needs the MIR that the Rattle compiler writes, so CI checked it, at `0fd917e`:
GREEN, with an `entry_theorem` for each of the 45 kernels, and none for 6 wrong entries of each. Two earlier runs were red. The test took AnTT's notes for errors, and the proofs were right.

**What this doesn't show.** It is about one thread. That each index has exactly one, and that threads leave each other's memory alone, is about the launch (M6). It rests on what the driver has to see to, which `Starts` lists, and on the model of PTX. AnTT was built from upstream's source here, as in E62.

Rerun: `scripts/check.sh`

## E65. The sixteenth run on a GPU: all 101 tests pass, with the simpler entry

`scripts/gpu_test.sh` at commit `0fd917e`, on the machine of E16. The project's owner ran it. All 101 tests passed. They are those of E59, and each file in `golden/` has the entry of E61 now. The functions are the same. From the report:

```
rattle-gpu, GPU tests
date    2026-12-24T03:18Z
commit  0fd917e
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  double, proved               PASS  0.000 s
  a kernel that panics         PASS
  a write to the context       PASS
  ray tracer 64x48             PASS  2.804 s
  ray tracer 320x240           PASS  15.736 s
  ray tracer 64x48, managed    PASS  2.618 s

ALL 101 PASS
```

- **The entry's stores by generic addresses work,** of 1, 4 and 8 bytes at a time, for structs and `f64`s too: every byte equals the CPU's. No entry in `golden/` stores 2 bytes.
- **It costs next to nothing.** The ray tracer took 15.736 s at 320×240, and 15.572 s in E59. Each is one run.
- **The index is right in each thread here,** in blocks of 128, since each result is in its place. This is a test of launches of up to 76,800 results. It doesn't show that a launch gives each index one thread in general (M6).

Rerun: `scripts/gpu_test.sh`, on a machine with an NVIDIA GPU

## E66. The entry, proved for structs, and so for the ray tracer (M8, step 4, the last part)

**Each thread that starts at the `.entry` of the pixel kernel does what `refinement/src/Thread.antt` says,** as in E64. The kernel gives a struct of three bytes, a color, and the entry moves it to the array one number at a time. The theorem now holds for any struct whose numbers are integers without a
sign, `bool`s and pointers, padding and structs in it included.

**How.** The template of E64 also takes a list of pieces, each a size and a place. The proof goes along that list by induction, and then uses what the functions' proof already has about stored structs (`src/Storing.antt`): the numbers from the call's answer, each stored in its place, are the bytes
that MIR stores. AnTT tests that the pieces are all of the struct's numbers, each once and in its place (`has_pieces`). `Thread.antt` is as it was.

**The functions' theorem says one thing more:** a result has its function's type (`HasType` in `src/Machine.antt`). MIR tests that before it returns, so nothing more is assumed.

**The checker runs once.** Its answer, `accepted`, is a lemma of its own in each proof, and the theorems about the functions and about the entry share it.

| Test | Result |
|---|---|
| The whole theorem, from an empty cache | 1,831 declarations, no axioms and no holes, in 9 s |
| The proof that rattle-ptx writes for `pixel_kernel`, in CI at `4a20681` | accepted, with its `entry_theorem`: `golden/pixel.ptx`, all 88 functions and the entry |
| The pixel kernel's entry with one of 8 mistakes: the six of E64, a number left out, a number stored twice | AnTT refuses each. Here it only compares the entry's text, since the whole proof takes minutes |
| The 45 small kernels, whose proofs have the new form | accepted, and refused with 6 wrong entries each |
| `src/EntryExample.antt`: the entry for a struct with padding and a struct in it, run by AnTT | the bytes of its five numbers are right. The two bytes of padding that it looks at and the one before the element are as they were |
| Pieces that don't fit the struct: one left out, one twice, another size, and a struct with an `f64`, an `i32`, or an enum | the test says no to each |

**Not covered:** a struct with a float or a signed number, an enum, an array, an `f32` and a number of 8 or 16 bits. No kernel with a proof gives one. For a struct with an `f64` the entry's PTX would have to change, since the model of the ABI doesn't let a float be read as an integer.

**The PTX is the same,** so the run of E65 is of these files. This is about one thread, as E64 is.

Rerun: `scripts/check.sh`

## E67. From the compiler's proof of `double` to the runs of its MIR (M6, a test of the route)

**The contract that Rattle proves of `double` holds of what its MIR really gives, and AnTT checks that with upstream as it is.** This was the doubt about M6: upstream's theorem about runs covers only a program's `main`, and says nothing directly of a kernel that a GPU calls.

**The route.** A small program calls `double` once. Its only memory is the context, in a static that nothing writes. Its `main` gives 1 if the result equals `v`, and its contract says that `v` is then what `double`'s contract asks for. Upstream's own linker joins `main`'s proof with what the compiler
proves of `double`. The theorem is for every context and index below 2^32 and every `v` below 2^64, so any result that a thread gives has its program. `launch/README.md` has the details.

From `launch/double/proofs/Launch.antt`:

```
pub gives_the_contract : DoubleIsProved
    → (trace : List Event)
    → MayEnd the_program (main_call 104) (returned (Value.int u8 (pos 1))) trace
    → v ≡ c * i
```

`DoubleIsProved` is the goal that the compiler proves for `double`, by its own name. `never_faults` says that no run does anything undefined.

| Test | Result |
|---|---|
| The compiler's step that proves `double`, with these proofs in the crate | accepted, with no axioms |
| The program's MIR of `double` | equal to the compiler's |
| Two runs of the program in AnTT, for a context of 2 and index 21 | it gives 1 for 42, and 0 for 43 |
| Another claim, another `main` (twice), a claim about 0, other MIR, another body, an axiom, a contract that says nothing | each is refused, at the changed part |
| A `Vec` whose header, allocator and elements can be read for good (`launch/scene`) | it can be shared as `&Vec` needs. With a wrong length in its header it is refused |

**What this doesn't show.**
- Nothing here is about PTX or a launch. That a thread's steps (C34) are a run of this program is open.
- The compiler's goal is a premise. The compiler proves it in the same step, but doesn't let a proof in the crate name that proof. For the ray tracer, all of its crates' theorems would be premises.
- The ray tracer's scene has two `Vec`s. The table's last row is the step for one of them. No program with the scene in it has been made.
- This is the step that proves a crate. No verdict covers the small program, since the compiler doesn't make it.

Rerun: `python3 launch/check.py out/launch`, in the environment of `scripts/setup.sh`. Half a minute

## E68. The ray tracer's scene in memory that is only read, and a program that calls the kernel on it (M6)

**The whole scene can be static data, and a program that calls the kernel on it is proved, as a crate.** E67 left open whether the scene, with its two `Vec`s, can sit in read-only memory. It can: for any number of things and any noise, `&Scene` can lead to it. It isn't linked with the crates below
it yet, so there is no theorem about its runs. M6 is paused here.

**How.** Three statics hold the scene: the things, the noise, and the `Scene` itself, whose `Vec`s point to the other two. Nothing writes them. `main` asks `ask`, a Rattle function that calls `pixel_kernel` and gives 1 if the color is a given one. The compiler proves `ask`, and AnTT checks `main`'s
proof in the compiler's step, from the contract of `ask` and what each crate says of its types.

`caller_is_proved` (`launch/ray_tracer/one_call/proofs/Launch.antt`) is upstream's `CrateIsProved` for that program. Its `main` promises: if it gives 1, the color is in `pixel ε scene lines.throws at`, the kernel's own spec. It holds for each scene, index and color with:
- fewer than 2^31 things and as many rows of noise, each row of 16 numbers
- an index below 2^32 and within the picture, and a color of three bytes

| Test | Result |
|---|---|
| `ask`, proved by the compiler from the contract of `pixel_kernel` | accepted |
| The proofs of `one_call`, in the compiler's step for that crate, without `--trial`, which refuses holes and axioms | accepted |
| A scene of a ball and a block, 2 by 2 pixels, with one row of noise | meets the conditions above |
| `closing`, for any crates below: the linker's checks and loading give the contract for each run | accepted, with those as premises |
| The standard library, `optics`, `lemmas`, `plain_gpu` and `pixel_program`, proved again from upstream's source here | all passed, in 12 minutes. The proofs in upstream's archive (E63) weren't compared with these |
| The whole files of those proofs, given to upstream's `antt-core` | passed, in 9.5 minutes |
| The program linked with those crates, given to `antt-core` | **refused, once**, before the new term. The script gave `antt-core` the wrong version of a library module, which the verdict's files don't fit. The fix hasn't been run |

**What this doesn't show.**
- No theorem about a run of this program. The link and loading are open here, and E69 has them. It also found that this scene couldn't load, since its static listed two types too early.
- A theorem about runs of this program, as it is, wouldn't be about a real launch. It is linked with the default heap, whose 13 statics no GPU has, and C34 asks that they are in memory. E69 has a program without it.
- No test that has to fail has been run on it. E67 has those for `double`.
- Nothing about PTX, a thread or a launch, as in E67.

Rerun: `python3 launch/ray_tracer/check.py out/proved/pixel out/launch_ray_tracer`, after `scripts/check.sh`. 15 seconds. It covers the table's first four rows. The next two were run by hand, in a copy of upstream

## E69. The runs of the ray tracer's program: one that gives 1 shows a color that the contract allows (M6, step 1)

**For the ray tracer there is now what E67 has for `double`: a theorem about the runs of a program that calls the kernel.** For every scene, index and color that fit, the program starts, a run that gives 1 shows that the color is one that `pixel_kernel`'s contract allows, and no run does anything
undefined. `antt-core` checks it with the compiler's proofs of the kernel and of the library, so none of those is a premise. It rests on no axioms. It is about MIR, and says nothing of PTX, a thread or a launch.

`Final.alone`, which `launch/ray_tracer/unfinished/trim.py` writes, is this statement (`one_call/proofs/Loads.antt`):

```
IsRightAlone below = (s : SceneBits) (at : ℕ) (color : ColorBits)
    → AreSmall s at color
    → SceneFits s
    → Starts gpu known_gpu below s at color tt × Shows gpu known_gpu below s at color tt
```

`AreSmall` asks for fewer than 2^31 things and as many throws of noise, 16 numbers in each, an index within the picture, and a color of three bytes. `SceneFits` asks that each number of the scene has no more bits than its type. `Example.antt`'s scene meets both, and `Final.example` is the theorem for it.

**Its statics are the scene's three and the kernel's two tables,** and nothing else, so step 2 has a true starting point. This took other bodies for four methods, as a refusing allocator wasn't enough:

| Program (`launch/ray_tracer/statics.py`, from the verdicts' MIR) | Statics besides the scene's | Thread locals |
|---|---|---|
| one that owns a scene, with the default heap | 16: the kernel's 2 tables, `alloc`'s `LEDGER`, the default allocator's own, and 12 of `heap` | 3 |
| the same with an allocator that has no state and refuses each request | 4: the 2 tables, `LEDGER`, the allocator's own | none |
| `one_call`, which is only lent a scene, with that allocator, and a verdict that takes only what it reaches (`--sliced`) | the same 4 | none |

`LEDGER` is one byte, 0, that MIR may write. `Scene` has a `Vec<Thing>`, which is a `Vec<Thing, Global>`, so the verdict links the four methods of `impl Allocator for Global`, and each starts with `&LEDGER`. The kernel calls none of them. The linker takes a function by its id and its contract, so
`one_call/proofs/Replacing.antt` gives those four bodies that refuse or do nothing, and proves `alloc`'s own contracts of them. `trim.py` takes the verdict's crates without `alloc`'s eight functions that allocate, `LEDGER` and `global`, and has upstream's own checks of each crate made again. Upstream isn't
changed, and the kernel's functions are the compiler's.

**The scene of E68 never loaded.** Its static listed each `Vec` before the types that it names, and upstream's semantics gives a term that names a later one no value. So a theorem with loading as its premise would have said nothing, and E68 had no way to notice. The one-scene computation did. The list
is in order now, and the wrong order is one of the changed versions below.

| Given to `antt-core` | Result |
|---|---|
| the logic, and the 3,776 modules that the term reaches | accepted. This was what failed in E68: `closure.py` now leaves out the `typing` caches |
| the trimmed `alloc`, `optics`, `plain_gpu` and `ask`, each a proved crate, and `Final.found`: each finds all that it imports, on a host without system calls whose loader adds nothing | accepted |
| `Final.statics`: the ids of the statics in the linked code, for the scene of `Example.antt` | accepted: the five |
| the linker's five checks of the new crate, for any scene, and `closing` with them (`Final.right`) | accepted |
| loading, for the scene of `Example.antt` (`Final.example_loads`), and what `Loads.antt` leaves to compute for any scene that fits (`Final.linked`) | accepted |
| `Final.alone` and `Final.example` | accepted, on no axioms |
| the same with `LEDGER` left in, or without the crate of the four | refused, at `Final.statics` and at `Final.finds_alloc` |

| Changed in `one_call/proofs`, for the compiler's step (`launch/ray_tracer/check.py`) | Refused at |
|---|---|
| the header has another count of things | `Lending.antt`, for the count |
| the scene has the two lists exchanged | `Lending.antt`, for the lists |
| the claim is about another pixel | `Launch.antt`, for `main`'s contract |
| `main` says yes without asking | `Launch.antt`, for that statement of `main` |
| a `Vec` is listed before the type of its things | `Loads.antt`, for the scene's static |
| an axiom | `Launch.antt`, for the axiom |

**What this doesn't show.**
- That a run ever gives 1. None was computed, and the theorem says what follows if one does. That a thread's result is such a run is step 2.
- That a real launch's memory holds these five statics. That stays assumed.
- `list.rs`, which reads the verdicts' MIR for the first table, isn't proved. `trim.py` needn't be trusted, since `antt-core` checks what it writes, but what `Final.alone` says has to be read.
- `antt-core` ran with its new kernel and AnTT's native numbers and strings, as in E68. AnTT's proved kernel wasn't tried.

Rerun: `python3 launch/ray_tracer/check.py out/proved/pixel out/launch_ray_tracer` and `python3 launch/ray_tracer/statics.py out/proved/pixel out/launch_statics`, after `scripts/check.sh`. Half a minute each. The part with `antt-core` was run by hand, with the commands of
`launch/ray_tracer/unfinished/README.md`: 17 minutes to prove the library, and then 1

## E70. `render_gpu`, proved from two axioms (M5)

`gpu/` is a Rattle crate with `launch_pixels`, an `extern "C"` import, and `render_gpu`, whose `ensures` is that of upstream's `plain::render`:
`result ∈ picture (1 ÷ 1_000_000_000) lines scene.now`. `gpu/program` renders one of upstream's scenes with it.

**The scene** goes as `repr(C)` structs: a slice for the things, one for the noise and a struct for the rest. `scene_of` in `gpu/specs/Lib.antt` says which
`Scene` they stand for, and `render_gpu` is proved to pass those of its own scene.

**The launch's contract** states `pixel_kernel`'s for every index. It asks for room for each pixel, and that the threads, in whole blocks of 128, are
fewer than 2³². `render_gpu` proves both for every scene: the largest picture, 65,535 × 65,535, takes 4,294,836,352 threads, which is 130,944 below.

**A second axiom was needed.** An import can't have a level parameter, so its contract has to be a `Type 0`, and Rattle refuses one that states the `Type 1` of
`pixel` ("this is in a universe above the logic's level"). `Holds P` in `gpu/specs/Lib.antt` is the `Type 0` that AnTT's `resize` gives for ∥ P ∥₁, and `resize` rests on excluded middle.
Another way would be a change to upstream that lets an import name its level.

| Step | Result |
|---|---|
| `optics`, `lemmas`, `scenes`, `plain_gpu`, `gpu` and the program | a verdict, whose axioms are `gpu::launch_pixels` and `Prim.Axiom.lem` and no others (`gpu/axioms.txt`), in 80 s on 4 cores |
| `one_by_one`: a loop that calls `pixel_kernel` for each index, with the launch's `ensures` | proved. So that `ensures` asks for no more than the kernel's contract gives, one call after another. That a GPU's launch does what the loop does stays assumed (M6) |

**Broken on purpose.** `gpu/test.py` checks that each has no proof, and that the error is about the claim named here:

| Change | What fails |
|---|---|
| the eye's place passed as the corner's | that the numbers stand for the scene |
| the launch promises pixel `at + 1` for index `at` | that pixel `i` is allowed for `i` |
| `render_gpu` doesn't look at the launch's status | `status ≡ 0`, an open goal |
| the launch asks for fewer than 2³¹ threads | the launch's `requires no_wrap`, an open goal |

A first version of the third failed only because the proof named a step that was gone. `render_gpu` now states `status ≡ 0` where it needs it, so the
claim itself is what fails.

**What this doesn't show:** that the launch keeps its contract, which E71 tests and M6 is about, nor that the picture equals the CPU's.

Rerun: `python3.13 gpu/test.py` (about two minutes; it isn't part of `scripts/check.sh`)

## E71. The launcher of `render_gpu`, without a GPU (M5)

`launcher/pixel_launch.c` rebuilds the scene in managed memory, loads `golden/pixel.ptx` and launches it. `gpu/tests/fake_cuda.c` takes the place of
the driver, runs nothing, and saves all of the memory that the launch could see. `gpu/tests/harness.rs` prints Rattle's own bytes of the same scene and where each
field is.

| Test | Result |
|---|---|
| a scene with two balls and a block, no two fields of a struct equal | each of its 64 fields has Rattle's bytes |
| the kernel's PTX in the simulator, on the memory from the launcher | the CPU's 6 pixels. It reads all 64 fields, and 17 bytes between them (tags and padding), which are Rattle's too |
| two neighboring fields changed over in the launcher's `Scene` or `Thing`, for each of the 20 pairs | the comparison fails for each |
| `right` and `down` of `Camera` changed over in `optics`, so that Rattle's layout is another | the comparison fails |
| each of the 12 functions of the driver that the launcher calls fails | the program ends with an error and writes no picture |
| a driver that can't be opened, no PTX file, a PTX file with one instruction changed | the same. The last is refused for its SHA-256 |
| a picture with no pixels | no launch, and no error |
| a scene with no things | the simulator gives the CPU's pixels |
| `gpu/gpu_test.sh`, on a driver that gives the CPU's pixels, and with one bit wrong | passes, and fails |

**What this doesn't show:** anything about a GPU or NVIDIA's driver. The offsets are tested for these scenes, not proved.

Rerun: `python3.13 gpu/test.py`

## E72. `render_gpu` on a GPU (M5)

`gpu/gpu_test.sh` at commit `2144379`, on the machine of E16. The project's owner proved and built the program there with `gpu/test.py`, and ran it. Its report:

```
render_gpu on a GPU
date    2026-12-24T06:42Z
commit  2144379
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47
ptx     d231d37778ee9b63860a9f6e1d26a96326f9ab6b7b5000e09a052438dfabaa38  golden/pixel.ptx

== stairs 64x48
pixel_launch: 3072 pixels from NVIDIA GeForce RTX 4080 SUPER
PASS: the picture is the CPU's, byte for byte

== stairs 320x240
pixel_launch: 76800 pixels from NVIDIA GeForce RTX 4080 SUPER
PASS: the picture is the CPU's, byte for byte

ALL PASS
```

So the program whose verdict has the two axioms of E70 rendered on a GPU, from the scene that the launcher rebuilt.

**What this doesn't show:** that the launch keeps its contract for other scenes and sizes, or on other GPUs. It is one scene at two sizes.

**A wrong test.** On that machine 31 of the 32 tests of `gpu/test.py` passed. The other, "no driver", gave the loader an empty folder to search, and it went on to the
system's own folders and found NVIDIA's driver there. So the launch rightly worked, and the test was wrong. It now puts a file that is no library first, which ends the search. With the
fake driver behind it on the path, the old way rendered and the new one gives the error. The launcher hasn't changed.

Rerun: `python3.13 gpu/test.py`, then `gpu/gpu_test.sh`, on a machine with an NVIDIA GPU

## E73. What one thread of `double` stores (M6, step 2)

**For `double`, the step from a PTX thread to a run of the MIR works.** This was the biggest risk in M6. If a thread that the driver started has ended, and its index is below the launch's count, its element of the array holds the context times its index. AnTT checks it, on no axioms. Nothing upstream
or in `refinement/` was changed for it.

From `launch/thread/`:

```
IsARun  = IsProved c (index_of globals) → IsDone
    → MayEnd (program c (index_of globals) (stored globals it ended)) (main_call 104) (returned (Value.int u8 (pos 1))) []
IsRight = IsProved c (index_of globals) → IsDone → stored globals it ended ≡ c * index_of globals

pub is_a_run_of : (c : ℕ) (globals : Globals) (it : Launch) (start ended : Cpu Registers) → IsARun c globals it start ended
pub is_right : (c : ℕ) (globals : Globals) (it : Launch) (start ended : Cpu Registers) → IsRight c globals it start ended
```

`IsDone` says that the thread starts as the driver should start it, runs any number of instructions by the model of PTX, and has ended. `IsProved` is what E67 proves of the MIR program for one call.

**How it goes.** The theorem behind C34 says how MIR keeps up with the thread, however the code goes. `Following.antt` follows it along the thread's own run, by induction on how many instructions are left, and gathers MIR's moves as a run of MIR's machine. No case of upstream's `Reaches` stayed open:

| Case | What is done with it |
|---|---|
| an instruction, a step of MIR, a memory access | followed. One thread never races with itself |
| `assumes` | MIR's memory is well-formed at each step |
| `faults`, and an access that MIR leaves undefined | a run that faults, which `never_faults` rules out |
| the cache, a panic, an overflow, a routine of the linker | ruled out, since the setting has none |
| a search for an exposed pointer, an atomic access | ruled out for this program |

This file isn't about `double`. The run's result is then the number that the thread stored, since the element has the bytes of it, and `main` says yes to it.

| Test (`launch/thread/check.py`) | Result |
|---|---|
| the statement, its proof and the example | accepted, no axioms, no holes. `antt check --no-cache` too |
| a thread that meets all of the assumptions: context 2, index 21 of 30 | its whole run of 31 instructions stores 42 |
| the two functions of the statement | equal to the text of `golden/proved/double.ptx`, but for what isn't code |
| `launch/check.py`: `Launch.antt` proves the two premises in the words that both share (`Code.antt`) | accepted |
| the example stores 43, has another index, has its context on the stack, or stops one instruction early | refused, each at the changed place |
| another product in the claim, PTX that multiplies something else or gives its result before it has it, MIR that multiplies something else | refused, at the claim or by the checker of `refinement/` |
| nothing says that the context is aligned, or that the stack is apart from it; an axiom | refused, where the proof needs it, and for the axiom |

**What this doesn't show.**
- **That any thread ends,** beyond the example's.
- **That it changes nothing else in memory,** or that other threads don't disturb it. The thread runs by itself here. Both are step 3.
- That a real driver keeps to the assumptions. The new one is about addresses: the context and the stack lie from 4096 up to 4096 below 2^47, since upstream's model of memory asks that. `Thread.antt` doesn't say it, and it wasn't checked on a GPU.
- **Anything of `pixel_kernel`.** `Following.antt` asks a program to show `Keeps`, and `Quiet.antt` shows it only for a thread that loads and calls nothing. For `pixel_kernel` it has to be shown for calls, stores and blocks on the stack.
- That the premises hold, in one theorem. The compiler proves E67's, and AnTT this, in two checks that share the file with the words. E67's own premise is the compiler's goal for `double`.

Rerun: `python3 launch/thread/check.py out/refinement out/launch_thread`, after `scripts/check.sh`. 10 seconds. `python3 launch/check.py out/launch` for the premises, half a minute

## E74. What a whole launch of `double` leaves in memory (M6, step 3)

**For `double`, the step from one thread to a launch works.** When all threads of a launch have ended, in whatever order their instructions went, each element of the array holds the context times its index, and nothing else in shared memory has changed. On the way no thread traps, and none touches what
another writes. AnTT checks both claims, on no axioms. Nothing upstream or in `refinement/` was changed, and the claims and the model are those that the project's owner reviewed.

From `launch/thread/`, with `IsALaunch` for what the driver sees to and `AllProved` for what E67 proves of each index:

```
GivesAll = AllProved → IsALaunch c grid it first
    → (last : State) → RunsTo the_file grid first last → AllHaveEnded the_file grid last
    → ((index : ℕ) → index < it.count → number_at 8 last.shared (it.results + index * 8) ≡ c * index)
      × ((address : ℕ) → in_range (array_of it) address ≡ false → last.shared address ≡ first.shared address)
IsFine = AllProved → IsALaunch c grid it first
    → (now : State) → RunsTo the_file grid first now → (who : ℕ) → who < threads_in grid
    → HasEnded the_file grid (seen_by the_file grid now who)
      ⊎ Runs the_file (plain (may_read grid it who) (may_write grid it who)) (seen_by the_file grid now who)

pub gives_all : (c : ℕ) (grid : Grid) (it : Launch) (first : State) → GivesAll c grid it first
pub is_fine : (c : ℕ) (grid : Grid) (it : Launch) (first : State) → IsFine c grid it first
```

**How it goes.** The first three parts are for any kernel.
1. An instruction depends only on the thread's registers and the bytes that it reads, and changes only the bytes that it writes (`Touching.antt`).
2. Say that each thread alone, wherever its run stops, has ended or may go on, and keeps to its places, and that no thread's own places are another's or read by another. Then in any order each thread is where it would be alone (`Together.antt`). This is by induction on the run of the launch.
3. A thread that starts at an entry of C34's does so (`Entering.antt`). For this `Following.antt` also covers runs that stop on the way, and `Stays` is what a kernel has to show of where it reads and writes.
4. For `double` the places are the context, the thread's stack, and its element. Each index has one thread, since there are at most 2^32. What a thread leaves alone is E73.

| Test (`launch/thread/check.py`) | Result |
|---|---|
| the claims, their proofs and the example | accepted, no axioms, no holes. `antt check --no-cache` too |
| a launch of 4 threads in 2 blocks for 3 results, that meets all assumptions | its run of 103 instructions, in turns, leaves 0, 2 and 4 |
| the example with another result, two threads of one number, too few threads, the array on the stacks, or one round fewer | refused, each at the changed place |
| another product in the claim, a thread that may not read the context or may not write its element | refused |
| nothing says that the array is apart from the context, or from the stacks; twice as many threads; a thread that goes on after its end | refused, where the proof needs it |
| an axiom | refused |

**What this doesn't show.**
- **That a GPU keeps to the model.** An instruction is done at once there, and seen by all. PTX promises less. `is_fine` shows that no thread touches what another writes, and that this is enough on a GPU is assumed.
- That the threads end, or that the driver starts them as assumed. That it returns 0 only when all have ended stays assumed.
- That addresses lie below 2^47, as in E73.
- **Anything of `pixel_kernel`.** The three general parts apply to it, but `Keeps` and `Stays` have to be shown for calls, stores and blocks on the stack, and the start with the scene in memory.

Rerun: `python3 launch/thread/check.py out/refinement out/launch_thread`, after `scripts/check.sh`. 15 seconds

## E75. What a thread of any kernel keeps to in MIR's memory (M6, for step 4)

**A thread that calls functions, stores and has blocks on its stack leaves MIR's memory as `Following.antt` needs it, whatever the kernel is.** E73 had this only for a thread that calls nothing and only loads. AnTT checks it, on no axioms. Nothing upstream was changed, nor `Thread.antt`, `Model.antt` or `Launches.antt`.

From `launch/thread/`, with `IsKept` for what holds at each moment: memory is well-formed, all of it that isn't on the thread's own stack is as it was at the start, and the thread will ask only for plain accesses.

```
KeepsMemory = IsReady first start → Keeps globals file setting (IsKept first)
StaysInside = (may_read may_write : (address : ℕ) → Bool)
    → IsReady first start → MayTouch first may_read may_write → Stays globals file setting (IsKept first) may_read may_write
AsksForNothing setting = IsQuietProgram setting → (invocation : Invocation) → StaysPlain setting (new_thread invocation)

pub keeps_memory : (setting : Setting) (globals : Globals) (file : File) (first : Memory) (start : Thread) → KeepsMemory setting globals file first start
pub stays_inside : (setting : Setting) (globals : Globals) (file : File) (first : Memory) (start : Thread) → StaysInside setting globals file first start
pub asks_for_nothing : (setting : Setting) → AsksForNothing setting
```

They assume that memory is well-formed when the thread starts, that all of it that isn't on the stack is only read, that the linked file has no bytes of its own in memory, and that the program has no thread locals and no foreign code.

**How it goes.** The first two look at one memory operation at a time (`Blocks.antt`, `Kept.antt`): it changes nothing, or changes one block of the thread's own, or adds one on its stack. No code is followed, so calls and loops need nothing of their own. The third goes through all of MIR's statements
(`Asking.antt`, `Trees.antt`). A function with a loop may go on forever, so it is by how many steps are looked at.

**Two mistakes came out on the way.**
- `Stays` asked that a thread may write wherever MIR does. MIR may put a stack block in the stack's shadow, from 2^63 up, where no launch lets a thread write. It now asks this only of addresses below 2^47.
- The third claim, as first written, was false. The test of a program's text passed a cast from an integer to a pointer that stands in each lane of a vector. It looks at those now.

| Test | Result |
|---|---|
| the three claims and their proofs (`launch/thread/check.py`) | accepted, no axioms, no holes. So are E73 and E74 with the new `Stays`, whose claims are as they were |
| `outer` of `refinement/src/Example.antt`, which has a block and calls `line`, which has one too | it meets all that is assumed. Where both blocks are alive, memory is as the first claim says, which is also shown without it |
| a scene that can be written, a callee that stores another number, a callee's block on the caller's, a caller's block off the stack, a table that may not be read | refused, each at the changed place |
| a test that passes a fence, or anything in a vector's lanes; nothing says that what isn't on the stack is only read, or that there is no foreign code; an axiom | refused, where the proof needs it, and for the axiom |
| the 122 functions that a verdict links for the program that calls `pixel_kernel` (`launch/ray_tracer/quiet.py`) | each passes the test of its text, with its MIR decoded by AnTT |
| the same program with the default heap, as a control | 35 of 437 functions fail, all of the heap or of `core::sync::atomic` |

**What this doesn't show.**
- **Anything of a thread of `pixel_kernel` yet.** Its start has to be shown to meet what is assumed, with the scene's three statics and the two tables in memory. Then `Following.antt` and `Entering.antt` apply.
- That the program of `Final.alone` (E69) passes the test. It is the program above but for `alloc`'s functions that allocate, some of which have other bodies there, and those bodies weren't tested.

Rerun: `python3 launch/thread/check.py out/refinement out/launch_thread`, after `scripts/check.sh`, 15 seconds. Then `python3 launch/ray_tracer/statics.py out/proved/pixel out/launch_statics`, half a minute, and
`python3 launch/ray_tracer/quiet.py out/refinement out/launch_statics out/launch_thread out/launch_quiet`, 2 seconds

## E76. How a thread of `pixel_kernel` starts (M6, for step 4)

**If the driver has put the scene and the tables in memory and starts a thread at the `.entry` of the ray tracer's kernel, that thread meets all that the theorems for any kernel ask of a start,** for every scene, index and color. That covers what C34, `Following.antt` and `Calling.antt` (E75) assume. AnTT checks it, on no axioms.
Nothing upstream was changed, nor `Thread.antt`, `Model.antt` or `Launches.antt`. The project's owner reviewed the statement before the proof.

**For any kernel** (`launch/thread/Starting.antt`, proved in `Started.antt`):

```
StartsWell = IsKernel k → OneCall k program position → IsLaunched k program placement globals it first start
    → (called : HasCalled k program main placement position (index_of globals) first) → HasStarted called.callers
```

- `IsLaunched` is what the driver sees to, and the final theorem will assume it. It says that memory holds the program's statics by upstream's own `initial_memory`, each where the driver put it, so no layout is written by hand.
- `Placed.antt` proves what `initial_memory` leaves if nothing may be written: a block for each static in their order, all apart, and where MIR finds each.
- `Reaching.antt` makes a run of MIR's machine from the list of what `main` does.

**For the ray tracer** (`launch/ray_tracer/thread/Linked.antt`): `has_started`, from the proof that rattle-ptx writes of the kernel, from `IsLaunched`, and from `IsLinked`. That is a list of closed facts about the linked program: its `main` and `ask`, that it has the 88 functions and their types, its statics, and that it passes the test of its text.
`Reaches.antt` runs `main` and `ask` up to the call, for every scene, index below 2^32 and color. `ask` calls the kernel first of all, so no block is on the stack then.

**rattle-ptx's proof of a kernel now says which function its entry calls.** `RunsKernel` says that a file has an entry for one of its functions. The new `entry_names` in each kernel's proof says that these are the listed tables and functions, and names that one (`IsNamed` in `refinement/src/Entry.antt`).

| Test | Result |
|---|---|
| the theorem for any kernel (`launch/thread/check.py`) | accepted, no axioms, no holes, with everything of E73 to E75 |
| a thread of `outer` of `refinement/src/Example.antt` | meets the assumptions. What the theorem says of it is also shown without it, and C34's theorem takes it |
| the theorem for `pixel_kernel`, on rattle-ptx's proof of all 88 functions (`launch/ray_tracer/thread/check.py`) | accepted, no axioms, no holes |
| a thread for pixel 3 of a scene with a ball and a block, with the kernel's own functions, types and tables | meets `IsLinked` and all of `IsLaunched`, so it has started. The scene's 172 bytes are written as the structs of `launcher/pixel_launch.c` have them, and Rattle's layout gives the same |
| another byte in the ball or in a pointer, the tables' names exchanged, the scene on the stack, two statics in one place, another index, another function, another order in `ask` | refused, each at the changed place |
| nothing says that the statics are off the stack, hold their bytes or are only read, or that the functions are apart; an index with no bound; an axiom | refused, where the proof needs it, and for the axiom |

**What this doesn't show.**
- **What the thread stores.** That is next: `Following.antt` along the kernel's run, and then the rest of `ask` and `main`, with a struct for the result.
- That the program of `Final.alone` (E69) is as `IsLinked` says. Its facts are closed, for `antt-core` to compute when the two are joined. The bodies that E69 puts in place of four of `alloc`'s have to pass the test of a program's text too.
- That a real driver does what `IsLaunched` says. It stays assumed.

Rerun, after `scripts/check.sh`: `python3 launch/thread/check.py out/refinement out/launch_thread`, half a minute, `python3 launch/ray_tracer/statics.py out/proved/pixel out/launch_statics`, half a minute, and
`python3 launch/ray_tracer/thread/check.py out/refinement out/launch_statics out/launch_thread out/pixel_thread`, 10 seconds

## E77. What a thread of `pixel_kernel` stores (M6, for step 4)

**If a thread of the ray tracer's kernel that the driver started has ended, and its index is below the launch's count, the three bytes of its element are a color that the kernel's contract allows for that index.** That takes Rattle's proof about the program for one call, as E69 has it. AnTT checks it, on no axioms.
Nothing upstream was changed, nor `Thread.antt`, `Model.antt` or `Launches.antt`. The project's owner reviewed the statement before the proof.

**For any kernel** (`launch/thread/Stored.antt`, proved in `Answered.antt`):

```
stored = q.read ended.bytes (it.results + index_of globals * k.layout.size)
IsRight Allowed = IsProved q (index_of globals) Allowed → IsDone → Allowed stored
```

- The proof follows C34's theorem along the thread's own run, with the start of E76 and the memory of E75. That gives a run of the program that asks about the very answer that the thread stored. It can't fault, so it says yes, and then the contract allows the answer.
- `RunsTo` lets a run go on after the last `ret`, since the model of PTX has a step there. `Resting.antt` shows that nothing changes then, for an entry with nothing after its `ret`. AnTT finds that of an entry by running it.

**For the ray tracer** (`launch/ray_tracer/thread/Answers.antt`): `stores_a_color`, for every scene, index and color.
- `Colors.antt`: whatever Rattle's layout of `Color` gives bytes for is a color, and its parts are those bytes, red first.
- `Reaches.antt`: when the kernel gives the color that `main` asked about, `ask` says yes, and `main` gives that on.

| Test | Result |
|---|---|
| the theorem for any kernel (`launch/thread/check.py`) | accepted, no axioms, no holes. With an empty cache too: 745 declarations |
| the thread of `outer` that runs all its 67 instructions in AnTT and stores 164 | the theorem applies to it: whatever contract Rattle proves of `outer`, it allows 164 |
| the theorem for `pixel_kernel`, on rattle-ptx's proof of all 88 functions (`launch/ray_tracer/thread/check.py`) | accepted, no axioms, no holes. With an empty cache too: 165 declarations |
| the thread for pixel 3 of the scene of E76 | the theorem applies to it. Only its run to an end and Rattle's proof are left to assume |
| no word that the program can't fault, that the thread has work or that it has ended; an entry that goes on after its `ret`; another place, another answer, 165, a run that is one short; an axiom | refused |
| two parts of the color exchanged, in the claim, in the proof or in `Colors.antt`; `ask` content with two parts; the linked program for one color only | refused |

**What this doesn't show.**
- That a thread of `pixel_kernel` ends. No whole run of one is in AnTT, since it takes tens of millions of instructions. The simulator and the GPU have run them.
- That E69's linked program is as `IsLinked` says, and that its theorem gives `IsProved` in these words. E78 has that, and what had to change for it.
- A launch. This is one thread by itself. `Launches.antt` has the step to all threads for `double` only.

Rerun, after `scripts/check.sh`: the three commands of E76

## E78. The linked program and a thread of `pixel_kernel`, joined (M6, for step 4)

**For every scene that fits, a thread of `pixel.ptx` that the driver started and that has ended, with an index below the launch's count, has left a color that `pixel_kernel`'s contract allows for that index.** The count may be no more than the picture has pixels.
E77 took Rattle's proof and some facts about the linked program as given. Now neither is: the proof is E69's `Final.alone`, and `antt-core` computes the facts on the crates that E69 links. It accepts all of it, on no axioms. Nothing upstream was changed, nor `Thread.antt`, `Model.antt` or `Launches.antt`.

- `launch/ray_tracer/thread/Joined.antt`, for AnTT: the theorem for `link` of `main`'s crate and any crates below it. It asks five things of those (`Checks`): the kernel's functions, its types, `ask`, that each function passes the test of its text, and that no static can be written.
- `launch/ray_tracer/unfinished/join.py`, for `antt-core`: those five for the real crates, and `Final.alone` plugged in.

**The join found a fact that was false.** `IsLinked` asks that the linked program has all types that the kernel's proof is about. The proof was set beside the MIR of the program that `scripts/check.sh` proves the kernel in, which declares 104 things. 57 of them aren't in the linked program, which has only what is reached. So E76 and E77 held, but not for this program.
rattle-ptx now gets the MIR of the verdict that E69 links. From that it writes the same PTX as `golden/pixel.ptx`, byte for byte, and the same text of the proof. `check.py` has AnTT check that proof beside the smaller list, without the declarations of the two crates that the link leaves out. rattle-ptx didn't change.

| Given to `antt-core` | Result |
|---|---|
| the logic, and the 3,915 modules that the term reaches: E69's, rattle-ptx's proof of the kernel, and `launch/thread` and `launch/ray_tracer/thread` | accepted |
| `Final.checks`: the five, for `ask`, `plain_gpu`, `optics`, `alloc` without what allocates, the four other bodies, and `core` | accepted. So the four bodies of E69 pass the test of their text too |
| `Final.same_program`: the program here is the one that `Final.alone` is about | accepted |
| `Final.threads`: the theorem, for every scene that fits | accepted, no axioms |
| `Final.example_thread`: pixel 3 of the example's scene. Its five statics, as upstream's `initial_memory` loads them from the linked program, are the memory of E76's example | accepted, no axioms. Only the thread's run to an end is assumed |
| the types of the larger list | refused, at `Final.are_types` |
| the claim about another pixel | refused, at `Final.runs` |
| no crate of `ask` | refused, at `Final.is_ask` |
| two of the scene's statics exchanged | refused, at `Final.scene_statics` |
| `LEDGER` left in, which can be written | refused, at `Final.is_constant` |

`launch/ray_tracer/thread/check.py` refuses three more changed versions: crates without the kernel's functions, functions that fail the test, and an index outside the picture.

**What this doesn't show.**
- That a thread ends, and anything about other threads. The launch is next: `Launches.antt` has it for `double` only.
- That the scene which `launch_pixels` gets is the scene of these statics (`scene_of` against `SceneBits`). That belongs to `specs.Launched`.
- `antt-core` ran with its new kernel and AnTT's native numbers and strings, as in E69. It isn't part of `scripts/check.sh`, since the library has to be proved from source for it.

Rerun, after the three commands of E76: `launch/ray_tracer/unfinished/README.md`, 8 minutes to prove the library with one job, 1 to build `antt-core` and 1 to 2 for the check

## E79. What a whole launch of `pixel_kernel` leaves in memory (M6, for step 4)

**For every scene that fits: when all threads of a launch of `pixel.ptx` have ended, in whatever order their instructions went, each pixel's three bytes are a color that `pixel_kernel`'s contract allows for that pixel, and nothing else in shared memory has changed. On the way no thread traps, and none touches what another writes.**
The launch may have no more results than the picture has pixels. AnTT and `antt-core` check it, on no axioms, with the compiler's proofs of the kernel and of the library, and rattle-ptx's of the PTX. Nothing upstream was changed, nor `Thread.antt`, `Model.antt` or `Launches.antt`. The project's owner reviewed the statement before the proof.

**"No thread traps" says too much,** as an audit of `d238534` found. `GoesWell` says that each next instruction is defined by `Runs` of `refinement/src/Machine.antt`, and that asks nothing of an `isspacep.local`. Where it says no the code traps, and the model has no step (`GoesOn`). So that each such check says yes is assumed (C33), and `pixel.ptx` has two. The same goes for room on the stack (C30). What the launch leaves in memory is as above, since that is about launches that have ended. The comments in `Launching.antt` and in `join.py` still say it the old way: both files are among those of `accepted.txt`.

It takes what the driver sees to (`IsALaunch` in `launch/thread/Launching.antt`), and the model of a launch in `Model.antt`, both trusted.

- **For any kernel** (`launch/thread/Launched.antt`): the two claims of `Launching.antt`. `Entering` has that each thread alone may always go on (E74), `Together` that this holds in every order, and `Answered` what a thread leaves (E77). `Prepared.antt` has what both take of a thread's start.
- **For the ray tracer** (`launch/ray_tracer/thread/Painted.antt`): `picture_is_right`, from the closed checks of E78 and from what `Final.alone` says of the runs. `join.py` gives it both for the linked program.

| Test | Result |
|---|---|
| the theorem for any kernel (`launch/thread/check.py`) | accepted, no axioms, no holes. With an empty cache too: 841 declarations |
| a launch of `outer`, a small kernel with two calls, two stack blocks and a table: 4 threads take turns for 211 instructions, for 3 results | it leaves 49, 50 and 51, and each access is where its thread may touch. The theorem applies to it: whatever contract Rattle proves of `outer` for these indices, it allows those |
| the same with a scene for which MIR leaves `outer` undefined at those indices | its threads read outside the table, and the test of what they touch found it. The theorem says nothing of it, since Rattle could prove nothing there |
| the theorem for `pixel_kernel` (`launch/ray_tracer/thread/check.py`) | accepted, no axioms, no holes. With an empty cache too: 216 declarations |
| `Final.pictures` in `antt-core`: the claim for the linked program of E69 | accepted, no axioms |
| `Final.example_picture`: a launch of 128 threads for the four pixels of the example's scene | accepted, no axioms. Nothing of the driver's part is assumed there, only a run of the launch |
| no word that the array is apart from the statics or the stacks, that there are at most 2^32 threads or one for each result, or that a color is read from its own bytes; more results than pixels; colors four bytes apart; an axiom | refused, each where the proof needs it |

**What this doesn't show.**
- That a launch ends. No run of a whole launch of `pixel_kernel` is in AnTT, since it takes too many instructions.
- That a real driver does what `IsALaunch` says, and that a GPU's memory is as the model has it. `Model.antt` says why the second makes no difference if no thread touches what another writes, which is proved here.
- That the scene which `launch_pixels` gets is the one in these statics, and `specs.Launched` itself. That is what is left of step 4.

Rerun: the commands of E78

## E80. The random programs, made ready for a GPU (M8)

`model.py --gpu` turns the random programs of C21 into files that `launcher/gpu_run` runs on a GPU and checks step by step. `tests/gpu_model/run.sh` runs them. This entry is about the test itself, before any GPU ran it. E81 has the run.

**How.** After each instruction that writes a register, the program records the register and then loads the model's value into it. So each instruction starts from what the model has, and one difference doesn't lead to others. ptxas can't compute a result in advance either, since it doesn't know what is loaded. After each store the program records the eight bytes around, and after each call the caller's frame. `tests/refinement/on_gpu.py` has the details.

**Which programs.** ptxas refuses 86 of the 400, which have a jump without its one label or a call that doesn't fit, on purpose. The other 314 are in `tests/gpu_model/programs.tar.gz`. Where the model stops, a program ends after the last record before that.

| Test | Result |
|---|---|
| AnTT on the same 400 runs, with thread numbers that a launch can have | the model agrees with the simulator |
| The 314 programs in the simulator, as whole launches, with other addresses than the model's and other bytes in unwritten memory | all 17,384 records that count are as the model says |
| A wrong result from one of the 201 kinds of instructions that write a register | found, for each kind |
| 17 instructions exchanged for others, such as `setp.lt` for `setp.le`, and all frames in one place | found, each |
| ptxas 12.9.86, for `sm_75` and `sm_89` | assembles all 314 |
| Seeds 1, 2 and 3, for `sm_89` | the same: 311, 315 and 301 programs |
| The machine code for `sm_89`, searched for the `f64` operations that ran | all there but one `setp.lt` of a register with itself, which ptxas knows to be false |
| `run.sh` on a fake driver: the right answers, another NaN, a number for a NaN, one wrong bit, a trap, and a control that passes | it passes the first two and fails the rest |

**What a run on a GPU doesn't show:**

- **Addresses.** The model's differ from the GPU's, so the program adds the difference before each load, store and `cvta`. `cvta.global` gets a table's address, whatever the register has.
- **Tables.** No random program loads from a table or stores to one. C27 has its own tests.
- **What the model leaves open:** which NaN an operation gives, the integer that a NaN converts to, and bytes that were in a frame that is gone. The records leave these out, and any NaN passes for another.
- **Threads together.** One thread runs each program, and the others in its launch only fill results. So this says nothing about E27.
- **ptxas on code without the records.** With them it has less to optimize.

Rerun: `python3.13 tests/refinement/model.py out/model_gpu --gpu tests/gpu_model --no-mutants` (which writes the same archive), then `python3.13 tests/gpu_model/test.py out/gpu_model_test`

## E81. The random programs on a GPU: all 314 agree with the model (M8)

`tests/gpu_model/run.sh` at commit `06422fe`, on the machine of E16. The project's owner ran it. The report:

```
rattle-gpu, the model of PTX against a GPU
date      2026-12-24T06:48Z
commit    06422fe
programs  7c5c8c80983769d3
kernel    Linux 6.18.33.2-microsoft-standard-WSL2
gpu       NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

device: NVIDIA GeForce RTX 4080 SUPER, compute capability 8.9, HMM (pageable memory access): no
memory: CUDA managed memory
stack per thread: 16384 bytes
the control fails, as it has to
314 programs PASS, 0 FAIL, 37544 results, 135 s
ALL 314 PASS
```

- **The GPU gave what the model says at each step,** in each of the 314 programs, twice. `programs` is the start of the SHA-256 of the archive of E80, whose runs AnTT has checked against `refinement/src/Machine.antt`.
- **17,384 records compare a value.** The archive has 37,544 results. 42 of the others are records whose value the model leaves open, and the rest are zeros that fill up a launch.
- **Each of the 201 kinds of instructions that write a register was compared at least once,** and so were stores, by what is in memory after them. The jumps went where the model says, since each record has its place in the program.
- **The model needed no change.**

What this doesn't show is in E80. It is one run, on one GPU and driver.

Rerun: `tests/gpu_model/run.sh`, on a machine with an NVIDIA GPU

## E82. `launch_pixels` keeps its promise, if the launcher and the driver do their part (M6, step 4)

**The `ensures` of the axiom in `gpu/src/lib.rt` is a theorem now: for all arguments, if `launch_pixels` gives 0 only when it may, then `specs.Launched (specs.scene_of things noise view) out` holds.** `antt-core` accepts it (`Final.launch_pixels` in `launch/ray_tracer/unfinished/join.py`), joined with Rattle's proofs of the
kernel and of the library, rattle-ptx's of the PTX, and the launch of E79. It rests on excluded middle, as `Launched` itself does since E70, and on no other axiom. The project's owner reviewed the statement, and moved the limits of a scene's size into `HasRun`.

**When it may give 0** (`MayGiveZero` in `launch/ray_tracer/thread/Promises.antt`) is trusted: the picture has no pixels, or `HasRun`. That says that the scene has fewer than 2^31 things and throws of noise, the kernel was launched for all pixels as `IsALaunch` says, with the scene's bits in memory, the launch has ended, and `out` is a copy
of the array.

- **`launch/ray_tracer/one_call/proofs/Given.antt`:** the bits of a `Scene` (`scene_bits`), and `reads_the_scene`: Rattle reads that same scene back from them, if each number fits its type.
- **`launch/ray_tracer/thread/Promised.antt`:** from the launch's picture to the copy of it.
- **`gpu/proofs/Lib.antt`** has one more lemma, `is_launched`, which opens `Launched`. `gpu`'s contracts and its two axioms are as they were.

**`launcher/pixel_launch.c` launches nothing for a larger scene now.** The axiom promises something for any number of things, Rattle's proof (E69) is for fewer than 2^31, and the launcher didn't refuse more. The check comes after the return for a picture with no pixels, which needs no launch.

| Test | Result |
|---|---|
| `Final.launch_pixels` in `antt-core`, with 3,968 modules | accepted. Axioms: `Prim.Axiom.lem` |
| the example's scene: the arguments stand for it, its bits are the statics that E79's example has, and Rattle reads it back, numbers below zero included | accepted |
| `launch/ray_tracer/given.py`: `pixel_launch.c` on those arguments, on a fake driver | it makes the bytes that AnTT has, for the things, the noise and the scene, and launches one block of 128 threads. With two fields exchanged it doesn't |
| `gpu/test.py`: 2^31 things, 2^31 throws of noise, and 2^63 things | refused, and the driver isn't called |
| 2^31 - 1 of both | on to the driver |
| 2^31 of both, and no pixels | 0, with no launch |
| a launcher without the check, for 2^31 things | on to the driver, so the test tells them apart |
| `gpu/test.py`, all the rest | as expected |
| more things allowed, fewer pixels launched, a shorter `out`, one that isn't a copy, coordinates that needn't fit, the eye's bits in the corner's place, a scene with the two exchanged | refused, each where the proof needs it |

**What this doesn't show.**
- That `pixel_launch.c` does what `MayGiveZero` says, for every scene. It is C, and tested: here, in E71 and on a GPU (E72, and E84 with this check).
- That the verdict of `gpu/program` rests on fewer axioms. Rattle still takes the import's contract as an axiom, since a verdict can't see into C. M6's last step is that its text comes from the kernel's own contract.
- What else that axiom gives Rattle: that the call is safe, gives valid values, and doesn't end the process.

Rerun: `python3 gpu/test.py`, two and a half minutes, `python3 launch/ray_tracer/given.py out/launch_given`, a second, `launch/ray_tracer/check.py` as in E69, and the commands of E78

## E83. The axiom of `launch_pixels` names the kernel's own contract (M6, step 5)

**What the axiom promises of each color isn't written by hand any more.** `rattle-ptx --launch gpu=FILE` writes `gpu/specs/Launch.antt`, and `Launched` there says of each answer `kernel.pixel_kernel-ensures-as-written`. That is the clause of `kernels/plain_gpu/pixel_kernel.rt`, as Rattle's `contracts` step has it. The plan was to copy the
clause as text, but MIR has no contracts to copy, and a copy can go stale. The project's owner chose the name.

- `gpu/specs/Given.antt` has what is still by hand: `scene_of`, `threads`, `Holds`, and how many pixels a picture has. So are the import's C signature and its two `requires`.
- `gpu/src/lib.rt` didn't change, `gpu/axioms.txt` didn't either, and nor did the proof of `render_gpu`.
- rattle-ptx refuses a function that isn't `fn(&C, u32) -> T`, or MIR that isn't from a verdict. Its PTX is as it was.

| Test | Result |
|---|---|
| `gpu/launch.py`: the committed file is what rattle-ptx writes | yes |
| `gpu`'s proofs, against the contract of the proved kernel | pass |
| a kernel whose contract speaks of each pixel's neighbor | the axiom follows, and the proof of `render_gpu` is refused, for `i + 1` |
| `Final.launch_pixels` for this axiom, in `antt-core` (`launch/ray_tracer/unfinished/link.sh`) | accepted, on excluded middle alone |
| a file that this proof is made from changes | `gpu/launch.py` names it and fails, until `link.sh` has passed again |
| `gpu/test.py`, with a launch that promises the first pixel's color for each pixel | as expected: no proof |

**What this doesn't show.**
- **The name is one that upstream's compiler makes up.** Upstream is pinned. Another version may need another name, and then `gpu`'s specs don't pass.
- `scripts/check.sh` doesn't run `antt-core`. It only knows, by their hashes (`accepted.txt`), that these are the files that it accepted.
- `--launch` was tried for one kernel. A clause that isn't in `Type 1`, or a kernel with ghosts, isn't covered.

Rerun: `python3 gpu/launch.py out/proved out/gpu_launch`, half a minute, after `scripts/check.sh`, and `launch/ray_tracer/unfinished/link.sh WORK_DIR`, three minutes, after steps 1 and 2 of the README beside it

## E84. `render_gpu` on a GPU again, with the launcher's size check (M6)

`gpu/gpu_test.sh` at commit `40418a3`, run by the project's owner on an RTX 4080 SUPER with the driver of E72. The launcher has its check for 2^31 things or throws of noise (E82), and the axiom names the kernel's contract (E83). Both are newer than E72. The report:

```
render_gpu on a GPU
date    2026-12-25T03:28Z
commit  40418a3
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47
ptx     d231d37778ee9b63860a9f6e1d26a96326f9ab6b7b5000e09a052438dfabaa38  golden/pixel.ptx

== stairs 64x48
pixel_launch: 3072 pixels from NVIDIA GeForce RTX 4080 SUPER
PASS: the picture is the CPU's, byte for byte

== stairs 320x240
pixel_launch: 76800 pixels from NVIDIA GeForce RTX 4080 SUPER
PASS: the picture is the CPU's, byte for byte

ALL PASS
```

On the same machine and in the same checkout, the owner also ran:

| Command | Result |
|---|---|
| `scripts/check.sh --full` | GREEN, all 15 lines, with nine simulated pixels and `gpu/launch.py` |
| `python3.13 gpu/test.py` | `all as expected`, with the six cases of E82 for the sizes. It built the program that ran on the GPU |

`gpu/launch.py` found every file as `accepted.txt` has it. One of them is rattle-ptx's proof of `pixel_kernel`, which was written anew there.

**What this doesn't show.**
- **That the launcher refuses a scene that is too large, with a real driver.** `stairs` is far below the limit, so here the check let it through. The refusals are from `gpu/test.py`, on a fake driver, which isn't called.
- Other scenes, sizes or GPUs, as in E72.
- That `antt-core` accepts `Final.launch_pixels` on that machine. `scripts/check.sh` compares hashes, and this report has no run of `link.sh`.

Rerun: `scripts/check.sh --full`, `python3.13 gpu/test.py`, then `gpu/gpu_test.sh`, on a machine with an NVIDIA GPU

## E90. Upstream's programs: the pass rate (M4)

`tests/upstream/run.py` measures rattle-ptx on every program that upstream declares with `program_test` in `tests/first_programs`,
`tests/programs` and `tests/language`, at `3237c1496`. Those are 303 declarations of 296 programs, since some build one source with
other options. None is left out.

Each becomes a kernel by one edit of a copy: its `main` gets another name, and a new function calls it and returns the exit status.
The rest of the program stays as it is. The kernel is compiled with nothing refused, assembled for sm_75 and sm_89 without a warning,
and simulated. The status has to be the one that upstream's BUILD file expects, and that the CPU and Rattle's interpreter give.

| | `first_programs` | `programs` | `language` | All |
|---|---|---|---|---|
| Passes | 0 | 29 | 43 | **72** |
| Passes, but checks nothing itself | 0 | 0 | 2 | 2 |
| **Wrong result** | 0 | 0 | 0 | **0** |
| Refused (E91) | 26 | 87 | 109 | 222 |
| All | 26 | 116 | 154 | 296 |

`tests/upstream/results.tsv` has a line for each program, with every cause for which it is refused. A second run gave the same file. These results
are with the simpler `.entry` of E61. With the one before it, each program had the same outcome, one instruction later.

One of the passes takes a run of its own: `programs/orders/scalars` goes through 19,900 pairs of arrays, in 1,134,361,477 instructions
and 26 minutes. The script stops at 2 million by default, so `results.tsv` and the script's own table have it as "not finished".
`python3.13 tests/upstream/run.py out/scalars --only orders/scalars --steps 3000000000` runs it to its end.

**What a pass is worth.** These programs take no input, so each is one comparison of one byte, for one index. Most check themselves
and give another status if something is wrong. The other 73 ran 886 of the 927 functions in their PTX, and are small: 32 to 47,275
instructions, half of them under 157. None of them panics. An `asm fn` has a body in Rattle too, and that is what is
compiled, so nothing here is about its machine code.

**Does it notice a wrong result?** With one instruction changed throughout the PTX, programs that had passed were wrong:

| Changed | Into | Wrong |
|---|---|---|
| `mul.lo.u32` | `add.u32` | 4 |
| `setp.lt.u64` | `setp.le.u64` | 4 |
| `add.u64` | `sub.u64` | 12 |
| `setp.eq.u32` | `setp.ne.u32` | 29 |

**The CPU's answers.** The converted program gave upstream's status, and its output where upstream has one, for all but four, which
were not run: `assuming` needs C code, and three of `linux/` need a network of their own. All four are refused. The machine had AVX-512, which a few of the programs need.

Nothing here ran on a GPU.

Rerun: `scripts/build_rattle_ptx.sh`, then `python3.13 tests/upstream/run.py` (half a minute on 4 cores). It fails if a result is wrong
or `results.tsv` differs. `scripts/check.sh` doesn't run it.

## E91. What rattle-ptx refuses in upstream's programs (M4)

The 222 refused programs of E90, by cause. "Alone" counts the programs that have no other cause.

| Cause | Programs | Alone |
|---|---|---|
| Printing and formatting | 90 | 12 |
| Files, streams and system calls | 24 | 12 |
| The heap | 126 | 11 |
| `dyn` | 45 | 5 |
| Threads and locks | 33 | 5 |
| Function pointers | 24 | 4 |
| Bulk copies, fills and comparisons | 69 | 2 |
| Statics that point to statics | 37 | 2 |
| Alignments above 16 bytes | 2 | 2 |
| A type with no layout | 2 | 2 |
| A trait's constant from a parameter | 2 | 1 |
| A `switch` on 128 bits | 1 | 1 |
| Float remainders | 1 | 1 |
| Foreign functions | 1 | 1 |
| Statics that a thread can write | 33 | 0 |
| `async` | 24 | 0 |
| Atomics | 20 | 0 |
| SIMD | 19 | 0 |
| Thread locals | 10 | 0 |
| Comparing types (`Any`) | 3 | 0 |
| Large array repeats | 1 | 0 |

61 programs have one cause. Most of the others have several, so the causes free more together:

| Causes gone | Programs freed | Of the 26 in `first_programs` |
|---|---|---|
| The heap, printing and formatting | 26 | 2 |
| ... and bulk copies | 49 | 11 |
| ... and statics that point to statics | 71 | 13 |
| ... and `dyn` | 96 | 17 |
| ... and SIMD | 111 | 26 |
| `async` and statics that a thread can write, without the others | 10 | 0 |
| All the constructs, with none of the four services | 39 | 0 |

**How the causes are counted** (`tests/upstream/causes.py`). Four of them, the heap, printing, files and threads, are services of the
library, whose code has many refused constructs of its own: statics that a thread can write, atomics, thread locals and system
calls for the heap alone. What the library reaches only through such a service counts as the service. So "bulk copies" means those outside the services,
and a version of the service for a GPU is assumed to need nothing that is refused. The calls are those in the PTX, which rattle-ptx writes even if it refuses something.
Where rattle-ptx says only "this intrinsic" or "this rvalue", the function's MIR says which.

- **The counts are a lower bound.** What a `dyn` call, a call through a pointer or an `async` block leads to isn't compiled, so more may be refused once those work.
- rattle-ptx compiles all that the kernel leads to, so a cause may be in code that never runs.
- The two types with no layout are futures that hold themselves. Upstream expects both to abort.

Rerun: as E90, which prints these tables. `out/upstream/refusals.txt` then has every refusal, in rattle-ptx's words.

## E100. An unproven `f32` kernel for a speed test (M7)

`experiments/f32_speed` has a pixel kernel with the formulas of upstream's `fast`, for one ray in place of eight, and no contract and no proof. It is built twice from
one source, with `f32` and with `f64`, to be timed beside `golden/pixel.ptx`. Its README says what differs. **It hasn't run on a GPU yet, so there is no time here.**

| Check | Result |
|---|---|
| rattle-ptx | nothing refused: 104 functions with `f32`, 80 with `f64` |
| ptxas 12.9, for sm_75 and sm_89 | accepts both without warnings. No loop with a call changes a uniform register (`tools/uniform.py`) |
| The simulator, pixels 0, 2285 and 2395 of `stairs` at 64×48 | the CPU's bytes, for both |
| `run.sh` on the fake driver | passes with the right pictures, and fails with one wrong byte |

**The pictures,** all from the CPU at 320×240: of `f32` and `f64`, more than 99.9% of the bytes are the same, and the largest difference is 3. Of `f32` and `golden/`, 92.5% are the same, and the largest is 16.

**What the simulator counts,** for pixel 2285 (pixel 0 has the same shares, to 0.1%):

| Kernel | PTX instructions | `f64` arithmetic, with roots |
|---|---|---|
| `golden/pixel.ptx` | 38.1 million | 4.0% |
| new, `f64` | 32.0 million | 3.2% |
| new, `f32` | 32.0 million | 85 instructions, for five sines |

So most of what runs isn't arithmetic, and nothing here says how much faster `f32` is.

Rerun: `experiments/f32_speed/build.sh`, and on a machine with an NVIDIA GPU `experiments/f32_speed/run.sh`

## E101. Two reported faults of NVIDIA's compiler

The Rattle Foundation's tests (github.com/rattle-foundation/rattle at `f71a64f2b`, `rattle/tests/ptx/README.md`) report three pieces of code that an RTX 5070 Ti with driver 621.47 gets wrong, and right without the
driver's optimizer, and say that ptxas 13.5 does the same. That is the driver version of E28. Two of the three are small, and are tried here with ptxas 12.9.86, for sm_89, by reading the machine code:

| Code | As a whole kernel by hand | As rattle-ptx writes it |
|---|---|---|
| `x.abs() >= -1.0`, false for a NaN | **wrong with `abs.f32`**: the kernel stores 1 and never loads `x`. Right with `and.b32` in place of `abs.f32`, and with `-O0` | right: the comparison is there |
| `(x \| 1) * (x \| 1) & 1`, always 1 | right: it stores 1 | right |

- **rattle-ptx never writes `abs.f32`,** since MIR says what `abs` does to a NaN's sign (DESIGN.md, 4.4). That avoids this fault too, which nobody knew then.
- The same comparison is missing for sm_75, sm_86 and sm_90.
- **Not known:** what the driver on the RTX 4080 SUPER does. `experiments/f32_speed/run.sh` asks it, with the optimizer and without. The third fault needs that project's random kernels, and wasn't tried.
- It is a fault in what C25 and C26 assume, for an instruction that no proof here has.

Rerun: `ptxas -arch=sm_89 -o out/bare.cubin experiments/f32_speed/faults/bare_nan_compare.ptx && nvdisasm -c out/bare.cubin`, which has no `FSETP`; with `-O0` it has one.

## E102. The speed test on a GPU: the unproven `f32` kernel is 62 times as fast (M7)

`experiments/f32_speed/run.sh` at commit `fede7fc`, on the machine of E28. The project's owner ran it. From the report:

```
date    2026-12-25T04:12Z
commit  fede7fc
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

Faults of the compiler in the driver  optimizer   without it
  nan_compare                         right       right
  odd_square                          right       right
  bare_nan_compare                    WRONG       right
  bare_nan_compare_bits               right       right
  bare_odd_square                     WRONG       right

stairs 64x48     median s      least       most   times as fast as old_f64
  old_f64           2.523      2.410      2.555   1.00
  new_f64           0.229      0.227      0.230   11.02
  new_f32           0.081      0.080      0.084   31.15

stairs 320x240   median s      least       most   times as fast as old_f64
  old_f64          16.011     15.370     16.114   1.00
  new_f64           1.299      1.273      1.336   12.33
  new_f32           0.259      0.254      0.264   61.82

Every picture is the CPU's, byte for byte.
```

- **At 320×240, `f32` alone gives 5.0 times** (`new_f64` to `new_f32`), and the new formulas and the loop 12.3 times (`old_f64` to `new_f64`). At 64×48 it is 2.8 and 11.0 times.
- **The simulator didn't foretell the second.** It counts 16% fewer instructions for `new_f64` than for `golden/pixel.ptx` (E100). Which of the changes matters, no recursion, less work for each hit, shorter shadow rays or
  the table of sines, hasn't been measured.
- Each median is of three runs, each from another start, and the most is at most 6% above the least. That is enough for these factors.
- **`new_f64` and `new_f32` have no proof.** Both also have the wider tolerance of 3e-5. So this compares a proved kernel with two unproven ones, and says nothing of another ray tracer.
- **The driver has both faults of E101.** `abs.f32` compared with -1 is true for all 8 NaNs. The last bit of an odd number's square is 0 for all 16 numbers, which ptxas 12.9 gets right. Both are right without the optimizer, so ptxas 12.9 doesn't
  stand for the driver.
- **rattle-ptx's own form of both was right.** For `abs` that is because it clears the sign bit. For the square it writes the same three instructions as the wrong kernel, but with a function around the product, and nothing says that this always helps.
  The model of `refinement/` has these three instructions, so a proof wouldn't notice (CLAIMS.md, C26).

Rerun, on a machine with an NVIDIA GPU: `experiments/f32_speed/run.sh`

## E103. Upstream's proofs about shapes hold for one lane (M7)

Upstream's `fast` computes with eight `f32`s at a time, which rattle-ptx refuses. Its contracts speak of one lane, for every lane. So a crate `lanes` with one value in place of eight, and upstream's own contracts,
might leave the proofs as they are. `experiments/one_lane/check.py` makes that crate and cuts `fast` down to rays and shapes, all from upstream's text:

| Crate | What changed | Rattle's theorem and typing steps |
|---|---|---|
| `lanes` | `MaybeNan<f32>`, `bool` and `usize` in place of vectors. 14 functions that tell lanes apart are gone. No contract that is left has changed, and no proof is written by hand | pass |
| `fast` | 22 files as upstream has them, and 8 cut, of which none has a new lemma. The code: where a ray is aimed, meets a ball or a block, and lands on it, with a box around each shape, and a thing's surface | pass |

So about 2,000 lines of proof hold for one lane. They check in seconds.

**Broken on purpose,** in eight ways, one at a time: a sign in the test of a ball or a block, a smallest chord of 0, boxes that are too large, directions that can be 0, a rounded gloss, `<=` in place of `<`, and a `mul_add` that rounds twice.
Each is refused at the theorem.

**On a GPU:** a kernel that aims a ray at a ball or a block, meets it and lands on it with this code gives PTX with 60 functions, nothing refused and no `f64`, and ptxas 12.9 accepts it. That was tried once by hand. It hasn't run anywhere.

**Not covered:**

- The dice, the camera, a whole path, the mean of a pixel, and the search for the nearest thing. In `fast` these proofs speak of packets, of 256 throws or of the tree. `plain` has some of them for `f64` and 289 throws.
- A verdict. There is no program yet, so Rattle checked two libraries and not all that is below them.
- `experiments/f32_speed`. Its formulas are near these, but it isn't this code.
- Anything of PTX. `refinement/` has no `f32`.

Rerun: `experiments/one_lane/check.py --broken` (a little over a minute on 4 cores)

## E104. An `f32` pixel kernel with a proof of its contract (M7)

`kernels/f32_pixel` has a kernel `fn(&World, u32) -> Color` in `f32`. Its contract is that of `plain_gpu::pixel_kernel` with a slack of 3/100,000 in place of 1/1,000,000,000, and the same 289 throws. It
says `∥ result ∈ … ∥₁` where the other says `result ∈ …`, as upstream's `fast` does.

| Check | Result |
|---|---|
| Rattle, a program that calls the kernel | a verdict with no axioms |
| rattle-ptx, on that verdict's MIR | 166 functions, nothing refused, no recursion |
| ptxas 12.9, for sm_75 and sm_89 | no warnings, and 1,776 bytes of stack for a thread. No loop with a call changes a uniform register |
| The simulator, pixels 0, 2285 and 2395 of `stairs` at 64×48 | the CPU's bytes |
| The CPU's picture against `new_f32` of E100 | the same bytes at 64×48, and 2 of 230,400 differ, by 1, at 320×240 |

**Broken on purpose,** in six ways, one at a time, all in the code that is new here: the first thing is never tried, the sun has the sky's color, one path is missing, the tone curve is that of 256 paths, a bounce takes another's die, and the
table of sines is a little off. Each is refused at the theorem. E103 has eight more for the shapes.

**What carried over.** Upstream's `fast` proves one lane of a packet at a time, so its proofs of a path hold as they are but for the number of a throw. The sum had room for 289 in a row in place of 256 in eight lanes. New are the search
for the nearest thing without a tree, the table of dice for `plain`'s pattern, and the loop over bounces.

**It runs more instructions than the speed test's kernel:** 98.7 million steps of the simulator for pixel 2285, where `new_f32` takes 37.9 million and `golden/pixel.ptx` 43.0 million. (E100 leaves out labels and declarations, so its counts are lower.) It has a
struct for each float, and a ray with more than eight numbers is in memory. What that costs on a GPU isn't known.

**Not covered:** a GPU, the launch, and that the PTX does what the MIR says.

Rerun: `kernels/f32_pixel/check.py --broken`, then `kernels/f32_pixel/make_gpu_files.py`, and on a machine with an NVIDIA GPU `experiments/f32_speed/run.sh`

## E105. The proved `f32` kernel on a GPU: 24 times as fast (M7)

`experiments/f32_speed/run.sh` at commit `3349319`, on the machine of E28. The project's owner ran it. From the report:

```
date    2026-12-25T04:48Z
commit  3349319
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

stairs 64x48     median s      least       most   times as fast as old_f64
  old_f64           2.468      2.375      2.569   1.00
  new_f64           0.232      0.224      0.245   10.64
  new_f32           0.080      0.079      0.084   30.85
  proved_f32        0.259      0.254      0.267   9.53

stairs 320x240   median s      least       most   times as fast as old_f64
  old_f64          17.056     16.285     17.848   1.00
  new_f64           1.312      1.284      1.339   13.00
  new_f32           0.259      0.246      0.278   65.85
  proved_f32        0.705      0.701      0.711   24.19

Every picture is the CPU's, byte for byte.
```

- **The proved `f32` kernel (E104) renders 320×240 in 0.705 s,** where `golden/pixel.ptx` takes 17.1 s. Both have a proof of their contract by Rattle. The slack is 3e-5 in place of 1e-9, and only the `f64` one has a proof
  from MIR to PTX.
- **It takes 2.7 times as long as `new_f32`,** whose picture is the same but for 2 bytes. The simulator has 2.6 times as many steps. For pixel 0, 64% of the instructions move arguments and results of calls, most of them of functions that do one operation on one
  float, and 1.5% are arithmetic. The accesses to memory are 1.9 times as many. Which of these costs the time isn't measured.
- The faults of the driver are as in E102.

Rerun, on a machine with an NVIDIA GPU: `experiments/f32_speed/run.sh`

## E106. ptxas inlines nothing, and upstream's optimizer does (M7)

**ptxas 12.9 keeps every function that rattle-ptx writes.** The machine code of E104's PTX for sm_89 has all 166 of them, and that of `new_f32` all 104. So each sum of two floats that is a method is a call on the GPU. The PTX ISA has no
directive that asks for inlining, and ptxas refuses `.FORCE_INLINE`, which it has for code of its own.

**Upstream's MIR optimizer inlines.** `tools/mir_optimize` runs it over a verdict's MIR and writes the same kind of file, which rattle-ptx compiles as before. Upstream proves of the optimizer that if the program is safe then so is the
new one, which does only what the old one may do (`optimizing_composes`, `compiler/backend/passes/optimize/README.md`). That was read, and its proof wasn't checked here. The result is the same from run to run.

**The boxes are made once.** `World` has a box for each thing, where the kernel of E104 made it again for each ray. The kernel's contract is the same but for the type `World<l>`, and the program has a verdict with no axioms. A seventh broken version, which takes a ball for a block, is refused too.

| Kernel, pixel 2285 of `stairs` at 64×48 | Functions in the PTX | Steps in the simulator |
|---|---|---|
| `golden/pixel.ptx` | 88 | 43.0 million |
| the same, optimized | 5 | 18.5 million |
| `f32`, as in E104 | 166 | 98.7 million |
| `f32`, with the boxes | 168 | 62.7 million |
| `f32`, with the boxes, optimized | 5 | 10.4 million |

All give the CPU's bytes there, for this pixel and one or two more. ptxas accepts them for sm_75 and sm_89 without warnings, and no loop with a call changes a uniform register.

**What it does to the claims:**

- `golden/pixel.ptx` and all proofs of `refinement/` are as they were. The optimizer is a step of its own, and off unless one runs it.
- An optimized kernel's MIR isn't what the verdict covers. That it does the same rests on upstream's theorem about the optimizer, and on this build of it, as trusted as rattle-ptx. `refinement/` could still prove that the PTX does what the optimized MIR says.

**Not known yet:** how fast any of it is on a GPU.

Rerun: `tools/mir_optimize/build.py`, `kernels/f32_pixel/check.py --broken`, `kernels/f32_pixel/make_gpu_files.py`. On a machine with an NVIDIA GPU: `experiments/f32_speed/run.sh`

## E107. The optimized `f32` kernel on a GPU: 324 times as fast (M7)

`experiments/f32_speed/run.sh` at commit `280a9d9`, on the machine of E28. The project's owner ran it. From the report:

```
date    2026-12-25T05:10Z
commit  280a9d9
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

stairs 64x48     median s      least       most   times as fast as old_f64
  old_f64          2.6800     2.4770     2.7210   1.00
  optimized_f64    1.4460     1.3690     1.4560   1.85
  new_f64          0.2280     0.2270     0.2300   11.75
  new_f32          0.0800     0.0800     0.0810   33.50
  proved_f32       0.1480     0.1470     0.1520   18.11
  optimized_f32    0.0160     0.0160     0.0170   167.50

stairs 320x240   median s      least       most   times as fast as old_f64
  old_f64         15.8830    14.9850    15.9350   1.00
  optimized_f64    5.7700     5.7500     6.1540   2.75
  new_f64          1.2650     1.2640     1.2960   12.56
  new_f32          0.2610     0.2550     0.2760   60.85
  proved_f32       0.3480     0.3470     0.3930   45.64
  optimized_f32    0.0490     0.0480     0.0550   324.14

Every picture is the CPU's, byte for byte.
```

- **`optimized_f32` renders 320×240 with 289 paths for each pixel in 0.049 s.** It is what upstream's optimizer and rattle-ptx make of the MIR that a verdict covers. Its contract has 3e-5 of slack where `golden/pixel.ptx` has 1e-9.
- **At 320×240, the optimizer gives 7.1 times** (`proved_f32` to `optimized_f32`), and 2.75 times for the `f64` kernel. The boxes that are made once give about 2.0 times, from 0.705 s in E105, which was another run.
- The optimized `f32` kernel is 5.3 times as fast as `new_f32`, which wasn't optimized.
- `launcher/gpu_run` prints milliseconds, so the 64×48 time of `optimized_f32` is good to about 6%.
- The faults of the driver are as in E102. The scene has 27 things and no BVH, and there is no other ray tracer here to compare with.

Rerun, on a machine with an NVIDIA GPU: `experiments/f32_speed/run.sh`

## E108. `f32` in the model of PTX, and the optimized kernel's PTX proved (M7)

**`refinement/` has `f32`.** The project's owner agreed to this change of four trusted files. `Syntax`, `Text`, `Machine` and `Abi` have the `.f32` forms of what they had for `.f64`: registers, constants, loads, stores, calls, `add`, `sub`, `mul`,
`div`, `sqrt`, `fma`, comparisons, moves to and from the bits, conversions from and to integers, and between the two sizes. No rule for `.f64` has another text. The new ones follow the PTX ISA 9.5 as read on NVIDIA's site: `.rn` is IEEE 754's rounding, subnormals are kept without `.ftz`,
and which NaN comes out is unspecified, so the model leaves it open. The checker and its proof hold for either format. AnTT accepts all 1,881 declarations, with no axioms.

The checker takes three more things, and none of them touches a trusted file: `&` and `!` on `bool`, and a NaN without bits that goes from a register into the frame.

**The optimized `f32` kernel's PTX has a proof.** `kernels/f32_pixel/prove_ptx.py` checks the theorem from nothing and then what rattle-ptx writes:

```
  proved, with no axioms: 5 functions, 5892 instructions, and the entry
  74 of 74 wrong versions refused
```

The wrong versions have one thing changed in one instruction of each kind on floats in the code: another operation, a wrong operand, or a wrong constant or offset. Of the kernel that isn't optimized, 153 of the 159 functions have a proof.

**What it rests on:** the MIR is what upstream's optimizer made of the verdict's (E106). That step has upstream's theorem, which was read and not checked here, and an unproved build. The model's rules are an assumption about ptxas, the driver and the GPU, as for `.f64`. Nothing is proved of the launch.

**The kernel changed for it.** `World` has the surface of each thing too, made once, with a proof. Before, the kernel copied a whole `Thing` at each hit, by an address that the checker doesn't follow. The contract is the same, the verdict has no axioms, eight broken versions are refused, and
the pictures of `stairs` at 64×48 and 320×240 have the bytes that they had. In the simulator, pixel 2285 takes 10.0 million steps, 3% fewer than in E106.

**The model and the simulator agree** on 700 random functions with all 295 kinds of instructions, 59,526 steps in all (`tests/refinement/model.py`), and with seven other seeds on 4,900 more. All broken models are found, 18 of them about `.f32`, such as a sum rounded twice, a fused product rounded before its sum, and
an integer that becomes an `f64` on its way to `f32`. `tests/gpu_model/programs.tar.gz` has 539 such programs for a GPU, which record 30,886 results. ptxas 12.9 accepts them.

**Not known yet:** whether a GPU agrees with the rules for `.f32`, and how fast the changed kernel is.

Rerun: `tools/mir_optimize/build.py`, `kernels/f32_pixel/check.py --broken`, `kernels/f32_pixel/prove_ptx.py`, `tests/refinement/model.py out/model`. On a machine with an NVIDIA GPU: `tests/gpu_model/run.sh` and `experiments/f32_speed/run.sh`

## E109. A GPU agrees with the rules for `f32`, and runs the proved PTX (M7)

Both at commit `2f93145`, on the machine of E28, an RTX 4080 SUPER with driver 621.47. The project's owner ran them.

**`tests/gpu_model/run.sh`:** the 539 random programs of E108, with every `.f32` instruction that the model has.

```
date      2026-12-25T06:06Z
programs  1b69ee65081d6b8a
the control fails, as it has to
539 programs PASS, 0 FAIL, 69357 results, 232 s
ALL 539 PASS
```

**`experiments/f32_speed/run.sh`:** `optimized_f32` is the PTX that has a proof (C36).

```
date    2026-12-25T06:11Z

stairs 64x48     median s      least       most   times as fast as old_f64
  old_f64          2.3960     2.3420     2.5680   1.00
  optimized_f64    1.3870     1.2970     1.4620   1.73
  new_f64          0.2340     0.2140     0.2350   10.24
  new_f32          0.0820     0.0750     0.0890   29.22
  proved_f32       0.1410     0.1400     0.1480   16.99
  optimized_f32    0.0150     0.0140     0.0150   159.73

stairs 320x240   median s      least       most   times as fast as old_f64
  old_f64         15.7100    14.9250    16.8390   1.00
  optimized_f64    5.9640     5.7300     6.6920   2.63
  new_f64          1.3000     1.2700     1.3160   12.08
  new_f32          0.2370     0.2330     0.2590   66.29
  proved_f32       0.3060     0.3050     0.3220   51.34
  optimized_f32    0.0400     0.0400     0.0440   392.75

Every picture is the CPU's, byte for byte.
```

- **At 320×240, `optimized_f32` takes 0.040 s, where E107's took 0.049 s.** The kernel now makes each thing's surface once. These are two runs, and `gpu_run` prints milliseconds.
- The faults of the driver's compiler are as in E102: two sequences of instructions go wrong that rattle-ptx didn't write here. The 539 programs don't show them, since each instruction in them starts from values that the compiler can't know.

Rerun, on a machine with an NVIDIA GPU: `tests/gpu_model/run.sh`, `experiments/f32_speed/run.sh`

## E110. The launch's proof with `f32` in the model (M6, M7)

M6's proofs rest on the four files that E108 changed, so all of them were made again.

- **One trusted file changed,** with the project's owner's consent. `launch/thread/Statement.antt` has the PTX of `double` as a term, which now also says that it declares no `%f` (`f_count = 0;`). The claim is the same.
- `Following`, `Resting` and `Touching` have a clause for each new instruction, and the two examples a value for the new registers. None of these is trusted. `launch/thread/check.py` accepts the whole and refuses its 67 wrong versions.
- With the library proved from source again, `launch/ray_tracer/unfinished/link.sh` had `antt-core` check the final theorems. It accepts them all with the axioms that they had: excluded middle for `Final.launch_pixels`, and none for the others.

All of this is about the `f64` kernels. Nothing is proved of a launch of the `f32` kernel.

Rerun: `launch/thread/check.py out/refinement OUT_DIR`, and `launch/ray_tracer/unfinished/README.md`

## E111. A speed test for a tree, built and not yet run on a GPU (M7)

`experiments/bvh_speed` has the proved `f32` kernel's source with a tree in place of the loop over every thing: `tree_2` and `tree_4` with a builder of its own, and
`tree_8` with the tree that upstream's `fast` builds. **They are unproven.** Each went through upstream's MIR optimizer, as `optimized_f32` did. ptxas 12.9 accepts all three for sm_75 and sm_89 without warnings.

On the CPU, 4 cores:

| | `stairs` 64×48, 27 things | `town` 64×48, 6,251 things |
|---|---|---|
| Bytes that differ from the proved kernel's picture, of 9,216 | 0 for all three | `tree_2` 16, `tree_4` 12, `tree_8` 14, each by 1 of 255 |
| Time for `town`, the loop and a tree | | 48.7 s and 0.5 s |

- At 320×240, of 230,400 bytes, `stairs` differs in 3, by up to 3, for `tree_2` alone. `town` differs in 344, 227 and 215, by up to 6.
- **The differences are ties.** For 128 of the pixels of `town` at 64×48, each ray also went through the loop: 573,280 rays for each tree. The time that a ray meets something is the same to the bit for all of them, and for 491, 368 and 311 it is another thing at that same time.
  This was a changed copy of the kernel, which isn't in the repository.
- **The simulator gives the CPU's bytes** for pixels 1700 and 2285 of both scenes at 64×48, for all three.
- **The stack:** each has 64 entries. At 32×24, with one pixel of 8, no ray needs more than 24. With 6 entries more than 5,000 rays of `town` run out in each tree and try every thing, and the picture stays the same. This is a sample, and no bound.
- `run.sh` passes on `tests/launcher/fake_cuda.c` for both scenes, and fails if one bit is wrong. `gpu_run` now prints microseconds, and takes 16 regions in place of 8.

Nothing here says how fast a tree is on a GPU.

Rerun: `experiments/bvh_speed/build.py --quick`, and on a machine with an NVIDIA GPU `experiments/bvh_speed/run.sh`

## E112. A GPU runs the trees: much faster on a big scene, slower on a small one (M7)

`experiments/bvh_speed/run.sh` at commit `a8d8575`, on the machine of E28. The project's owner ran it. From the report:

```
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

stairs 64x48     median s      least       most   times as fast as loop
  loop            0.01511    0.01395    0.01645   1.00
  tree_2          0.04270    0.04184    0.04511   0.35
  tree_4          0.03712    0.03648    0.03884   0.41
  tree_8          0.04314    0.04145    0.04471   0.35

stairs 320x240   median s      least       most   times as fast as loop
  loop            0.04338    0.04255    0.04542   1.00
  tree_2          0.30932    0.29106    0.33594   0.14
  tree_4          0.31461    0.29636    0.33918   0.14
  tree_8          0.75822    0.71460    0.80233   0.06

town   64x48     median s      least       most   times as fast as loop
  loop            9.60231    9.38111    9.70023   1.00
  tree_2          0.23246    0.22820    0.24539   41.31
  tree_4          0.20388    0.19933    0.21048   47.10
  tree_8          0.24946    0.23136    0.26293   38.49

town   320x240   median s      least       most   times as fast as loop
  loop           17.58845   17.51887   17.77012   1.00
  tree_2          1.11255    1.02979    1.13273   15.81
  tree_4          0.93234    0.86141    0.93751   18.86
  tree_8          1.40259    1.30735    1.44164   12.54

Every picture is the CPU's, byte for byte.
```

**The likely cause of the slow `stairs`:** each ray made its own stack. That wrote all 64 entries and copied them once more, before the ray looked at a box. In the simulator, for pixel 2285 of `stairs` at 64×48:

| | Instructions | Loads and stores of the thread's own frame |
|---|---|---|
| `loop` | 9.7 million | 476,000 |
| `tree_4` as it was timed | 8.5 million | 1,047,000 |
| `tree_4` now | 7.6 million | 252,000 |
| `tree_8` as it was timed, and now | 9.7 and 8.9 million | 1,258,000 and 456,000 |

So the kernels changed after this run. A pixel makes one stack for all its rays, as upstream's `fast` does, a ray stays in registers, and the narrow trees go to the nearest box without a turn on the stack. **The changed kernels haven't run on a GPU**, so that this was the cause isn't shown yet.

What E111 says of the first version was checked again for the changed one. The simulator gives the CPU's bytes for the same pixels. The time that a ray meets something is the loop's for all of 573,280 rays for each tree, and 116, 179 and 311 of them meet another thing at that time.
Of the 230,400 bytes of `town` at 320×240, 13, 112 and 215 differ from the loop's, by up to 6. No ray of the sample needs more than 24 entries.

Rerun, on a machine with an NVIDIA GPU: `experiments/bvh_speed/run.sh`

## E113. The proof of PTX covers a tree, with its stack in the frame (M7)

The question was whether the proof that rattle-ptx writes can cover a kernel with a tree. Its stack is an array in the thread's frame, written and read at places that the code computes.

**AnTT accepts the proof for `tree_2` and `tree_4`, with no axioms:** 9 functions each, and the `.entry`. Nothing in `refinement/` or rattle-ptx changed, so no trusted file did. The kernels had to change, in what the checker doesn't cover:

| It has no | So the kernel has |
|---|---|
| overflow check of a product of two `usize` | an array for each node, so that no index is multiplied |
| `None` as an argument, for the panic of an index out of bounds | `get`, and a ray that tries every thing if there is nothing there |
| `u32 as usize` as ordinary Rust compiles it | the search in Rattle's dialect, where the cast is another one |

**`tree_8` is refused.** The checker stops at the store of an entry of its stack, a `usize` and an `f32` with 4 bytes of padding. With a field in place of the padding it stops at the same store. To cover it takes a change to the checker, which isn't trusted.

- The contract of these kernels is still **unproven**. This is about the step from optimized MIR to PTX alone.
- No wrong version was tried here. `kernels/f32_pixel/prove_ptx.py` does that for the same checker and another kernel.
- The changed kernels give the pictures of E112's second version, byte for byte, and pass its other checks again: the simulator for the same pixels, the 573,280 rays, and the stack.
- For pixel 2285 of `stairs` at 64×48, `tree_4` now takes 7.0 million steps in the simulator, where the version of E111 took 8.7 million and the loop takes 10.0 million. **It hasn't run on a GPU.**

Rerun: `experiments/bvh_speed/build.py --quick`, then `experiments/bvh_speed/prove_ptx.py`

## E114. A GPU runs the changed trees: 31 times as fast on a big scene, and no slower on a small one (M7)

`experiments/bvh_speed/run.sh` at commit `8eac1e9`, on the machine of E28. The project's owner ran it. From the report:

```
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

stairs 64x48     median s      least       most   times as fast as loop
  loop            0.01347    0.01280    0.01478   1.00
  tree_2          0.01961    0.01891    0.02150   0.69
  tree_4          0.01531    0.01516    0.01599   0.88
  tree_8          0.02256    0.02194    0.02270   0.60

stairs 320x240   median s      least       most   times as fast as loop
  loop            0.04019    0.03856    0.04186   1.00
  tree_2          0.04760    0.04581    0.04927   0.84
  tree_4          0.03604    0.03535    0.03630   1.12
  tree_8          0.04833    0.04720    0.05055   0.83

town   64x48     median s      least       most   times as fast as loop
  loop            8.82530    8.79272    8.86749   1.00
  tree_2          0.13898    0.13792    0.13944   63.50
  tree_4          0.11446    0.11393    0.11641   77.10
  tree_8          0.17006    0.16969    0.17294   51.90

town   320x240   median s      least       most   times as fast as loop
  loop           17.10023   16.35762   17.29423   1.00
  tree_2          0.64972    0.63327    0.67477   26.32
  tree_4          0.55163    0.54909    0.56179   31.00
  tree_8          0.60668    0.58884    0.62134   28.19

Every picture is the CPU's, byte for byte.
```

- **`tree_4` is the fastest tree in all four.** The headline is about 320×240: at 64×48 it takes 14% longer than the loop on `stairs`.
- On `stairs` at 320×240 `tree_4` took 0.315 s in E112 and takes 0.036 s now. Two things changed since: one stack for a pixel (E112), and the code that the proof of PTX covers (E113). Which gave how much wasn't measured.
- `tree_8` differs from the others in its builder, its layout and its order of visits, and not only in its width.
- **The `tree_` kernels are unproven.**

Rerun, on a machine with an NVIDIA GPU: `experiments/bvh_speed/run.sh`

## E115. Two changes to `tree_4`, built and not yet run on a GPU (M7)

`experiments/bvh_speed` has three variants of `tree_4`, **unproven** as it is: `tree_4_stack32` with 32 entries in the stack in place of 64, `tree_4_small` with a node in 64 bytes in place of 112, and `tree_4_both`.
A scene's coordinates have 16 bits, so a small node has two in a word. The boxes of things are the same to the bit, and those of nodes a little larger. The builder checks both for each box that it makes. `tree_4.ptx` is the file that E114 timed.

- **AnTT accepts the proof from optimized MIR to PTX for all three,** with no axioms, for 9 functions and the `.entry` each. Nothing in `refinement/` or rattle-ptx changed.
- The CPU's pictures are `tree_4`'s, but for 3 bytes of 230,400 of `town` at 320×240 with small nodes, by up to 2. Of 573,280 rays, as in E111, all meet something at the same time as in the loop, and 186 meet another thing at that time. That was with small nodes that load each word twice, and the pictures stayed the same without that.
- None of these rays needed more than 32 entries. In the frame, `ptxas` counts 2,272 bytes for a thread in place of 2,784.
- In the simulator, all four give the CPU's bytes for pixel 2285 at 64×48 in both scenes. Its instructions for `town`:

| | All | Loads from the scene |
|---|---|---|
| `tree_4`, `tree_4_stack32` | 12.5 million | 353,000 |
| `tree_4_small`, `tree_4_both` | 16.1 million | 230,000 |

So small nodes load less and compute more, and only a GPU can say which counts.

Rerun: `experiments/bvh_speed/build.py --quick`, `experiments/bvh_speed/prove_ptx.py`, and on a machine with an NVIDIA GPU `experiments/bvh_speed/run.sh`

## E116. A GPU times the two changes, and `tree_4` stays as it is (M7)

`experiments/bvh_speed/run.sh` at commit `22ed9be`, on the machine of E28. The project's owner ran it. From the report:

```
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

stairs 64x48       median s      least       most   times as fast as tree_4
  tree_4            0.01530    0.01513    0.01684   1.00
  tree_4_stack32    0.01498    0.01484    0.01644   1.02
  tree_4_small      0.02424    0.02417    0.02531   0.63
  tree_4_both       0.02384    0.02380    0.02526   0.64

stairs 320x240     median s      least       most   times as fast as tree_4
  tree_4            0.03519    0.03458    0.03544   1.00
  tree_4_stack32    0.03485    0.03441    0.03714   1.01
  tree_4_small      0.05147    0.05080    0.05233   0.68
  tree_4_both       0.05139    0.05075    0.05177   0.68

town   64x48       median s      least       most   times as fast as tree_4
  tree_4            0.11153    0.11088    0.11378   1.00
  tree_4_stack32    0.11280    0.11175    0.11642   0.99
  tree_4_small      0.12288    0.12147    0.13461   0.91
  tree_4_both       0.12338    0.12234    0.13356   0.90

town   320x240     median s      least       most   times as fast as tree_4
  tree_4            0.51408    0.50128    0.52406   1.00
  tree_4_stack32    0.51332    0.50892    0.54147   1.00
  tree_4_small      0.34547    0.34216    0.35854   1.49
  tree_4_both       0.34407    0.33783    0.36420   1.49

Every picture is the CPU's, byte for byte.
```

The rule was set before the run: a change stays if `town` at 320×240 is at least 10% faster, `stairs` isn't slower, and AnTT accepts the proof of the PTX.

- **Small nodes don't pass.** `town` at 320×240 is 1.49 times as fast, but `stairs` takes 46% to 58% longer, and `town` at 64×48 10% longer.
- **A stack of 32 entries doesn't pass.** It changes no time by more than 2%.

So `tree_4` is the kernel to prove, as E114 timed it. Small nodes may be worth another look for big scenes alone.

Rerun, on a machine with an NVIDIA GPU: `experiments/bvh_speed/run.sh`

## E117. The `f32` kernel with a tree has a proof of its contract (M7)

`kernels/bvh_pixel` is `tree_4` of `experiments/bvh_speed`, as frozen in E116, with what a proof needs. Its contract is that of `kernels/f32_pixel` (C35), with the same 289 throws and 3/100,000 of slack. `check.py` compares the text of the contract and of the specs
that it speaks of with that kernel's.

| Check | Result |
|---|---|
| Rattle, a program that calls the kernel | a verdict with no axioms |
| rattle-ptx on that verdict's MIR, and on what upstream's optimizer makes of it | 179 and 6 functions, nothing refused |
| ptxas 12.9 on both, for sm_75 and sm_89 | no warnings |
| Eleven broken versions | each refused at the theorem |
| Trees with one thing wrong, for `stairs` and `town` | 195 of 195 and 865 of 865 rejected by the proved check, on the CPU |
| The trees of the unproved builder, 13 and 2,750 nodes | taken |

**The builder isn't proved.** `World::new` takes a proposed tree from anywhere, and `Tree::sealed` checks it. The proof says that a tree that passes leads to every thing of the scene that has points, through boxes that enclose it, and to nothing else. A tree that fails gives one with no
nodes. Then each ray tries every thing by the loop of E104, whose proof is as it was. So does a ray whose stack of 64 is full, or that has visited 2^20 nodes.

**Broken on purpose,** one at a time: in the check, a thing's box isn't compared, a node's box needn't be around its own, the links to nodes aren't checked, a thing may have no link, a link may go back up. In the walk, a lane is left out, too much is taken for behind the ray's end, the farther box is
forgotten, a ball is taken for a block, a ray that gives up says that it is done, and one that gave up doesn't try every thing. Some are refused because a fact that the proof names is gone, and not because AnTT found the claim false.

- **No trusted statement changed,** and nothing in `refinement/`, rattle-ptx or upstream.
- **The contract says nothing of speed.** It would hold if every tree were rejected. That these two are taken is a test.
- The program for the verdict proposes no tree. The contract is for every `World`, so for every proposal.

Rerun: `kernels/bvh_pixel/check.py --broken`, then `kernels/bvh_pixel/make_gpu_files.py`

## E118. The PTX of the kernel with a tree has a proof, and awaits a GPU (M7)

`kernels/bvh_pixel/prove_ptx.py` does for this kernel what E108 did for the one without a tree:

```
  proved, with no axioms: 6 functions, 7925 instructions, and the entry
  74 of 74 wrong versions refused
```

**The checker refused the first two versions of `push`.** It takes a store only if the address is in a register. Upstream's optimizer folds an address with an index into a store that comes right after it, and it had not done so in `tree_4`. `push` now makes the new `Way` between the two. Neither the checker nor
rattle-ptx changed.

**It does what `tree_4` does:**

- The nodes and the rest of the scene in memory, for `stairs` and `town`, are `tree_4`'s to the byte. So are the CPU's pictures, at 64×48 and 320×240. Those of `town` differ from the loop's in 4 bytes of 9,216 and 112 of 230,400, as `tree_4`'s did in E112, where a ray meets two things at the same time.
- The simulator gives the CPU's bytes for pixels 1700 and 2285 of both scenes at 64×48. Loads and stores are as many as `tree_4`'s, and all instructions 3.6% to 4.3% more:

| Pixel, at 64×48 | `tree_4` | `tree_proved` |
|---|---|---|
| `stairs` 1700 | 4,769,458 | 4,940,680 |
| `stairs` 2285 | 6,831,286 | 7,122,984 |
| `town` 1700 | 18,091,723 | 18,863,681 |
| `town` 2285 | 12,464,053 | 13,001,376 |

- `run.sh` passes for it on `tests/launcher/fake_cuda.c` for both scenes, and fails if one bit is wrong.

**Not known yet:** whether a GPU gives these pictures, and how fast. **Not proved:** that the optimized MIR does what the verdict's MIR does (E106), nor the launch.

Rerun: `kernels/bvh_pixel/check.py`, `kernels/bvh_pixel/prove_ptx.py`. On a machine with an NVIDIA GPU: `NAMES="loop tree_4 tree_proved" experiments/bvh_speed/run.sh`

## E119. A GPU runs the proved kernel with a tree: 33 times as fast as the loop on a big scene (M7)

`NAMES="loop tree_4 tree_proved" experiments/bvh_speed/run.sh` at commit `0f35e69`, on the machine of E28. The project's owner ran it. From the report:

```
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

stairs 64x48       median s      least       most   times as fast as loop
  loop              0.01294    0.01283    0.01426   1.00
  tree_4            0.01532    0.01525    0.01684   0.84
  tree_proved       0.01560    0.01549    0.01647   0.83

stairs 320x240     median s      least       most   times as fast as loop
  loop              0.03930    0.03777    0.04128   1.00
  tree_4            0.03470    0.03389    0.03506   1.13
  tree_proved       0.03917    0.03775    0.04187   1.00

town   64x48       median s      least       most   times as fast as loop
  loop              8.65491    8.51439    8.82095   1.00
  tree_4            0.11276    0.11068    0.12033   76.75
  tree_proved       0.11578    0.11326    0.12477   74.75

town   320x240     median s      least       most   times as fast as loop
  loop             16.29582   16.05950   16.71658   1.00
  tree_4            0.51608    0.49753    0.53015   31.58
  tree_proved       0.48845    0.47636    0.50442   33.36

Every picture is the CPU's, byte for byte.
```

- **On `town`, 6,251 things, the proved kernel is 75 and 33 times as fast as the loop.** On `stairs`, 27 things, it is as fast as the loop at 320×240, and takes 21% longer at 64×48.
- **Against `tree_4`,** which has no proof of its contract, it takes 5% less time on `town` at 320×240 and 13% longer on `stairs` at 320×240. At 64×48 it takes 2% and 3% longer. Why it is faster in one place and slower in another wasn't looked into.
- This compares the project's own kernels with each other. It is no baseline against CUDA or OptiX, which M7 still needs.

Rerun, on a machine with an NVIDIA GPU: `NAMES="loop tree_4 tree_proved" experiments/bvh_speed/run.sh`

## E120. Both `f32` kernels under the theorem about the whole file (M7, M11a)

M11a made a kernel's `entry_theorem` cover its complete `.ptx` file (E151). The kernel with a tree (E118) was proved on another branch, before that. After both were merged, `kernels/f32_pixel/prove_ptx.py`, which `kernels/bvh_pixel/prove_ptx.py` uses too, checks the stronger theorem for both:

| | `optimized_f32.ptx` | `tree_proved.ptx` |
|---|---|---|
| Proved, with no axioms | 5 functions, 5,892 instructions, the entry and the whole file | 6 functions, 7,925 instructions, the entry and the whole file |
| Files with something else in them than what is proved | 13 of 13 refused, each for that reason | 13 of 13 refused, each for that reason |
| Wrong versions of one instruction | 74 of 74 refused | 74 of 74 refused |

Neither `.ptx` file changed, so the GPU runs of E109 and E119 are about these files. The scripts fail if a wrong version or a wrong file isn't refused.

The proofs of `tree_2`, `tree_4` and its three variants (E113, E115) hold under the stronger theorem too, for `.ptx` files that came out as they were. No wrong versions of those were tried. Their contract stays unproven.

`scripts/check.sh --full` is GREEN on the merged tree, in 63 minutes on 4 cores.

Rerun: `scripts/check.sh --full`, or `kernels/f32_pixel/check.py`, `kernels/f32_pixel/prove_ptx.py`, `kernels/bvh_pixel/check.py`, `kernels/bvh_pixel/prove_ptx.py`. For the others `experiments/bvh_speed/build.py --quick`, then `experiments/bvh_speed/prove_ptx.py`

## E121. A CUDA baseline, built and not yet run on a GPU (M7)

`experiments/cuda_baseline` has what M7 still needs: the proved kernel with a tree beside kernels in CUDA C++. [Its README](../experiments/cuda_baseline/README.md) says what is compared, how it's timed and what it can't show. **None of the CUDA kernels is proved, and nothing here says how fast any of them is.**

On the CPU, with the same C++ that nvcc compiles:

| Check | Result |
|---|---|
| `cuda_same`, the proved kernel's algorithm by hand, and `cuda_unchecked`, without its run-time checks | the proved kernel's bytes, for `stairs` and `town` at 64×48 and 320×240 |
| `cuda_same` against new pictures by the proved kernel's own source, at 320×180, 640×360, 1280×720 and 1920×1080 | the same SHA-256, in both scenes |
| `tree_4` at 1280×720, by its own source | the same SHA-256 as the proved kernel, in both scenes |
| The three trees of `cuda_best`, ray by ray against a loop over every thing, 42,206 rays and 17,498 shadow rays for each | each meets something at the same time to the bit, and no shadow ray is wrong. 13 to 76 in a scene meet another thing at that same time |
| A tree with a link gone, or a box cut | found, in both scenes |
| The rays that `cuda_best` sends for a picture | as many as the proved kernel, to 0.0001% |
| `cuda_best`'s pictures at 320×240 | up to 0.013% of the bytes differ for `stairs`, and up to 0.55% for `town`, by up to 3 and 13 |

**The limits for `cuda_best`'s pictures** come from 20 pictures that have to pass and 30 that mustn't, before any run on a GPU. A signed mean alone would let a wrong renderer through: one whose paths take each other's dice has a mean of 0.00004 and a mean absolute error of 0.76, of 255.
Two things that share a face account for most of what differs in `town`. Which of them shows depends on the order in which a tree tries them, and upstream's spec allows either.

**What went wrong on the way.** Two of the renderers that have to fail didn't, since a thing that they left without a shadow had none that anyone sees. The control now leaves out two things, one for each scene. A picture can't tell about such a thing, and the rays do.

- **The compiler.** nvcc 13.0.88 writes PTX 9.0. NVIDIA's table gives that to driver R580 and later, and the machine of E28 has 621.47. That this driver takes these files is not tested yet. `run.py` asks it first. ptxas 12.9.86 of `scripts/setup.sh` stays as it is.
- **cuBQL** is at `02890f880bf2dadbcd91c4950ff4da1998a79c52`, Apache 2.0: two headers, unchanged, with its license. `NOTICE` names it.
- `test_run.py` runs the launcher and the statistics on a stand-in for the driver. It finds the ratios that were put there, and refuses a wrong picture, launches that disagree, a kernel that fails, PTX that the driver won't take, files that changed and a benchmark that isn't frozen.
- Nothing in `refinement/`, `launch/`, `golden/`, `kernels/`, `launcher/` or `scripts/` changed.

Rerun: `experiments/cuda_baseline/check_cpu.py` and `test_run.py`, half a minute each. `build.py reference` after `scripts/setup.sh`, about 20 minutes. `check_cpu.py calibrate`, about 5 minutes. On a machine with an NVIDIA GPU: `experiments/cuda_baseline/run.py quick`, then `run.py tune`

## E122. The baseline runs on a GPU, and a first tune of its design (M7)

`experiments/cuda_baseline/run.py quick` and `run.py tune` at commit `ee4ab12`, on the machine of E28. The project's owner ran them. **These times served to choose a design, and aren't the benchmark.** The report begins:

```
date       2026-12-25T21:28Z
gpu        NVIDIA GeForce RTX 4080 SUPER, 80 multiprocessors, compute capability 8.9
driver     621.47, for CUDA 13.5. A limit on a kernel's time: yes
```

- **The driver takes all of nvcc 13.0.88's PTX,** and every picture passed, from every launch. `tree_proved`, `tree_4`, `cuda_same` and `cuda_unchecked` gave the CPU's bytes at 320×240 and 1280×720, in both scenes.
- **Twelve designs at 1280×720, by CUDA events.** Medians of 3 rounds in ms, all with 8 by 4 pixels to a warp and nvcc's own flags. The eight that aren't here lost to one that is, with the same tree:

| | `stairs` | `town` | Geometric mean, as a share of `cuda_same` |
|---|---|---|---|
| `cuda_same` | 109.5 | 397.0 | 1 |
| by hand, four boxes to a node | 83.8 | 292.2 | 0.750 |
| the same, and a path starts as soon as another has ended | 90.3 | 392.7 | 0.902 |
| cuBQL, two boxes | 127.5 | 398.3 | 1.082 |
| cuBQL, four boxes | 131.4 | 419.1 | 1.126 |

- **Flags of the first,** in 10 rounds: fast 0.746, nvcc's own 0.751, strict 0.769. Fast is faster on `stairs` and slower on `town`, so the choice between it and nvcc's own is a close one. It fell by the rule that was there before the run, the lowest geometric mean.
- **`quick` has one round and no interval.** In it `tree_proved` took 315 ms for `stairs` and 1,050 ms for `town` at 1280×720, 2.9 and 2.6 times as long as `cuda_same`. What the benchmark says of this comes later.

**cuBQL wasn't used fairly.** That it lost to `cuda_same` was looked into. Four handicaps were ours and not the library's: a block was tested twice, a thing was looked up by its number, shadow rays took the query for the nearest thing in place of cuBQL's `fixedAnyShapeQuery`, and a node took three loads.
Seven more designs with cuBQL leave these out, with its headers unchanged ([README](../experiments/cuda_baseline/README.md)). On the CPU all of them meet what a loop over every thing meets, at the same time to the bit, for the rays of E121, and their pictures are within the limits. How fast they are isn't known yet.

The first three walks have the PTX that was timed here, byte for byte. The path that starts at once and the rows of 32 pixels are gone, since both lost everywhere they were tried.

Rerun: at `ee4ab12`, on a machine with an NVIDIA GPU, `experiments/cuda_baseline/run.py quick` and `run.py tune`. For the new designs: `experiments/cuda_baseline/check_cpu.py`, and `run.py tune` at this commit

## E123. cuBQL used fairly, and the baseline frozen (M7)

`experiments/cuda_baseline/run.py tune` at commit `44f7e7f`, on the machine of E28. The project's owner ran it. **As in E122, these times served to choose a design.** Every picture passed, from every launch.

The time at 1280×720 as a share of `cuda_same`'s, by CUDA events:

| | Rounds | `stairs` | `town` | Geometric mean |
|---|---|---|---|---|
| cuBQL, two boxes, as in E122 | 3 | 1.165 | 1.002 | 1.080 |
| `cubql2lean1`, without the four handicaps | 10 | 1.102 | 0.876 | 0.982 |
| `cubql2lean2` | 10 | 1.092 | 0.886 | 0.983 |
| `cubql2lean4`, up to four things in a leaf | 10 | 1.043 | 0.870 | 0.953 |
| the same with fast flags | 10 | 1.006 | 0.850 | **0.925** |
| **by hand, four boxes, fast flags** | 10 | 0.786 | 0.750 | **0.767** |

- **The four handicaps cost cuBQL about 9%,** from 1.080 to 0.982, though the two weren't in one contest. On four boxes to a node it stayed slower than on two.
- **So `cuda_cubql` is `cubql2lean4` with fast flags, and `cuda_best` the walk by hand.** The last two rows are from one contest. Its intervals on `stairs` are 0.744 to 0.825 and 0.993 to 1.040, and on `town` 0.719 to 0.762 and 0.825 to 0.888.
- **That contest was noisier than those of E122.** There the intervals of 10 rounds were within 1%. If the benchmark is as noisy, it says that it's inconclusive.
- **Four things in a leaf was the most that was tried.** Would more be faster? That wasn't timed. On the CPU, `stairs` at 64×48 takes 13.0, 12.5, 12.2, 13.7 and 14.1 tests of a box or a thing for each ray with up to 1, 2, 4, 6 and 8 in a leaf, and `town` 31.7, 31.0, 30.8, 31.6 and 32.1.
  So four has the fewest in both. The count was made with a changed copy of `best.h`, which isn't in the repository.

**Frozen in `config.json` before the benchmark:** seven kernels, 1280×720 and 320×240, 10 rounds of 4 launches after one to warm up, and `limits.json` as in E121. The PTX of the three chosen kernels is byte for byte what was timed here. `run.py final` runs only on files as they were committed.

Rerun: `experiments/cuda_baseline/build.py candidates`, and on a machine with an NVIDIA GPU `experiments/cuda_baseline/run.py tune`

## E124. The benchmark against CUDA, first run (M7)

`experiments/cuda_baseline/run.py scale` and `run.py final` at commit `9afbf0e`, on the machine of E28: an RTX 4080 SUPER with driver 621.47, under WSL2, with the display on the same GPU. The project's owner ran them, `final` at 2026-12-25T22:19Z.
Every picture passed, from every launch: the bytes of the CPU's for `tree_proved`, `tree_4`, `cuda_same` and `cuda_unchecked`, and the others within `limits.json`.

**One of the four cells is inconclusive by the rule that was there before the run,** `stairs` at 320×240, where the interval reaches 6.9% to one side. So the whole benchmark runs again, and this is the first of two. What counts was settled before the second: both runs are reported, 1280×720 is the size that M7 rests on, and a cell that is inconclusive twice is reported as that.

The kernel's time by CUDA events in ms, the median of 10 rounds, and how many times as long `tree_proved` takes, with the interval of 95%:

| | `stairs` 1280×720 | | `town` 1280×720 | | `stairs` 320×240 | | `town` 320×240 | |
|---|---|---|---|---|---|---|---|---|
| `tree_proved` | 320.3 | | 1,086.4 | | 34.74 | | 147.0 | |
| `tree_4` | 297.2 | 1.09 (1.08 to 1.09) | 923.9 | 1.17 (1.15 to 1.20) | 31.91 | 1.09 (1.04 to 1.11) | 134.1 | 1.11 (1.08 to 1.12) |
| `cuda_same` | 111.0 | 2.88 (2.75 to 2.91) | 400.8 | 2.69 (2.65 to 2.73) | 12.88 | 2.72 (2.65 to 2.81) | 62.6 | 2.38 (2.31 to 2.41) |
| `cuda_cubql` | 113.9 | 2.88 (2.77 to 2.89) | 341.9 | 3.13 (3.10 to 3.20) | 12.00 | 2.87 (2.83 to 2.99) | 49.1 | 2.99 (2.92 to 3.06) |
| `cuda_best_strict` | 89.3 | 3.60 (3.47 to 3.70) | 310.9 | 3.48 (3.41 to 3.60) | 9.39 | 3.69 (3.58 to 3.80) | 42.9 | 3.44 (3.30 to 3.47) |
| **`cuda_best`** | 82.8 | **3.88 (3.82 to 3.89)** | 302.6 | **3.56 (3.52 to 3.63)** | 8.75 | inconclusive: 3.94 (3.67 to 4.07) | 42.7 | 3.43 (3.41 to 3.49) |

- **The proved kernel takes 3.6 to 3.9 times as long as the CUDA baseline at 1280×720.** With IEEE flags for the baseline it's 3.5 to 3.6.
- **Most of that is already there against the same algorithm.** `tree_proved` takes 2.7 to 2.9 times as long as `cuda_same`, which gives the same bytes. That ratio holds rattle-ptx, upstream's optimizer, NVIDIA's front end and the shape of the source, and doesn't say which counts.
- **Without the run-time checks the port isn't always faster.** `cuda_same` / `cuda_unchecked` is 1.06 on `stairs` and 0.97 on `town`, both intervals apart from 1. So these ratios aren't costs that add up. This one has to hold something of how the compiler lays out two programs that differ a little.
- **`tree_proved` is 9% and 17% slower than `tree_4`,** which has no proof of its contract. In E119 it was 5% faster on `town` at 320×240.

**How the time grows,** in ns for a pixel, 3 rounds:

| | 320×180 | 640×360 | 1280×720 | 1920×1080 |
|---|---|---|---|---|
| `stairs`, `tree_proved` | 562 | 381 | 348 | 357 |
| `stairs`, `cuda_best` | 153 | 98 | 89 | 87 |
| `town`, `tree_proved` | 2,081 | 1,453 | 1,153 | 1,099 |
| `town`, `cuda_best` | 667 | 394 | 323 | 305 |

From 320×180 to 1280×720 a pixel gets 34% to 56% cheaper, over the four kernels that were timed. From there to 1920×1080 it changes by at most 6%. So small pictures say little about large ones. `tree_proved` / `cuda_best` is 4.03 and 3.54 at 1920×1080, and 3.60 and 3.12 at 320×180.

**Other times** at 1280×720, medians in ms, `stairs` and `town`:

| | Driver's compiler | From scene to picture, once warm | The same, with compiling |
|---|---|---|---|
| `tree_proved` | 275, 274 | 334, 1,134 | 613, 1,411 |
| `cuda_same` | 149, 149 | 117, 417 | 267, 568 |
| `cuda_best` | 54, 54 | 86, 315 | 143, 368 |

The copies take 0.3 to 0.4 ms each way or less, and an empty kernel 0.02 ms by events and 0.04 ms by the CPU's clock. Building a tree isn't in any of these.

**Two things that need care:**

- **The CPU's clock gives 4.2% more than the events,** for nearly every kernel, scene and size. An overhead of the launch wouldn't grow with the time. So the two clocks seem to disagree, and which is right isn't known. A time in ms is good to about 4% for that reason. The ratios are the same by either: 3.87 and 3.59 by the CPU's clock.
- **The same `tree_proved.ptx` took 488 ms on `town` at 320×240 in E119, and 147 ms here.** On `stairs` it was 39 and 35 ms. For `tree_4.ptx` on `town` it was 516 and 134 ms. `launcher/gpu_run.c` uses managed memory under WSL2 and `bench.c` the GPU's own. That is one difference between the two, and whether it's the cause wasn't tested.
  So the times of E102 to E119 are about that launcher too, and the factors between kernels in them, such as the 33 times of E119, may be others with memory of the GPU's own.

**What this doesn't show:** anything of OptiX, of RT cores, of other GPUs or scenes, that `cuda_best` is the fastest there can be, or the price of a proof.

Rerun, on a machine with an NVIDIA GPU: `experiments/cuda_baseline/run.py scale` and `run.py final`

## E125. The benchmark again: the proved kernel takes 3.5 to 3.9 times as long as CUDA (M7)

`experiments/cuda_baseline/run.py final` at commit `9afbf0e` again, on the same machine, at 2026-12-25T22:38Z, 19 minutes after the first (E124). The project's owner ran it. The report has the same seven files of PTX by their hashes, and every picture passed, from every launch.

How many times as long `tree_proved` takes, by CUDA events: the median of 10 rounds, and the interval of 95%:

| | | `cuda_best`, the baseline | `cuda_best_strict` | `cuda_cubql` | `cuda_same` | `tree_4` |
|---|---|---|---|---|---|---|
| **`stairs` 1280×720** | E124 | **3.88 (3.82 to 3.89)** | 3.60 (3.47 to 3.70) | 2.88 (2.77 to 2.89) | 2.88 (2.75 to 2.91) | 1.09 (1.08 to 1.09) |
| | now | **3.89 (3.86 to 3.90)** | 3.70 (3.61 to 3.74) | 2.89 (2.88 to 2.90) | 2.88 (2.85 to 2.90) | 1.07 (1.05 to 1.09) |
| **`town` 1280×720** | E124 | **3.56 (3.52 to 3.63)** | 3.48 (3.41 to 3.60) | 3.13 (3.10 to 3.20) | 2.69 (2.65 to 2.73) | 1.17 (1.15 to 1.20) |
| | now | **3.54 (3.51 to 3.61)** | 3.49 (3.46 to 3.53) | 3.09 (3.02 to 3.14) | 2.65 (2.63 to 2.69) | 1.16 (1.15 to 1.17) |
| `stairs` 320×240 | E124 | inconclusive: 3.94 (3.67 to 4.07) | 3.69 (3.58 to 3.80) | 2.87 (2.83 to 2.99) | 2.72 (2.65 to 2.81) | 1.09 (1.04 to 1.11) |
| | now | inconclusive: 3.95 (3.92 to 4.22) | 3.71 (3.67 to 3.98) | 2.89 (2.87 to 3.10) | 2.68 (2.63 to 2.90) | 1.09 (1.08 to 1.17) |
| `town` 320×240 | E124 | 3.43 (3.41 to 3.49) | 3.44 (3.30 to 3.47) | 2.99 (2.92 to 3.06) | 2.38 (2.31 to 2.41) | 1.11 (1.08 to 1.12) |
| | now | 3.46 (3.41 to 3.54) | 3.43 (3.36 to 3.53) | 3.06 (2.99 to 3.07) | 2.41 (2.39 to 2.46) | 1.12 (1.12 to 1.13) |

- **The two runs agree.** At 1280×720 the medians against the baseline differ by less than 1%. There `tree_proved` took 319 ms and 1,057 ms this time, and `cuda_best` 81.9 ms and 298 ms.
- **`stairs` at 320×240 is inconclusive twice,** and stays that. M7 rests on 1280×720, as E124 said before this run. A picture that takes `cuda_best` 9 ms may be too short for a rule of 5% on this machine. That wasn't looked into.
- **What E124 found in the parts holds.** `cuda_same` / `cuda_unchecked` is 1.06 on `stairs` and 0.97 on `town` again, at 1280×720. The CPU's clock gives about 4% more than the events again.

**What the comparison shows,** for these two scenes, this GPU, this driver and WSL2: the proved kernel renders the picture that its contract asks for in 3.5 to 3.9 times the time of an unproven CUDA renderer that was tuned for the same two scenes, and in 2.7 to 2.9 times that of its own algorithm in CUDA C++.
**What it doesn't show** is as in E124.

Rerun, on a machine with an NVIDIA GPU: `experiments/cuda_baseline/run.py final`

## E126. The optimized `f32` kernels in the simulator, in every run of the checks (M7)

**A wrong optimizer would have passed `scripts/check.sh`.** An audit of `d238534` changed one constant in the optimized MIR of the `f32` kernel, so that a pixel has 288 paths in place of 289. rattle-ptx compiles that, and AnTT accepts the proof, as it should: the proof starts from the optimized MIR (C36). Nothing ran either kernel's optimized PTX but the GPU, by hand, and
the simulator, once, for E108 and E118. In the checks only the comparison with the committed file could have shown it, and that file is made from the same MIR.

**Now `tests/f32_pixels/run.py` simulates a few pixels of each and compares them with the CPU's.** The PTX is what the kernel's `check.py` made in the same run, and the memory and the CPU's pixels are those that its `make_gpu_files.py` made again.

```
  optimized_f32, pixel 558 of stairs: 1a2330, as the CPU (5950466 steps)
  optimized_f32, pixel 1700 of stairs: 5b372f, as the CPU (7659888 steps)
  optimized_f32, pixel 2285 of stairs: ce924d, as the CPU (10038974 steps)
  with 288 paths in place of 289, another color: 142130
  tree_proved, pixel 558 of stairs: 1a2330, as the CPU (2507690 steps)
  tree_proved, pixel 2285 of stairs: ce924d, as the CPU (7332874 steps)
  tree_proved, pixel 1700 of town: ce9a70, as the CPU (19467003 steps)
  with 288 paths in place of 289, another color: 142130
```

- **The control has to show.** One path less gives another color for 983 of the 3,072 pixels of `stairs`, and not for 2285, where a first version of the test looked. For 558 the wrong PTX gives what a native build with 288 paths gives, `142130`.
- **The CPU's side has an optimizer too,** in the build that `make_gpu_files.py` makes. So all 3,072 pixels were made again once with `rattle build --baseline`, which has none, for `stairs` by both kernels and for `town` by the one with a tree. All have the same bytes.

**What this doesn't show.**

- That other pixels are right. It is a test of three.
- Anything of `sin_by_f64` and `cos_by_f64`, the way in `f64` for what `f32` can't round for sure. None of these pixels runs them. The test names them, and fails if any other function doesn't run.
- That the optimized MIR does what the verdict's does. That is M10.

Rerun: `scripts/check.sh --group f32`, or after it `python3.13 tests/f32_pixels/run.py f32_pixel` and `bvh_pixel`, about a minute each on 4 cores

## E130. Bulk copies, fills and comparisons (M9)

rattle-ptx refused MIR's `Bulk` statement, with its two copies, its fill and its comparison. It now writes a loop over bytes
for each (`rattle-ptx/src/bulk.rs`), after upstream's `logic/semantics/denotation/src/Bulk.antt`:

- `copy_bytes` may overlap. If the target comes after the source, the last byte goes first.
- `compare_bytes` gives -1, 0 or 1 by the first bytes that differ, as numbers without a sign.
- A copy or a fill of at least one byte traps if its target isn't on the thread's own stack, as a store does (E17). With no bytes, the
  pointers aren't looked at.

**The tests**, in the simulator. Four new kernels in `tests/kernels/main.rs` give the bytes of the CPU and of Rattle's interpreter:

| Kernel | Indices | What |
|---|---|---|
| `overlapping_copies` | 648 | a copy of 0 to 31 bytes in one array, from each of 9 places to each of 9 |
| `copies_and_fills` | 648 | copies from the context and between arrays, and fills, at any alignment |
| `bulk_comparisons` | 2,048 | text that differs first at any of 32 places, on either side of 128, whole, in part and empty |
| `copies_in_a_loop` | 256 | copies in a loop with a call that takes each thread another time, as in E27 |

Three more in `writes.rs` copy or fill into the context, and trap for exactly the indices that write at least one byte there. The context stays as it was.

**Do they notice a mistake?** With one change to the PTX, on every seventh index, scalars were wrong:

| Change | Kernel | Wrong |
|---|---|---|
| Overlapping copies go the wrong way | `overlapping_copies` | 111 |
| Bytes compared with a sign | `bulk_comparisons` | 292 |
| Less and greater swapped | `bulk_comparisons` | 512 |

`golden/pixel.ptx` is the same, byte for byte. ptxas takes the new PTX for sm_75 and sm_89 without a warning, and `tools/uniform.py` finds no
shared counter in it.

**Upstream's programs:** `language/lexical` and `language/macros/statements` pass now. None gives a wrong result.

**No proof:** the model of PTX in `refinement/` has no theorem about these loops, and `--proof` refuses a function that has one. `scripts/gpu_test.sh`
runs the four, and `write_copied`, whose launch has to fail. They have since passed on a GPU (E133).

Rerun: `scripts/make_kernel.sh out/regen`, then `python3.13 tests/kernels/run.py`. `scripts/check.sh` runs both.

## E131. Statics that point to statics (M9)

A static with a pointer to another one was refused. Its bytes now hold the other's generic address, with the offset that MIR gives. The PTX is a
`.u8` array with each byte of that address on its own, a form that PTX has had since version 7.1:

```
.global .align 8 .u8 s_b_1[8] = {0xFF(generic(s_a_0)+4), 0xFF00(generic(s_a_0)+4), 0xFF0000(generic(s_a_0)+4), ...};
```

**ptxas first.** Before anything else was written, ptxas 12.9 got a small file by hand, with a table that points into a table that points into a third. It took it for sm_75 and sm_89
with no warning. In both, each of the 24 bytes is a relocation of its own against the right table, with the right offset (`R_CUDA_G8_0` to `R_CUDA_G8_56`). The driver fills these in when it loads the
code, and has since done so on a GPU (E133).

- The statics that one leads to come before it in the file. One that leads back to itself is refused, since a name has to be declared first.
- One that points to a static that a thread can write is refused, as using that static is.
- A static with no pointers has the text that it had. `golden/pixel.ptx` is the same, byte for byte.

**The tests**, in the simulator, which knows this form now and refuses a pointer to a table that isn't declared yet. `linked_tables` goes through structs that point to structs, strings, slices and places in the middle of
an array, up to four statics deep. It gives the bytes of the CPU and of Rattle's interpreter for 64 indices. `refused.rs` has a kernel for each of the two refusals.

**Does it notice a mistake?** Of its 512 numbers:

| Change | Wrong |
|---|---|
| Every offset 0 | 107 |
| The address without `generic()` | 376 |
| Two bytes of each pointer swapped | it stops at a misaligned load |

**No proof:** the theorem of `refinement/` is about tables of numbers (`IsTable` in `Statement.antt`), and that stays as it was. `--proof` refuses a function that reads a table with pointers, or one that another
table points to.

Rerun: as E130.

## E132. Upstream's programs again: the pass rate (M9)

The measurement of E90, with E130 and E131. `tests/upstream/run.py` on the same 296 programs, in the simulator:

| | `first_programs` | `programs` | `language` | All | In E90 |
|---|---|---|---|---|---|
| Passes | 0 | 29 | 51 | **80** | 72 |
| Passes, but checks nothing itself | 0 | 0 | 2 | 2 | 2 |
| **Wrong result** | 0 | 0 | 0 | **0** | 0 |
| Refused | 26 | 87 | 101 | 214 | 222 |
| All | 26 | 116 | 154 | 296 | 296 |

The eight new ones are those that E91 gave for the two causes: `language/lexical`, and of `language/macros` `braced_header`, `docs`, `helpers`, `modules` and `statements`, and `language/constants/borrowed_values` with its `dropped`.
They ran 259 to 22,193 instructions, and 144 of the 167 functions in their PTX.

As in E90, the script's own table has `programs/orders/scalars` as "not finished". It wasn't run to its end again, since rattle-ptx gives the same PTX for it as before the two changes. That holds for all 74 programs that passed, but for the
output folder's name, which nine of them have in a static.

**What is left**, by cause, for those with the most programs alone:

| Cause | Programs | Alone |
|---|---|---|
| The heap | 126 | 20 |
| Printing and formatting | 90 | 20 |
| Files, streams and system calls | 24 | 12 |
| `dyn` | 45 | 5 |
| Threads and locks | 33 | 5 |

The heap and printing together would free 63 more. `language/constants` has a static that leads back to itself, among other causes.

Nothing here ran on a GPU.

Rerun: as E90.

## E133. The seventeenth run on a GPU: all 107 tests pass, with bulk copies and linked tables (M9)

`scripts/gpu_test.sh` at commit `3cd088d`, on the machine of E16. The project's owner ran it. All 107 tests passed: the 101 of E65, the four kernels of E130 with `write_copied`, and
`linked_tables` of E131. From the report:

```
rattle-gpu, GPU tests
date    2026-12-25T05:19Z
commit  3cd088d
kernel  Linux 6.18.33.2-microsoft-standard-WSL2
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB

  bulk_comparisons             PASS  0.000 s
  copies_and_fills             PASS  0.000 s
  copies_in_a_loop             PASS  0.001 s
  linked_tables                PASS  0.000 s
  overlapping_copies           PASS  0.000 s
  a write to the context       PASS
  a copy to the context        PASS
  ray tracer 64x48             PASS  2.610 s
  ray tracer 320x240           PASS  15.141 s
  ray tracer 64x48, managed    PASS  2.505 s

ALL 107 PASS
```

- **The driver fills in the pointers between tables,** and a load through them finds the other table: `linked_tables` follows up to three.
- **Copies in a loop with a call are right,** though its threads take calls of different lengths. That is where E27 went wrong. No version without the zero of `keep_per_thread()` was tried, so this doesn't show that it is needed here.
- **A copy to the context makes the launch fail,** as `write_cell` does.

Upstream's programs (E132) haven't run on a GPU.

Rerun: `scripts/gpu_test.sh`, on a machine with an NVIDIA GPU

## E140. From the verdict's MIR to the optimized MIR, step by step (M10a)

An investigation of `tools/mir_optimize`, at upstream `3237c1496`. **There is a gap, and nothing here closes it.** Upstream's theorems about the optimizer and its proofs of the optimizer's code pass here. But none of them speaks of the file that
the tool wrote. The tool that wrote it was built without its proofs, its own code promises nothing, and the theorem is about whole programs, not about a kernel that a thread calls. So C36 still ends at the optimized MIR.

### `walk`, followed

`experiments/mir_optimizer/trace.py` builds the tool with prints between the passes, and its output is byte for byte the usual tool's. `kernels/calls` has 298 functions in its verdict's file, of which `walk` leads to three:
itself, `begin` and `step`. The optimizer takes them callees first.

| | Steps that changed something, in order | Statements |
|---|---|---|
| `step` | specialize, finish | 6, and 6 after |
| `begin` | specialize, **inline** (`step`), propagate, sweep, finish | 5, 12 with `step` in it, and 6 after |
| `walk` | specialize, **inline** (`begin`, then `step`), propagate, sweep, finish | 9, 23 with both in it, and 10 after |

`walk` before, and after, where `%0` is the pointer to the context and `%1` the index:

```
%3 = begin(%0, %1)                          %2 = *%0
%4 = step(%3, %1)                           %3 = %2 as u64
%6 = %3.far                                 %4 = %3 / 2
%8 = %4.far                                 %5 = %1 ^ 5
%5 = %6 + %8                                %6 = %4 / 2
%9 = %4.turns                               %7 = %5 ^ %1
%7 = %9 as u64                              %8 = %4 + %6
%2 = %5 + %7                                %9 = %7 as u64
return %2                                   %10 = %8 + %9
                                            return %10
```

Then `apply` puts the new functions in the program, and `fold_loads` changes nothing in `walk`. It changes one function of that program, `main`, where a load of the context, a static, becomes its value, 40.

**The `f32` pixel kernel** goes the same way, with more passes: 159 functions, as E108 counts them, and 803 steps, down to 5 functions. The steps are specialize 159, finish 159, propagate 147, sweep 143, inline 110, split 35, separate 23,
thread 13, promote 10 and tidy 4. **`fold_loads` changes nothing in its program**: the file is byte for byte the same with and without it.

### The list

"Checked" is what passed here (below). A contract is what Rattle proves of a function's source. It holds of a run only if the code that ran is that source, compiled right.

| Step | What upstream states | Checked here | Only trusted |
|---|---|---|---|
| 1. `rattle verdict --mir` writes the file | Nothing: "it is trusted that the file has the verdict's crates, `main` and limits" (`compiler/cli/rattle/src/proved.rs`) | no | The compiler, as for C10 |
| 2. `main.rs` reads it | `from_bytes` gives what the format says of the bytes, or an error | its contract | `main.rs`, which has no contract, and the file system |
| 3. The hints of what to inline, and the tables of functions and declarations that `main.rs` makes | Nothing is needed. `rewrite` promises the same for any input, and `apply` compares what it read with the program | yes, as part of 4 and 5 | Nothing more |
| 4. `mir_optimizer::rewrite` | `IsRewrite`: in every program that has what the run read, each new function is `Derived` from the old one | its contract | That the unproved build did what the source says |
| 4a. `specialize` | A rule of `Derived`: `from_source`, and `from_constant` or `from_alike` for a trait's constant or a coroutine | rule and pass | As 4 |
| 4b. `inline`, `sweep`, `finish` | The rule `after_copying`. An inlined callee is itself `Derived` | rule and pass | As 4 |
| 4c. `separate`, `propagate`, `pick` | The rule `by_propagating` | rule and pass | As 4 |
| 4d. `split`; `promote`; `thread` and `tidy`; `devirtualize` | `by_splitting`; `by_promoting`; `by_rearranging`; `by_devirtualizing` | rule and pass | As 4 |
| 4e. What to inline, in which order, and when to stop | Nothing is needed: any choice is right. That the result doesn't depend on the threads isn't proved, so the tool uses one | | Nothing more |
| 5. `apply::apply` | `Applies`: the new program is the old one with those functions, and has all that the run read | its contract | As 4 |
| 6. `static_loads::fold_loads` | `AreFolded`: only loads from statics that nobody can write have become constants, each the static's own. **Another theorem than the optimizer's,** `folding_composes`, with the same conclusion | its contract, rules and theorem | As 4 |
| 7. `main.rs` writes the file, without hints | `to_bytes` gives bytes that read back as the program | its contract | `main.rs`, and the file system |
| 8. rattle-ptx and AnTT read it | C36's proof has the functions' bytes and decodes them by the same format | C36 | Nothing of the optimizer |

Upstream's own build also makes atomics plain, turns recursion into loops and prunes, and this tool does none of that. The tool also drops `exposed`, the instances that a pointer to a function leads to. rattle-ptx refuses such pointers.

### What the theorem says

`OptimizingComposes` (`compiler/backend/passes/common/theory/src/Optimized.antt`, proved as `optimizing_composes`):

```
OptimizingComposes =
    (config : RuntimeConfig) (source : Program) (functions : Functions) (main : Invocation)
    → AreDerived source functions
    -- Otherwise a pointer to a promoted variable could come from outside.
    → HasNoIds main
    → CallsIgnoreIds source.system_calls
    → let old : Source = record { program = source; main = main; config = config } in
      let new : Source = record {
        program = with_functions source functions;
        main = main;
        config = config;
      } in
      IsSafe old
      → IsSafe new
        × ((may_hang : HangingCalls) (behavior : Behavior)
            → Allows new may_hang behavior
            → Allows old may_hang behavior)
```

In words: take any program, any functions that are `AreDerived` from its own, any settings, and any call of `main`. **If**

1. no argument of `main` names a block of memory (`HasNoIds`),
2. the system calls can't tell one block from another (`CallsIgnoreIds`), and the foreign code neither (`IsTame`, a field of `AreDerived`),
3. and the old program is safe: no run from `main` does anything undefined, and each that ends does so in a way that can be seen from outside,

**then** the new program is safe too, and whatever can be seen of it from outside, the old one allows: its system calls, its exit code or panic, and whether it ends. `FoldingComposes` (`compiler/backend/passes/statics/theory/src/Folded.antt`)
says the same of `IsFolded`.

What the README's "allows all that the copy does" doesn't show at first sight:

- **It is about whole programs.** It says nothing of a call of `pixel_kernel` with a pointer to a scene: such an argument breaks premise 1. The lemmas inside the proof do compare single calls (`CallHides`), but not as a claim that says what the result is.
- **What can be seen is an exit code, not a color.** `kernels/f32_pixel/program` drops the color that the kernel gives. So for that program even the whole chain, proved, would say nothing of the kernel's result.
- **`IsRewrite` holds only in programs that have all that the run read,** and the run on the `f32` program read 546 of its 548 functions. The launch of M6 is proved with another program than the verdict's, a smaller one. The optimizer has to run on that one.
  Then the kernel can come out otherwise: with only the 153 functions that it needs, the `f32` kernel becomes 6 functions and not 5, since the optimizer weighs the whole program. `walk` comes out the same.
- **The new program may run out of stack** where the old one doesn't. The launch assumes that there is enough, and has to for the new frames.

**M6's launch proof takes just such a claim.** It asks about a result with a program that calls the kernel and gives 1 if the result is the one asked about (`Question` in `launch/thread/Stored.antt`), whose `main` has no arguments. What it needs of that
program is `IsProved`: a run that gives 1 shows a result that the contract allows, and no run does anything undefined. By the theorem both should carry over from the old program to the new one, but that step isn't written (below).

### What was checked

`experiments/mir_optimizer/check_proofs.sh`, on 4 cores:

| What | Result |
|---|---|
| The two theorems, by AnTT, with no cache | accepted with no axioms: 3,158 declarations (`RattleMirOptimizer`) and 135 (`RattleStaticReads`), 7 s and 5 s. Without a premise of one rule in each, refused |
| Rattle's proofs of the crates that have `rewrite`, `apply` and `fold_loads` | pass: contracts, bodies and types. 6 minutes once AnTT is built, with the contracts of all that they depend on |
| The same for every crate of the compiler below them, 63 in all | pass, 9 minutes more |
| `steps_compose` (`experiments/mir_optimizer/tool`), written here: if the three contracts hold of three steps in the tool's order, the last program does only what the first allows, for programs on Linux | accepted. The three are premises, and nothing says that they hold of a run |
| Rattle's verdict of `tools/mir_optimize/main.rs`, unchanged | given, with no axioms, in under a minute. The proved executable writes the same bytes as `build/mir-optimize` for `calls` and for the `f32` kernel's program |
| Four wrong versions | refused: the optimizer drops each store, `apply` doesn't look for ids that are taken, `fold_loads` takes statics that can be written, and `steps_compose` claims the other direction. A refusal says that the proof doesn't fit any more, not that no proof could |

**What that verdict says is little:** `main.rs` has no contract, so it says only that a run does nothing undefined. It would hold of a tool that writes another program. But it shows that the unproved build isn't needed, and that a contract is all that is missing for a verdict that speaks of the file.

Not checked again: the standard library and its logic, whose proof results come from the release of E63. AnTT and Rattle themselves are trusted, as everywhere here.

### The gap

1. **From the proofs to the file.** The optimized MIR of C36 came from an unproved build, for which upstream guarantees nothing. And no contract says that the file which `main.rs` writes is what the three steps made of the file that it read.
2. **From whole programs to a launch.** Nobody has written the step from the theorem's conclusion to `IsProved`, nor run the optimizer on the program that the launch's proof is about.

### Options

| | What is left to do | What stays trusted | For |
|---|---|---|---|
| **A. Leave it** | Nothing | The unproved build and `main.rs` | M10 isn't done, unless the project's owner accepts it |
| **B. Prove the tool** | A contract for `main.rs`: the bytes written are a program `AreDerived` and `IsFolded` from the bytes read. Then its proof. Upstream's `compiler/cli/verified` has such a contract for a compiler | That one run of the proved tool did what its verdict says: Rattle's compiler, Linux and the machine. In AnTT it is an assumption about two files | The least work: upstream's proofs pass, and the tool has a verdict already, without the contract |
| **C. Prove each output** | A checker in AnTT for each of the five relations that are used, with a proof, as `refinement/src/Checker.antt` is for PTX. The tool writes down its steps, and AnTT checks them for each file | Nothing of the optimizer | The only one after which a proof checked here connects the two files |
| **D. Don't optimize** | PTX proofs for the 6 of 159 functions that have none (E108) | Nothing more | No gap, but 0.306 s and not 0.040 s at 320×240 (E109) |

B and C both need the second part of the gap closed first, in the same way: from `AreDerived` to `IsProved`.

How large C is: `walk` has 12 steps with 128 statements in all the bodies between them, and needs two relations: `CopiesAt`, behind `from_source` and `after_copying`, and `IsPropagation`. The `f32` kernel has 803 steps with 76,000 statements, the largest body has 1,954, and 741 of the steps are by
those same two. The other 62 need `IsSplit`, `IsPromotion` and `Rearranges`. How long AnTT takes for such a checker isn't known.

**Recommendation: B first, then a trial of C on `walk`.**

1. **The join,** for `walk`: a program that asks about its result, and AnTT's proof that `AreDerived` gives `IsProved` for the optimized one. Both B and C need it, and it settles whether the theorem is enough. Stop and report.
2. **B.** Take `fold_loads` out of the tool, which does nothing for this kernel, if that is still so for the final one of M7 (`trace.py` says it). Then the contract, its proof, and the proved build in place of the unproved one. The assumption that is left goes into CLAIMS.md, and
   whether that is enough for M10 is the owner's decision.
3. **The trial of C:** checkers for the two relations that `walk` needs. Its time for the `f32` kernel's largest step says whether the rest is worth it. If it is, C replaces B's assumption, and the rest stays.

M10b has to run the optimizer on the program that its launch proof is about, and to compile that kernel.

Rerun: `experiments/mir_optimizer/README.md`

## E141. From upstream's optimizer theorem to a launch's proof, for `walk` (M10)

The join that E140 recommends first. **Upstream's theorem is enough.** If the optimized program's functions are `AreDerived` from the old ones, then `IsProved`, which M6 asks of a program, holds of the optimized program too. AnTT accepts that with no axioms,
for any kernel (`keeps_proof` in `launch/optimized/Join.antt`), and used for `walk` of `kernels/calls`.

**`AreDerived` is a premise. Nothing here shows it of what `tools/mir_optimize` wrote,** so the gap of E140 is still open: its second part is now a theorem for `walk`, and its first part is as it was. No trusted file changed.

**M6's `IsProved` isn't enough by itself.** The join takes three more things of the old program, and all hold for `walk`: that its result is a byte, that it has no system calls, and that the contract can hold in one way only. `launch/optimized/README.md` says why each is
needed.

| What | Result |
|---|---|
| Rattle's side: a program that calls `walk` with a context and an index and gives 1 if the result is the one asked about, in M6's form. From what the compiler proves of `walk`, `begin` and `step`, each run that gives 1 shows what the contract asks for, none does anything undefined, and each result is a byte | accepted in the step that proves `kernels/calls`, for every context, index and answer that fits |
| The join, for any kernel and for `walk` | accepted, no axioms, from an empty cache |
| An example with every premise met and nothing left open: the context 40 and the index 21, with `step` inlined in `begin`. The new program gives 1 for 35 and 0 for 36 | accepted. The inlined `begin` is written by hand, and isn't the optimizer's |
| Two wrong versions of `begin`, one that passes 6 and not 5 and one that does something undefined | **proved** not to be `AreDerived`, by the join itself |
| 20 changed versions, 6 for Rattle and 14 for AnTT: each premise of the join left out in turn, a wrong contract, other MIR than the compiler's, an inlined body with a wrong number or a wrong local, an axiom in place of the proof, and others | refused, each with an error about what was changed |

`check.py` takes 25 s on 4 cores and ends with `ALL PASS`. In its first run three of the changed versions were refused for another reason than theirs, such as a name that wasn't in scope. Two were mended, and the third, which didn't test the join, was left out.

**What it found for B and C:** the optimizer has to run on the kernel's functions without the `main` that asks. A launch's proof needs `AreDerived` for the programs of all answers, `main` has the answer as a constant, and what upstream promises of a run holds only in programs that have every
function that the run read, as it was (`Suits`). The same goes for the static that holds the context. This was read in upstream's source, and not tried.

**Still assumed:** `AreDerived`; that Rattle's three facts and the premises of the join, which are the same words in one file, are the same claim, since two tools check them in two steps; AnTT and Rattle; and that the optimized program has enough stack. Nothing here is about PTX, or a launch of
`walk`.

**For the `f32` kernel** the join stays as it is. It needs its own program that asks about a color, with Rattle's proof (C35 has none), the optimizer's run on that program, M6's checks of the new functions, and `AreDerived` for 803 steps by five relations, where this example has one step by one. The README has the list.

Rerun, after `scripts/check.sh`: `python3.13 launch/optimized/check.py out/refinement out/launch_optimized`

## E142. The optimizer on a kernel without its `main` (M10)

E141 left this open: a launch's proof needs `AreDerived` in the programs for all answers, `main` has the answer as a constant, and what upstream promises of a run holds only in programs that have every function that the run read. **The optimizer can run on the kernel's functions alone, and its
result fits all of those programs.**

`launch/optimized/derive/cut.py` makes a file of MIR that has `walk`, `begin`, `step` and the type `Place`, and nothing else: no `main`, no static. The unchanged `build/mir-optimize` takes it. **It writes the same three functions, byte for byte, as from the whole verdict** with its 298 functions.
The programs for all contexts, indexes and answers have these three functions and this type, the same limits, and no function with another id that the run could have made.

That the result fits isn't only argued: E143 has it from AnTT, with the context, the index and the answer as unknowns.

The file keeps the verdict's hints of what is good to inline. They have copies of functions in them, but only choose what to do, and E143 doesn't rest on them.

Rerun: the first line of E143's check.

## E143. What the optimizer wrote for `walk` is derived, checked in AnTT (M10)

The trial of option C of E140. **`AreDerived` is proved for the optimizer's real output on `walk`,** in the program that asks about its result, for every context, index and answer (`are_derived` in `launch/optimized/derive/Walked.antt`). With E141's join, `IsProved` holds of the optimized program
(`optimized_is_proved`). For the context 40 and the index 21 nothing is left open (`optimized_example`). No trusted file changed.

**How:** AnTT decodes the bytes that the optimizer wrote and those of its versions on the way, and runs two checkers on them, one for each relation that `walk` needs. They are proved right once, for all functions: a yes gives upstream's `Copies` and `Propagated`, and a function whose steps pass is
`Derived`. The README beside them says how they work. They have 4,000 lines with their proofs.

| What | Result |
|---|---|
| Without `main`, the unchanged optimizer writes the same three functions (E142) | yes |
| The checkers are right, and what they say of `walk`'s 12 steps | accepted, no axioms, from an empty cache. Running them takes 114,000 of the kernel's steps, of the 50,000,000 that AnTT allows for one declaration |
| Each of the 392 bytes of the optimized functions, changed by one | all refused |
| `walk` with a step left out, with the steps called by another relation's name, or before `begin` or `step` is done | refused, 7 ways |
| 14 checkers and proofs with one thing left out, such as that a fact is forgotten when a local changes, or that an inlined function gets locals of its own | refused, each where the proof needs it |
| Another file as the optimizer's output, and an axiom in place of the result | refused |

`check.py` takes 25 s on 4 cores and ends with `ALL PASS`. In its first run three of the 16 last ones were refused elsewhere than expected: two had the wrong place written down, and one had a mistake of its own and was replaced.

**What is trusted now, for `walk`'s MIR:** AnTT, upstream's model of MIR and its definition of the format, that the bytes in the proof are those of the optimizer's file, and Rattle's proof of the program before the optimizer. **Nothing of the optimizer.** This is the "done when" of M10 for the step from
the verdict's MIR to the optimized one, for `walk` only.

**Not shown:** anything of PTX or a launch of `walk`. The proofs of E108 and M6 would have to be made for it.

Rerun, after `scripts/check.sh` and `tools/mir_optimize/build.py`: `python3.13 launch/optimized/derive/check.py out/refinement out/proved/calls/calls.mir out/launch_derive`

## E144. What that costs for the `f32` kernel (M10)

The checkers of E143 on the steps of E108's run, each step by itself (`measure.py`, whose place `coverage.py` has taken, E146). **This proves nothing of the kernel.** It says which steps the checkers take, and how long.

**The largest steps** are those of `pixel_kernel` itself, on one core:

| Step | Statements | AnTT's steps | Time |
|---|---|---|---|
| inline | 1,869 | 5.1 million | 1.1 s |
| propagate | 1,869 | 5.3 million | 1.0 s |
| sweep | 1,869 | 5.0 million | 1.0 s |
| finish | 1,841 | 5.4 million | 1.2 s |

All four are taken. 36 versions of the first three with one byte changed are refused.

**All steps of the two relations,** 741 of the 803:

| | Taken | Statements | Time on one core |
|---|---|---|---|
| specialize | 141 of 159 | 1,430 | 9 s |
| inline | 107 of 110 | 11,219 | 11 s |
| propagate | 138 of 147 | 15,348 | 9 s |
| separate | 23 of 23 | 640 | 1 s |
| sweep | 140 of 143 | 15,781 | 9 s |
| finish | 157 of 159 | 10,212 | 13 s |
| **together** | **706 of 741** | **54,630** | **51 s** |
| that all locals have layouts, once for each function | 159 of 159 | | 18 s |

The times are from one run on 4 cores. Two others gave 61 s and 76 s for the 51 s here, with more running beside it. The numbers of steps were the same. The whole script takes a minute. The most for one function is 22 million steps, below AnTT's limit of 50 million.

The 35 that aren't taken: 13 with a `switch`, 11 instances of generic functions and 6 functions that call one with generic arguments, and 5 where the optimizer computed with constants. The checkers don't have these rules yet.

**The estimate for all 803 steps: 90 to 130 s on one core, or about half a minute on 4.** That is the 69 s above, or 94 s in the slowest run, and 20 to 30 s for the other 97 steps, if a statement costs the same there, 1 to 1.4 ms. The 62 steps of the other three relations have 15,800 statements.

**What the estimate leaves out:**

1. **Whether the other three relations cost the same.** `IsSplit`, `IsPromotion` and `Rearranges` have no checker, so their cost per statement is a guess. Promotion has to follow each address through the whole body, and may cost more.
2. **The work itself:** those three checkers with their proofs, and rules for the 35 steps above. It isn't in the estimate.
3. **The kernel that a launch needs.** Without its `main` the kernel comes out otherwise, with 6 functions and not 5 (E140). So the steps are others, about as many and somewhat smaller, and its PTX needs a new proof.
4. What E141 lists for the `f32` kernel: a program that asks about a color, with Rattle's proof, and M6's checks of the new functions.
5. AnTT's check of the checkers themselves, about 10 s, and its start for each file.

**So the computation isn't what decides about C.** Its cost grows in proportion to the statements, and the kernel's largest function is far below the limit. What decides is the work for the three other relations.

Rerun, after E143's check and `kernels/f32_pixel/check.py`: `python3.13 launch/optimized/derive/coverage.py f32_pixel out/coverage_f32`

## E145. Any kernel's functions, one by one and in pieces (M10)

What E143 did for `walk` in one test and a proof by hand for its three functions, for any list of functions of any program. **The claim for `walk` is the same,** word for word, and has no axioms. No trusted file changed, and neither did a statement that was there: three lemmas of
`Derives.antt` and one of `Walked.antt` are now visible to other files.

- **`launch/optimized/derive/Assembled.antt`:** if each changed function is `Derived` and nothing else changed, the functions are `AreDerived`. What it takes of the program is in its signature: that the ids of generic functions' instances are new to it, and that its foreign code is tame.
- **`Pieces.antt`:** a function's way in several declarations. AnTT gives one declaration 50 million steps. One piece hands the next that the version with these bytes is derived. The proof is E143's lemma `chain`, unchanged, which takes any part of a function's versions.
- **`WalkedInPieces.antt`:** `walk` by these two.

| What | Result |
|---|---|
| `walk`, `begin` and `step`, for every context, index and answer, in one test and in pieces | accepted, no axioms, from an empty cache |
| 29 wrong versions, 13 of them new: a premise of the new lemmas left out in turn, a step left out between two pieces, `begin` before `step` | refused. For each the types don't fit in the lemma that needs what is left out |
| A way of 57,939 statements, twice as long as the longest of the two renderers: `pixel_kernel`'s own steps and 28 that each drop a label, on versions of 1,869 statements that all differ | past the limit in one declaration. **Accepted in 8 pieces,** with at most 9 million steps in one |

**The estimate of E144 was high for steps like these.** Half of that way, 29,904 statements, takes 33 million steps in one declaration. Steps that inline or propagate cost more for a statement.

**Two tests tested nothing at first.** One wrong version was refused because it had an argument too few, and not for what was wrong in it, so `check.py` now takes only a refusal where the types don't fit. And a long way of equal versions fitted in one declaration, since AnTT computes equal text once.

**Function extensionality is no axiom in AnTT.** `fun_ext` is defined in its library in one line, `λ i x. h x i`, and upstream's proofs about its optimizer use it.

Rerun: E143's check. The long way: `launch/optimized/derive/coverage.py f32_pixel out/coverage_f32 --long`

## E146. How far the checkers get with both renderers (M10)

On the MIR of both verdicts, made again here with no axioms. `launch/optimized/derive/coverage.py` gives AnTT each function's own way as declarations. **Nothing is proved of either renderer as a whole.** Four things, none of which stands for another:

| | `f32_pixel` | `bvh_pixel` |
|---|---|---|
| **1. Steps** that a checker takes, by AnTT | 706 of 803 | 753 of 929 |
| **2. Functions** that are `Derived` from the verdict's bytes to the optimizer's, with all that they inline, by AnTT | 100 of 159 | 102 of 179 |
| Functions of which all steps are taken, and that inline others which aren't done | 13 | 13 |
| Of the functions that are left after the optimizer, done | 0 of 5 | 0 of 6 |
| **3. The verdict:** the bytes in AnTT are its file's | yes, a script compares them | yes, likewise |
| **4. The PTX:** rattle-ptx makes the committed file of this output | yes, byte for byte | yes, byte for byte |

**What 2 says exactly:** in each program that has the kernel's functions as the verdict's file has them, and just the file's types, the function that the optimizer wrote is `Derived` from the source's. That a program has them is a premise. Open between that and a launch: that the linked program has
these functions, that it may have more types, the impls, the source of the 11 and 24 instances of generic functions, and one theorem that has the same bytes as the proof of the PTX.

**The steps that aren't taken:**

| | `f32_pixel` | `bvh_pixel` |
|---|---|---|
| `IsSplit` | 35 | 43 |
| `Rearranges` | 17 | 24 |
| `IsPromotion` | 10 | 12 |
| Instances of generic functions | 11 | 24 |
| A `switch` in the step, or in what it inlines, also beside something else | 13 | 59 |
| Other steps of the two relations | 11 | 14 |

The last two rows, besides a `switch`: calls with generic arguments or by a trait, computations on constants, and only with the tree the intrinsics `Repeat`, `Addr` and `WithAddr`, the size of a type and generic constants. Each refused step has a line with its reason. `fold_loads` changes nothing in either kernel, and no
loop is unrolled.

**The committed PTX files can stay.** `gpu/optimized_f32.ptx`, whose entry is `pixel_f32`, and `gpu/tree_proved.ptx` are what check.py's of both kernels made here of the verdicts, byte for byte. E142 has the optimizer run without `main`, which gives other functions (E140). That is for
using what upstream promises of a run. The checkers don't ask what the run read, and all sources of these steps are the kernel's own functions.

**Wrong versions:** of the largest step taken of each of four kinds, for each kernel: 12 with a byte changed, of which 6 to 10 are still MIR, 8 without a statement and 8 with two statements exchanged. And the step told as another relation, left out, with nothing done that it inlines, and with another function as the
output. AnTT computes that the checker says no, for all of them.

**`trace.py --alone` was wrong for the kernel with a tree.** The optimizer refused its program, since it also looks up the other methods of an impl of which the kernel calls one. `apply` names what is missing, and the script now adds it: four functions there, and none for `f32_pixel` and `walk`.

Rerun, after E143's check and both kernels' `check.py`: `launch/optimized/derive/coverage.py f32_pixel out/coverage_f32 --changed`, and the same with `bvh_pixel`. One to two minutes each

## E147. A gate for `IsPromotion` (M10)

Of the three relations without a checker this one looked the hardest: it follows a variable's address through the whole body. **One promotion that the optimizer really made is proved to be `IsPromotion`,** by hand, for `single::mean::develop` of the `f32` kernel. It isn't a checker, and E146 doesn't count the step.

**The way is upstream's own theorem.** `compiler/backend/passes/optimize/plans` has a plan as a table of parts, and `body_promotes` and `is_laid_out`: if the plan is ready, the old body passes its checks and the new one is the code for the plan, it is a promotion. AnTT accepts that library here: 296 declarations,
no axioms, 2 s. So a checker has to decide those three, and the hard part, what a store does to what is known of memory, is proved already.

| What | Result |
|---|---|
| `develop`'s step, from the verdict's bytes: a struct stored whole, and its field loaded | `IsPromotion`, accepted with no axioms |
| Seven wrong versions: another field, another local, no store, the address used elsewhere, a scratch local that isn't new, no test for fresh storage, another type in the plan | refused, each where the proof needs it |

**What both renderers ask for** (22 promotions, by their text): structs alone, stored whole or by a field and loaded so. There is no test of an enum's variant, no array that stays in memory and no `MaybeUninit`. So what is known of variants, half of the relation's rules, stays empty.

**No blocker found. Not tried:**

- a load of a whole value whose fields have locals of their own (`Gathers`), which the text suggests for some of these steps
- storage in loops and blocks, and more than one variable
- the time for a large body: `develop` has 19 statements, and the largest step 2,172
- the plan as a hint: the optimizer has it, and a hook has to print it

**For all three checkers to come:** a launch's program has more types than the kernel's file. The proof that a checker is right should therefore speak of a program with more declarations than those that it computes with, by the lemmas of `refinement/src/Types.antt`. That is less work before they are written than after.

Rerun, after E143's check and `kernels/f32_pixel/check.py`: `python3.13 experiments/promotion_gate/check.py out/launch_derive out/f32_pixel out/gate`, 6 s

## E148. `switch`, known variants and constants, in any program with the kernel's types (M10)

More rules for the two checkers of E143, each a rule of upstream's `Copies` or `Propagated`, and proved to be one. No axioms, and nothing outside `launch/optimized/derive/` changed.

| Rule | What the checker asks | Upstream's |
|---|---|---|
| A copy of a `switch` | the same keys in the same order, and each arm a copy | `copy_switch` |
| A `switch` that goes | nothing is left of any arm | `drop_switch` |
| Propagation through a `switch` | the same keys. An arm with one key knows it. After it holds what held before and no arm changed, or what the only arm knows that gets there | `of_switch` |
| A `switch` on a constant | the body is that of its arm | `of_known_switch` |
| A variant that is known | the constant is that variant, a `u32`, and below 2^32 | `known_variant` |
| Computations on constants | the operator's result, for `bool` and integers of up to 64 bits | `folded`, with its proofs in `Proofs/Locals/Folding.antt` |

A `cond` on a constant was there already. Not here, since neither renderer has it: a `switch` whose arms are all the same (`of_common_arm`).

**Programs that declare more.** The checkers compute with the declarations of the kernel's file alone. That a yes is right is now proved for any program that `Extends` these: for x86-64, with the file's types, and with a limit of at least 32 on how deep types nest. Whatever else it declares is left open (`Wider.antt`, by the
lemmas of `refinement/src/Types.antt`). The premise goes one way only. **A type that the file lacks may be in the program,** so no lemma rests on a type or a layout that wasn't found. `InAnyProgram.antt` has the three functions of `walk` in any such program, an example with one more type, of which the file has no
layout and the program has one, and a program that declares the file's type otherwise, for which `Extends` is false.

| What | Result |
|---|---|
| `walk`'s two claims, by `Walked.antt` and `WalkedInPieces.antt`, which didn't change | accepted, no axioms, from an empty cache |
| `Rules.antt`: each rule on small bodies, 28 right steps, and 40 wrong ones that differ from a right one in what one premise is about | AnTT computes yes for the first, and no for the others |
| 50 wrong versions of checkers and lemmas, 21 of them new: a premise left out in turn, 17 for these rules and 4 for `Extends` | refused, in the lemma that needs it. With each of the 17, exactly the tests of that premise in `Rules.antt` come out otherwise |
| The gate of E147 and the join of E141 | pass as before |

**What changed in statements that were there.** `all_derived`, `begun_so`, `on_so` and `ended_so`, on which the claims for `walk` rest, say what they said. Each is now a case of a wider one (`all_derived_wider` and so on). The lemmas below them (`copied_so`, `propagated_so`, `chain`, `told_so` and others) got
wider themselves: they take the declarations that the test computes with, and that the program extends them. With the program's own declarations for these, each is what it was.

Rerun: E143's check, 23 s

## E149. Both renderers since then (M10)

E146 again with the rules of E148. **Still nothing is proved of either renderer as a whole.**

| | `f32_pixel` | `bvh_pixel` |
|---|---|---|
| **1. Steps** that a checker takes, by AnTT | 724 of 803 (was 706) | 799 of 929 (was 753) |
| **2. Functions** that are `Derived` from the verdict's bytes to the optimizer's, with all that they inline, by AnTT | 107 of 159 (was 100) | 109 of 179 (was 102) |
| Functions of which all steps are taken, and that inline others which aren't done | 10 | 10 |
| **3. Of the functions that are left after the optimizer, done** | 0 of 5 | 0 of 6 |
| **4. The verdict:** the bytes in AnTT are its file's | yes, a script compares them | yes, likewise |
| **5. The PTX:** rattle-ptx makes the committed file of this output | yes, byte for byte | yes, byte for byte |

What 2 says is wider than in E146: it holds in each program that has the kernel's functions and types, whatever else it declares. That a program has them is still a premise.

**The steps that aren't taken:**

| | `f32_pixel` | `bvh_pixel` |
|---|---|---|
| `IsSplit`, `Rearranges` and `IsPromotion`, which have no checker | 62 | 79 |
| Instances of generic functions, which have no source in AnTT yet | 11 | 24 |
| Specializing a function with generic calls or calls by a trait | 6 | 9 |
| Other steps of the two relations | 0 | 18 |

So the two checkers take every step of the `f32` kernel that is theirs, but for generic functions. The 18 of the kernel with a tree are in `push`, `visit`, `walk`, `stack` and `pixel`, and in one instance of `core::slice::element`.

**No `switch` is left among the reasons.** Three steps named only a `switch` as the reason after its rules were there, so the reasons were tried and not guessed. A throwaway checker that lets generic constants and `Repeat` pass took 11 of the 14 such steps of `push`, `visit`, `walk` and `pixel`, and the other three asked for two more rules of upstream's that nobody had
listed. With both it took those three as well:

- **`visit` and `walk`:** control never leaves a block at its end, since each way out of it leaves the block around it too. So the `Unreachable` after it goes (`of_block` with no ending).
- **`pixel`:** a pointer to an array of 64 is one to its first element (`first_element_of`).

They belong with the pointer steps and the generic constants that these functions need anyway. The steps that specialize or finish weren't tried this way, and neither was `element`'s, which has `Addr`, `WithAddr` and the size of a type. Nothing here hints at a wrong step of the optimizer.

**Wrong versions,** as in E146: all refused, for the largest step taken of each of four kinds, for each kernel. With the tree that is now `path`, with 2,345 statements. The way of E145 that is too long for one declaration is accepted in 8 pieces as before.

Rerun as in E146

## E150. A proof held of files without the proved code (M11a)

At commit `85860c7`. `RunsKernel`, what was proved of a kernel's file, said that the file has the text of the proved tables, functions and entry **with any other text around them**. So it was also true of files in which the proved code is in a comment, or has other code beside it.

**The test.** Files made from a kernel's own `.ptx` file, each given to AnTT with the proof that rattle-ptx wrote for the right one, and to ptxas 12.9 for sm_75. All eleven were tried on `double` and on `entered`, which has a table, and the first two on the pixel kernel.

| What is wrong with the file | AnTT, before | ptxas |
|---|---|---|
| a proved function in a `/* */` comment, and one in its place that adds 1 to what it gives | accepted | accepted |
| the entry in such a comment, and one after it that takes `%ntid.x` for `%tid.x` | accepted | accepted |
| the entry in a comment, and no other | accepted | accepted |
| all of the file in a comment, and only a header after it | accepted | accepted |
| a function that no proof covers | accepted | accepted |
| a second entry | accepted | accepted |
| a table that no proof covers | accepted | accepted |
| a table after the end | accepted | accepted |
| a function's first line in a `//` comment, for lack of a line's end | accepted | refused: a syntax error |
| another header, `.target sm_75, debug` | accepted | refused: no debug information |
| a prototype of no function | accepted | refused: no such function |

**What was shown, and what wasn't.** AnTT accepted a theorem about a file whose code isn't the proved code, and ptxas compiled that file. For the pixel kernel ptxas took both files for sm_75 and sm_89. **None of these files was run on a GPU,** so nothing is said here of what a launch of one does.

**What stood in the way:**

- `launcher/pixel_launch.c` refused both changed files of the pixel kernel by their SHA-256, on a fake driver. No other kernel has such a launcher, and nothing compared that hash with the file in the proof.
- `scripts/check.sh` compares what rattle-ptx writes with `golden/`. So the files in `golden/` weren't such files, and rattle-ptx writes none. That was tested, and not part of a theorem.
- **`tests/refinement/run.py` refused five of the eleven, by accident.** A proof is given the places where the file is cut, and this script took all from the first `.visible .entry` to the end of the file for the entry. With text after the entry the cut was wrong, and then no theorem holds of any file. Cut at the end of
  the entry's own text, all five were accepted, which is what the table has.

Rerun: `before_m11a` in what `tests/refinement/wrong_files.py` adds to each proof. AnTT checks there, for each such file, that the old statement about the text holds of it. The table itself was made by hand at that commit.

## E151. A kernel's proof covers its complete `.ptx` file (M11a)

**The change.** `RunsThreads` now says what the file is from its first character to its last: the header, the tables, a prototype of each function, the functions and the entry, with only empty lines and `//` comments between them ([refinement/README.md](../refinement/README.md#the-whole-file)).

- **Two trusted files changed,** with the project's owner's consent. `Text.antt` has four definitions more: `header`, `prototype`, `is_in_comment` and `are_comments`. In `Thread.antt`, `has_code` of `RunsThreads` lists all of the file's texts, and `has_no_more` is new.
  `Refines` is as it was, since 34 of the 80 proofs in `run.py` are of single functions of the pixel kernel, which have others around them.
- `Entry.antt` proves the new claim for every kernel, and rattle-ptx writes one `refl` more. `Proved.antt` only makes two of its lemmas public, and the other files of `refinement/` are as they were.
- **No `.ptx` file changed.** `golden/pixel.ptx` and the 45 of `golden/proved` are the same, byte for byte.

**What came out.** AnTT accepts it with no axioms for the pixel kernel, the 45 small kernels and the optimized `f32` kernel.

**The eleven files of E150 are refused for each of these 47 kernels,** and so are two more, with a comment that ends with a `\` and with a `/*` in one. ptxas accepts those two. The 13 are in `tests/refinement/wrong_files.py`.

**Each is refused by the theorem, and not by how the test cuts the file.** That needed two changes in `run.py`, which now cuts at the end of the entry's own text, and at the header and the prototypes. In the run in which AnTT refuses `entry_theorem`, it accepts all of this about the same file:

- the functions' theorem, and the statement from before, so the file would have passed;
- for twelve of the files, that with the cut which `entry_theorem` got, the file is exactly the texts and what is between them, and which of the pieces between aren't comments. They are the expected ones and no others, and AnTT's error is at that condition;
- for the one with another header, that the right header isn't in the file at all.

Apart from AnTT, a scan in Python finds no cut of any of these files with only comments between the texts, and exactly one of the right file, the one that the test uses.

**The test finds a weaker theorem.** These were tried by hand on `double`:

| Changed | Files that are no longer as expected |
|---|---|
| a comment may have any character | the two added ones. None of the eleven, which is why they were added |
| a comment needs no line's end | the function's first line in a comment |
| anything is a comment | all but the one with another header |
| `run.py` cuts to the end of the file, as before | the five that E150 names |

**One existing test expected such a file to pass.** `a longer name beside it` in `run.py` adds `.global .u32 NAME_, xNAME;` to a file with a table `NAME`, to show that a longer name isn't taken for the table's own. That is also a table that no proof covers. So for a whole kernel only `entry_theorem` has to be refused now, for what
is between the texts, and the functions' theorem still has to be accepted. For proofs of single functions the test is as it was. With the old expectation `scripts/check.sh --full` was red, for this test alone.

**The hash.** `gpu/ptx_hash.py` asks AnTT for the text that the pixel kernel's proof is about, and compares its SHA-256 with that of `golden/pixel.ptx` and with the one in `launcher/pixel_launch.c`. All are `d231d377…`. With one byte changed, at six places in the proof's file, four in the golden file and three in the launcher's number, it
fails each time. `scripts/check.sh` and `link.sh` run it. **This is a tested check in a trusted launcher, and not a proof.** `launcher/pixel_launch.c` hasn't changed.

**What is still assumed:**

- that ptxas and the driver take empty lines and comments for white space, as the PTX ISA 9.5 says (4.2), and that a prototype adds nothing to its function. ptxas refuses a prototype with another parameter type, and two functions with one name. Both were tried;
- that the launcher does what it says, the comparison of the hash among it. The optimized `f32` kernel has no such launcher yet;
- all that C34 and C24 name: the model of PTX, the driver's part, the stack, and `run.py`, which copies the file into AnTT.

**None of the wrong files was run on a GPU,** and nothing here was. The right files are those that ran there before (E109 and earlier).

**`scripts/check.sh --full` is GREEN,** in 45 minutes on 4 cores: all 80 proofs of `run.py`, the 88 functions of the pixel kernel, the nine simulated pixels, and the optimized `f32` kernel, whose proof also refuses 74 of 74 versions with a wrong instruction. In that run ptxas answered for the 13 files of each of the 47 kernels as E150's table and the lines above say. After it `accepted.py` finds no file changed since
`antt-core` accepted the launch's proof (E152).

Rerun: `scripts/check.sh --full`

## E152. The launch's proof on top of it (M11a)

M6's proof of a launch rests on `Text.antt` and `Thread.antt`, so all of it was made again. No trusted file in `launch/` changed. `launch/thread/Example.antt`, which isn't trusted, says of `double`'s file that it is its texts, and now names the header and the prototype too.

On 4 cores with 16 GB of memory: the library, proved from source with one job, took 11 minutes, `antt-core` a minute and a half, and `link.sh` 3 minutes.

**`antt-core` accepts the final theorems, with the axioms that they had in E110:** excluded middle (`Prim.Axiom.lem`) for `Final.launch_pixels`, and none for `statics`, `alone`, `example`, `checks`, `threads`, `example_thread`, `pictures`, `example_picture`, `example_given` and `example_given_launch`. `link.sh` fails if one has another.

The `.ptx` file of the proof that `antt-core` took has the hash of E151. `launch/thread/check.py` and `launch/ray_tracer/thread/check.py` refuse their 67 and 26 wrong versions. The wrong versions of the link itself, in `launch/ray_tracer/unfinished/README.md`, weren't tried again.

It is about the `f64` kernel. Nothing is proved of a launch of the `f32` kernel.

Rerun: `launch/ray_tracer/unfinished/README.md`

## E153. The launch's proof made again on GitHub's machines

`scripts/weekly.sh link` does what `launch/ray_tracer/unfinished/README.md` says, on a machine that had none of the project's files but the toolchain. At commit `6a0c14a`, in run 51907574681 of `.github/workflows/weekly.yml`, 22 minutes in all:

| | |
|---|---|
| The library and the crates of `gpu/`, proved from source with one job | pass, 11 minutes |
| `antt-core`, built from upstream's source | 1 minute |
| `link.sh` | **accepted**, 4 minutes. Excluded middle (`Prim.Axiom.lem`) for `Final.launch_pixels`, and no axiom for the ten others, as in E152 |
| `accepted.txt`, which `link.sh` writes again | as committed, so the proof is of the files that are here |

The same run made the toolchain anew with `scripts/setup.sh`, and all of `scripts/check.sh --full` passed with it. The other parts of `scripts/weekly.sh` passed too: the rest of `launch/`'s checks, the counts of P18, the PTX of the speed test's trees, `tests/upstream` with the results that it has, and upstream's proofs about its optimizer, whose four wrong versions were refused.

**This isn't the reproduction that M11b asks for.** The Rattle compiler is the unofficial build that `setup.sh` installs, pinned by its SHA-256 (E63), and what M11b's audit is about hasn't been looked at. The wrong versions of the link itself weren't tried.

Rerun: `scripts/weekly.sh link`, with 25 GB of disk and 15 GB of memory, or `gh workflow run weekly.yml`

## E160. The two kernels of a sum over several launches (M13)

`kernels/sums` has `sum_bytes`, for the first launch, and `sum_words`, for each later one. An index sums a chunk of its own: up to 256 elements from `256 * index` on. [M13_DESIGN.md](M13_DESIGN.md) has the program that they are for.

**Each by itself is proved, from its contract to its PTX. Nothing is proved of several launches, and neither ran on a GPU.** No trusted file changed, `tests/refinement/run.py` among them, and neither did rattle-ptx.

| Step | Result |
|---|---|
| Rattle, on the contract `result ≡ specs.part context.now.now index`, with `#[total]` | a verdict with no axioms, in 6 s. `sum_words` asks that all elements together are below 2^64, and `sum_bytes` asks nothing |
| AnTT, on the proof that rattle-ptx writes of each, with `core`'s `len`, the entry and the whole file. `kernels/sums/prove_ptx.py` has `run.py` do this, with its own code | accepted, no axioms |
| The same with one instruction changed: 932 changes of `sum_bytes` and 918 of `sum_words` that give another result in the simulator | none has a proof |
| 13 files with something else in them, and 6 other entries, for each | none has a proof, each for its own reason |
| ptxas, for sm_75 and sm_89 | accepted, no warnings |
| The simulator, for 1,024 indices: a slice of 1,000 bytes and one of 600 numbers, so with a chunk that isn't full, and empty ones | the CPU's bytes (`golden/proved`) |

**Wrong versions.** `kernels/sums/check.py` has ten, and the theorem step refuses each at a goal about the mistake:

| Wrong | Refused at |
|---|---|
| chunks that overlap by a byte, or miss their first or last one | the invariant, where the loop begins |
| `<=` at the chunk's end | the invariant, after a round |
| no check of the slice's length, or `<=` there | the element is in the slice |
| a chunk that isn't full gives 0 | the result |
| a counter that stands still | the measure gets smaller |
| sums in 32 bits | the number fits its type |
| nothing asked of the sums' size | the addition doesn't overflow. AnTT gives an example: a sum of 2^64 - 1, and then a 1 |

**Launches one after another, as a test.** The same script runs the PTX in the simulator, each launch on what the one before left: 15 inputs, of 0, 1, 255, 256, 257, 511, 512, 513, 65,535, 65,536 and 65,537 bytes, some of them all 255 or all 0. With one, two and three launches it gives Python's sum. Each array on the way
is right too, and nothing else in memory changes. With the launches in the wrong order the result is another number.

### Changed MIR that the checker accepts

The tests of `tests/refinement/run.py` change each byte of a function's MIR, and want the checker to refuse the code for it. For these two kernels the checker accepted 23 changes. For 4 of them the test sees by itself why that is right (`Alike.antt`). **The other 19 were looked at one by one. In each the changed MIR gives what the right one gives, so the code is right for both, and none shows a fault of the checker.**
They are all in the loop, which `Alike.antt` doesn't look into.

The loop, as MIR has it. An exit's number says how many blocks or loops around it to leave out, from the inside:

```
block A {
  loop L {
    block C {
      block B {
        if !(at < end) { exit 0 }          to the end of B
        if !(at < length) { exit 0 }
        left = length - at;  left = left - 1        nothing reads `left`
        place = &all[at];  one = *place;  sum = sum + one as u64;  at = at + 1
        exit 1                              to the end of C
      }
      exit 2                                to the end of A
    }
  }
}
```

| What changed | Bytes from the end: `sum_bytes`, `sum_words` | Why the checker accepts it | Is it the same? |
|---|---|---|---|
| `block C` is a `loop` | 177, 168 | `exit 1` now goes to C's head, and not by its end to L's. C is all that L has, so both are one place in the code | yes. The same statements come next. No way leads to C's end but that one |
| the first `exit 0` is `exit 3` | 146, 137 | it leaves A at once. After B comes only `exit 2`, which leaves A | yes |
| the second `exit 0` is `exit 3` | 126, 117 | the same | yes |
| `length - at` may wrap | 97, 88 | `sub.u64` is the code for both | yes. It is only reached with `at < length`. Nothing reads the result |
| `left - 1` may wrap | 87, 78 | the same | yes. `left` is at least 1 there. Nothing reads the result |
| the element's type in `&all[at]`: the function's term 0 for `u8` | 68, none | term 0 is `u8` | yes. It is the same type |
| the element's type in `*place`, so too | 53, none | the same | yes |
| the cast from `u8` to `u64` may lose bits | 48, none | the code keeps the low 64 bits in both | yes. A `u8` loses none |
| `sum + one` may wrap | 37, 37 | `add.u64` is the code for both | yes, where the right one is defined, which is where the sum fits. Rattle proves that it does |
| `at + 1` may wrap | 26, 26 | the same | yes. `at` is below `end` |
| `exit 1` is `exit 2` | 11, 11 | it goes to L's head at once. After C the loop goes there | yes |

`sum_words` has no counterpart for three of them. It casts nothing. And 3 more in the byte for `u64` where it says the element's type names a term that the function doesn't have, so the checker refuses that.

**Asked of somebody else, too.** That the checker accepts them can't show that the checker is right. So `kernels/sums/changed_mir.py` gives each changed function to upstream's interpreter of MIR, which knows nothing of PTX. On slices of ten lengths from 0 to 700, for five indices each, all 19 give the 50 results of the right program and end as it does.
Of 269 other changes, which the checker refuses, 266 show there: another result, a fault, no end, or a file that isn't MIR any more. So the test can tell. For the other three the checker says no to code that may well be right, which it may.

**What this doesn't show.**

- That launches can be put together, that all sums fit for each slice of some length, or that the rounds come to an end. That is what M13 has to prove.
- Anything on a GPU. `scripts/gpu_test.sh` runs the two kernels now, since they are in `golden/proved`.
- The interpreter's run is a test, for those inputs. The argument for each change is the table's.

Rerun: `scripts/check.sh --group refinement-2`, or after it `python3.13 kernels/sums/check.py out/proved out/sums`, half a minute, `python3.13 kernels/sums/prove_ptx.py out/proved out/sums_ptx`, a minute, and `python3.13 kernels/sums/changed_mir.py out/proved out/changed_mir`, 20 seconds, which isn't part of `check.sh`

## E161. Launches one after another, for any kernels (M13)

M6 has a theorem about one launch, and it takes for granted that memory holds the kernel's input when the launch starts. For a second launch that reads what the first one wrote this has to be proved. `launch/chain` does that.

**If each launch leaves what the next one asks for, all of them together leave what the last one does.** `composes` in `launch/chain/Composes.antt` says it for a list of launches of any length and of any kernels, and AnTT accepts it with no axioms. Nothing in it is about a sum or a picture.

**There is one new trusted file,** `launch/chain/Chain.antt`, which the project's owner read and approved before it was committed. It says what it means that launches ran one after another. No other trusted file changed, and neither did M6's theorem or its files. [The README](../launch/chain/README.md#what-is-trusted) has each assumption, and whether M6 has it too.

- **`does` in `One.antt`** makes one launch of any kernel a part of a chain, by M6's `launches_right`. `HoldsInput` is what the launch asks of memory. It is a fact to prove, where M6 has an assumption.
- **`Elements.antt`:** an array of `u8`, `u32` or `u64` that a launch left has, byte for byte, what upstream's layout gives a static array of those numbers. That is how the program for one call has its input (E68), so the next launch can take the array as it is.
- **`NoMore.antt`:** M6's `IsALaunch` gives all that `Chain` asks of a launch's start, for the memory that M6 speaks of. So `Chain` assumes nothing more there. With one bound made tighter in `Chain`, AnTT refuses this.

| What | Result |
|---|---|
| All 92 declarations, from an empty cache | accepted, no axioms, in 15 s |
| `double` launched twice, where the second launch's context is any one element that the first one left | each result is the element's low 32 bits times the index |
| Two kernels with all their runs: `outer` of `launch/thread`, which calls and reads a table, for 3 results, and then `double` on the first of those | a `Chain`. It leaves 49, 50 and 51, and then 0, 49 and 98. By the theorem these are made from a number that `outer`'s contract allows, whatever that contract is. Rattle's proofs of the two kernels are the only premises left |
| 23 changed versions | refused, each where what was changed is needed |

**The changed versions.** Each of these leaves the theorem without a proof: memory needn't stay between two launches, a launch may begin before the last one has ended, it finds what the last one found and not what that left, the host needn't see the end, a stack may lie on the program's memory, memory may hold numbers that are no bytes, the array may lie on the input, the
input needn't be there, or may be in memory that isn't the program's, or a table may be elsewhere. For `double` twice: another buffer, the next element, one past the last, and the launches in the other order. For the two kernels: `double` starts from what was there before `outer` ran, or stops too early.

**A mistake of the first draft.** It left out kernels with tables of constants, and then none of the kernels with an example of their own met its premises, so nothing showed that they can be met. Now where the tables are is a premise, as in M6.

**What this doesn't show.**

- That any launcher sees to a `Chain`. None here makes more than one launch.
- That a launch ends. It is a premise, as in M6.
- Anything of `kernels/sums` or of a blur. For the kernels of a sum it is still to be proved what one launch leaves.
- Anything on a GPU. That a GPU keeps memory between launches, and shows it to the next one, is assumed.

Rerun: `python3.13 launch/chain/check.py out/refinement out/launch_chain`, after `scripts/check.sh`, half a minute

## E162. One launch of each kernel of the sum, for any slice (M13)

**After a launch of `sum_bytes` or `sum_words`, element `i` of the array is the sum of the slice's chunk `i`, and nothing else has changed.** `leaves` in `launch/sums/Kernel.antt` says it, for every slice that fits, for the PTX in `golden/proved` and in whatever order the threads go. AnTT accepts it with no axioms. Its premises are that the launch has ended, that memory held the slice, where the buffers lie, and that the kernel meets its contract in the runs of a program that calls it once.

**The last of these is proved too, but apart.** E164 puts them together. The compiler checks `launch/sums/proofs/` in the step that proves the kernels, and accepts it with no axioms. From its own goal for a kernel it has that no run of that program does anything undefined, and that a run which says yes has the right sum. The compiler's step can't see the proofs about the PTX, and AnTT can't see the compiler's proof. Both halves have the same `Slice`, and the MIR that rattle-ptx was given, and each checks that these are its own. To put them together is `antt-core`'s work, as for the ray tracer (E69).

This is what `double` has in E68 and E76 for a context of four bytes, and the ray tracer in E69 to E78 for a scene. Here the context leads to an array of any length:

- **Upstream has the rule for a slice in read-only memory,** `reads_slice`. So the program's proof is short: 500 lines with the linking. The ray tracer's was about 3,100.
- **`core`'s `len` is proved here,** as a crate of its own with a slice's type, against `core`'s own contracts for it. So nothing of the library has to be proved from source for these kernels, which took 25 GB and up to 17 minutes for the ray tracer.
- **The memory is what a launch leaves.** `HoldsSlice` asks for each number, and for the slice's place and length. By `Elements` of `launch/chain` that is, byte for byte, what upstream's layout gives the two statics. So it doesn't matter whether the host wrote them or the launch before.

| What | Result |
|---|---|
| The compiler, on `kernels/sums` with `launch/sums/proofs/`, for both kernels | accepted, no axioms |
| AnTT, on both of rattle-ptx's proofs beside only the types that the program has | accepted |
| AnTT, on what a launch leaves, for both kernels | accepted, no axioms |
| 6 changed versions of the first | refused |
| 14 changed versions of the last | refused, each where what was changed is needed |

**The changed versions.** For the compiler: the claim is about the next chunk, `main` says yes without comparing, the program has another kernel, `len` reads the slice's address, the slice is longer than its array, and the sums may be too large for 64 bits. For AnTT: the claim is about the next chunk, or about elements four bytes apart, other MIR, another function behind the entry, the other kernel's PTX, a wrong place, length or distance of the numbers, the array on the slice's elements or on its length, another context, too many results, a slice past what upstream's memory has room for, and an example whose slice is elsewhere.

**Not shown:** a run of either kernel in AnTT. `Example.antt` has a slice that meets all that is asked of memory, and `launch/chain` has starts and whole runs, but of other kernels. `kernels/sums/check.py` runs these in the simulator.

Rerun: `scripts/check.sh --group refinement-2`, or after it `python3.13 launch/sums/check.py out/refinement out/launch_chain out/sums_ptx out/sums_launch`, a minute

## E163. The sum of a slice, by several launches (M13)

**When the last launch has ended, its one number is the sum of all bytes of the slice.** `leaves_the_sum` in `launch/sums/Sum.antt` says it for every slice that fits, with as many launches as it takes, and in whatever order the threads of each went. AnTT accepts it with no axioms. It uses `composes` (E161), which knows nothing of a sum, and what one launch leaves (E162).

What is proved on the way, in `Rounds.antt` and `Sum.antt`:

| | |
|---|---|
| Each element is in exactly one chunk | the chunks' sums add up to the slice's, whatever is in it (`keeps_total`). The last chunk may be partly full |
| No sum overflows | bytes add up to at most 255 times their number, which is below 2^64 here, and no partial sum is above the whole |
| Fewer numbers are left after each launch, until there is one | `gets_smaller`, and `it_ends` for any length |
| At most five launches | `are_few`, for as many first results as a `u32` counts |
| The bound | up to `2^40 - 2^15` bytes, and for no more, each chunk has a thread with an index of its own below 2^32, in whole blocks of 128 (`is_the_bound`) |
| No bytes | one launch, whose one thread sums an empty chunk |
| Each launch finds what the one before it left | from `composes`. No later launch's array lies on a context that is still to be read |

**What the claim assumes:** that the launches ran one after another and each has ended (`Chain`), where the buffers lie (`IsReady`), and what the host wrote before the first (`HasInput`). And that each kernel meets its contract in the runs of the program for one call, which is E162's premise. E164 has it proved. **It doesn't say that a launch ends.** The number of launches is finite. Whether the driver and the GPU finish each is outside of any proof here.

| What | Result |
|---|---|
| `launch/sums`, with the 20 changed versions of E162 | as expected |
| 300 bytes, for which there are two launches (`TwoLaunches.antt`) | meet all that is asked of the buffers and of the host |
| 18 more changed versions | refused, each where what was changed is needed |

**The changed versions.** Of the arithmetic: two threads sum the same chunk, a chunk leaves out its last element or begins one late, the last chunk is dropped if it isn't full, a round may leave as many numbers as there were, four launches are always enough, the bound is a byte higher, a byte may be 256, and no bytes need no launch. Of the launches: a sum may be too large for 64 bits, a launch reads the array that it writes instead of the last one's, it reads too few numbers, the launcher forgets how many are left, the first launch is one of the other kernel, an array lies on the context of a later launch, the launcher stops with two numbers left, and the result is read from the first array. And of the example: one of the 300 bytes isn't there.

**Not shown:** that these launches run, in AnTT. In the simulator they do, and give the CPU's sum (E160).

Rerun: as in E162

## E164. The sum's proof, with the compiler's proofs of its kernels (M13)

**`antt-core` accepts `Final.sum`: several launches leave the sum of a slice of bytes, with no premise about the kernels and no axioms.** E163 has it from what Rattle proves of each kernel. That was checked in the compiler's step, and the rest in AnTT beside the PTX. `launch/sums/link.py` writes the term that joins them, and gives `antt-core` that and all that it rests on. It is about the PTX in `golden/proved`, byte for byte.

| Step | Result |
|---|---|
| Upstream's library and `kernels/sums` with `launch/sums/proofs/`, proved from source | 11 minutes on 4 cores |
| `antt-core` on upstream's logic, the 3,621 other modules that the term reaches, and the term | accepted. `Final.sum` rests on 33,627 other items, and on no axioms |
| The same with the two kernels' proofs exchanged | refused |
| The same with the proof about `sum_words` for both kernels | refused |

- **The compiler's theorem holds for whatever the library hides.** The proof of each kernel is stated for any value of 122 private definitions of `core`, `alloc` and `std`, most of them about iterators and cells that the kernels don't use. The term gives it the library's own. `link.py` reads which those are from the theorem as `antt-core` prints it.
- **The two halves have types of their own.** Each has a copy of `Slice`, so its records are two types with the same fields. The term takes them apart and puts them together again. The program for one call is the same in both, by computing.

**What this doesn't show.** The compiler that proved the library is the unofficial build of E63. `antt-core` checked its proofs again, so they don't rest on it. The run was by hand, once, and no check repeats it. What the claim assumes of the launches is as in E163.

Rerun: the four steps at the end of [launch/sums/README.md](../launch/sums/README.md#run-it), about 20 minutes, with 15 GB of memory and 20 GB of disk

## E165. The launcher of the sum, on a fake driver (M13)

**`launch_sum` in `launcher/sum_launch.c` sums a slice of bytes by as many launches as it takes.** If it gives 0 only when `launch/sums/Promises.antt` allows it, the number that it leaves is the sum: `gives_the_sum` in `Promised.antt`, which AnTT accepts with no axioms. Nothing proves that it keeps the promise. Both files are new and trusted, and the project's owner read and approved them before they were committed. No existing trusted file changed.

**No GPU here.** E166 has the run on one. The driver is a stand-in, `tests/sum_launch/fake_cuda.c`, which computes what the kernels' contracts say, and only when the launcher waits for a launch. It ends the program if a launch begins before the last one has ended, if the host writes to the memory between two launches, or if memory is asked for or given back in between.

| Test | Result |
|---|---|
| 80 slices of 0 to 20,000,003 bytes, in one to four launches, against the CPU's sum: random bytes, all 255, and only the last one 1 | the same |
| The same, built to stop at C's undefined behavior | the same |
| The PTX of both kernels in the simulator, on the memory that the launcher made for 700 bytes | leaves what the next launch finds, and the sum |
| Each call of the driver fails, the second and later ones too, another PTX file, none, a driver that can't be opened, and memory at an address that the proof doesn't cover: 24 cases | an error, and the result is left alone |
| **Added after an audit of `d238534`:** the driver gives a stack a byte too small, or memory that isn't at a multiple of 8, is below 4096, past 4096 below 2^47, or ends past that | refused, and the result is left alone. A launcher without the test for one of these goes on, so each of the 5 tests is needed. Three of them had no test before |
| 2^40 - 2^15 bytes, one more, and 2^64 - 1 | goes on to the driver, and refused twice before it |
| 14 changed launchers: it doesn't wait, or not each time, a launch reads the wrong array or too few numbers, a last chunk that isn't full is dropped, it stops too early, the wrong kernel, order or result, no thread for no bytes, the host writes in between, and too few threads | each found |
| 5 changed versions of `Promises.antt` | refused by AnTT |

**With the compiler's half, checked as one.** `launch/sums/link.py`, run once by hand as for E164: `antt-core` accepts `Final.launch_sum : GivesTheSum`, with no premise about the kernels and `axioms: none`, and `Final.sum` again. It refuses the same two wrong joins. The run before it failed: a changed version of `Promises.antt` that is accepted by itself had stayed in the cache in the right one's place. `launch/sums/check.py` checks the right version again after the changed ones since then. No check repeats `link.py`.

What it has in common with `launcher/pixel_launch.c`, the driver's functions and the SHA-256, is that file's text, which the test compares. It loads only the two files of `golden/proved` whose hashes it knows.

**Not shown:** that a driver keeps the program's memory as it was between two launches, that its blocks don't overlap, and that no stack lies on them. That is `Chain`'s part of the promise, and a fake driver says nothing of it.

Rerun: `python3.13 tests/sum_launch/run.py out/sum_launch`, 5 seconds. On a GPU: `scripts/gpu_sum.sh`

## E166. The eighteenth run on a GPU: the sum, over up to five launches (M13)

**`launch_sum` gives the CPU's sum for all 81 slices** on an RTX 4080 SUPER, driver 621.47, on 2026-12-26. The project's owner ran `scripts/gpu_sum.sh --large`:

```
gpu     NVIDIA GeForce RTX 4080 SUPER, 621.47, 16376 MiB
seed 13
...
  five launches   4294967297 bytes  PASS  547608330240
ALL 81 PASS
```

| Slices | Launches |
|---|---|
| No bytes, 1, 2, 255 and 256 bytes | 1 |
| 257 to 65,536 bytes: full chunks, one byte less and one more | 2 |
| 65,537 to 16,777,216 bytes | 3 |
| 16,777,217 and 20,000,003 bytes | 4 |
| 2^32 + 1 bytes | 5, the most that there can be |

Each length up to 20,000,003 has random bytes, all 255, and only the last byte 1. 20 more slices have random lengths. The launches are what the launcher makes of each length. The report doesn't list them.

- **It ran from an archive, not from a checkout,** so the report says "commit unknown, with changes". The launcher, `sum_run.c`, the script and both PTX files in the archive are byte for byte those of commit `b12e613`, and the launcher refuses other PTX. The script has since been changed in what it says of the commit, and gives the launcher's SHA-256 too.
- **The CPU's side was looked at again on another machine:** the first 80 lines are the same there with the fake driver, and the sum of the last slice is what arithmetic gives for its bytes.

**What this shows and doesn't.** The GPU and its driver did what the theorem asks of them in these runs. That is evidence and no proof: it is one GPU, one driver and one run of each slice.

Rerun: `scripts/gpu_sum.sh --large`, on a machine with a GPU

## E167. The sum's proof joined again, by both kernels, and each week (M13)

**E164 and E165 had one run by hand, and nothing said for which files.** An audit of `d238534` repeated it from source: the library proved again, `antt-core` built again, and `link.py` as it was. The result is the same, down to how many items each theorem rests on. Then AnTT's proved kernel got the same terms, which it hadn't before.

| | Main kernel | Proved kernel |
|---|---|---|
| `Final.sum`, which rests on 33,627 other items | accepted, no axioms | accepted, no axioms |
| `Final.launch_sum`, on 33,632 | accepted, no axioms | accepted, no axioms |
| The two kernels' proofs exchanged | refused | refused |
| The proof about `sum_words` for both | refused | refused |

The statements have the content hashes `66ea0bb27b2b11b2702a2465cab19bfd63a746bd20cd05b0c781606a2269d434` and `7f62a58ed8024cbfe7e0e52eb60fa84fd749477b16f86234dab7afeed55d53ba`.

**What repeats it now.** `launch/sums/link.sh` does all of this for the files that are here, from the proofs about launches on. If both kernels accept, it writes the SHA-256 of each file that the theorems are made from to `launch/sums/accepted.txt`. `scripts/weekly.sh sums` runs it with the library proved from source and wants the same `accepted.txt`. `scripts/check.sh` has a new check, `sums-accepted`, which is red if one of those files has changed since.

**So a change to any of them needs `link.sh` again,** as for the ray tracer's. Those are the kernels of the sum, their PTX and proofs, `refinement/src/`, and what `launch/thread/`, `launch/chain/` and `launch/sums/` have.

**What this doesn't show.** Anything new of the theorems: what they assume of a launch, of the time between two and of the launcher is as in E163 and E165. The compiler that proved the library is the one of E63, and `antt-core` checked those proofs again.

Rerun: `scripts/weekly.sh sums`, about 40 minutes, with 20 GB of disk and 15 GB of memory

## E170. The CPU's results, made again (M11b)

The simulator and the GPU runs are compared with the CPU's pixels in `golden/stairs_*.dump`, and with its `sin_cos` in `tests/trig/cpu.txt`. Those files were made once, and no check made them again. `tests/scene_dump/check.py` does, in a container with a bare Ubuntu 24.04.5
(`ubuntu-base`, by its signed SHA-256) that had only what `scripts/setup.sh` installs, at commit `11e717f`:

| | |
|---|---|
| `tests/trig/cpu.txt` | the same bytes |
| `golden/stairs_64x48.dump`, `golden/stairs_320x240.dump` | the same, but for the addresses: all 9,216 and 230,400 bytes of pixels, and the scene, its things and its noise |
| `golden/stairs_320x240_cpu.ppm` | the same pixels |
| The committed dump with one bit of a pixel, of the scene, of a thing or of the noise changed, with the scene leading elsewhere, or without a line | found, each for what was changed |
| The committed dump with the scene at another address | no difference, as it should be |

**A dump can't come out byte for byte.** It has the addresses at which the scene lay, and Linux picks others for each run.

**What this doesn't show.**
- Anything of another CPU: it was one Xeon, in the cloud. Nor of a GPU.
- That these pixels are right. They are what upstream's program gives, built without its proofs by the unofficial compiler (E63).
- `scripts/check.sh` doesn't run it. The text in `golden/mir/` is still as it was made for E1, and wasn't made again.

Rerun: `python3.13 tests/scene_dump/check.py`, 49 seconds on that machine

## E171. The proofs made again in a container with a bare Ubuntu (M11b)

At commit `11e717f`, in a container with `ubuntu-base` 24.04.5, whose checksums Ubuntu has signed, on 4 cores with 15.7 GB of memory. It had no compiler, git, curl or Python, no folder of this project, and a user who may use sudo. The repository was cloned from GitHub. Only the proxy of
the network and its certificate were added.

| | Result | Time | Most memory of its processes | Disk |
|---|---|---|---|---|
| `scripts/setup.sh` | done, with the compiler of E63 by its SHA-256 | 20 min, of which AnTT 16 | 6.8 GB | |
| `scripts/check.sh --full` | **GREEN**: all 30 checks, with 80 proofs and nine pixels, and no committed file changed | 50 min | 11.4 GB | 21 GB in `out/` after it |
| `scripts/weekly.sh link`: the library and the crates, proved from source | built, then **RED**, see below | 10 min | 8.6 GB | 10 GB |
| The rest of it by its own commands: `antt-core` built, and `link.sh` | **accepted**, with excluded middle for `Final.launch_pixels` and no axiom for the ten others. `accepted.txt` came out as committed | 2 and 3 min | | |

- **`weekly.sh link` failed at first, and not in a proof.** Bazel's server had ended, but `bazel shutdown` waits until its process is gone, and the container's first process took no note of that. So it stayed as a zombie. In Docker, `--init` prevents this. `scripts/reproduce.sh` looks for it before it begins.
- **The disk that README.md asked for was too little.** `out/` alone has 21 GB after `check.sh --full`.
- ptxas and nvdisasm have the SHA-256 `983b0e92…c461` and `cc66fad7…4f50`. `setup.sh` takes them by their version and by the checksum that PyPI gives at that moment.
- Another build ran beside a part of the setup and of `check.sh`, so the times may be shorter without it. The memory is that of the container's own processes, looked at every 5 seconds.

**What this doesn't show.**
- **Nothing of the Rattle compiler.** It is the unofficial build, as in E153.
- It isn't M11b's reproduction. The project's own agent ran it, in several steps and not with one command, and helped one of them along.
- The other parts of `scripts/weekly.sh` weren't run there. No GPU was used.

Rerun: `scripts/reproduce.sh WORK_DIR`, in a container with an init

## E172. AnTT's proved kernel accepts the launch's proof (M11b)

AnTT has two kernels. `antt check` uses the main one, and so does `link.sh`, by `antt-core --kernel new`. E69 says that the other, which its authors have proved sound, wasn't tried. `launch/ray_tracer/unfinished/proved_kernel.sh` tries it, on the files that `link.sh` left in E171:

| Given to `antt-core --kernel proved` | Result |
|---|---|
| The logic, the 3,970 modules and the term | **accepted**, in under 2 minutes. All eleven theorems have the statements that `link.sh` accepted, by their hashes, and the same axioms: excluded middle for `Final.launch_pixels`, and none for the others |
| The seven wrong versions of the link in `launch/ray_tracer/unfinished/README.md`, which E152 didn't try again | **refused**, each at the name that the README has. 20 minutes for all |

The statements of the two that count, by AnTT's content hash: `Final.pictures` is `6448f0da4137cf166705dfde418039dade47e49341fee4dda740b1fa303b6561`, and `Final.launch_pixels` is `b809e7c37a646c9d97b62405c7a9fb57453fd06396d672cbc3a37c3cac950c5e`. Whoever makes the proof again can compare theirs.

**What this shows.** A wrong yes now needs a fault in both kernels, or in what they share: `antt-core`'s reader and `num-bigint`. And by its authors' theorem, what this kernel accepts without axioms has a model. That is so for `Final.pictures` (P14).

**What this doesn't show.**
- **The model isn't one for `Final.launch_pixels`** (P15), since that rests on an axiom. The kernel says only that it follows from excluded middle.
- That theorem is about the kernel's rules, as translated to Lean. The authors haven't published its proof, and list what else a yes rests on (upstream's `antt/docs/kernel/proved.md`). The proved kernel was ported from the main one, so they may share a mistake where that theorem is silent.
- Nothing of the statements. A kernel says that a proof is right, and not that the claim is the one that somebody wants.
- The proofs that `scripts/check.sh` has AnTT check, from MIR to PTX, aren't given to it by themselves. That of `pixel_kernel` is among what was accepted here.

Rerun: `launch/ray_tracer/unfinished/proved_kernel.sh WORK_DIR`, and the same with `--wrong`, after `link.sh WORK_DIR`

## E180. The two kernels of a blur, and why it is rounded once (M12)

`kernels/blur` has `rows`, for the first launch, and `columns`, for the second. [M12_DESIGN.md](M12_DESIGN.md) has the blur, what else was compared, and the program that they are for.

**Each kernel is proved, and so is that the two passes together are the blur. Nothing is proved of a launch or of the PTX, and nothing ran on a GPU.** No trusted file changed, and neither did rattle-ptx.

| Step | Result |
|---|---|
| Rattle, on both contracts, with `#[total]`, and in the same step on the lemmas in `proofs/` | a verdict with no axioms, in 4 s |
| ptxas, for sm_75 and sm_89 | accepted, no warnings. No function has a frame |
| This machine's results for 61 × 47 pixels, noise and shapes (`golden/blur`) | the reference's bytes, in between too |
| The simulator: a launch of `rows` and then one of `columns` on what it left, for 32 pictures | the reference's bytes, in between too, and nothing else in memory has changed |
| The same for 45 pixels at the corners, the edges and the middle of four pictures: 65,536 × 65,535, 2,147,483,584 × 2, 1 × 4,294,967,168 and 4,294,967,168 × 1. Only the pixels that they need were in memory | the reference's bytes |
| 28 wrong versions | refused, each at a goal or a lemma about the mistake |

**The reference** is in `check.py` and has no part of the kernels' code: one sum over 25 pixels, with places that may be negative and are then moved to the edge, and one exact division. The 32 pictures are three with no pixels, 1 × 1, one row, one column, sizes below the 5 of the square, odd and even ones, all of one value, single points, a checkerboard, a step, gradients and noise.
For 10 of them rounding after each pass would give something else. The launches in the wrong order give another picture, and a blurred picture blurred again is right too.

**What is proved in `proofs/`:**

| | |
|---|---|
| `Sums` | sums that aren't rounded can be taken along one axis and then along the other, in either order, for any weights and any size of the square |
| `Places` | what `near` is, and that nothing else is that. A pixel's place in the list, its x and its y give each other. Each pixel that one needs is in the picture |
| `Passes` | `two_passes`: the two passes give the blur, for every pixel of every picture. `rows_are_small`: what the first leaves is what the second asks for |
| `Rounding` | the result is the nearest number. It is between the least and the largest pixel that it takes, so a byte, and a picture of one color stays as it is. Rounding twice is up to 1 off, isn't the same, and depends on the order. With one row or one column it is the same |
| `Bounds` | up to 2^32 - 128 pixels, and for no more, each has a thread with an index of its own below 2^32, in whole blocks of 128. What fits in memory, and which weights fit in 32 bits |

**The wrong versions.** By layer:

| Refused by | What is wrong |
|---|---|
| a kernel's contract, 20 | the square goes one past the edge, starts a step too far, goes on at the other side or takes the last pixel but one. A pixel is missing, or there twice, in a row or a column. Two weights exchanged. Divided by 255 or by 16, or rounded down. The row's sum is divided already, or kept in 8 bits. Nothing asked of the sums' size. A row as long as the picture is high, or one longer. x and y exchanged. The pixel after the last is read. The picture may have fewer pixels than its size says. Each result is that of the next index |
| the theorem about both passes, 3 | both round, the second rounds down, or it takes one row five times. **Here each kernel's code keeps its own contract, which has the same mistake.** So only this theorem can see it, and nothing else complains |
| the lemmas on bounds and rounding, 5 | a bound that is one block too high, weights that don't fit, the same as an axiom, "rounding twice gives the same", and "it differs" for a picture where it doesn't |

A refusal says that the proof fails there. For some of them AnTT also prints numbers for which the goal is false.

**What this doesn't show.**

- That the PTX does what the MIR says. The simulator's runs are tests, one thread after another.
- That a launch leaves what the contracts say, or that the second finds what the first left.

Rerun: `scripts/check.sh --group model`, or `python3.13 kernels/blur/check.py out/blur`, a minute on 4 cores

## E181. The PTX of the blur's two kernels (M12)

**AnTT accepts the proofs that rattle-ptx writes of `rows` and of `columns`, with `near`, which both call, the `.entry` and the whole file, with no axioms.** The PTX is that of `golden/blur`, and the MIR that of E180's verdict. rattle-ptx, `refinement/` and `tests/refinement/run.py` are as they were. `kernels/blur/prove_ptx.py` runs the checks of `run.py` on these two, with its own code:

| | `rows` | `columns` |
|---|---|---|
| The functions, the entry and the whole file | accepted, no axioms | accepted, no axioms |
| One instruction changed, so that the simulator gives another result, or something wrong with a frame or a branch | 3,843 changes, none has a proof | 4,902 changes, none has a proof |
| One byte of the statements' MIR changed | 1,983 changes refused by `run.py`, and 36 more leave the code right. Of the 705 below, all but those that leave it right are refused | 2,929 refused, and 35 leave the code right |
| 13 files with something else in them | none has a proof, each for its own reason | the same |
| Other entries | 6, none has a proof | 8, none has a proof |

**`columns` gives a struct with one byte.** For a struct `run.py` counts on 8 wrong entries, and finds two of those only if it has several numbers. So the script adds two for this one: an entry that stores nothing, and one that stores a byte too far.

**Bytes that `run.py` leaves out.** It takes four bytes that say how many come after them for the count of the function's statements, and in `rows` finds such by chance in the middle: 531, where there are 766. So the first 235 bytes of statements weren't tried. The script changes them too, in 705 ways. In every other function here, and in `columns`, it finds the right place.

**Changed MIR that the checker accepts.** Most of it `Alike.antt` explains, such as a sum that may wrap for one that may not. It doesn't know two kinds, 14 changes in all, and each was read in both forms:

| What changed | How often | Is it the same? |
|---|---|---|
| the element's type in `&pixels[at]` or in the load from it: the function's term 0 for `u8` | 10, in `rows` | yes. Term 0 is `u8` |
| a 0 of type `usize` as `WideConstant`, which has room for 128 bits, for `Constant` | 4: the first call of `near` in each kernel, and the 0 that `near` gives, in both proofs | yes. Upstream's interpreter reads both by the same function, `scalar_value` |

**Asked of somebody else, too.** `kernels/blur/changed_mir.py` runs these 14 in upstream's interpreter, which knows nothing of PTX, on every pixel of six pictures from 1 × 1 to 6 × 7. All give the 132 results of the right program and end as it does. Of 506 other changes 489 show there, so the test can tell.

**What this doesn't show.** Anything of a launch, or on a GPU. The proof holds under the model of PTX in `refinement/src/Machine.antt`, as all others here.

Rerun: `scripts/check.sh --group model`, or `python3.13 kernels/blur/check.py out/blur`, a minute, then `python3.13 kernels/blur/prove_ptx.py out/blur/proved out/blur_ptx`, 3 minutes on 4 cores, and `python3.13 kernels/blur/changed_mir.py out/blur/proved out/blur_mir`, 10 seconds

## E190. A proof held of another kernel under a kernel's name

**`tests/refinement/run.py` accepts `half` of `kernels/integers` as `add`.** An audit of `d238534` found it. The PTX is what rattle-ptx writes for `half` with the entry `add`, and in both files its function has `add`'s name. The theorem is true of that file: its entry calls one of the file's functions, and that does what its MIR says. That this is `half`'s MIR, nobody asked.

So of a kernel's proof alone, rattle-ptx was trusted for which kernel it is about. No published proof was wrong. For the ray tracer and the sum, the proof of a launch names the kernel's id in AnTT (`Naming` of `launch/thread`), and the CPU's results would have shown it for the small kernels. For both `f32` kernels nothing in `scripts/check.sh` would have.

**Now AnTT has to accept, for each kernel, that its entry has the kernel's name and calls the function of MIR with the kernel's id.** `tests/refinement/whose.py` asks for it. The id comes from the verdict's file, by the kernel's path. What the scripts ask is trusted, and `Whose.antt`, which has the proof, isn't. No file of `refinement/src/` or `launch/` changed, and neither did `run.py`.

| What | Result |
|---|---|
| The 45 small kernels of `run.py`, and the pixel kernel | each is its own |
| `sum_bytes`, `sum_words`, `rows`, `columns`, the `f32` kernel and the one with a tree, by their `prove_ptx.py` | each is its own |
| `half` as `add` | its proof is accepted, and it is refused as `integers::add`. As `integers::half` with the entry `add`, which it is, it is accepted, and with the entry `half` refused |

**What this doesn't show.** Anything of a proof without an entry, as those of the pixel kernel's single functions. The kernel's own proof has all of those. And the kernels of `experiments/bvh_speed`, which have no contract, aren't asked about.

Rerun: after `scripts/check.sh`, `python3.13 tests/refinement/whose.py out/proved out/refinement all`, a minute, and each `prove_ptx.py`
