# The PTX of `double` does what its MIR says

A proof in AnTT, checked on every run of `scripts/check.sh`, about one `.func` that rattle-ptx wrote: the toy kernel
`kernels/double`, 9 instructions up to its `ret`. It is a first, tiny version of milestone M8. EVIDENCE.md, E20, has the
results.

## What it says

`theorem` in `src/Theorem.antt` has the type `Refines ptx_file mir_bytes` (`src/Statement.antt`):

1. The `.ptx` file has, character for character, the text of a list of PTX instructions.
2. `double`'s bytes in the verdict's file of MIR are those of a MIR function, by upstream's own definition of the format.
3. In every program that has this MIR function, those instructions **implement** it.

The third part is upstream's `Implements`, the statement that its x86 backends prove of each function. Whatever the
arguments and the memory are, if the caller passes them as PTX does, the code never does anything undefined, reads
only memory that the MIR lets it read, and returns to its caller with a result that the MIR allows. If the MIR faults,
as on a bad pointer, the theorem promises nothing. The verdict rules that out.

`src/Product.antt` says the same without MIR: the code returns `context * index`, which is the kernel's contract,
and leaves memory as it was.
`src/Example.antt` has one call, `double(&2, 21)`, that meets everything the theorem assumes, so it isn't true for lack
of calls. Both sides give 42.

## What is trusted

Read these four files, about 360 lines:

| File | What it says |
|---|---|
| `src/Syntax.antt` | The PTX instructions that `double` has |
| `src/Text.antt` | How they are written in a file |
| `src/Machine.antt` | **What they do.** This is an assumption about ptxas, the driver and the GPU. No theorem covers it. `tests/refinement/model.py` compares it with `tools/ptxsim.py` on random functions |
| `src/Statement.antt` | What the theorem means |

Also trusted: upstream's semantics of MIR and its `Implements`; AnTT, with its native numbers and strings, here
rattleup's unofficial build; and `tests/refinement/run.py`, which copies the two files into AnTT.

The other files are proof. AnTT checks them, so they can't make the theorem false.

## What it doesn't say

- Nothing of the `.entry` around the function: how a launch picks the index, calls the function and stores the result.
- Nothing of any other kernel. The proof was written by hand for this function, and rattle-ptx is still trusted.
- It assumes that the GPU sees the context at the address and with the bytes that MIR has. The launcher has to see to
  that.
- The model knows three kinds of value: `u32`, `u64` and pointers.
- No single theorem joins this one to Rattle's proof of `double`. That one is about the MIR, this one takes the same
  MIR, and a reader puts them together.

## Working on it

A new instruction goes into `Syntax.antt`, `Text.antt` and `Machine.antt`, straight from the PTX ISA, and into the tables of
`tests/refinement/model.py`, which fails without it.


`tests/refinement/run.py` lays out a project in `out/refinement/`, one folder for each case, and runs `antt check` on it.
To work on the proof, edit there, in `out/refinement/the_files_as_they_are/src`, check with `antt check src` in the
folder above, format with `antt fmt src/*.antt`, and copy the files back.

| File | What it proves |
|---|---|
| `src/Tree.antt` | `double`'s MIR loads four bytes and returns the product, or faults |
| `src/Refines.antt` | The code and that MIR, side by side |
