# Kernels

A kernel is a function `fn(context: &C, index: u32) -> T`, and a launch runs it once for each index.

## The programs

| Folder | What | Proof from MIR to PTX |
|---|---|---|
| `plain_gpu/` | The ray tracer's pixel kernel. `pixel_kernel.rt` is added to a copy of upstream's `plain` crate, and `program/` is a small program around it that gets Rattle's verdict | all 88 functions |
| `f32_pixel/` | The ray tracer's pixel in `f32`, with a proof of its contract. [Its README](f32_pixel/README.md) says more | Rattle's, of the contract, and one from the optimized MIR to PTX |
| `bvh_pixel/` | The same with a tree of boxes in place of the loop over every thing, and the same contract. [Its README](bvh_pixel/README.md) says more | Rattle's, of the contract, and one from the optimized MIR to PTX |
| `blur/` | `rows` and `columns`, the two passes of a blur in integers, for two launches. [The design](../docs/M12_DESIGN.md) says what they are for | Rattle's, of both contracts, and that the two passes together are the blur. And the one from MIR to PTX |
| `filter/` | A bilateral image filter in ordinary Rust, with `f32`, closures and a `Vec` | none |

## The small kernels with proofs

Each folder is a Rattle program with a `main.rt` and, in `proofs/Lib.antt`, what Rattle needs to prove it. They exist to
test the proofs that rattle-ptx writes, one feature at a time, so most compute nothing useful. They are in the order in
which the proofs came to cover them.

| Folder | Kernels | What it tests |
|---|---|---|
| `double/` | `double` | One product. [The walkthrough](../docs/WALKTHROUGH.md) follows it from source to proof |
| `integers/` | `add`, `shift`, `line`, `mask`, `half` | Unsigned integers of 32 and 64 bits |
| `structs/` | `mirror` | Structs in registers |
| `calls/` | `walk` | Functions that call others |
| `floats/` | `blend`, `slope` | `f64` arithmetic |
| `numbers/` | `narrow`, `signed` | Narrow and signed integers |
| `conversions/` | `rounded`, `clamped`, `ordered` | Between integers and `f64`, and comparisons of `f64` |
| `tables/` | `looked_up`, `entered` | Tables of constants |
| `wide/` | `carried`, `added`, `shifted` | 128-bit integers |
| `branches/` | `sorted`, `graded`, `limited` | `if`, early returns, and `\|` on `bool` |
| `frames/` | `kept`, `nested`, `copied`, `ignored` | Structs in memory, and functions with no result |
| `loops/` | `divisor`, `halved`, `rounds`, `stored`, `called` | Loops, also with calls in them |
| `enums/` | `asked`, `enclosed`, `picked`, `loaded`, `moved`, `joined` | Enums, `Option` and `switch` |
| `arrays/` | `filled`, `drawn`, `sliced`, `given` | Whole arrays, slices, and an array as a call's answer |
| `recursion/` | `folded`, `layered`, `traded` | Functions that call themselves or each other |
| `sums/` | `sum_bytes`, `sum_words` | The two kernels of a sum over several launches ([M13](../docs/M13_DESIGN.md)). They have exact contracts, and a slice as their context. `check.py` has wrong versions of them, and `prove_ptx.py` checks the proofs of their PTX |

To add one, write it here, then add it to `SMALL` in `tests/proved/run.py`, with its result's type and a context, and to
`PROOFS` in `tests/refinement/run.py`. `scripts/check.sh --update-golden` then adds it to `golden/proved`.

The 54 small kernels in [`tests/kernels/`](../tests/kernels/main.rs) are others. They test the compiler and have no proof.
