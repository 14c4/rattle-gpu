# What is trusted

An inventory for M11b: each part that a result of this project rests on, what is proved of it, what is only tested, and what is assumed. [CLAIMS.md](CLAIMS.md) has the claims themselves and stays the record that counts. This page doesn't
change a level or close a milestone. An agent of this project wrote it, so it isn't an outside audit.

"The launch's theorem" is P15 of CLAIMS.md, for the `f64` renderer. The two `f32` renderers have less, see [Level 2](#the-ladders-level-2).

## From source to picture

| Part | Proved | Tested | Assumed |
|---|---|---|---|
| **What the contract asks for** (`pixel_kernel`'s `ensures`, `gpu/specs/`) | That the kernel's MIR keeps it, for every scene and pixel | – | That it says what a reader takes it to say. Upstream's spec of a picture is part of this |
| **Rattle's front end**, from source to MIR and from a clause to its statement | Nothing. Upstream says that it is best effort, and lists programs that it compiles wrongly | Upstream's tests | For P13 to P15, only the meaning of the contract: these theorems are about the MIR as it came out, right or wrong |
| **Rattle's verdict** (C10, C35, C37, C45, P4) | – | Wrong kernels get none (`tests/proved`) | The compiler's executable, which has no theorem, and AnTT inside it. P13 to P15 don't rest on its yes: `antt-core` checks the proofs again |
| **The file of MIR** | How AnTT decodes the bytes is upstream's own definition of the format | The PTX from `rattle mir` and from the verdict is the same | That the file is the verdict's. P13 to P15 have the linked program itself, so there it is checked |
| **MIR's semantics,** and upstream's x86-64 layout | – | Upstream's | All of it |
| **The optimizer,** for both `f32` renderers | Upstream's theorem about its source. For `walk`, and some functions of the renderers, that these outputs are derived (P17, P18) | The PTX gives the CPU's bytes on one GPU | That the unproved build which wrote the MIR did what its source says |
| **rattle-ptx** | Each kernel's PTX does what its MIR says (C20, C24, C34, C36, C38, C47), so nothing is trusted for those. That a proof is about the kernel of its name is checked beside it, by the kernel's id in the MIR (E190) | `tests/kernels`, `tests/upstream` | For every other kernel, all of it (C12) |
| **PTX's semantics** (`refinement/src/Machine.antt`, `Syntax`, `Text`, `Abi`) | – | 400 random programs against the simulator, and 314 of them on one GPU with one driver | That ptxas or the driver and the GPU do this, for every input. **One program is known for which that driver doesn't** (T7), so a kernel still has to be run |
| **The stack:** room for each call, frames apart, each `isspacep.local` says yes (C30, C33) | – | A few kernels on one GPU | The rest. Where it fails, the theorems say nothing |
| **A launch** (`launch/thread/Model.antt`, `IsALaunch`) | That no thread touches what another writes, in every order of the model | – | That the driver starts the threads so, and that PTX's weaker memory gives what the model gives when no thread interferes |
| **Several launches** (`launch/chain/Chain.antt`) | That each finds what the ones before it left, for any kernels (P19) | – | That the program's own memory stays as it was between two launches and the next one sees it, that a launch starts only when the one before it has ended, and that no stack lies on that memory. `launcher/sum_launch.c` has to see to it |
| **The launcher** (`launcher/pixel_launch.c`) | – | A fake driver, each field of a scene, and a GPU for two pictures | That it gives 0 only when `MayGiveZero` holds, for every scene. It is 322 lines of C |
| **The launcher of the sum** (`launcher/sum_launch.c`) | – | A fake driver, for 80 slices, 24 failures, 5 things that the driver may give and the proof doesn't cover, and 19 changed versions of it, and a GPU for 81 slices | That it gives 0 only when `launch/sums/Promises.antt` holds. It is 281 lines of C, 77 of them `pixel_launch.c`'s |
| **The file that is loaded** | That the file in the proof is proved text throughout (C34) | Its SHA-256 is compared in the launcher and by `gpu/ptx_hash.py` | SHA-256, and that nobody changes the memory in between |
| **CUDA's host API, ptxas or the driver's compiler, the GPU** | – | 107 tests on an RTX 4080 SUPER with driver 621.47 | All of it. ptxas 12.9 doesn't stand for the driver: T7 is wrong in one and right in the other |
| **That a launch ends** | Nothing | It has | Not assumed either. The theorem is about launches that have ended |

## The logic

| Part | What is known | Assumed |
|---|---|---|
| **AnTT's main kernel,** which `antt check` uses | New, and by upstream's word no person has read it line by line. Upstream lists eight open ways to a false statement, by stale files, or by how an axiom's text is read | That it is right |
| **`antt-core`** for P13 to P15 | It reads no cache of the elaborator's and has none of its code. `link.sh` runs it with the main kernel, and `proved_kernel.sh` with the one whose rules its authors have proved sound. Both accept the same theorems (R3) | For a wrong yes, that both kernels have a fault, or what they share has: `antt-core`'s reader and `num-bigint`. That the sound kernel's code does what its proof is about. That proof isn't published |
| **The elaborator** | Its terms are checked by the kernel | That a trusted statement means what its text says |
| **Native numbers, characters and strings** | – | For `antt check`, that the native code computes what the definitions say. The proved kernel checks its laws itself, so P13 to P15 don't rest on that alone |
| **Excluded middle** (`Prim.Axiom.lem`) | P14 and all below it use no axiom. P4, and P15 because its statement has `Holds`, use this one | That it is consistent with AnTT's logic. Its authors expect so and haven't proved it |
| **The launch's contract** as Rattle's axiom (P4) | P15 proves what it ensures. | That the call is safe, gives valid values and doesn't end the process. A verdict can't see into C |

## What builds and checks

| Part | Pinned by | What stays |
|---|---|---|
| **The Rattle compiler** | SHA-256 in `scripts/setup.sh` | That the file is what upstream's source gives. Others report the same number from builds of their own (E63), and nobody here has built it from source yet. Even then, that upstream's source compiles itself says nothing about whether it is right |
| **The library's proof results** (`checked.tar.gz`) | SHA-256 | That the library's proofs were checked. `scripts/weekly.sh link` checks them again from source (R2), with the compiler above, but nobody here has made this archive again |
| **AnTT** | Built from upstream's commit, crates by `Cargo.lock` | The Rust of 2026-08-15 that rustup gets. rustup takes its checksums from the same server |
| **Bazel, and what upstream's rules fetch** | SHA-256, and a commit of Bazel's registry | Bazel itself, a prebuilt program |
| **ptxas and nvdisasm** | The version, and SHA-256 of the wheel and of the program, in `scripts/setup.sh` | Closed programs. No proof rests on them, and `scripts/check.sh` does |
| **uv and Python 3.13** | uv by SHA-256, and Python by its version, 3.13.18, whose SHA-256 uv knows. At `11e717f`, where E171 ran, it was the newest that uv knew | The simulator, and the scripts that hand files to AnTT |
| **Ubuntu's packages** | No | A C compiler and the usual tools |
| **`tests/refinement/run.py`, `tests/refinement/whose.py`, `gpu/launch.py`, `link.sh`, `closure.py`** | This repository | That they give AnTT the files they say, and that `whose.py` asks AnTT for the right kernel's id. `trim.py` and `join.py` aren't trusted for a proof, but what `Final.launch_pixels` states has to be read in what they write |

## Made again, or taken as recorded

| | Made again each time | Taken as it is |
|---|---|---|
| `scripts/check.sh` | the PTX, the verdicts of the kernels, the proofs from MIR to PTX, the simulator's results, the small kernels' CPU results | the two `accepted.txt` (hashes of what `antt-core` accepted), the library's proofs, the CPU's pixels in `golden/stairs_*.dump`, `tests/trig/cpu.txt` |
| `scripts/weekly.sh link` | the library's proofs and the launch's theorem, by each of AnTT's kernels | the compiler |
| `scripts/weekly.sh sums` | the same for the sum's theorems | the compiler |
| `tests/scene_dump/check.py` | the CPU's pixels and `cpu.txt` | the compiler |
| By hand, on a GPU | – | `report.txt` as quoted in EVIDENCE.md. No CI has a GPU |

A green CI is the first row on GitHub's machines. It isn't a reproduction of the launch's theorem, and it can't be of what a GPU gave.

## The ladder's Level 2

[The ladder](ROADMAP.md#the-trust-ladder) says of Level 2: proven, "the PTX refines the kernel's MIR, checked per kernel in AnTT against a formal semantics of single-thread PTX"; trusted, "that PTX semantics (validated on hardware by differential testing), ptxas, the driver, the GPU".

### The `f64` renderer

What the row wants proven is proven (C24, C34), and so is what Level 1 adds (P14, P15). **What the row lists as trusted is less than what is trusted:**

| Also trusted | Why it isn't in the row |
|---|---|
| The launcher | Level 0 lists "the CUDA host API", and Level 1 keeps it. Level 2 leaves it out, and nothing has been proved that would remove it |
| The model of a launch, and when the launcher may give 0 | The row says "single-thread PTX". P14 needs what happens between threads |
| Excluded middle | Of P15's statement, not of the PTX |
| Enough stack, and what C30 to C33 assume of it | They are part of the PTX semantics in `Machine.antt`, if one reads it so. Whether there is room isn't |
| AnTT, Rattle's meaning of a contract, MIR's semantics | No level names them, so this is no difference between levels. It is still trust |

**"Validated on hardware" has one GPU, one driver and a known exception** (T7).

### The two `f32` renderers

They don't meet what the row wants proven, by the plain reading of "the kernel's MIR":

- Their PTX refines the MIR **after** upstream's optimizer (C36, C38). The verdict is about the MIR before it (C35, C37). Between the two, no proof covers either renderer (P18). That is M10.
- **Nothing is proved of a launch of either,** and there is no host program with a contract for one. So they don't have what Level 1 adds.
- The optimizer is trusted, and no level's row names it. Each run of the checks compares 3 pixels of each kernel, in the simulator, with the CPU's (C48). That is a test.

### Where the ladder is unclear

For the project's owner to decide. Nothing here chooses for them:

1. Whether "Trusted" is meant to be the whole list. If so, AnTT, Rattle's front end and MIR's semantics belong in every row.
2. Whether "the driver" stands for the launcher and CUDA's host API too.
3. Whether a level is about a kernel's function, its file, or a launch. M8 is done by the first two, and Level 1's launch lemma is about the third.
4. Which MIR counts for an optimized kernel.
5. Which kernel of AnTT has to accept a proof, and on which axioms. The proved kernel's theorem reaches P14 and not P15.

So the `f64` renderer stays at Level 1, as [ROADMAP.md](ROADMAP.md) says, until the owner has settled 1 to 3 and M11b is done.

## What would shrink this

| Step | Removes | Needs |
|---|---|---|
| A bootstrap by someone else | The word of this project for the compiler | A machine and hours. No code |
| Proved checkers for the optimizer's last three relations | The optimizer, for both `f32` renderers | M10 |
| A launch's proof for a `World` | The second gap of the `f32` renderers | M10b |
| A launcher in Rattle | Most of the C, but not CUDA's functions | A contract for each function of CUDA that it calls |
| The random programs on more GPUs and drivers | Nothing. It makes the assumption about PTX better tested | Hardware |
| A GPU with published machine code | ptxas and the driver's compiler | M16 |
