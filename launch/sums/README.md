# One launch of the sum, for any slice

What one launch of `sum_bytes` or `sum_words` leaves (M13, its third step): element `i` of the array is the sum of the slice's chunk `i`, and nothing else in shared memory has changed. It holds
for every slice that fits and in whatever order the threads go, if the launch has ended. `leaves` in `Kernel.antt` says it.

It is M6's theorem about a launch, by `One.antt` of [`launch/chain`](../chain/README.md). M6 takes for granted that memory holds the kernel's input. Here that is a premise about the slice, so that
the launch before can meet it.

| File | What it has |
|---|---|
| `Slice.antt` | a slice as two statics of a program, an array and its place and length. It loads for any numbers and any place that fits. And the program that calls a kernel once and compares |
| `proofs/Slices.antt` | what the kernels need of `core`: a slice's type, and `len` with its proof. So the library doesn't have to be proved again for them |
| `proofs/Call.antt` | from the compiler's proof of a kernel to the runs of that program, for any slice, index and answer |
| `Asking.antt` | the same program as a thread meets it: `main` up to the kernel's call, and after it |
| `Finding.antt` | if memory has each number, and the slice's place and length, it has byte for byte what Rattle gives the two statics |
| `Launch.antt` | with that, a launch is one that M6's theorem is about |
| `Kernel.antt` | `sum_bytes` out of the proof that rattle-ptx wrote of it, and `leaves` |
| `Example.antt` | a slice of three bytes that meets what `leaves` asks of memory |
| `check.py` | checks all of it, and that changed versions are refused |

`check.py` makes the files for `sum_words` out of `Call.antt` and `Kernel.antt`, by changing the lines that differ, and `Mir`, which is the MIR that rattle-ptx was given.

## What has to be read

No file here is trusted for its proofs, and no trusted file changed. But the claim is only as good as what it says, so read these: `leaves`, and `IsPlaced`, `Fit` and `HoldsSlice`, which say where a
launch's buffers lie and what is in them. `part` and `total` are the kernels' own spec. How a launch starts and runs is `Chain.antt`'s and M6's.

## What is still a premise

- **That a kernel meets its contract in the runs** (`IsProved`). `proofs/Call.antt` proves just that, from the compiler's goal for the kernel. But that proof is checked in the compiler's step and
  this one in AnTT beside the PTX, and nothing puts the two together yet. Both are about the same `Slice` and the same MIR. `antt-core` has to check them as one, as it did for the ray tracer (E69).
- **That the launch has ended,** as in M6.
- **Where the buffers lie, and that the slice is there.** The launcher sees to the first. The second is for the launch before, or for the host.

## Run it

```bash
source ~/rattle-gpu-env/env.sh
python3.13 launch/sums/check.py out/refinement out/launch_chain out/sums_ptx out/sums_launch
```

It needs what the checks `refinement-2`, `launch-chain` and `sums-ptx` of `scripts/check.sh` leave, and takes about a minute. It ends with `ALL PASS`.
