# Launches one after another

`Composes.antt` has a theorem about any number of launches, of any kernels: if each leaves what the next one asks for, then all of them together leave what the last one does. It is for [M13](../../docs/ROADMAP.md#m13-reductions-over-several-launches), a sum, and for M12, a blur in two passes, and says nothing of either. It uses
[M6's theorem about one launch](../README.md) as that is.

| File | What it has |
|---|---|
| `Chain.antt` | **Trusted, all of it:** what it means that launches ran, one after another |
| `Composes.antt` | `composes`, the theorem, by induction on the list of launches |
| `One.antt` | `does`: one launch of any kernel as a part of a chain, by M6's `launches_right`. `HoldsInput` is what the launch asks of memory, and has to be proved |
| `Elements.antt` | an array of `u8`, `u32` or `u64` that a launch left is, byte for byte, what Rattle has for a static array of them. So the next launch can take it as its input |
| `Bytes.antt` | after a launch each thread still finds a byte at each address |
| `NoMore.antt` | `Chain` assumes no more of how a launch starts than M6 does |
| `Twice.antt` | `double`, launched twice: the second launch's context is an element that the first one left |
| `TwoKernels.antt` | two launches of two kernels, with all their runs, and what the theorem says of them |
| `check.py` | checks all of it, and that 23 changed versions are refused |

```bash
python3.13 launch/chain/check.py out/refinement out/launch_chain
```

It takes half a minute and needs `out/refinement`, which `scripts/check.sh` leaves.

## What is trusted

A program that launches kernels has to see to a `Chain`, by its launcher and the driver. `launcher/sum_launch.c` is written to (P22 of [CLAIMS.md](../../docs/CLAIMS.md)). Then this is assumed:

| Assumption | In `Chain.antt` | New, or M6's |
|---|---|---|
| **How a launch starts:** the threads' numbers, how many there are, where they begin, their parameters, an empty stack that lies where upstream's model of memory has room, and that memory is made of bytes | `IsStarted` | M6's. `NoMore.antt` proves that `IsALaunch` gives all of it |
| **No stack lies on the program's memory** | `StacksAreApart` | M6's, for a launch's input and array. **New** for the rest of what the program owns, such as an array for a later launch |
| **A launch goes as the model says,** and nobody but its threads touches memory while it runs | `RunsTo`, of `launch/thread/Model.antt` | M6's |
| **It has ended,** each of its threads | `AllHaveEnded` | M6's. It is a premise. Nothing says that a launch ends |
| **The program's memory stays as it was between two launches, and the next one sees it** | `IsKept`, in `runs` | **new** |
| The same from the host's last write to the first launch, and from the last launch to the host's reading | `IsKept`, in `runs` and `is_done` | M6's, in other words: that memory holds the input when a launch starts, and that the host copies what the array holds |
| **The order:** a launch starts only when the one before it has ended, from the memory that it left | how `runs` goes on | **new** |

**What is owned** is up to the program: `owned` says which addresses are its own, for the whole chain. The host may write there before the first launch and read after the last, and nobody else may. The driver's other memory may change at any time, since nothing is said of it. So a program that owned nothing would have a chain
for little, and could prove nothing with it.

**What isn't assumed,** and has to be proved for each launch (`HoldsInput` in `One.antt`):

- that its input is in memory. For the first launch it follows from what the host put there, which the program has to say. For each later one it follows from what the launches before it left;
- that its input lies in the program's memory, its array too, and the two apart. It follows from the addresses, which the launcher gives out. An array may lie where an older launch had its input;
- that no thread touches what another writes, or does what PTX leaves undefined. M6's theorem gives that for each launch (`goes_well`). It gives no more than the model of PTX: that each check for the stack says yes, and that each call finds room, is assumed there.

## Limits

- **The host writes nothing between two launches,** at least not to what is owned. It has to write each context beforehand. For a host that does write there, `Chain` would need one more case.
- One launch at a time. Two at once, or a launch that begins while another still runs, have no `Chain`.
- Where a kernel's tables are has to be asked of the driver, as in M6 (`has_tables`). A program whose kernels have tables needs that on top of a `Chain`.
- It says nothing of whether the launcher makes the right launches. The list of launches is part of the claim, so a launcher that makes others has another `Chain`, or none.
- Nothing of this folder ran on a GPU. The launches of the sum, which rest on it, did (E166).
