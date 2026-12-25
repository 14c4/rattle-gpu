# Is a tree faster on a GPU than trying every thing? Three UNPROVEN kernels, beside the proved one

A speed test for M7's BVH, and nothing else. **No contract, no proof and no claim about the picture covers the `tree_` kernels**, so they aren't in `golden/`.

```bash
experiments/bvh_speed/run.sh
```

It runs on a machine with an NVIDIA GPU, needs no Rattle, and writes `out/bvh_speed_gpu/report.txt`.

## What it times

All four have the source of the proved `f32` kernel (`kernels/f32_pixel`), and went through upstream's MIR optimizer and rattle-ptx. They differ in how a ray finds what it meets first.

| Name | Search |
|---|---|
| `loop` | every thing, with a proof: `kernels/f32_pixel/gpu/optimized_f32.ptx` |
| `tree_2`, `tree_4` | a tree with 2 or 4 boxes to a node, by `narrow_builder.rs`, the nearest box first (`kernel/narrow.rt`) |
| `tree_8` | the tree that upstream's `fast` builds, which has a proof there, with its way down for one ray (`kernel/wide.rt`), one box at a time |

If `tree_8` is about as fast as the others, it is the one to prove, since its proofs exist for eight lanes.

There is no recursion. A pixel makes one stack of 64 entries for all its rays: with one for each ray, as at first, the trees were slower than `loop` on `stairs` (E112). If that is too small, the ray tries every thing (`kernel/search.rt`).

The scenes are upstream's `stairs`, with 27 things, and `town`, with 6,251, at 64×48 and 320×240, and 289 paths for each pixel. Each of five rounds starts each kernel once, in turn, and runs it four times. For E112 and E114 there were three rounds.
The first run also moves the scene to the GPU, so it doesn't count. Every run's picture has to be the CPU's, byte for byte, where the CPU ran the same source.

## Variants of `tree_4`

`run.sh` now times these, against `tree_4`. `NAMES="loop tree_4 tree_proved" experiments/bvh_speed/run.sh` times `tree_4` against the version of it that has a proof, `kernels/bvh_pixel`. `NAMES="loop tree_2 tree_4 tree_8" experiments/bvh_speed/run.sh` times the four above.

| Name | What it changes |
|---|---|
| `tree_4_stack32` | 32 entries in the stack, in place of 64 |
| `tree_4_small` | a node of 64 bytes, in place of 112 (`kernel/small.rt` in place of `kernel/full.rt`) |
| `tree_4_both` | both |

A change is kept if it makes `town` at 320×240 at least 10% faster, doesn't slow down `stairs`, and leaves the proof of the PTX accepted. **None passed (E116),** so `tree_4` stays as it is. Small nodes make that one 1.49 times as fast, and `stairs` 1.5 times as slow.

## What came of it

`tree_4` is the fastest tree on an RTX 4080 SUPER. At 320×240 it is 31 times as fast as `loop` on `town` and 1.1 times on `stairs`. At 64×48 it takes 14% longer than `loop` on `stairs` (E114).

## The pictures

The trees' pictures are nearly `loop`'s. At 320×240, up to 3 of 230,400 bytes differ for `stairs`, and up to 215 for `town`, by at most 6 of 255. A ray that meets two things at the same time gets the one that was tried first, and that is all that differs in the rays that were compared (E111, E112).

## The proof of the PTX

`experiments/bvh_speed/prove_ptx.py`, after `build.py`, has AnTT check that the PTX of `tree_2`, `tree_4` and the variants does what their optimized MIR says. It accepts them, and refuses `tree_8`'s (E113, E115). This says nothing of the contract.

## Building it again

`experiments/bvh_speed/build.py`, after `scripts/setup.sh`, `scripts/build_rattle_ptx.sh` and `tools/mir_optimize/build.py`. It takes about 25 minutes, nearly all for the CPU's pictures of `town` by `loop`; `--quick` leaves those as they are.
An unproven kernel has no verdict, which is where `tools/mir_optimize` gets a program's MIR. So `unproved_mir/` builds a program from upstream's front end that writes the same kind of file with no proof.
