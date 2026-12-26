# From upstream's theorem about its optimizer to a launch's proof

M10 wants a launch's proof for a kernel that upstream's MIR optimizer has changed. A launch's proof (M6) asks one thing of MIR: `IsProved` of a small program that calls the kernel once and gives 1 if the result is the one asked
about. Upstream's theorem about its optimizer asks for `AreDerived`: the new functions come from the old ones by its rules. **This folder proves that `AreDerived` gives `IsProved` for the optimized program:** for any kernel (`Join.antt`), and used for
`walk` of `kernels/calls`, a kernel with calls (`Walk.antt`).

**`AreDerived` is a premise in this folder.** For what `tools/mir_optimize` wrote for `walk`, [`derive/`](derive/README.md) proves it (E143).

## What it says

```
walk_keeps_proof : (c index : ℕ)
    → GivesTheContract c index → NeverFaults c index → GivesAByte c index      -- proved by Rattle, in walk/proofs
    → (kernel : Functions)
    → (… → AreDerived (program c index …) (around kernel index …))              -- the optimizer's part, proved in derive/
    → IsProved (with_these (question c) (around kernel)) index (Allowed c index)
```

In words: take any functions in place of `walk`, `begin` and `step`. If they are derived from those, in upstream's sense, then a run of the new program that gives 1 for a number shows that the number is what `walk`'s contract asks for, and no run does anything undefined.

## What it needs besides `AreDerived`

M6's `IsProved` for the old program isn't enough by itself. `Premises` in `Join.antt` has three more, and all of them hold for `walk`:

| Premise | Why | Where it comes from |
|---|---|---|
| `gives_bytes`: what the old program returns is a byte | Upstream's theorem starts from a safe program, and there a result that isn't a byte is not safe. `IsProved` doesn't say it | Rattle's proof of `main` has it (`ends_well`), and `bytes_of_runs` takes it from there |
| `has_no_system_calls` | An exit code of 1 could otherwise come from a request to exit, and not from `main`'s result | By computing. A kernel on a GPU has none |
| `is_a_claim`: the contract can hold in one way only | The theorem says that some run of the old program gives 1, and not which | Numbers are equal in one way, and `∥ … ∥₁` is such a claim for any contract |

The theorem's other two premises, `HasNoIds` and `CallsIgnoreIds`, follow: `main` has no arguments, and there are no system calls.

## The files

| File | What it has |
|---|---|
| `walk/proofs/Code.antt` | the MIR of `walk`, `begin`, `step` and of the `main` that asks. AnTT compares it with the compiler's |
| `walk/proofs/Launch.antt` | Rattle's side, as `launch/double/proofs/Launch.antt`: from what the compiler proves of the three functions to the three facts about each run |
| `Finished.antt` | a run that has ended is a behavior in the sense of upstream's theorem, and back again |
| `Join.antt` | **`keeps_proof`, for any kernel** |
| `Walk.antt` | `walk_keeps_proof` |
| `Inlined.antt` | `begin` with `step` inlined, and its `AreDerived` by upstream's rules. **Written by hand, and not what the optimizer gives**, which does more |
| `AllRuns.antt` | the three facts again, for the context 40 and the index 21 and without Rattle, so that the example has nothing open |
| `Example.antt` | **every premise met,** the join used on them, and two runs of the new program: 1 for 35 and 0 for 36 |
| `Refused.antt` | a proof that two wrong versions of `begin` aren't `AreDerived`: one that passes 6 and not 5, and one that does something undefined |
| `check.py` | checks all of this, and that 20 changed versions are refused, each for its own reason |

## Run it

`out/refinement` comes from `scripts/check.sh`.

```bash
source ~/rattle-gpu-env/env.sh
python3.13 launch/optimized/check.py out/refinement out/launch_optimized
```

It takes half a minute on 4 cores and ends with `ALL PASS`. `scripts/check.sh` runs it.

## What stays assumed

- **`AreDerived`,** for what an optimizer wrote. For `walk`, `derive/` proves it, and for the two `f32` kernels in any program that has their verdict's functions.
- That the facts of `walk/proofs` and the premises of `walk_keeps_proof` are the same. They are, word for word, in one file that both sides check (`Code.antt`). But Rattle and AnTT check them in two steps, and no theorem has both. For the ray tracer M6 closed this with a link (`launch/ray_tracer/unfinished`).
- AnTT, Rattle and upstream's model of what MIR does.
- **That the new program has enough stack.** The theorem lets it run out where the old one doesn't. `IsProved` says nothing of a run that ends so.

It says nothing of PTX, or of a launch of `walk`. For that, C36's kind of proof for the optimized `walk` and M6's steps for a thread would have to follow.

## What the optimizer has to run on

This is about using what upstream promises of a run. `derive/` doesn't: it checks the steps, whatever the run read. There the output of any run will do whose steps start from functions that the launch's program has, so also that of a run on the whole verdict.

The theorem speaks of one program at a time, and a launch's proof needs it for the programs of all answers, since `main` has the answer as a constant. What upstream promises of one run (`IsRewrite`) holds in each program that has all the functions **that the run read**, as they
were, and all the statics (`Suits`). So a run that has read one `main` promises nothing about the others. **The run has to be given the kernel's functions without `main`, and without the static that holds the context.** Then one run serves for all of them. For `walk` that works (E142).

## What changes for the `f32` kernel

`Join.antt` stays as it is. The rest would be:

1. **Its program that asks about a color,** with a `World` in statics and Rattle's proof that a yes shows what the contract allows, as `launch/ray_tracer/one_call` has it for the `f64` kernel. C35 has no such program, and its launch has no proof yet.
2. **`gives_bytes`** out of that proof. It is there (`ends_well`), and M6 didn't keep it.
3. **`is_a_claim`** holds: the contract is `∥ … ∥₁`. No system calls: as in M6.
4. **The optimizer's run on that program,** without `main` and the scene's statics, as above. Its result can differ from C36's five functions, since the optimizer weighs all that it gets (E140), and then the PTX proof has to be made again for it.
5. **What M6 checks of the functions** (`Checks`: what they call, and that they only read statics), for the new ones.
6. **`AreDerived`** for them. E108's run took 803 steps, by five of upstream's relations. `derive/` has it for this output, and for that of the kernel with a tree, in any program with the functions, types and impls of the verdict (E155). Left is that the program of 1 has these, that the instances' ids are new to it, and that its foreign code is tame.
7. **`fold_loads`** has another theorem (`folding_composes`). It has the same form, so the same join should fit, but that isn't written. It changes nothing in this kernel today, so the tool can leave it out.
8. Enough stack for the frames of the new functions.
