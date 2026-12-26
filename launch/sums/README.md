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
| `Promises.antt` | when `launch_sum` of `launcher/sum_launch.c` may give 0. **Trusted** |
| `Promised.antt` | then the number that it leaves is the sum of its bytes, and five launches were enough |
| `Example.antt`, `TwoLaunches.antt` | slices of 3 and of 300 bytes that meet what the theorems ask of memory and of the buffers. The second takes two launches |
| `check.py` | checks all of it, and that changed versions are refused |
| `link.py`, `bazel/` | [puts the two halves together](#the-two-halves), for `antt-core` |

`check.py` makes the files for `sum_words` out of `Call.antt` and `Kernel.antt`, by changing the lines that differ, and `Mir`, which is the MIR that rattle-ptx was given.

## What has to be read

**`Promises.antt` and `launcher/sum_launch.c` are trusted:** nothing proves that the launcher keeps what the first one says. No other file here is. But the claim is only as good as what it says, so read these: `leaves_the_sum`, and in `Sum.antt` all from `Round` to
`HasInput`, which say which launches there are, where their buffers lie and what the host writes. They use `IsPlaced`, `Fit` and `HasNumbers`. `part` and `total` are the kernels' own spec. How a launch starts and runs, and what it means that
several ran, is `Chain.antt`'s and M6's.

## What is still a premise

- **That the launches ran, one after another, and that each has ended.** `Chain` says so. The number of launches is proved to be finite (`it_ends`), and that a launch ends isn't.
- **Where the buffers lie, and what the host writes before the first launch** (`IsReady` and `HasInput`): the bytes, and for each launch its slice's place and length. `launcher/sum_launch.c`
  has to see to all of this.

That a later launch finds its numbers is no premise. It is proved from what the one before it left.

## The two halves

That a kernel meets its contract in the runs of the program for one call (`IsProved`) is a premise of `leaves_the_sum`. `proofs/Call.antt` proves just that, from the compiler's goal for the kernel. But
the compiler checks that in its own step, and AnTT the rest beside the PTX. Both are about the same `Slice` and the same MIR. `link.py` puts them together, and `antt-core`, upstream's small checker,
accepts `Final.sum`: **the claim about the sum, with no premise about the kernels and no axioms** (E164). `Final.launch_sum` is the same for a launcher that keeps `Promises`. It checks all that this rests on again: upstream's logic, the library's proofs that are
reached, the compiler's proofs of the kernels, and these files.

## Run it

On a GPU, `scripts/gpu_sum.sh`. It needs a C compiler and NVIDIA's driver, and nothing else. The proofs:

```bash
source ~/rattle-gpu-env/env.sh
python3.13 launch/sums/check.py out/refinement out/launch_chain out/sums_ptx out/sums_launch
```

It needs what the checks `refinement-2`, `launch-chain` and `sums-ptx` of `scripts/check.sh` leave, and takes about a minute. It ends with `ALL PASS`.

To put the halves together after that, with 15 GB of memory and 20 GB of disk. The first step proves upstream's library from source, in 11 minutes on 4 cores:

```bash
export REPO=$PWD W=$HOME/sums-link
mkdir -p "$W" && git clone -q ~/rattle-gpu-env/rattle "$W/source" && mkdir -p "$W/source/rattle/build" "$W/source/rattle/gpu/sums"
cp ~/.rattle/bin/rattle "$W/source/rattle/build/rattle"
curl -fsSL -o "$W/bazel" https://github.com/bazelbuild/bazel/releases/download/9.3.1/bazel-9.3.1-linux-x86_64
echo "7f775b54bbec487efaf0f49ccda1d2ed02cd34f582edfdd6aeeec76e39ef585c  $W/bazel" | sha256sum --check && chmod +x "$W/bazel"
cp -r out/sums_launch/calls/{src,specs,proofs} launch/sums/bazel/BUILD.bazel "$W/source/rattle/gpu/sums"
```

```bash
cd "$W/source/rattle"
"$W/bazel" --output_user_root="$W/root" build --jobs=1 --lockfile_mode=off --color=no --curses=no \
  --registry=https://raw.githubusercontent.com/bazelbuild/bazel-central-registry/658867b5b7d938a97b9140f721e7e967d33c9ffc //gpu/sums
"$W/bazel" --output_user_root="$W/root" shutdown
```

```bash
(cd "$W/source/antt" && cargo build --release --locked --package antt-core)
```

```bash
cd "$REPO"
python3.13 launch/sums/link.py "$W/source/rattle/bazel-bin" out/launch_chain "$W/source/antt/target/release/antt-core" out/sums_link
```

The last step takes 7 minutes. No check of `scripts/check.sh` or `scripts/weekly.sh` does this yet, so it has to be run again after a change here, in `launch/chain` or in the kernels.
