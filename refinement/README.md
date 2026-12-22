# The PTX of small kernels does what their MIR says

A theorem in AnTT, and proofs that rattle-ptx writes with it. `rattle-ptx --proof FILE.antt` gives a kernel its PTX and a file
that proves that function, for seven kernels so far: `kernels/double`, the five of `kernels/integers` and `kernels/structs`. Nobody writes
anything by hand for a kernel. `scripts/check.sh` checks all of it. EVIDENCE.md, E23 and E29, has the results.

## What a proof says

Each kernel's `theorem` has the type `Refines ptx_file mir_bytes type_bytes` (`src/Statement.antt`):

1. The `.ptx` file has, character for character, the text of a list of PTX instructions.
2. The function's bytes in the verdict's file of MIR are those of a MIR function, by upstream's own definition of the format.
3. In every program that has this MIR function and declares these types, those instructions **implement** it.

The third part is upstream's `Implements`, the statement that its x86 backends prove of each function. Whatever the
arguments and the memory are, if the caller passes them as PTX does, the code never does anything undefined, reads
only memory that the MIR lets it read, and returns to its caller with a result that the MIR allows. If the MIR faults,
as on a bad pointer or an overflow, the theorem promises nothing. The verdict rules that out.

## How it works

`src/Checker.antt` is a small program that takes MIR and PTX and says yes or no. It runs the PTX with unknown numbers, and
asks of each MIR statement that the code puts the right expression in the right register, or one in each register of a struct, and disturbs no other local.
`src/Accepted.antt` proves, once for all functions, that a yes means `Implements`.

So a kernel's own file is short: the instructions as a term, the registers of each MIR local, and one line that has AnTT
run the checker. rattle-ptx writes it, and doesn't have to be trusted for it. A wrong term doesn't print as the `.ptx` file,
and with a wrong register or a wrong instruction the checker says no.

The checker takes any moves, constants and unused registers on the way to an expression, so it doesn't mind how
rattle-ptx picks those. It wants the operation itself to be the one that it knows for that MIR. A no says that the
checker doesn't see why the code is right, not that it is wrong.

`src/Example.antt` has one call of `line` that meets everything the theorem assumes, so it isn't true for lack of
calls. Both sides give 43.

## What it covers

Functions with one or more parameters and a result that are `u32`, `u64` or pointers, and a body of assignments and a
`return`: moves, `u32` to `u64`, 32-bit and 64-bit loads through a pointer or of a struct's field, and `+`, `*`, `/` on
`u64` and `%`, `>>`, `&`, `^` on `u32`. A local may be a struct that rattle-ptx keeps in registers, with structs in it too. The code can make one, copy it and
take its fields. `usize` counts as `u64`. rattle-ptx refuses to write a proof for a function with any other instruction.

Not covered: calls, branches, loops, stores, `.local` frames, floats, narrower or signed integers, `u128`, enums, a load of a whole struct, and a
struct as a parameter or result, which comes with calls.

**One more operation** takes one line in each of about ten places, all by its neighbors' pattern: `Syntax`, `Text`, `Machine`,
`Checker`, `Meaning` (one arithmetic lemma, which a tactic has proved so far), and the tables of `rattle-ptx/src/proof.rs` and
`tests/refinement/terms.py`. One that rattle-ptx writes as several instructions needs an expression for all of them.

## What is trusted

Read these four files, about 470 lines:

| File | What it says |
|---|---|
| `src/Syntax.antt` | The PTX instructions |
| `src/Text.antt` | How they are written in a file |
| `src/Machine.antt` | **What they do.** This is an assumption about ptxas, the driver and the GPU. No theorem covers it. `tests/refinement/model.py` compares it with `tools/ptxsim.py` on random functions |
| `src/Statement.antt` | What the theorem means, and what it asks of the program (`Contains`) |

Also trusted: upstream's semantics of MIR and its `Implements`; AnTT, with its native numbers and strings, here
rattleup's unofficial build; and `tests/refinement/run.py`, which copies the files into AnTT.

The other files are proof. AnTT checks them, so they can't make a theorem false.

## What it doesn't say

- Nothing of the `.entry` around the function: how a launch picks the index, calls the function and stores the result.
- Nothing of any other kernel. rattle-ptx is still trusted for those, the pixel kernel among them.
- It assumes that the GPU sees the context at the address and with the bytes that MIR has. The launcher has to see to
  that.
- No single theorem joins these to Rattle's proofs of the contracts. Those are about the MIR, these take the same MIR,
  and a reader puts them together.

## Working on it

A new instruction goes into `Syntax.antt`, `Text.antt` and `Machine.antt`, straight from the PTX ISA, and into
`tests/refinement/terms.py`. `tests/refinement/model.py` fails without it.

`tests/refinement/run.py out/proved out/refinement` (after `scripts/check.sh`) lays out a project in `out/refinement/theorem`, and one for
each kernel, and runs `antt check` on them. To work on the proof, edit there, check with `antt check src/FILE.antt` in that
folder, format with `antt fmt src/*.antt`, and copy the files back.

| File | What it proves |
|---|---|
| `src/Checker.antt` | Nothing. It is the test |
| `src/Code.antt` | When the code runs, the registers get what the checker's expressions stand for |
| `src/Types.antt` | What upstream computes of types and their layouts with the declarations of one file, it computes in every program that has those. So the checker runs upstream's own layout on the file |
| `src/Meaning.antt` | What upstream's semantics of MIR says of each assignment that the checker takes |
| `src/Sound.antt` | The two side by side, for a whole body |
| `src/Accepted.antt` | The theorem: from a call's start to its return |
| `src/Proved.antt` | The step from the checker's yes to `Refines`, which rattle-ptx's files use |
