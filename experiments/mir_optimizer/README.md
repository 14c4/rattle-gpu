# Upstream's MIR optimizer, step by step

What `tools/mir_optimize` does to a verdict's MIR, and which of upstream's proofs about it pass here. The results are E140 in [EVIDENCE.md](../../docs/EVIDENCE.md). Nothing here connects the optimized MIR to the verdict's.

| File | What it is |
|---|---|
| `trace.py` | prints every pass that ran on a kernel, with the body that it left, and what `fold_loads` changed after them |
| `hooks/` | what prints, in place of upstream's crate `hooks`, which does nothing and is there for this |
| `check_proofs.sh` | checks upstream's theorems about the optimizer, and Rattle's proofs of its code |
| `tool/` | `steps_compose`, in AnTT: what upstream's two theorems say of the tool's three steps in their order, if the contracts of the three functions hold. That they hold of a run is a premise |

After `scripts/setup.sh` and `tools/mir_optimize/build.py`, `walk` takes a few seconds:

```bash
python3.13 scripts/prove.py out/m10a/proved calls=kernels/calls
experiments/mir_optimizer/trace.py out/m10a/proved/calls.mir out/m10a/calls calls::walk --show --alone
```

For the `f32` pixel kernel, after `kernels/f32_pixel/check.py`:

```bash
experiments/mir_optimizer/trace.py out/f32_pixel/out/f32_program.mir out/m10a/f32 single::pixel_kernel --alone
```

The theorems take half a minute after the first run, which lays out a copy of upstream. The proofs of the code take longer, since Bazel builds AnTT first:

```bash
experiments/mir_optimizer/check_proofs.sh ~/m10a theory
experiments/mir_optimizer/check_proofs.sh ~/m10a contracts
experiments/mir_optimizer/check_proofs.sh ~/m10a all
```
