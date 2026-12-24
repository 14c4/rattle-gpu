# From Rattle's proof to a kernel's results

A test for M6, on `double`. It isn't the launch proof.

Rattle proves a kernel's contract in its own logic. Its theorem about what a program really does covers only `main`. So nothing upstream says directly:
if the MIR of `double` gives `v` for a context and an index, then `v` meets `double`'s contract. This folder gets that from the compiler's proof, with
upstream as it is.

## How

It makes a small program for one call, in MIR:

```rust
static CONTEXT: u32 = c;

fn main() -> u8 {
    (double(&CONTEXT, i) == v) as u8
}
```

`main`'s contract is: if it gives 1, then `v` is what `double`'s contract asks for. Its proof uses that contract, and nothing about `double`'s body.
Upstream's linker joins it with what the compiler proves of `double`, and gives a theorem about each run of the whole program. That holds for every
`c`, `i` and `v`. So for a result that a thread gives, take the program that asks about that result.

The context is in read-only memory, as a thread on the GPU finds it.

| File | What it has |
|---|---|
| `double/proofs/Code.antt` | the MIR of `main` and of `double`. AnTT compares `double`'s with the compiler's |
| `double/proofs/Launch.antt` | `main`'s proof, the program, and `gives_the_contract` and `never_faults` about its runs |
| `runs/Runs.antt` | two runs of the program: 1 for the right result, and 0 for another |
| `scene/` | a `Vec` can be shared from memory that is only read, which the ray tracer's scene needs |
| `check.py` | checks all of this, and that nine changed versions are refused |

`gives_the_contract` starts from the compiler's goal for `double`, `goals.double`, word for word. The compiler proves that goal in the same step in which it
checks this file. It doesn't let a file in `proofs/` name its proof, so the goal is a premise here.

## Run it

```bash
source ~/rattle-gpu-env/env.sh
python3 launch/check.py out/launch
```

It takes half a minute on 4 cores and ends with `ALL PASS`. It isn't part of `scripts/check.sh`.

## What is left for the ray tracer

1. **The scene as static data.** Its two `Vec`s point to other statics. `scene/` has the step that was in doubt. The proof has to take it inside `main`, since a static's own
   proof can't use another static. Upstream's `read_only_points` gives `main` the bytes there. The two haven't been put together.
2. **All of its crates.** The program needs what the compiler proves of each crate below the kernel, `core` and `alloc` included, and not of one function.
3. **From a thread to a run.** C34 says that a thread's steps are ones that MIR allows. That has to become a run of the program here, from its start to its end.
