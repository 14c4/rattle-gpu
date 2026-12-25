# Is `f32` faster on a GPU? Two UNPROVEN kernels, beside two that have a proof

A speed test for M7, and nothing else. **No contract, no proof and no claim about the picture covers the kernels in this folder**, so they aren't in `golden/`.
The question was whether an `f32` kernel is worth a proof. It has one since (`kernels/f32_pixel`), and is timed here too.

```bash
experiments/f32_speed/run.sh
```

It runs on a machine with an NVIDIA GPU, takes a few minutes, needs no Rattle, and writes `out/f32_speed/report.txt`.

## What it times

Each kernel renders upstream's `stairs`, 27 things, at 64×48 and at 320×240, with 289 paths for each pixel, up to four bounces, and a test of every thing for every ray.

| Name | Numbers | Formulas |
|---|---|---|
| `old_f64` | `f64` | `golden/pixel.ptx`, the proved kernel: upstream's `plain` |
| `new_f64` | `f64` | `kernel/`: those of upstream's `fast`, for one ray in place of eight |
| `new_f32` | `f32` | the same source as `new_f64` |
| `proved_f32` | `f32` | `kernels/f32_pixel/gpu`: nearly those of `new_f32`, with a proof of the contract |
| `optimized_f64`, `optimized_f32` | | `old_f64` and `proved_f32`, after upstream's MIR optimizer (`tools/mir_optimize`, E106) |

- **`new_f64` against `new_f32` shows what `f32` gives.** They differ in `real.rs` and the digits of a table, which `build.sh` writes.
- **`old_f64` against `new_f64` shows what the formulas give.** The new ones find the point and the normal only for the thing that a ray hits first, stop
  a shadow ray at the first thing in its way, use a loop in place of recursion, and take their sines from a table.
- **Why other formulas:** `f32` needs a tolerance of 3e-5, about 500 roundings, and `fast` has formulas with a proof for that. The numbers in `plain`'s proof don't
  scale to it.

Each round starts each kernel once, in turn, and runs it twice. The first run also moves the scene to the GPU, so only the second counts. There are three rounds.
The time is from the launch to its end, as in `scripts/gpu_test.sh`. Every run's picture has to be the CPU's, byte for byte, where the CPU ran the same source.

## The pictures

Of the CPU, which the GPU has to match:

| 320×240 | Bytes that are the same | Largest difference |
|---|---|---|
| `new_f64` and `new_f32` | more than 99.9% | 3 of 255 |
| `old_f64` and `new_f32` | 92.5% | 16 of 255 |

So `f32` changes next to nothing here, and the other tolerance and formulas change more. The spec allows many pictures. That this is one of them isn't proved.

## Checks for faults of NVIDIA's compiler

`run.sh` begins with five small kernels, with the driver's optimizer and without it. The Rattle Foundation reports that the optimizer of driver 621.47 gets two such pieces of code wrong
(see `faults/kernels.rs`). E101 in `docs/EVIDENCE.md` has what `ptxas` does.

| Kernel | What it is |
|---|---|
| `nan_compare`, `odd_square` | written by rattle-ptx. They have to be right |
| `bare_nan_compare` | by hand, with PTX's `abs.f32`, which rattle-ptx never uses. `WRONG` says that the driver has the fault |
| `bare_nan_compare_bits` | by hand, with the sign bit cleared, as rattle-ptx does it |
| `bare_odd_square` | by hand. `WRONG` says that the driver has the fault |

`tools/ptxsim.py` gets `bare_nan_compare` wrong too, since it takes `abs.f32` for an operation on integers.

## Building it again

`experiments/f32_speed/build.sh`, after `scripts/setup.sh` and `scripts/build_rattle_ptx.sh`, gives the same files again, in about a minute.
