<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.svg">
    <img src="docs/assets/logo-light.svg" width="294" alt="rattle-gpu">
  </picture>
</h1>

<p align="center">A proof-producing NVIDIA PTX backend for Rattle.</p>

<p align="center">
  <a href="#quick-start"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/nav-start-dark.svg"><img src="docs/assets/nav-start-light.svg" height="36" alt="Quick start"></picture></a>
  <a href="docs/WALKTHROUGH.md"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/nav-walk-dark.svg"><img src="docs/assets/nav-walk-light.svg" height="36" alt="Walkthrough"></picture></a>
  <a href="#architecture"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/nav-arch-dark.svg"><img src="docs/assets/nav-arch-light.svg" height="36" alt="Architecture"></picture></a>
  <a href="#verification"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/nav-verify-dark.svg"><img src="docs/assets/nav-verify-light.svg" height="36" alt="Verification"></picture></a>
  <a href="docs/ROADMAP.md"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/assets/nav-road-dark.svg"><img src="docs/assets/nav-road-light.svg" height="36" alt="Roadmap"></picture></a>
</p>

rattle-gpu translates the intermediate representation (MIR) of [Rattle](https://github.com/anthropics/rattle) programs into NVIDIA PTX.
For supported kernels, the `--proof` option makes `rattle-ptx` emit a proof that the PTX implements the input MIR.
AnTT independently checks the proof against a [formal PTX model](refinement/src/Machine.antt).
This **translation validation** covers one compilation at a time. General compiler correctness remains open.

<p>
<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="docs/assets/example-mobile-dark.svg">
  <source media="(max-width: 640px)" srcset="docs/assets/example-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/example-dark.svg">
  <img src="docs/assets/example-light.svg" width="100%" alt="The double kernel promises context times index. AnTT accepts the generated mul.lo.u64 %rd11, %rd3, %rd4 and rejects add.u64 with the same registers.">
</picture>
</p>

The principal demonstration is a ray tracer. AnTT verifies the PTX for [all 88 functions](docs/CLAIMS.md#c24-the-pixel-kernel) that compute a pixel in the original renderer.
The [BVH renderer](kernels/bvh_pixel/README.md) uses a bounding volume hierarchy to skip groups of objects during ray traversal.

<p align="center">
  <img src="docs/assets/stairs.png" width="49%" alt="Stairs in a shaft of light below an orange door">
  <img src="docs/assets/town.png" width="49%" alt="A train approaching a hilltop town across a viaduct">
</p>
<p align="center"><em>stairs</em> and <em>town</em> · 320×240 · BVH output on the GPU matched these CPU images byte for byte (<a href="docs/EVIDENCE.md#e119-a-gpu-runs-the-proved-kernel-with-a-tree-33-times-as-fast-as-the-loop-on-a-big-scene-m7">E119</a>).</p>

## Quick start

Run the PTX simulator from the repository root with Python 3.13. No GPU or extra packages are required.

```sh
python3 tools/demo.py
```

The demo compares the original and altered [`double`](kernels/double/src/main.rt) PTX with CPU results, then tests an image filter. The [walkthrough](docs/WALKTHROUGH.md) shows how AnTT detects the change without executing the kernel.

## Architecture

A map kernel `fn(&Context, u32) -> T` reads a shared context and returns one value per index.
Rattle verifies the source contract over MIR. The original `f64` renderer passes that MIR directly to
[`rattle-ptx`](rattle-ptx/src/main.rs). Both `f32` renderers pass optimized MIR instead.

<p>
<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="docs/assets/architecture-mobile-dark.svg">
  <source media="(max-width: 640px)" srcset="docs/assets/architecture-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/architecture-dark.svg">
  <img src="docs/assets/architecture-light.svg" width="100%" alt="Rattle proves the MIR contract. The f64 path is direct. Both f32 paths use the optimizer, and AnTT checks that what it wrote is derived from the proven MIR. AnTT checks the proof from rattle-ptx against its input MIR and generated PTX. The NVIDIA driver compiles the PTX for execution on the GPU. Both are trusted.">
</picture>
</p>

## Verification

The original pixel kernel is at [Level 1](docs/ROADMAP.md#the-trust-ladder).
The [verification record](docs/CLAIMS.md) separates proofs about each translation from tests on an RTX 4080 SUPER.

<p>
<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="docs/assets/verification-mobile-dark.svg">
  <source media="(max-width: 640px)" srcset="docs/assets/verification-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/verification-dark.svg">
  <img src="docs/assets/verification-light.svg" width="100%" alt="All three renderers have proofs for their source contract, PTX entry and complete file. Original f64 has 88 proven functions, no optimizer and a conditional launch proof. The f32 loop has 5 proven functions and f32 BVH has 6. What the optimizer wrote for both is proved to be derived from the proven MIR. Both f32 launch proofs remain open. GPU tests cover stairs for all three and town for BVH.">
</picture>
</p>

**Translation.** AnTT verifies the functions, per-thread `.entry` and [complete PTX file](refinement/README.md#the-whole-file)
without axioms. For both `f32` renderers, the link from Rattle’s original verdict to the optimized MIR remains open.

**Launch.** For a scene that fits the [launch model](docs/CLAIMS.md#the-launch-as-rattle-sees-it), a completed `f64`
launch writes a permitted color per launched pixel and leaves other shared memory unchanged. Termination remains open.
The [host proof](docs/EVIDENCE.md#e152-the-launchs-proof-on-top-of-it-m11a) uses excluded middle. It assumes that success means
the image was empty or the kernel ran for every pixel on the supplied scene and the launcher copied the output back.

**Trust.** The [proof assumptions](docs/CLAIMS.md#what-the-proofs-assume-of-a-gpu) include the modeled PTX semantics,
correct thread and memory setup, sufficient stack space and successful stack checks.
The launcher, CUDA host API, driver, ptxas and GPU remain trusted.
The [trust inventory](docs/TRUST.md) goes through every part.
[Hardware tests](docs/CLAIMS.md#c9-the-gpu-runs) compare bytes with the CPU, accepting any NaN for another.

## Validation and findings

- **Differential testing.** The model and simulator agreed on 400 random programs. Of these, ptxas accepted 314.
  An RTX 4080 SUPER matched all 17,384 compared values in those instrumented, single-thread tests ([E80](docs/EVIDENCE.md#e80-the-random-programs-made-ready-for-a-gpu-m8), [E81](docs/EVIDENCE.md#e81-the-random-programs-on-a-gpu-all-314-agree-with-the-model-m8)).
- **File coverage.** The earlier theorem allowed a verified function inside a comment alongside an executable replacement.
  The strengthened theorem accounts for the entire file ([E150](docs/EVIDENCE.md#e150-a-proof-held-of-files-without-the-proved-code-m11a), [E151](docs/EVIDENCE.md#e151-a-kernels-proof-covers-its-complete-ptx-file-m11a)). For each optimized `f32` renderer,
  AnTT rejected 13 altered files and 74 single-instruction mutations ([E120](docs/EVIDENCE.md#e120-both-f32-kernels-under-the-theorem-about-the-whole-file-m7-m11a)).
- **Optimizer output.** AnTT verified all 12 steps deriving the optimized MIR for `walk` and its callees
  ([E143](docs/EVIDENCE.md#e143-what-the-optimizer-wrote-for-walk-is-derived-checked-in-antt-m10)). For both `f32` renderers it verified all 803 and 929 steps, in any program with their verdict's functions
  ([E155](docs/EVIDENCE.md#e155-what-the-optimizer-wrote-for-both-renderers-is-arederived-m10)). No launch proof uses this yet.
- **Driver optimization.** On the RTX 4080 SUPER, driver 621.47 gave the wrong result for a NaN comparison
  and the low bit of an odd square in two hand-written PTX tests. Both passed with optimization disabled
  and in the forms emitted by `rattle-ptx` ([E101](docs/EVIDENCE.md#e101-two-reported-faults-of-nvidias-compiler), [E102](docs/EVIDENCE.md#e102-the-speed-test-on-a-gpu-the-unproven-f32-kernel-is-62-times-as-fast-m7)).

## Performance

[E119](docs/EVIDENCE.md#e119-a-gpu-runs-the-proved-kernel-with-a-tree-33-times-as-fast-as-the-loop-on-a-big-scene-m7) compares two optimized `f32` kernels at 289 samples per pixel. The baseline (`loop`) tests every object.
**Loop time divided by BVH time** gives the speedup of `tree_proved`. Above 1, the BVH is faster. Below 1, the loop is faster.

The [launcher](launcher/gpu_run.c) measures wall time from launch through synchronization.
The [benchmark](experiments/bvh_speed/run.sh) takes the median across five rounds, discarding the first of four runs in each round.

<p>
<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="docs/assets/benchmark-mobile-dark.svg">
  <source media="(max-width: 640px)" srcset="docs/assets/benchmark-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/benchmark-dark.svg">
  <img src="docs/assets/benchmark-light.svg" width="100%" alt="RTX 4080 SUPER median seconds, loop versus BVH. Stairs 64×48 0.01294 vs 0.01560 (0.83×), 320×240 0.03930 vs 0.03917 (1.00×). Town 64×48 8.65491 vs 0.11578 (74.75×), 320×240 16.29582 vs 0.48845 (33.36×).">
</picture>
</p>

On `stairs` (27 objects), the BVH took 21% longer at 64×48. At 320×240 the timing ranges overlapped with no clear winner.
On `town` (6,251 objects), the BVH was 33.36 times as fast at 320×240.

**Against CUDA it is slower.** At 1280×720, `tree_proved` takes 3.5 to 3.9 times as long as an unproven CUDA renderer that samples the same paths,
and 2.7 to 2.9 times as long as its own algorithm written in CUDA C++ ([E125](docs/EVIDENCE.md#e125-the-benchmark-again-the-proved-kernel-takes-35-to-39-times-as-long-as-cuda-m7),
[how to run it](experiments/cuda_baseline/README.md)). That benchmark uses another launcher, so its times and those above don't compare. OptiX wasn't compared.

## Installation and reproduction

**GPU tests and benchmark.** Use Linux or WSL2, a C compiler, a Turing or newer NVIDIA GPU and a driver
supporting CUDA 12.5 or later. The scripts use committed PTX and require no CUDA toolkit.

```sh
scripts/gpu_test.sh
NAMES="loop tree_4 tree_proved" \
  experiments/bvh_speed/run.sh
```

The benchmark also times the experimental `tree_4`. Regenerate the graphics from the [recorded data](docs/EVIDENCE.md)
with `python3 docs/assets/build.py`.

**Build and proof checks.** Use Ubuntu 24.04 on x86-64 with AVX2, 16 GB of RAM and 30 GB of free disk.
[Setup](scripts/setup.sh) downloads about 2 GB, uses sudo for packages when needed and installs an unofficial,
SHA-256-pinned Rattle build. No GPU is required.

```sh
bash scripts/setup.sh
. ~/rattle-gpu-env/env.sh
scripts/check.sh
```

CI runs [`scripts/check.sh`](scripts/check.sh) to rebuild and assemble PTX, compare reference outputs, run simulations
and check generated proofs and rejection tests. It checks the recorded acceptance of the launch proof against the current files.
The [final launch proof](launch/ray_tracer/unfinished/README.md) requires a separate check with the library proved from source.

## Documentation

| Area | Source and documentation |
|---|---|
| Compilation | [Design](docs/DESIGN.md), [MIR optimizer](tools/mir_optimize), [PTX backend](rattle-ptx/src) |
| Verification | [Refinement](refinement/README.md), [launch theorems](launch/README.md), [proof generator](rattle-ptx/src/proof.rs) |
| Execution | [Kernels](kernels/README.md), [launcher](launcher/gpu_run.c), [simulator](tools/ptxsim.py) |
| Reproduction | [Tests](tests/README.md), [reference outputs](golden/README.md), [evidence log](docs/EVIDENCE.md) |

## Contributing

Follow [AGENTS.md](AGENTS.md). AI agents perform much of the development. The same rules apply to human contributors.
Changes require a GREEN result from `scripts/check.sh` and [claims](docs/CLAIMS.md) that match the recorded evidence.
Run `scripts/check.sh --full` for backend changes.

## License

[Apache License 2.0](LICENSE). [NOTICE](NOTICE) credits Rattle, rattle-wasm and rattle-builds.
This independent project has no affiliation with or endorsement from Anthropic or the Rattle Foundation.
