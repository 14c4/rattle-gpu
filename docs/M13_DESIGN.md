# M13: a sum over several launches (design)

The design of [M13](ROADMAP.md#m13-reductions-over-several-launches), as the project's owner approved it in outline, with the conditions that came with that. **M13 is done by the roadmap's criterion.** Part 6 isn't in that: that each launch ends stays an assumption. What is shown is in [CLAIMS.md](CLAIMS.md), and that counts where the two differ.

| Part | Status |
|---|---|
| 1. The two kernels, with their contracts and the proof of their PTX | in this repository (C40, E160) |
| 2. A theorem that puts launches of any kernels together | in this repository (P19, E161). `launch/chain/Chain.antt` is the new trusted file |
| 3. What one launch of each kernel leaves, for any slice | in this repository (P20, E162) |
| 4. The sum: the mathematics of the rounds, and all launches together | in this repository (P21, E163), and `antt-core` accepts it together with the compiler's proofs of the kernels (E164) |
| 5. The launcher, and runs on a GPU | the launcher is in this repository (P22, E165). It and `launch/sums/Promises.antt` are trusted, and the owner approved both. It gives the CPU's sum for 81 slices on a GPU, by up to five launches (E166) |
| 6. That each launch ends | open, see [below](#what-ends) |

## The program

`kernels/sums` has two map kernels. Index `i` sums chunk `i` of a slice: up to 256 elements from `256 * i` on.

1. The first launch runs `sum_bytes` on the bytes, for `max(1, ⌈n / 256⌉)` indices. No bytes are no special case: one index then sums an empty chunk.
2. Each later launch runs `sum_words` on the array that the one before left, for a 256th as many indices, rounded up. The last launch has one.
3. Each launch has an array of its own. Every context, which is a slice's place and its length, is written before the first launch. So the host writes nothing between two launches.

`sum_words` asks that all numbers of its slice together are below 2^64. That each launch is given such a slice is part of what 4 has to prove.

## The bound: 2^40 - 2^15 bytes

For `n` bytes let `m` be `max(1, ⌈n / 256⌉)`, the first launch's results. A launch starts whole blocks of 128 threads, so `T = 128 * ⌈m / 128⌉` of them.

| Limit | From | What it asks | At `n = 2^40 - 2^15` |
|---|---|---|---|
| Results of a launch | the entry's third parameter is a `u32` (`few` in `launch/thread/Starting.antt`) | `m < 2^32` | `m = 2^32 - 128` |
| **One index for each thread** | the entry computes `%ctaid.x * %ntid.x + %tid.x` in 32 bits (`are_few` in `Launching.antt` lets `T` be 2^32. The launcher of the ray tracer asks for less, and so does this) | **`T < 2^32`, so `T ≤ 2^32 - 128`, so `m ≤ 2^32 - 128`** | `T = 2^32 - 128` |
| Blocks in a grid | PTX ISA: `%nctaid.x` up to 2^31 - 1 from sm_30 on, `%ntid.x` up to 1024 | `T / 128 ≤ 2^31 - 1` | 2^25 - 1 blocks of 128 |
| A chunk's place in the slice | `usize`, 64 bits. `256 * i + 256` mustn't overflow | `256 * m < 2^64` | below 2^40 |
| Where memory may lie | upstream's model: from 4096 up to 4096 below 2^47 (`are_mapped`) | the bytes, all arrays and the contexts fit there | 2^40 bytes and 32.1 GiB of arrays |
| The sum | a byte is at most 255 | `255 * n < 2^64` | below 2^48 |

**The second one decides.** `m ≤ 2^32 - 128` holds for exactly the lengths up to `256 * (2^32 - 128) = 2^40 - 2^15`. All others leave room.

**Later launches need no bound of their own,** since they have fewer results. From `2^32 - 128` it goes to 2^24, 2^16, 2^8 and 1. So there are five launches at most.

**The 2^56 of the roadmap is right, and doesn't decide anything here.** It is about the sum alone. The exact limit there is `(2^64 - 1) / 255 = 72,340,172,838,076,673` bytes, a little more than 2^56, and no launch of this program gets near it. Larger chunks would raise the bound of this program. Nothing needs that.

**A GPU has less.** The bytes and the arrays have to fit in what the driver can give, about 16 GB on the project's. The theorem will be about launches that ran. If the driver has no room, the launcher reports an error and promises nothing.

## Memory for the arrays

The first array has 8 bytes for each chunk of 256. All sizes here are for large `n`. For small ones rounding up adds to them.

| | Bytes | As a share of the input | As a share of the first array |
|---|---|---|---|
| The first array | `8 * m` | 3.125% | 100% |
| All arrays of later launches | about `8 * m / 255` | 0.012% | **0.39%** |
| All arrays | about `8 * n / 255` | **3.14%** | 100.39% |

So an array of its own for each launch costs 0.39% **of the first array**, or 0.012% of the input, over a program that could write all later results into the first. Two buffers used in turn would save next to nothing over that. In return no launch can read what an older one left.

## What ends

| | Status |
|---|---|
| **The number of launches** | Proved (`it_ends` and `are_few` in `launch/sums`). Each launch but the last leaves fewer numbers than it read, and five are enough |
| A kernel's MIR, for one index | Rattle proves it: both kernels are `#[total]` |
| A thread of the PTX, alone | open. Rattle's proof and that of the PTX should give it, and nobody has put them together |
| One launch | **assumed,** as in M6. The theorem is about launches that have ended. In the model nothing about the schedule should be needed for it, once each thread alone ends |
| That a GPU goes on until all threads have ended | assumed. No proof here can reach it: a GPU can hang, and a driver can stop a launch that takes long |
| The host's program | It ends if each call of the driver returns. That is assumed |

So the theorem says: **if** the launcher ran these launches and each has ended, the last array holds the sum. It won't say that they end. That needs no new axiom, and none is to be added for the sum.
