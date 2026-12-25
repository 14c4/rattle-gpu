# rattle-gpu

[![check](https://github.com/14c4/rattle-gpu/actions/workflows/check.yml/badge.svg?branch=main)](https://github.com/14c4/rattle-gpu/actions/workflows/check.yml)

**An NVIDIA PTX backend for Rattle with translation validation in AnTT.**

<img src="golden/stairs_320x240_cpu.png" width="480" alt="A staircase to an orange door in a dark blue room, with an egg and a golden ball at its foot">

A ray tracer proven correct in Rattle draws this picture. rattle-gpu compiled it for an NVIDIA GPU, where it gives the same
bytes as on the CPU. For each of the 88 functions that compute a pixel, there is a machine-checked proof that the compiled
code does what the verified code says.

## Why

[Rattle](https://github.com/anthropics/rattle) is a language like Rust in which you can prove that a program is correct. But
a proof about a program says nothing about what a compiler makes of it. If the compiler swaps two registers, the proven
program computes the wrong thing, and no proof notices.

The usual answer is to trust the compiler and test it. rattle-gpu writes a proof along with the code instead. A separate
program, the proof assistant AnTT, checks that proof against the compiled code. If the compiler made a mistake, there is no
proof that AnTT accepts, so for these functions you don't have to trust the compiler.

## How it works

Rattle turns a program into MIR, a simple intermediate code, and its proofs are about that MIR. rattle-gpu's compiler,
`rattle-ptx`, translates MIR to PTX, the assembly language that NVIDIA's driver takes.

```mermaid
flowchart TD
    kernel["Kernel in Rattle"] -->|Rattle proves it| mir["MIR"]
    mir --> compiler["rattle-ptx"]
    compiler --> ptx["kernel.ptx"]
    compiler --> proof["proof.antt"]
    ptx --> driver["NVIDIA's driver"] --> gpu["GPU"]
    mir --> antt{{"AnTT checks that<br>the PTX does what<br>the MIR says"}}
    ptx --> antt
    proof --> antt
```

A kernel is a function `fn(context: &C, index: u32) -> T`. The GPU runs it once for each index, as for each pixel of a
picture, and no two threads write to the same memory. So each thread is an ordinary sequential program, which keeps the
proofs within reach.

## A small example

This kernel multiplies two numbers, and its contract says so:

```rust
pub fn double(context: &u32, index: u32) -> u64
    ensures { result ≡ specs.scaled context.now index }
{
    *context as u64 * index as u64
}
```

The multiplication becomes one line of PTX, `mul.lo.u64 %rd11, %rd3, %rd4`. Change it to `add.u64`, and AnTT refuses the
proof, without running the code on any input.
**[The walkthrough](docs/WALKTHROUGH.md)** follows this kernel from its source to its proof, and shows what AnTT says to the
broken one.

## What is proven, and what isn't

For the ray tracer:

| Stage | Status |
|---|---|
| The kernel's MIR meets its contract | **proven**, by Rattle |
| The PTX of its functions does what the MIR says | **proven**, 88 of 88 functions |
| The `.entry` around them, which picks the pixel and stores its color, does so in each thread | **proven** |
| The launch, which starts a thread for each pixel | open |
| It gives the CPU's bytes on a real GPU | tested, on an RTX 4080 SUPER |

45 small kernels have the same kind of proof, and one for their `.entry` too. 49 others and an image filter are
tested without a proof.

The proofs cover every scene and pixel for which the MIR is defined. They use no axioms, and rest on these assumptions:

- PTX instructions do what [`Machine.antt`](refinement/src/Machine.antt) says. It follows NVIDIA's manual.
- The GPU's stack has room for every call.
- The driver starts each thread with the launch's parameters, and with the scene in memory.
- Before some stores, the code checks that a pointer leads to the stack, and traps if not. The proofs assume that each check
  passes.

A NaN may have other bits than the CPU's. No single theorem joins the first two rows yet: both are about the same MIR, and
the reader puts them together. [docs/CLAIMS.md](docs/CLAIMS.md) has every claim with its evidence, and is the one to trust if
another page disagrees. [The roadmap](docs/ROADMAP.md#the-trust-ladder) says what each next step removes from what you have to
trust.

## Try it

**In seconds, with nothing to install.** You need Python 3.13 and no GPU:

```sh
python3 tools/demo.py
```

It runs the PTX of `double` in a simulator, breaks the multiplication, and runs an image filter. With `--pixel` it also
computes a pixel of the ray tracer, in about a minute.

**On your NVIDIA GPU.** You need Linux or WSL2, a C compiler, a Turing card (GTX 16, RTX 20 series) or newer, and a driver for
CUDA 12.5 or newer. No CUDA toolkit:

```sh
scripts/gpu_test.sh
```

It runs every kernel in `golden/`, compares each byte with the CPU's, and writes `out/gpu/report.txt` and the pictures.

**The whole check, proofs included.** On Ubuntu 24.04, x86-64 with AVX2, no GPU. The setup downloads 1.5 GB and takes 4 GB
of disk, and the check takes about half an hour on four cores:

```sh
bash scripts/setup.sh           # Rattle, AnTT, Python 3.13, ptxas, Rattle's source. Asks for sudo once
. ~/rattle-gpu-env/env.sh
scripts/check.sh                # prints GREEN or RED
```

Most of that half hour goes into breaking the proofs on purpose, to see that AnTT refuses them.

## Where things are

| Document | For |
|---|---|
| [docs/WALKTHROUGH.md](docs/WALKTHROUGH.md) | One small kernel, from its source to its proof. Start here |
| [docs/CLAIMS.md](docs/CLAIMS.md) | What has been shown, proven and assumed |
| [docs/DESIGN.md](docs/DESIGN.md) | How it works, and why it is built that way |
| [docs/ROADMAP.md](docs/ROADMAP.md) | The milestones and what comes next |
| [docs/EVIDENCE.md](docs/EVIDENCE.md) | The lab notebook: each experiment, its output and the command that reruns it |

| Path | What |
|---|---|
| [`rattle-ptx/`](rattle-ptx/src) | The compiler from MIR to PTX. `emit.rs` writes the PTX and `proof.rs` the proof |
| [`refinement/`](refinement/README.md) | The theorem behind the proofs, the model of PTX, and the checker, in AnTT |
| [`kernels/`](kernels/README.md) | The ray tracer's kernel, the image filter, and the small kernels that have proofs |
| [`launcher/`](launcher/gpu_run.c) | `gpu_run`, which runs one kernel on the GPU and compares every byte with the CPU's |
| [`scripts/`](scripts) | `setup.sh`, `check.sh` and `gpu_test.sh` from above, and the build steps they share |
| [`tests/`](tests/README.md) | What `check.sh` runs |
| [`tools/`](tools) | The demo, the PTX simulator (`ptxsim.py`), upstream's MIR optimizer as a step before rattle-ptx (`mir_optimize`), and scripts that inspect PTX, machine code and MIR |
| [`golden/`](golden/README.md) | Committed reference output: PTX, the CPU's results, and the list of proved functions |
| [`experiments/`](experiments) | How a proved Rattle program can call the GPU, hand-written PTX, an unproven speed test of `f32`, and `fast`'s proofs for one lane. Not part of the compiler |

## Contributing

A change is done when `scripts/check.sh` prints GREEN and [docs/CLAIMS.md](docs/CLAIMS.md) says exactly what the evidence
shows. [AGENTS.md](AGENTS.md) has the scope and the working rules. It is written for AI agents, which do much of the work
here, and it holds for people too.

## License

Apache License 2.0. See [LICENSE](LICENSE), and [NOTICE](NOTICE) for what comes from Rattle, rattle-wasm and
rattle-builds.
