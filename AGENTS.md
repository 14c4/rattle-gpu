# rattle-gpu: guide for agents

rattle-gpu compiles proven [Rattle](https://github.com/anthropics/rattle) kernels to NVIDIA PTX and checks
them byte for byte against the CPU. Progress is measured on the **trust ladder** in `docs/ROADMAP.md`.
Today the project is at Level 1 for the pixel kernel, with most of Level 2 done: Rattle proves the kernel's MIR, and AnTT checks a proof that the PTX
does what that MIR says, for all 88 functions of the pixel kernel and the `.entry` around it, and that a launch of it gives what the kernel's contract
allows. What the launcher and the driver do, ptxas and the GPU are trusted.

## Scope

- **In:** rattle-ptx (MIR → PTX), map kernels `fn(&Context, u32) -> T` and programs of several launches of them, upstream's
  MIR optimizer as a step before rattle-ptx, the GPU launcher, the PTX simulator, the AnTT proofs that connect a launch to
  Rattle contracts, and the roadmap's milestones.
- **Fixed:** upstream Rattle, pinned at `3237c1496`. rattle-gpu builds against it and reads it; changes to
  upstream live in a separate fork.
- **Later**, when the project's owner opens their milestone: shared memory and barriers (M14), atomics (M15), other GPU
  vendors (M16).

## The loop

1. Take a milestone from `docs/ROADMAP.md`. Its completion criterion is the target.
2. Read the doc for the task (table below), then change the code.
3. Run `scripts/check.sh` until it prints GREEN (about an hour on 4 cores). While you work, `--group backend`, `refinement`, `model` or
   `f32` runs one part of it. Before calling a backend change done, run `--full`. Use
   `--update-golden` only when changed PTX is the intended effect, and give the reason in the commit message.
4. Record each new result in `docs/EVIDENCE.md` (what ran, the output, the rerun command, and a line in its index) and its
   status in `docs/CLAIMS.md`: the table's row, and the full statement below if it has one.

The work is done when check is GREEN and `docs/CLAIMS.md` states exactly what the evidence shows.

## Claims

`docs/CLAIMS.md` is the single source of truth for progress. State each result at its **rung**: compiles,
assembles, simulated, ran on a GPU, proven. Simulator agreement is evidence about rattle-ptx under the modeled
PTX semantics; the GPU run is the arbiter for hardware. Before trusting a passing test, check with
`tools/coverage.py` that it executes the code in question.

## Read before the task

| Task | Read |
|---|---|
| Changing rattle-ptx (`rattle-ptx/src/emit.rs`) | `docs/DESIGN.md` section 4, and the MIR grammar `$RATTLE_SRC/logic/semantics/language/src/Syntax.antt` |
| Adding a PTX instruction to the simulator or to `refinement/` | That instruction in NVIDIA's PTX ISA, `tools/ptxsim.py`, and `refinement/README.md` |
| Writing Rattle code, contracts or proofs | `$RATTLE_SRC/../skills/rattle/SKILL.md` |
| Writing AnTT | `$RATTLE_SRC/../skills/antt/SKILL.md` |
| Planning, scoping, choosing next work | `docs/ROADMAP.md` |
| The Level 2 proofs, or making rattle-ptx's `--proof` cover more | `refinement/README.md` |
| Reporting status | `docs/CLAIMS.md` |
| Adding a small kernel, or a file to `golden/` | `kernels/README.md`, `golden/README.md` |
| Changing the CI, or adding a check to `scripts/check.sh` | `docs/CI.md` |

## Facts the code doesn't state

- **PTX ABI:** each `.func` has one result, aggregates travel as one `.param .b8` array, and values cross calls at
  32 bits or wider. ptxas refuses recursion otherwise.
- **Canonical form:** small integers and `bool` live in `.b32` registers. Call `normalize()` after any wrapping
  operation on them.
- **The oracle is byte-identical output.** CPU, simulator and GPU all do IEEE `.rn` arithmetic in the same
  order, so a one-bit difference is a bug. The one exception is a NaN, which equals any other NaN.
- **Upstream crates link into `third_party/`,** so copy them with `cp -rL`.
- **A `.rs` file is already in the Rust dialect.** Leave `#![dialect(Rust)]` to `.rt` files.
- **`tools/ptxsim.py` needs Python 3.13** (`math.fma`) and runs about 25 million instructions a minute. Simulate
  a few pixels, in parallel.
- **The proof of a launch isn't part of `scripts/check.sh`.** `scripts/weekly.sh link` checks it, each week in the CI. If `scripts/check.sh` says that its files have changed, run `launch/ray_tracer/unfinished/link.sh`.
  It needs the library proved from source once (the README beside it). The same goes for the sum: `scripts/weekly.sh sums`, and `launch/sums/link.sh`.
- **`golden/` is committed reference output**; `build/` and `out/` are generated.
- **The Rattle compiler from `scripts/setup.sh` is an unofficial build,** pinned by the SHA-256 that independent
  bootstraps give (E63). For results that matter, bootstrap upstream from source.
