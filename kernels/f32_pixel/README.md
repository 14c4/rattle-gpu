# The ray tracer's pixel in `f32`, proved

```rattle
pub fn pixel_kernel<level l>(world: &World<l>, at: u32) -> Color
    requires { at < world.now.scene.width * world.now.scene.height }
    ensures { ∥ result ∈ spec.pixel ε world.now.scene net.throws at ∥₁ }
```

For every scene and every pixel of it, the color is one that upstream's spec allows, with `ε` = 3/100,000 of slack. `net` is the pattern of 289 throws of today's `f64` kernel, whose
slack is 1/1,000,000,000. `∥ … ∥₁` says that it holds and keeps no proof of how, which is what the spec's own `picture` asks of each pixel. The kernel ends and doesn't panic.

```bash
kernels/f32_pixel/check.py --broken        # after scripts/setup.sh, scripts/build_rattle_ptx.sh and tools/mir_optimize/build.py; about two minutes on 4 cores
```

- **What it does:** aims 289 paths, one after another, finds what each ray meets by trying every thing, and adds up the light in a loop, without recursion.
- **What is upstream's:** the formulas and most of the proof come from the `fast` crate, for one ray in place of eight (`experiments/one_lane`), and the pattern from `plain`. `assemble.py` takes those files from
  upstream's source and says what it changes in them. This folder has the rest: the search for the nearest thing, the dice, the loop over bounces and the sum.
- **`World`** is the scene, a box and a surface for each thing, and a table of 289 sines and cosines, which `World::new` computes. That these are right is part of the type, so the kernel's contract doesn't mention it.
- **`gpu/`** has the PTX that rattle-ptx makes of the verdict's MIR, the PTX of what upstream's optimizer makes of that MIR first (`tools/mir_optimize`), and what `experiments/f32_speed/run.sh` needs to run and time it. `make_gpu_files.py` writes it.

**The optimized PTX has a proof,** as the `f64` kernel's has: that `gpu/optimized_f32.ptx` does what the optimized MIR says, for its 5 functions and the `.entry` around them.

```bash
kernels/f32_pixel/prove_ptx.py             # after check.py; a minute and a half. It breaks the code in some 70 ways too
```

**Not proved:** that the optimized MIR does what the verdict's MIR does. Upstream has a theorem about its optimizer, which passes here, but `tools/mir_optimize` is an unproved build of it, and the theorem is about whole programs (E140).
Nor the launch, which has a proof only for `golden/pixel.ptx`. `gpu/pixel_f32.ptx`, which isn't optimized, has no proof as a whole: 153 of its 159 functions have one (E108).
