# M12: a blur in two launches (design)

The design of [M12](ROADMAP.md#m12-a-two-pass-image-blur). **M12 isn't done, and nothing is proved of a launch yet.** What is shown so far is in [CLAIMS.md](CLAIMS.md), and that counts where the two differ.

| Part | Status |
|---|---|
| 1. The two kernels, their contracts, and the mathematics of the two passes, the rounding and the bounds | in this repository (C45, C46, E180) |
| 2. The proof of the kernels' PTX | the next step. Nothing in rattle-ptx or `refinement/` has to change for it |
| 3. What one launch of each kernel leaves, for any picture | waits for M13 |
| 4. Both launches together, by M13's `composes` | waits for M13 |
| 5. The launcher, and runs on a GPU | not begun. The launcher and the file that says what it promises would be trusted, and need the owner's OK |

## The blur

A picture has `width * height` pixels of one byte, row by row. The blur of a pixel is a weighted mean of the 5 by 5 pixels around it. The weights are the products of 1 4 6 4 1 along the row and 1 4 6 4 1 along the column, so all together are 256. Where the square leaves the picture, the nearest pixel at the edge counts in its place.
The mean is **rounded once**, to the nearest number, and up from a half:

```
blurred x y = (sum over j, k of weight j * weight k * pixel (near width x k) (near height y j) + 128) / 256
near count at k = min (at + k - 2) (count - 1)         where a subtraction stops at 0
```

`kernels/blur/specs/Lib.antt` has it, in AnTT. It says nothing of two passes. `IsNear` in `proofs/Places.antt` says what `near` is without a subtraction that stops at 0, and that nothing else is.

- **No pixels** are no special case for the mathematics: no index is in the picture. A grid has at least one block, so a launch would start one, whose threads all find that they have nothing to compute.
- **One pixel, one row or one column** need nothing special either. All or some of the 25 are then the same pixel.
- **Colors:** a picture with three colors is three such pictures. An element with several colors would need `Elements` of `launch/chain` for structs, or numbers packed in one. Neither says more about two launches.

## Why it is rounded only once

The sum over the square is a sum along the column of sums along the rows, for any weights and any size of the square (`separates` in `proofs/Sums.antt`). **Rounding breaks that.** A program that divides by 16 after each pass gives another picture:

| Picture | The blur | Rounded after each pass | |
|---|---|---|---|
| `0 0` over `0 1` | 0 at the lower right, from 121 / 256 | 1: the row gives 11 / 16, so 1, and the column again | `it_differs` |
| `0 0` over `0 2` | the same at both corners beside the diagonal | 1 at the lower left and 0 at the upper right. So it matters which pass comes first | `order_matters` |

No smaller picture tells them apart: with one row or one column both give the same (`one_row_twice`, `one_column_twice`). They are never more than 1 apart (`twice_is_close`).

So the first pass leaves its sums as they are, and only the second one divides. Then the two passes give the blur exactly (`two_passes`), and in either order (`columns_first`).

## What was compared

| | Exact? | In between | Largest number | Memory for `n` pixels | For the proof |
|---|---|---|---|---|---|
| **Sums in between, rounded once (chosen)** | yes | `u32` | 65,408 | `n + 4 n + n` | `Elements` of `launch/chain` has `u32` already |
| Rounded after each pass | no, up to 1 off, and it depends on the order | a byte | 4,088 | `n + n + n` | The specification would have to be the program's own steps. It would hold, and say less |
| Rounded down in place of to the nearest | yes, if once | `u32` | 65,280 | as chosen | The same. No pixel gets brighter by it, and some get darker |
| Sums in between as `u16` | yes: 65,408 fits | `u16` | 65,408 | `n + 2 n + n` | `Elements` has no `u16`, and a kernel can't give a plain one. It would save memory, and show nothing new |
| A box, 3 by 3, divided by 9 | yes, if once | `u32` | 2,299 | as chosen | All weights are equal, so a proof wouldn't notice two pixels exchanged |
| One launch over the square | yes | none | 65,408 | `n + n` | No composition, which is what M12 is for |

And for the edge: with 0 outside, a white picture gets gray at the edge. Leaving out what is outside needs another divisor for each pixel. The nearest pixel keeps a picture of one color as it is (`keeps`).

## The program

`kernels/blur` has two map kernels, one index for each pixel.

1. `rows` gets a `Picture`: a slice of bytes, the width and the height. It gives a `u32`, the sum along the row, at most 4,080.
2. `columns` gets a `Sums`: a slice of those, the width and the height. It gives a `Gray`, a struct of one byte, since the proof of the `.entry` doesn't cover a plain `u8`. In memory it is that byte, so the result can be blurred again as it is.

Both ask that the slice has `width * height` elements and that the index is one of them. `columns` also asks that no sum is above 4,080. That the first launch leaves such sums is proved (`rows_are_small`), and not assumed. Neither kernel has a loop, a table or a frame.

## The bounds

For `n` pixels a launch starts `T = 128 * max(1, ⌈n / 128⌉)` threads.

| Limit | From | What it asks |
|---|---|---|
| **One index for each thread** | the entry computes it in 32 bits, and the launchers here ask for `T < 2^32` | **`n ≤ 2^32 - 128`**, and that is exact (`one_each`, `no_more`) |
| The same in M6's model | `are_few` lets `T` be 2^32 | `n ≤ 2^32`, and the parameter `count`, a `u32`, one less |
| Blocks in a grid | PTX ISA: up to 2^31 - 1 | below 2^25 here (`blocks_fit`) |
| Width and height | `u32` | each below 2^32. Any two whose product is in the bound |
| Places in a slice | `usize`, 64 bits | nothing: all are below `n` |
| Where memory may lie | upstream's model: from 4096 up to 4096 below 2^47 | nothing: picture, sums and result are 6 `n` bytes, below 24 GiB (`fits_in_memory`) |
| The numbers | `u32` | nothing here: 65,408. Weights that are up to 4,100 along each axis would fit, and 4,101 don't (`the_last`, `one_more`) |

**The first one decides.** A GPU has less memory than that. If the driver has no room, the launcher reports an error and promises nothing.

## What it needs from M13

From `launch/chain`, as it stands in its pull request:

| | For |
|---|---|
| `Chain`, `Stage`, `IsStarted` | what it means that both launches ran, the second after the first had ended |
| `composes`, `IsAboutOwned` | both together. `Holds 0` is that the picture and both contexts are in memory, `Holds 1` that the sums are there too and are `AreRows`, and `Holds 2` that each byte of the result is `blurred_at` |
| `does`, `Leads`, `HoldsInput` | one launch as a part of a chain |
| `u8s_are_there`, `u32s_are_there` | the picture for the first launch, and the sums for the second, byte for byte |

**None of it has to change for M12, as far as reading it can tell.** Two things are M12's own work:

- **A context that is a struct.** Both kernels of M13's sum get a bare slice, and what is proved there of memory is about a place and a length. Here the context is a slice, a width and a height: 24 bytes without padding. M6 has structs in read-only memory, for the scene.
- **A program that calls each kernel once,** with a contract that asks for the picture's size and for small sums.

M12 won't have a theorem of its own about several launches, nor a stand-in for M13's.

## What is left to prove

1. That the PTX of both kernels does what their MIR says, with the `.entry` and the whole file, by rattle-ptx's own proof.
2. `rows`: after a launch each `u32` is `across_at`, and nothing else has changed.
3. `columns`: the same for `down_at`, if memory held sums with `are_small`.
4. That the second launch finds what the first one left, and that the picture's size and both contexts are as they were. It follows from the addresses, which the launcher gives out.
5. Both: each byte is `blurred_at` of the picture. That is `composes`, then `rows_are_small` and `two_passes`.
6. `antt-core` on the compiler's half and AnTT's half together, as for the ray tracer.

**It won't say that a launch ends.** Rattle proves that both kernels end, for each index. That a launch does is a premise, as in M6 and M13.

## What would be trusted

Nothing new so far. M12 adds no axiom, no model and no trusted file, and rattle-ptx, `refinement/` and upstream are as they were. With the launches come the trusted files of M6 and M13, and a launcher for this program with a file that says what it promises.

## On a GPU

Nothing here ran on one. `golden/blur` has what is needed for the first test, which takes no new launcher: `rows` on a picture of 61 by 47 pixels, and `columns` on the CPU's sums for it. If `launcher/gpu_run` finds the CPU's bytes for both, the picture in between and the result are compared byte for byte.

The second test needs the launcher: two launches in one memory, with no copy in between. Then the pictures of `kernels/blur/check.py`, a photo, and sizes up to what the GPU has room for, each against `reference` in that script and against the CPU.
