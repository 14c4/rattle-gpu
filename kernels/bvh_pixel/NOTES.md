# UNFINISHED: the contract proof of the `f32` pixel kernel with a tree

Notes for whoever goes on with this. **Nothing here is proved as a whole, and no claim in `docs/CLAIMS.md` rests on it.** `scripts/check.sh` doesn't run it. When it is done, a README takes this file's place.

## The goal

M7 is done when Rattle proves this kernel's contract with a verdict that rests on no axioms, its PTX has a proof from its optimized MIR, and the benchmark against CUDA or OptiX is recorded.
The contract is that of `kernels/f32_pixel`, word for word: the same `ensures`, 289 throws and 3/100,000 of slack. **No trusted statement changes. Ask the owner before any does.**

The kernel is frozen: it is `tree_4` of `experiments/bvh_speed` (`kernel/narrow.rt`, `kernel/full.rt`, 4 boxes to a node, a stack of 64), by the rule in E116.

## The design

- **The builder isn't proved.** Anyone may give `World::new` a `Proposal`: nodes, the place that leads to each node (`parents`), and the place of each thing (`places`). `Tree::sealed` checks it, and gives a tree with no nodes if a check fails. Then every ray tries every thing, by the loop that is proved already.
- **What is checked** (`src/sealed.rt`): each link to a thing has the box and the kind of that thing's `Solid`. Each node but the first has a link from an earlier node, whose box is around all of its own. Each thing with points has a link.
  From these, by induction on the node's number, each thing is `Holds`-reachable from node 0 through boxes that all enclose it. That lemma isn't written.
- **The walk** (`src/tree.rt`): `Walks tree things wanted Left old now i` in `specs/Trees.antt` says that the ray is clear of every shape that the tree holds, but for what is `Left`. `Left` is what the stack owes (`OnStack`), the next entry (`OnWay`), and the lanes still to be looked at (`IsLater`).
  At the end nothing is left, so `IsCast` holds, which is what the loop ensures too. So the rest of the pixel's proof stays as it is.
- **If the walk gives false,** the ray is as it was, and `search` runs the loop.
- `assemble.py` takes `kernels/f32_pixel`'s crates, adds this folder's files, and changes a few lines, such as `cast` to `search` in `pixel.rt`.

**Differences from the timed `tree_4`,** which the proof needs: at most 2^20 nodes for a ray, since total code has to end (a ray that needs more tries every thing). The walk is cut into `walk`, `visit` and `push`. `one()` in `lanes` takes the place of `get(0)`, with the same code and a contract about every lane.
So the PTX won't be the same file. It has to be compared with `tree_4`'s in the simulator, and timed on a GPU again.

## Where it stands

The code compiles, and all contracts, specs and invariants are accepted by Rattle's checker of types. The proof isn't:

- **Accepted with no answer from us:** all other functions of `single`, among them `search`, `pixel_kernel`, `Tracer`, `World::new`, `find`, `has_leaves`, `has_places`, `is_leaf` and `are_same`. This holds as long as the contracts that they use stay the same.
- **Open: 13 goals in 8 functions.** `proofs/Ways.antt`, `Walk.antt` and `Sealed.antt` have no answers yet.

| Function | Goals |
|---|---|
| `sealed-is_same` | `returns`: the same bits, so the same number |
| `sealed-is_within` | `returns`: comparisons of floats, to `AreWithin` |
| `sealed-spans` | `returns`: from `AreWithin` for each axis, to `Encloses` |
| `sealed-impl-Tree-2-is_linked` | `loop-node-preserved` |
| `sealed-impl-Tree-sealed` | `returns-then-has_places`: the induction above, to `IsTree` |
| `tree-push` | `returns` |
| `tree-impl-Tree-visit` | `loop-lane-init`, `loop-lane-preserved`, `returns` |
| `tree-impl-Tree-walk` | `loop-_step-init`, `loop-way-init`, `loop-way-preserved`, `returns-then-depth-eq0` |

Not written: the builder as a crate that gives a `Proposal` (from `experiments/bvh_speed/narrow_builder.rs`), the program for the verdict, `check.py`, broken versions, and the dump for a GPU.
Not tried: optimizing this code, its PTX's proof, its speed.

## The next step

1. In `proofs/Ways.antt`, two lemmas that cite no goal:
   - *turned*: a `Walks` with `Left` gives one with another `Left`, if each shape that was left is now clear or left.
   - *stopping*: the same for a ray that `stop` shortened, from a `Meets`. `one_more` in `kernels/f32_pixel/proofs/Cast.antt` is nearly it, and upstream has the pattern in `fast/proofs/Search/Stopping.antt` and `Stacks.antt` (`too_far` and `compared` for a skipped entry).
2. `tree-push`, then `visit`, then `walk`, in `proofs/Walk.antt`. `visit`'s `loop-lane-preserved` is the hardest.
3. `proofs/Sealed.antt`: the three small ones, `is_linked`, and the induction.
4. The builder, the program and the verdict with no axioms. Then broken versions, which have to be refused: a check left out of `sealed`, the farther child first with a wrong skip, a lane left out.
5. `tools/mir_optimize`, rattle-ptx, `ptxas`, and the proof of the PTX as `kernels/f32_pixel/prove_ptx.py` does. Then the owner's GPU, `docs/EVIDENCE.md` (next number: E117), `docs/CLAIMS.md`, and `scripts/check.sh`.

## Checking it quickly

```bash
. ~/rattle-gpu-env/env.sh
kernels/bvh_pixel/helpers/quick.py 400
```

About 15 seconds, and 40 the first time. It prints the open goals with what is known in each, cut to 400 characters a line. All of it is in `out/bvh_pixel/quick.log`, with the lines to paste for an answer.

- `sealed-impl-Tree-2`, not `sealed-impl-Tree`, is how a second `impl` block of a type in one file is named.
- `borrow-NAME.new` is the first `&mut` of a call, and `borrow-NAME-2.new` the second. For the two calls of `search` in `pixel.rt`, the rays are `borrow-search` and `borrow-search-3`.
- A clause in `Type 1` needs `<level l>` with `l >= 1` on its function.
- The checker of the PTX's proof takes neither products of `usize` with an overflow check, nor `None` as a panic's argument, nor stores of a struct with padding (E113). So use `get`, and arrays for nodes.

## Helpers

| Script | For |
|---|---|
| `helpers/quick.py` | the check above |
| `helpers/where_ptx_checker_stops.py` | the instruction at which `refinement/`'s checker gives up on a refused proof |
| `helpers/count_steps.py` | a simulated pixel's loads and stores by kind. Traffic with the frame is what made the first trees slow (E112) |
| `helpers/compare_rays.py` | each ray through a tree of `experiments/bvh_speed` and through the loop, on the CPU |
