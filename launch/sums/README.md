# The sum of a slice, over several launches

**After the launches the last array holds the sum of all bytes** (M13). `leaves_the_sum` in `Sum.antt` says it, for every slice that fits and as many launches as it takes, if they ran one after
another and each has ended. It is [`composes`](../chain/README.md), for `sum_bytes` and then `sum_words` until one number is left.

Below that is what one launch of either kernel leaves: element `i` of the array is the sum of the slice's chunk `i`, and nothing else in shared memory has changed. It holds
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
| `Rounds.antt` | the arithmetic: a round keeps the sum, all but the last leave fewer numbers, five launches are enough, and `2^40 - 2^15` bytes is the largest length for which each chunk has a thread with a number of its own |
| `Sum.antt` | what is there after so many launches, and `leaves_the_sum` |
| `Example.antt`, `TwoLaunches.antt` | slices of 3 and of 300 bytes that meet what the theorems ask of memory and of the buffers. The second takes two launches |
| `check.py` | checks all of it, and that changed versions are refused |

`check.py` makes the files for `sum_words` out of `Call.antt` and `Kernel.antt`, by changing the lines that differ, and `Mir`, which is the MIR that rattle-ptx was given.

## What has to be read

No file here is trusted for its proofs, and no trusted file changed. But the claim is only as good as what it says, so read these: `leaves_the_sum`, and in `Sum.antt` all from `Round` to
`HasInput`, which say which launches there are, where their buffers lie and what the host writes. They use `IsPlaced`, `Fit` and `HasNumbers`. `part` and `total` are the kernels' own spec. How a launch starts and runs, and what it means that
several ran, is `Chain.antt`'s and M6's.

## What is still a premise

- **That a kernel meets its contract in the runs** (`IsProved`). `proofs/Call.antt` proves just that, from the compiler's goal for the kernel. But that proof is checked in the compiler's step and
  this one in AnTT beside the PTX, and nothing puts the two together yet. Both are about the same `Slice` and the same MIR. `antt-core` has to check them as one, as it did for the ray tracer (E69).
- **That the launches ran, one after another, and that each has ended.** `Chain` says so. The number of launches is proved to be finite (`it_ends`), and that a launch ends isn't.
- **Where the buffers lie, and what the host writes before the first launch** (`IsReady` and `HasInput`): the bytes, and for each launch its slice's place and length. There is no launcher yet that sees
  to any of this.

That a later launch finds its numbers is no premise. It is proved from what the one before it left.

## Run it

```bash
source ~/rattle-gpu-env/env.sh
python3.13 launch/sums/check.py out/refinement out/launch_chain out/sums_ptx out/sums_launch
```

It needs what the checks `refinement-2`, `launch-chain` and `sums-ptx` of `scripts/check.sh` leave, and takes about a minute. It ends with `ALL PASS`.
