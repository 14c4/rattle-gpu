# The ray tracer's pixel in `f32` with a tree, proved

```rattle
pub fn pixel_kernel<level l>(world: &World<l>, at: u32) -> Color
    requires { at < world.now.scene.width * world.now.scene.height }
    ensures { ∥ result ∈ spec.pixel ε world.now.scene net.throws at ∥₁ }
```

This is the contract of [`kernels/f32_pixel`](../f32_pixel/README.md), word for word: 289 throws, and `ε` = 3/100,000 of slack. That kernel tries every thing of the scene for each ray. This one goes down a tree
with four boxes to a node. It is `tree_4` of `experiments/bvh_speed`, as frozen in E116, with what a proof needs.

```bash
kernels/bvh_pixel/check.py --broken        # after scripts/setup.sh, scripts/build_rattle_ptx.sh and tools/mir_optimize/build.py; about five minutes on 4 cores
kernels/bvh_pixel/prove_ptx.py             # after check.py; about four minutes
kernels/bvh_pixel/make_gpu_files.py        # after check.py; 35 seconds
```

On a machine with an NVIDIA GPU:

```bash
NAMES="loop tree_4 tree_proved" experiments/bvh_speed/run.sh
```

## Why it is right

- **The builder isn't proved, and nothing rests on it.** `World::new` takes a `Proposal`: nodes, the place that leads to each node, and the place of each thing. `Tree::sealed` checks it, and that check is proved. If a check fails, the tree is
  one with no nodes, and each ray tries every thing by the loop that E104 proved.
- **What is checked** (`src/sealed.rt`): each link to a thing has the box and the kind of that thing. Each node but the first has a link from an earlier node, and that link's box is around all boxes of the node. Each thing that has points has a link.
  So every thing can be reached from the first node through boxes that enclose it (`proofs/Sealed.antt`, by induction on the node's number).
- **The walk** (`src/tree.rt`, `proofs/Walk.antt`): at each step the ray is clear of every thing in the tree, but for what is left. What is left is on the stack, or is the next node, or is in the lanes of this node that are yet to be looked at. At the end nothing is left.
- **If a ray can't get to the end,** because its stack of 64 is full or it has visited 2^20 nodes, it starts again as it was and tries every thing.

The contract says nothing of speed. It would hold too if every tree were rejected. That the trees of `stairs` and `town` are taken is a test, in `make_gpu_files.py`.

## What differs from `tree_4`

The proof of the contract needs a limit of steps, since the kernel has to end. The walk is cut into `walk`, `visit` and `push`, which the optimizer puts together again. `one()` takes the place of `get(0)`.
`push` makes the new `Way` between taking the stack's place and storing there. Without that, the optimizer folds the address into the store, and the checker of the PTX's proof only takes a store whose address is in a register.

The nodes in memory and the pictures are `tree_4`'s to the byte, so `gpu/` has the PTX alone.

## Files

| Files | What |
|---|---|
| `src/`, `specs/Trees.antt`, `proofs/` | the tree, its check and the walk. `assemble.py` adds them to the crates of `kernels/f32_pixel`, and says which lines of those it changes |
| `program/` | the program for the verdict. It proposes no tree, since the kernel's contract holds for any |
| `builder.rs`, `dump.rs` | the unproved builder, and what gives a GPU its memory |
| `helpers/quick.py` | checks `single` alone in 15 seconds, for work on the proof. It prints the open goals |
| `helpers/where_ptx_checker_stops.py` | the instruction at which `refinement/`'s checker gives up on a refused proof |
| `helpers/count_steps.py` | a simulated pixel's loads and stores by kind |
| `helpers/compare_rays.py` | each ray through a tree of `experiments/bvh_speed` and through the loop, on the CPU |

The proof of the PTX covers all of `gpu/tree_proved.ptx`: nothing else is in the file but its header, a prototype of each function, and comments (docs/EVIDENCE.md, E151 and E120).

**Not proved:** that the optimized MIR does what the verdict's MIR does. As for `kernels/f32_pixel`, upstream's theorem about its optimizer passes here, but it is about whole programs, and the build that wrote this MIR is unproved (E140). Nor the launch.
