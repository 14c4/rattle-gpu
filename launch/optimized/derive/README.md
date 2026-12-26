# Checkers for the optimizer's steps

The trial of option C of E140, on `walk` of `kernels/calls`. **What `tools/mir_optimize` really wrote for `walk`, `begin` and `step` is `AreDerived`** (`Walked.antt`), in upstream's sense and with no axioms, in the programs for every context, index and answer.
With the join beside it (`../Join.antt`), that gives `IsProved`, which is what a launch's proof asks of a program.

So nothing has to be believed of the optimizer here: not its proofs, not its build, not that it ran right. AnTT gets the bytes that it wrote and its steps, and checks those.

## How

The optimizer's run is followed step by step (`record.py`), and each version of each function goes into AnTT as bytes of MIR. AnTT decodes them by upstream's definition of the format. Small programs in AnTT then say yes or no for each step, one for each of upstream's relations that the
optimizer's steps are of:

- **`Copier.antt`**: is one body a copy of another? This is `CopiesAt`, for specializing, inlining, sweeping and finishing. It goes through the old body and takes what belongs to each statement from the front of the new one.
- **`Propagator.antt`**: is one body what propagation may make of another? This is `IsPropagation`, for propagating and separating. It keeps what is known of each local, with the time at which it was learnt. A fact dies by itself when a local that it mentions changes.
- **`Splitter.antt`**: are some structs and enums in a local for each field now? This is `IsSplit`. It gets the locals as a hint, checks that they fit, writes the code that takes a value apart or puts it together, and compares.
- **`Promoter.antt`**: are the values of some variables in locals now? This is `IsPromotion`, with a hint of the same kind. Nothing else may use such a variable's address.
- **`Rearranger.antt`**: are these the same statements in other blocks and branches? This is `Rearranges`, for threading and tidying. It follows the new body, and keeps the place in the old one where each way through it stands.

Proved once, for all functions: a yes gives upstream's relation (`Copied.antt`, `Propagates.antt`, `Splits.antt`, `Promoted.antt`, `Rearranged.antt`), and a function whose steps all pass is `Derived` (`Derives.antt`).
A no says that the checker doesn't see why a step is right, not that it is wrong.

**The program may declare more than the checkers know.** They compute with the types of the kernel's file. The proof that a yes is right is about any program that has these types too (`Extends`): what the file's declarations give, the program's give.
It doesn't say that the program lacks what the file lacks, and that isn't so. So each lemma rests only on types and layouts that were found.

| File | What it has |
|---|---|
| `Tables.antt` | tables with numbers as keys, so that the checkers take time in proportion to the bodies |
| `Forms.antt`, `Heads.antt` | whether two expressions have the same form, and what a body begins with |
| `Folds.antt` | computing with constants. The arithmetic is upstream's, and so is the proof of it |
| `Wider.antt` | programs that declare more than the kernel's file |
| `Views.antt` | which local and which type has which name in a copy |
| `Copier.antt`, `Copied.antt` | the first checker, and that a yes is right |
| `Propagator.antt`, `Learning.antt`, `Propagates.antt` | the second, what it knows held against upstream's list of facts, and that a yes is right |
| `Splitter.antt`, `Splits.antt` | the third |
| `Promoter.antt`, `Promoted.antt` | the fourth |
| `Rearranger.antt`, `Rearranged.antt` | the fifth |
| `Resolves.antt` | instances of generic functions, and which function a call by a trait is of |
| `Stories.antt`, `Derives.antt` | a function's whole way from the source to the output, and that it is `Derived` |
| `Walked.antt` | **the result for `walk`** |
| `Pieces.antt` | a function's whole way again, in pieces that are declarations of their own. AnTT allows 50 million steps for one, and a large function can need more |
| `Assembled.antt` | from functions that are derived one by one to `AreDerived`, for any program and any list of functions |
| `Shared.antt` | that the proof of a `.ptx` file and the one here are about the same functions |
| `WalkedInPieces.antt` | the claim of `Walked` once more, by those two |
| `InAnyProgram.antt` | `walk` in any program that has its functions and its type, whatever else it declares |
| `Refusals.antt` | what the checkers refuse, on `walk` |
| `Rules.antt` | each rule for `switch`, known variants and constants on small bodies: right steps, and wrong ones that break one premise |
| `MoreRules.antt` | the same for generic constants, sizes, pointers, `Rearranges`, `IsSplit` and `IsPromotion` |
| `cut.py`, `record.py` | give the optimizer only the kernel, and write its steps down for AnTT. Neither is trusted: if one is wrong, AnTT refuses |
| `check.py` | checks all of this |
| `coverage.py` | how far it gets with a renderer |

## Without `main`

A launch's proof needs `AreDerived` in the programs for all answers, and `main` has the answer as a constant. So the optimizer gets only what these programs share: the three functions and the type `Place` (`cut.py`). From that the unchanged `build/mir-optimize` writes the same
three functions, byte for byte, as from the whole verdict. That they fit all the programs isn't left to `Suits`, upstream's condition: AnTT runs the checkers with the context, the index and the answer as unknowns.

## Run it

After `scripts/check.sh` and `tools/mir_optimize/build.py`:

```bash
source ~/rattle-gpu-env/env.sh
python3.13 launch/optimized/derive/check.py out/refinement out/proved/calls/calls.mir out/launch_derive
```

It takes 40 s on 4 cores and ends with `ALL PASS`. A wrong version counts as refused only if the types don't fit in the lemma that needs what it leaves out. One that AnTT can't make sense of would test nothing.
For the rules in `Rules.antt` and `MoreRules.antt`, exactly the tests of the premise that is left out have to come out otherwise then.

## The renderers

After `kernels/f32_pixel/check.py` and `kernels/bvh_pixel/check.py` too:

```bash
python3.13 launch/optimized/derive/coverage.py f32_pixel out/coverage_f32 --changed --long
python3.13 launch/optimized/derive/coverage.py bvh_pixel out/coverage_bvh --changed
```

Each takes two to four minutes on 4 cores. None of this is part of `scripts/check.sh`. The weekly run has it. It tells six things apart, and none stands for another:

| | What it says | How | `f32_pixel` | `bvh_pixel` |
|---|---|---|---|---|
| **Steps** | a checker takes this step of the optimizer, by itself | AnTT, a declaration for each | 803 of 803 | 929 of 929 |
| **Functions** | this function is `Derived` all the way from the verdict's bytes to the optimizer's, with all that it inlines, in any program that has the kernel's functions and types | AnTT, `Together` in the output folder | 159 of 159 | 179 of 179 |
| **The whole output** | the program with all of them in place of its own is `AreDerived` | AnTT, `Whole` in the output folder | yes | yes |
| **The verdict** | the source bytes in AnTT are those of the verdict's file | this script compares them. That a program has them is a premise, `HasThese` | yes | yes |
| **The PTX** | rattle-ptx makes the committed `.ptx` file of this output, byte for byte | this script | yes | yes |
| **Both proofs** | the functions that the proof of that file is about are those of this program | AnTT, `Joined` in the output folder, which checks the PTX's proof too | yes | yes |

**`AreDerived` is of each program that meets these premises:** it has the verdict's functions, types and impls (`HasThese`), the ids that the optimizer gave its instances of generic functions are new to it, and its foreign code is tame (`IsOpenFor`). `Whole` also has one that does: the verdict's functions, types and
impls by themselves. **No program that a launch's proof asks about is shown to be one,** since there is none yet for these kernels. So nothing follows for a launch of either.

A step that isn't taken is printed with its function and upstream's relation. If one is refused for no known reason, or if the counts change, it ends with 1.

## What isn't covered

None of these is in either renderer. A step that needs one is refused.

- In promotion: a variable whose enum or array would have a local for each part, an array that stays in the storage, and a value that may be read before it is written. Upstream's theorem about plans has all of these, and one step goes by it
  ([`experiments/promotion_gate`](../../../experiments/promotion_gate/Develop.antt), E147).
- `IsDevirtualized`, and any call with generic arguments that is still there after specializing.
- Vectors, bulk copies, a `switch` whose arms are all the same, a load at an index that becomes a `switch`, computations on floats or on more than 64 bits, and loops that are written out.
- `fold_loads` has a theorem of its own. For `walk` and for both renderers it changes nothing: the bytes that are checked are those that the whole tool wrote, after it.

## What stays trusted

- AnTT, and upstream's model of MIR and definition of its format.
- That the bytes in AnTT are those of the optimizer's file, which `cut.py` reads. The proofs of the PTX rest on the same for theirs.
- Rattle's three facts about the program with the verdict's MIR, as in the README above. For the context 40 and the index 21 even those are proved in AnTT (`optimized_example`).

It says nothing of PTX, or of a launch of `walk`.
