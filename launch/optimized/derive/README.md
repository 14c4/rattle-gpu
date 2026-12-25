# Checkers for the optimizer's steps

The trial of option C of E140, on `walk` of `kernels/calls`. **What `tools/mir_optimize` really wrote for `walk`, `begin` and `step` is `AreDerived`** (`Walked.antt`), in upstream's sense and with no axioms, in the programs for every context, index and answer.
With the join beside it (`../Join.antt`), that gives `IsProved`, which is what a launch's proof asks of a program.

So nothing has to be believed of the optimizer here: not its proofs, not its build, not that it ran right. AnTT gets the bytes that it wrote and its steps, and checks those.

## How

The optimizer's run is followed step by step (`record.py`), and each version of each function goes into AnTT as bytes of MIR. AnTT decodes them by upstream's definition of the format. Two small programs in AnTT then say yes or no for each step:

- **`Copier.antt`**: is one body a copy of another? This is `CopiesAt`, for specializing, inlining, sweeping and finishing. It goes through the old body and takes what belongs to each statement from the front of the new one.
- **`Propagator.antt`**: is one body what propagation may make of another? This is `IsPropagation`, for propagating and separating. It keeps what is known of each local, with the time at which it was learnt. A fact dies by itself when a local that it mentions changes.

Proved once, for all functions: a yes gives upstream's relation (`Copied.antt`, `Propagates.antt`), and a function whose steps all pass is `Derived` (`Derives.antt`).
A no says that the checker doesn't see why a step is right, not that it is wrong.

| File | What it has |
|---|---|
| `Tables.antt` | tables with numbers as keys, so that the checkers take time in proportion to the bodies |
| `Forms.antt`, `Heads.antt` | whether two expressions have the same form, and what a body begins with |
| `Views.antt` | which local and which type has which name in a copy |
| `Copier.antt`, `Copied.antt` | the first checker, and that a yes is right |
| `Propagator.antt`, `Learning.antt`, `Propagates.antt` | the second, what it knows held against upstream's list of facts, and that a yes is right |
| `Stories.antt`, `Derives.antt` | a function's whole way from the source to the output, and that it is `Derived` |
| `Walked.antt` | **the result for `walk`** |
| `Refusals.antt` | what the checkers refuse |
| `cut.py`, `record.py` | give the optimizer only the kernel, and write its steps down for AnTT. Neither is trusted: if one is wrong, AnTT refuses |
| `check.py`, `measure.py` | check all of this, and time it on the `f32` kernel |

## Without `main`

A launch's proof needs `AreDerived` in the programs for all answers, and `main` has the answer as a constant. So the optimizer gets only what these programs share: the three functions and the type `Place` (`cut.py`). From that the unchanged `build/mir-optimize` writes the same
three functions, byte for byte, as from the whole verdict. That they fit all the programs isn't left to `Suits`, upstream's condition: AnTT runs the checkers with the context, the index and the answer as unknowns.

## Run it

After `scripts/check.sh` and `tools/mir_optimize/build.py`:

```bash
source ~/rattle-gpu-env/env.sh
python3.13 launch/optimized/derive/check.py out/refinement out/proved/calls/calls.mir out/launch_derive
```

It takes 25 s on 4 cores and ends with `ALL PASS`. For the times on the `f32` kernel, after `kernels/f32_pixel/check.py` too:

```bash
python3.13 launch/optimized/derive/measure.py out/launch_derive out/f32_pixel out/f32_steps
```

Neither is part of `scripts/check.sh`.

## What isn't covered

- **Three of upstream's relations:** `IsSplit`, `IsPromotion` and `Rearranges`. `walk` has no such step.
- In the two that are: `switch`, vectors, bulk copies, intrinsics, computations on constants that the optimizer did, calls with generic arguments, and instances of generic functions. None is in `walk`. The checkers refuse them.
- `fold_loads` has a theorem of its own. For `walk` it changes nothing: the bytes that are checked are those that the whole tool wrote, after it.

## What stays trusted

- AnTT, and upstream's model of MIR and definition of its format.
- That the bytes in AnTT are those of the optimizer's file, which `cut.py` reads. The proofs of the PTX rest on the same for theirs.
- Rattle's three facts about the program with the verdict's MIR, as in the README above. For the context 40 and the index 21 even those are proved in AnTT (`optimized_example`).

It says nothing of PTX, or of a launch of `walk`.
