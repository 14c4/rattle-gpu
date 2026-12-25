# Upstream's MIR optimizer, step by step

What `tools/mir_optimize` does to a verdict's MIR, and which of upstream's proofs about it pass here. The results are E140 in [EVIDENCE.md](../../docs/EVIDENCE.md). Nothing here connects the optimized MIR to the verdict's. For `walk`, [`launch/optimized/derive`](../../launch/optimized/derive/README.md) does, from the steps that `hooks/` prints as bytes if `RECORD` is set.

| File | What it is |
|---|---|
| `trace.py` | prints every pass that ran on a kernel, with the body that it left, and what `fold_loads` changed after them |
| `hooks/` | what prints, in place of upstream's crate `hooks`, which does nothing and is there for this |
| `check_proofs.sh` | checks upstream's theorems about the optimizer, and Rattle's proofs of its code |
| `proved/` | the rule for a proved build of `tools/mir_optimize/main.rs` as it is. It has no contract, so its verdict says nothing of the file that it writes |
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

The proofs, on 4 cores with 16 GB of memory. The folder outside of the repository takes 25 GB of disk. All but the first need AnTT from upstream's rules, whose build takes 10 minutes once:

```bash
experiments/mir_optimizer/check_proofs.sh ~/m10a theory         # half a minute after the first run, which lays out a copy of upstream
experiments/mir_optimizer/check_proofs.sh ~/m10a contracts      # 6 minutes
experiments/mir_optimizer/check_proofs.sh ~/m10a all            # 9 more
experiments/mir_optimizer/check_proofs.sh ~/m10a verdict        # a minute after those
experiments/mir_optimizer/check_proofs.sh ~/m10a broken         # 2 minutes after those
```
