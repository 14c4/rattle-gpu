# Design

How rattle-gpu works and why. Upstream paths refer to [anthropics/rattle](https://github.com/anthropics/rattle)
at commit `3237c1496`, under its `rattle/` folder unless they say otherwise.

## 1. Why this is feasible: facts from upstream

1. **MIR's semantics take the target as a parameter.** `logic/semantics/language/src/Target.antt` defines a
   `Target` record: pointer size and alignment, endianness, atomics, page size, and `has_system_calls`,
   `has_mapping`, `has_threads`, `has_thread_locals` ("A kernel may have none of these, and still has
   atomics"). The type checker refuses operations a target lacks. Only `x86_64` is defined.
2. **Proofs hold for every target.** Each contract and goal takes a `ThisTarget` instance
   (`compiler/proving/statements/README.md`, "A `usize`'s width"). A crate pins x86 only with
   `#![targets("x86_64-linux")]` or a 64-bit-only constant or atomic. No ray tracer crate pins it.
3. **The ray tracer already contains a kernel.** `examples/ray_tracer/plain/src/picture.rt`:
   ```rust
   pub(crate) fn pixel(self, at: u32) -> Color
       requires { at < self.scene.now.width * self.scene.now.height }
       ensures  { result ∈ spec.pixel ε self.scene.now lines.throws at }
   ```
   It allocates nothing, spawns nothing and makes no system call. `render` loops over `at`.
4. **Backends can live outside the compiler.** rattle-wasm (`mikamika06/rattle-wasm`, gone from GitHub since) reads the
   MIR that `rattle mir` writes, using the compiler's own `mir` and `layout` crates. rattle-ptx follows it.
5. **Rattle programs can call the CUDA driver.** `compiler/backend/abi/ffi/README.md`: the foreign image may be
   dynamically linked, so `libcuda.so` works; an import's contract becomes a printed axiom.
6. **Upstream's backend theorem is per function and per thread** (`compiler/backend/refinement/function/README.md`),
   the same shape as one GPU thread running one kernel call.

## 2. The central decision: map kernels

A **map kernel** is a Rattle function `fn(context: &C, index: u32) -> T`. A launch computes
`out[i] = kernel(context, i)` for every `i < n`.

- The kernel makes no writes through `context`, and uses no atomics, threads, system calls (beyond a panic's
  report), memory mapping or heap allocation.
- No two threads touch the same memory. Each thread needs only sequential semantics, so a launch means the same
  as a CPU loop over `i`, and the kernel's existing MIR proof applies unchanged.
- rattle-ptx refuses an index that isn't a `u32`, a context that isn't a pointer, atomics, and statics that can be
  written. It can't tell a `char` index from a `u32`, or `&mut C` from `&C`, because MIR has one type for both.
- A write through `context`, as to a `Cell` in it or by `unsafe` code, traps (section 4.4), so the launch fails. It
  isn't refused at compile time, since MIR doesn't say which pointers lead to the context.
- The memory model matters only at the launch boundary: host writes happen before the launch, and host reads
  after synchronization.
- This covers ray tracing, image filters, per-element math, fractals, and step functions of simulations.

Reductions, shared memory, barriers and atomics come later ([ROADMAP.md](ROADMAP.md), "Beyond map kernels").

## 3. Architecture

```mermaid
flowchart TD
    crate["Kernel crate and<br>Rattle's library (.rt)"] -->|rattle mir| rtm["MIR of each crate (.rtm)"]
    program["Whole program with<br>the kernel, proved"] -->|rattle verdict --mir| verdict["MIR that the<br>verdict covers"]
    rtm --> compiler["rattle-ptx"]
    verdict --> compiler
    compiler --> ptx["kernel.ptx"]
    ptx --> jit["Driver's JIT (ptxas)"]
    host["Host program"] -->|"libcuda: cuModuleLoadData,<br>cuLaunchKernel"| jit
    jit --> gpu["GPU"]
```

rattle-ptx takes MIR from either of two places:

- `rattle mir`, for each crate. No proof is needed, so this is for development and for kernels without contracts.
- `rattle verdict --mir`, for a whole program (`--verdict FILE`). All of its MIR is proved. `scripts/prove.py` runs the
  steps that lead there, and rattle-ptx refuses the first kind of file in place of this one. It can't tell who wrote
  the file, so the claim rests on the steps having run.

`tests/proved` checks that both give the same PTX for the pixel kernel.

Until a Rattle host crate exists, `launcher/gpu_run.c` plays the host: it loads a scene dump
(`tests/scene_dump`), launches the kernel once per pixel, and compares every byte with the CPU's.

## 4. rattle-ptx

`rattle-ptx/src/main.rs` reads `.rtm` files; `emit.rs` does nearly everything else; `parts.rs` keeps small structs in registers; `program.rs` (from rattle-wasm)
stores functions and declarations. It is written in Rattle's Rust dialect and built by Rattle's compiler against
the compiler crates `base`, `limits`, `encoding`, `mir`, `layout` and `file_header`
(`scripts/build_rattle_ptx.sh`).

### 4.1 Compilation

- **Monomorphization.** Starting from the kernel, every call `Function(id, args)` with fully known generic
  arguments becomes one PTX `.func` instance. So does a trait's method, once upstream's `Types::method` has found
  the impl's function. A table-driven (`dyn`) argument or call, or an indirect call, is refused.
- **Entry.** `rattle-ptx --kernel PATH --entry NAME` writes `.visible .entry NAME(p0, p1, p2)`: the context, the array for
  the results and `n`. It computes `i = ctaid.x * ntid.x + tid.x`, returns if `i >= n`, calls the kernel and stores the
  result's bytes at `p1 + i * size`. It is the same for every kernel but for the names, the size and how the result is moved,
  and it uses the instructions of the functions, written in the same way, plus the reads of `%ctaid.x` and `%ntid.x`. So the
  model of `refinement/` needs little more for it. Its store is the only one that leaves the stack, and has no check.
- **Target.** The PTX says `.target sm_75`, the oldest architecture with HMM (section 5). A driver compiles PTX
  for its own GPU if that is the target or newer, and refuses it otherwise.
- **Refusals** become `trap;` in the PTX plus a line `unsupported: FUNCTION: REASON`. rattle-ptx then exits 1,
  but still writes the file so ptxas can check the rest.

### 4.2 Values

| MIR | PTX |
|---|---|
| `bool`, 8/16/32-bit integers | one `.b32` register, **canonical**: zero-extended if unsigned, sign-extended if signed, `bool` is 0 or 1. `normalize()` restores canonical form after wrapping operations |
| 64-bit integers, `usize`, `isize`, pointers | one `.b64` register |
| `f32`, `f64` (also `MaybeNan`) | one `.f32` / `.f64` register |
| structs of up to 8 scalars and 64 bytes, `u128`/`i128` | one register for each scalar, as above, and no slot in the frame. A `u128` is two `.b64` registers |
| enums, arrays, larger structs | a slot in the function's `.local .b8 __frame[N]`, reached through `%rd0`, a generic pointer to the frame |
| zero-sized types | nothing. Their address, when taken, is one in the frame, so it isn't null. An assignment to one is dropped only if `assign()` lists it as having no effect |

**Structs in registers** (`parts.rs`). A MIR local has no address, so nothing else can tell where it is. What moves is its
scalars, and padding is dropped: in upstream's semantics it is uninitialized (`logic/semantics/language/src/Layout/Shapes.antt`).
A `MaybeUninit` may hold any bytes, so one whose contents have padding stays in the frame. The type alone decides, so a
caller and its callee agree on the pieces in which a struct crosses a call. A struct whose address is taken is in a
`WithStorage` slot, which is always in the frame. A local in registers has no offset in the frame, and code that asks for one is
refused, so a case that `emit.rs` forgot shows up as a refusal and not as wrong PTX.

A statement may take more of the frame for itself, as for a constant struct or an unaligned load. The next
statement uses the same bytes again.

Every load and store is a generic `ld`/`st`, so one code path serves the frame, GPU memory and, under HMM, host
memory. Struct fields, enum tags (niches included) and element strides come from upstream's `layout` crate,
with the same target parameters as x86-64, so host and GPU agree on every byte.

### 4.3 Calls and the PTX ABI

Every argument and the result travel through `.param` variables, and an aggregate travels as one
`.param .align A .b8 name[size]` array. Two rules come from ptxas ([EVIDENCE.md](EVIDENCE.md), E2):

1. **One result per function.** Several result registers turn the ABI off, and without the ABI ptxas refuses
   recursion (`radiance` recurses).
2. **No 8-bit, 16-bit or predicate values across a call.** Small integers and `bool` cross as `.b32`.

### 4.4 Operations

- **Floats:** only IEEE `.rn` forms (`add`, `sub`, `mul`, `div`, `fma`, `sqrt`). An instruction with an explicit
  rounding mode is never fused, so results are bit-identical to the CPU (E3).
  `neg` and `abs` change the sign bit with `xor` and `and` on the float's bits: MIR fixes what they do to a NaN of
  type `float`, and PTX's own `neg` and `abs` may give any NaN.
  `cvt.rmi`, `.rpi`, `.rzi` and `.rni` round to whole numbers. Ties away from zero have no such form, so `round`
  steps from the truncated number if the fraction is a half or more. `min` and `max` are comparisons, because PTX's
  own put -0 below +0 and MIR's don't.
- **Comparisons:** `setp` then `selp` into a 0/1 register. Float `!=` is `neu`, because NaN compares unequal.
- **Casts:** float to integer uses `cvt.rzi` (MIR's casts take whole numbers that fit), and the saturating cast
  uses `cvt.rzi.sat`, then picks 0 for a NaN itself, because what `cvt` gives depends on the types. Integer to
  float uses `cvt.rn`. Integer to integer widens by signedness, narrows with `cvt`, then normalizes.
- **Modes:** each operator matches the modes that its MIR allows by name, and refuses any other. Don't write
  `_` for a mode: that is how the wrapping shifts went wrong (E9).
- **Unaligned places** are read and written a byte at a time, because a PTX load or store has to be aligned to its
  size.
- **Overflow:** a type below 64 bits computes the exact result in a wider one and compares. 64 bits use the signs, or
  a product's high half, and 128 bits the carry. Saturating arithmetic picks the end of the range by the operands'
  signs.
- **Bits:** rotations are two shifts. Trailing zeros are the ones of `~a & (a - 1)`. An integer `abs` is
  `(a ^ s) - s`, because the PTX ISA doesn't say what its own gives for the least integer.
- **Panics** become `trap;`, which ends the whole launch: no message, and no results for any index. If every way
  through a body ends in a panic (`always_fails()`), the trap takes the place of the whole body, since nobody can see
  what it would compute first. That drops the code that formats the message, which needs a heap and locks. One
  difference is allowed: a body that would loop forever before it panics traps instead.
- **Stores:** a thread may write only its own stack. `frame_pointers()` finds the pointers that always lead to the
  function's own frame. A store through any other checks its address with `isspacep.local`, and traps if that isn't
  on the stack. The ray tracer has two such checks. This relies on pointer arithmetic staying inside its object, as
  proven and safe code does.
- **Shifts:** PTX clamps an amount at or above the width, and MIR's `wrapping` shifts take it modulo the width, so
  those mask the amount first. `strict` amounts are always below the width.
- **128-bit integers:** add, sub and mul inline on pairs of `u64`, using `add.cc/addc` and `mul.lo/hi`.
  Shifts rely on PTX clamping amounts of 64 or more (the signed right shift picks a result with `selp`).
- **Control flow:** `Block` gets an end label, and `Loop` a top label with a branch back. `Exit(k)` branches to
  the k-th enclosing Block's end or Loop's top. `Cond` becomes `setp` and `@!p bra`, and `Switch` a chain of
  compares.
- **Loops with calls:** ptxas may keep a value that it takes to be the same in all 32 threads of a warp in one register for all of
  them. A loop's counter there goes wrong if threads come back from a call at different times (E27). So in a loop with a call,
  `keep_per_thread()` adds a zero to each integer that the loop assigns, made from the thread's number in a way that ptxas doesn't see
  through. `tools/uniform.py` checks the machine code.
- **Bulk copies, fills and comparisons** (`bulk.rs`) are loops over bytes, whatever the alignment. A copy that may overlap starts from
  the last byte if the target comes after the source. A copy or a fill of at least one byte checks its target as a store does. With no
  bytes, nothing is checked. The count of bytes left gets the zero of `keep_per_thread()` in every such loop, in a loop with a call or not.
- **Statics:** initialized `.global .b8` arrays, and only those that no thread can write;
  `StaticPointer` is `mov` plus `cvta.global`. A static with pointers to others is a `.u8` array, with each byte of a pointer as
  `0xFF00(generic(name)+offset)`, whose mask says which byte of the generic address it is. PTX wants a name declared before that, so the statics
  that it leads to come first, and one that leads back to itself is refused.
- **`Abort` and `Unreachable`** become `trap;`. MIR defines an abort, and the launch then fails on the host.

### 4.5 Adding an MIR construct

1. Find where it lands in `emit.rs` (statements in `statement()`, values in `assign()`, operators in
   `unary()`/`binary()`, conversions in `cast()`). Its refusal message names the case.
2. Read its meaning in upstream's semantics (`logic/semantics/denotation/`) or interpreter
   (`compiler/interpreter`), and the PTX instruction's in the PTX ISA.
3. Implement it. Add the instruction to `tools/ptxsim.py` if it's new, straight from the PTX ISA's definition.
4. Add a test that executes it: a kernel in `tests/kernels/main.rs`, whose head says how. What rattle-ptx has to
   refuse goes in `refused.rs`.
5. `scripts/check.sh` is green.

## 5. Memory between host and GPU

- **HMM** (native Linux, NVIDIA open kernel modules, Turing or newer): the GPU dereferences ordinary host
  pointers, so the kernel takes the host's `&Scene` as is.
- **Managed memory** (`cuMemAllocManaged`): the fallback without HMM. `gpu_run` copies the dumped regions into
  managed memory and rewrites the aligned words of the scene that pointed into them.
- **Explicit device copies:** later, for speed.

## 6. The host side and the theorem

A Rattle host crate declares the launch as an `extern "C"` import whose contract states the kernel's
postcondition for every index:

> after `launch_pixel(.., out)`, every `out[at]` satisfies `pixel`'s `ensures` for that `at`.

The verdict prints that contract as an axiom, and `render_gpu`'s `ensures` (`result ∈ picture ε lines scene.now`)
is proven from it, as `plain::render` is proven from its loop. The resulting claim: the pixels are a picture the
spec allows, and the spec converges to the rendering equation. It holds given the kernel's MIR proof and one
axiom that reads "rattle-ptx, ptxas, the driver and the GPU ran `pixel`'s MIR correctly". The mechanism works
in a proved build (`experiments/axioms.sh`, EVIDENCE.md E4). The real version is `gpu/` (E70).

The import can't take `&Scene`: a verdict refuses a header that reaches a type with no `repr`, or one that owns a
`Vec`. So `gpu/src/lib.rt` passes `repr(C)` copies of its parts, and `scene_of` in `gpu/specs/Given.antt` says which scene
they stand for. `launcher/pixel_launch.c` rebuilds the `Scene` from them in managed memory, and that is the kernel's context.

An import's contract has to be a `Type 0`, and a pixel's spec is a `Type 1`, so the contract states an equivalent claim
that excluded middle gives (`Holds`). That is the verdict's second axiom (CLAIMS.md, P4).

What the contract says of each result isn't written by hand. `rattle-ptx --launch` writes `gpu/specs/Launch.antt`, which names the kernel's own `ensures` as Rattle's
`contracts` step has it. MIR has no contracts, so there is nothing that rattle-ptx could copy, and a name can't go stale. AnTT proves that the launch keeps this
(CLAIMS.md, P15).

## 7. Testing strategy

| Layer | Oracle | Where |
|---|---|---|
| PTX is well-formed for sm_75 and sm_89 | ptxas | `scripts/make_kernel.sh` |
| PTX computes what the MIR does, under PTX's semantics as modeled | CPU results, byte for byte, through `tools/ptxsim.py` | `scripts/check.sh` |
| Each part of rattle-ptx, one small kernel at a time | the CPU and Rattle's interpreter, through the simulator | `tests/kernels`, in `scripts/check.sh` |
| The launcher reads, runs and compares correctly | a fake driver | `tests/launcher`, in `scripts/check.sh` |
| The model is right | the GPU, through `launcher/gpu_run` | `scripts/gpu_test.sh`, by hand on an NVIDIA GPU |
| ptxas shares no loop counter between threads | its machine code, through `tools/uniform.py` | `scripts/check.sh` |
| Every generated function runs in some test | `tools/coverage.py` | by hand |
| The compiled MIR is the proved MIR | a verdict, and the PTX of both kinds of MIR | `tests/proved`, in `scripts/check.sh` |
| The PTX of the small kernels in `kernels/` and of all 88 functions of the pixel kernel does what its MIR says, for every input for which the MIR is defined | proofs in AnTT that rattle-ptx writes, under a PTX semantics that is assumed | `tests/refinement/run.py`, in `scripts/check.sh` |
| The proof's PTX semantics is the simulator's | random functions that call each other, step by step, in AnTT and in `tools/ptxsim.py` | `tests/refinement/model.py`, in `scripts/check.sh` |
| Unchanged output | `golden/pixel.ptx` | `scripts/check.sh` |

Results have to be equal byte for byte, except that any NaN equals any other: MIR lets arithmetic give any NaN,
and x86's differs from NVIDIA's. Each dump names its results' scalars so that both checkers can tell.

The simulator runs one thread at a time, so it can't see a fault between threads.

The simulator and rattle-ptx share an author, so a misreading of the PTX ISA can sit in both. The GPU run is
the arbiter.

## 8. The proofs that rattle-ptx writes

`refinement/` proves upstream's `Implements` for each `.func`, and joins those that call each other. Its
[README](../refinement/README.md) says what that means and what is trusted. These are the choices behind it.

### 8.1 The approach

- **PTX is a `Processor`.** `Implements` takes the processor as a parameter, so PTX goes where upstream puts x86. A
  function's registers, parameters and result belong to its call, and `ret` gives the caller its own back.
- **A function is proved without its callees.** At a call, the proof shows that the callee starts as its own proof expects, and takes its
  return from there. Upstream's `functions_compose` joins the functions. So callees need no order, a recursion needs nothing more, and a function's
  check needs only the types of its callees' parameters.
- **The files are tied by AnTT.** It prints the instructions and compares them with the `.ptx` file's text, and decodes
  the MIR's bytes with upstream's own reference. So no tool that translates either file has to be trusted.
- **A checker that is proved once, and no proof script for each function.** A script would have to follow each change
  in how rattle-ptx picks instructions, and tactics can fail or be slow on a function that nobody has seen. The checker is a
  computation: it takes well under a second, and a yes is a proof.
- **The checker compares expressions, not instructions.** It works out what each register holds, so moves,
  temporaries and where constants are loaded don't matter. rattle-ptx gives it only the registers of each local.
- **A local's value is known only through its register.** The proof never says which number a register holds, only that
  register and local agree. So no number of a function shows up in a proof, and one theorem serves all of them.
- **What MIR leaves undefined is free.** If a local has no value, or one of the wrong type, or a sum overflows, MIR
  faults and nothing is left to prove. So the checker doesn't look for overflow.
- **What PTX leaves undefined can't be run.** A misaligned load, a division by zero, a register that isn't declared and a
  `trap` have no meaning in the model, so the proof has to rule them out.

### 8.2 Calls

- **Memory may change at every call.** What a caller knows afterwards is what upstream's `MayBecome` says: its own blocks and those of its callers are as they were, and where its pointers lead there may be other numbers.
- **A `.param` variable holds numbers at offsets, not bytes.** A load has to find a number of its own width that was stored at that offset, and that nothing
  has overlapped since. Any other load would give something on a GPU, but here it can't be run. rattle-ptx writes no such load, and the proofs
  need no arithmetic on bytes.
- **A new call's registers hold anything.** The model takes them from a window that nothing is known of, so no proof can rest on what a
  register held before.

### 8.3 Control flow

- **What follows a join is checked once, and proved once.** The checker says where in the code each arm of an `if` goes on. The two have to agree, and the rest is
  looked at from there. That works because it knows nothing from one statement to the next but that each local's registers hold its value, which is the same on every path. If it carried
  more, such as what an arm had computed, it would have to follow each path by itself, and its time would double with each `if`. A trial of that took 7 s for 20 of them, and past AnTT's limit for 24.
- **What is left to do is data.** After a body come the rests of the bodies around it. The proof keeps them as a list, with the checker's answer for each (`Onward` in `Sound.antt`). A function that was called may run for
  long in between, and the proof takes the list up again when it returns.
- **Every path has to return.** MIR is undefined where a body runs off its end, so the theorem would hold and say nothing. The checker refuses that.
- **A loop's body is checked once.** What a proof usually has to find for a loop, its invariant, is here always the same: the locals have their registers, and the frame is as it was. So a proof stops at the loop's head and starts again from there, with what comes after the round as data, as it does at a call.
- **The zero in a loop with a call is proved, not trusted.** The model takes any number for `%tid.x`, which stays the same for as long as the thread runs, as the PTX ISA says. The proof shows that the lowest bit of n * n + n is 0, keeps the two registers that hold it like two locals that MIR doesn't have, and goes past each addition of one.
- **`unreachable` needs a `trap`.** MIR is undefined there, so any code would be right, and the theorem empty. rattle-ptx writes a `trap`, and the checker asks for it. So a mistake in the MIR's meaning can't hide behind one.

### 8.4 Integers

- **Registers have the types of MIR's scalars.** A small integer in a 32-bit register is its value modulo 2³², so the sign matters, and
  the width alone doesn't say which numbers may be there. The checker compares each register's type with its local's.
- **One rule for all integers.** The PTX model computes in whole numbers and takes the result modulo the width, by upstream's definitions of two's
  complement. So a new width or sign needs no new lemma. A wrapping sum of a small integer is two instructions, and the checker knows them as one.
- **A `u128` is two `u64`s.** The ABI, the checker and the proof take its low and its high half as two scalars, each with its own register and its own place in a
  `.param` variable. So every lemma about a `u64` serves for them. Arithmetic on both halves at once has its own lemmas (`Wide.antt`), and each says the same: if the registers hold the halves of the operands, they hold those of
  MIR's result afterwards. An `i128` is the same with an `i64` as its high half, and only inside a function, since the ABI here has none.
- **`add.cc` and `addc` are one instruction.** The carry is in no register. PTX has it in a condition code that nothing else reads and that a call may lose. A model with that would need it in each call's state, and a return would have to lose
  it. rattle-ptx always writes the `addc.u64` on the next line, so the model has the two lines as one step that writes two registers, and prints them as those two lines. Nothing can stand between them in a proved function. A sum that also asks for its last
  carry (`addc.cc`), as an overflow check does, isn't in the model, and has no proof.
- **A shift of 128 bits is checked as rattle-ptx writes it,** without a branch: with amounts of `n`, `64 - n` and `n - 64`, one of which wraps to a large number. That works because a shift by more than the width counts as one by the width, which the
  PTX ISA says and the model has. The lemma holds for every amount below 128, so an amount needn't be a constant. MIR leaves larger ones undefined.
- **`|` on `bool` is `or.b32` of two registers.** Each holds 0 or 1, as the ABI and every comparison leave it, so there are four cases, and the proof looks at each. `&` and `^` would go the same way. No
  function of the pixel kernel has them on `bool`, so the checker still refuses those.

### 8.5 Floats

- **A NaN may be any NaN.** PTX doesn't say which one an operation gives, so the model leaves it open, as it does a new call's registers.
  Assuming one fixed NaN would be another claim about hardware, for nothing.
- **Both sides use upstream's IEEE 754.** So no proof is about rounding. The price is that a mistake there can't be found by a proof, only by the
  tests against Python's floats and a GPU.
- **A float's result may only be moved in its own statement.** Two runs of one operation may give two NaNs, so an expression no longer
  says what a register holds. Each statement starts afresh from the registers, and there every bit is known again.

### 8.6 Types and structs

- **Types are computed, not described.** The checker runs upstream's own layout functions on the types that the file
  declares. One lemma says that whatever they give there, they give in every program that has those declarations. So
  generic and nested structs need no proof of their own.
- **A struct in registers is a tree of expressions,** one for each scalar, so a struct in a struct needs nothing new. A part with no register,
  such as a field with no size, is `unknown`, and then nothing is claimed of it.

### 8.7 Tables and addresses

- **A table is a name and a static.** The PTX names a `.global` where MIR names a static, so the theorem needs to know that the two are
  at one address. It assumes that, for each table that the functions read (`has_tables` in `Statement.antt`). Upstream already
  has a place for a static's address, and its agreement between the two memories says what is there. So a load from a table is proved
  as any other load is, and needs nothing new.
- **AnTT works out a table's bytes itself.** It decodes MIR's constant and lays it out by upstream's own definitions, for a program and a linker that it doesn't
  know, and compares the `.global`'s whole text with that. So the check has no second definition of a layout that could be wrong.
- **A name is counted by words, not by declarations.** ptxas takes a second `.global` of one name inside a function, in a list or after `.extern`. The theorem counts each time that the name
  stands between a `.global` and the next semicolon, which finds all of these without a parser of PTX.
- **Two kinds of addresses.** `mov.u64` gives a variable's address in the `.global` space, and `cvta.global.u64` makes the generic one that `ld`
  takes. On a GPU the two may be the same number. The model says nothing of that, and only has a name for each.
- **An element's address is computed modulo 2⁶⁴.** MIR's addresses have no end, and a pointer can't hold one that is too large. So MIR is undefined
  there, or both have the same address.

### 8.8 Frames and stores

- **A frame overlaps no other, and that is all that is said.** Upstream's x86 has a callee's frame below its caller's. ptxas puts most of them above (E44). So upstream's proofs about frames are copied and changed (`Room.antt`), and a callee may write to all of the stack but the frames of the calls under way. In
  return, a call that finds no room can't be run in the model, and that every call finds some is assumed.
- **The frame's address is a local that MIR doesn't have.** rattle-ptx keeps it in one register for the whole function. The checker gives that register to a local after MIR's last one, so the rule that a statement disturbs no other local covers it.
- **A block's place is found, not given.** The checker reads the offset from the first `add.u64` to the frame's address, and then looks whether the block is aligned, fits, and overlaps no block that is open. So rattle-ptx may use a place again, and the proof doesn't have to say where anything is.
- **MIR stores first, and then the code.** MIR's store is one step, and the code's are several. In between, the two memories differ, but nothing looks. The proof takes the code's stores together, and then the memories agree again.
- **A store writes only registers that were ready when the statement began.** So nothing has to be known of the order of loads, computing and stores. rattle-ptx puts a constant into a register within the statement, so a store of a constant is refused. No function that has a proof has one.
- **A load of a whole struct needs its target.** Any other assignment is checked by what MIR says alone. Here the registers of the local say which numbers there are and where each goes, so the checker works from those, and compares each with the struct's layout.
- **A failed check for the stack ends the theorem.** The code traps there, and MIR goes on, so no proof can have both. The other way would be to prove that each such pointer leads to the stack, which MIR's memory doesn't say. The checker takes the check only right before the store that it guards, so no other `trap` can hide behind this.

### 8.9 Enums and arrays

- **An enum in the frame is known by its bytes.** A struct in registers has an expression for each number. An enum has no fixed ones, so a proof keeps that the bytes at its place are some that MIR would store for the value. So it doesn't need to know which variant there is, and a copy is right whatever is in it.
- **An enum crosses a call as bytes, a struct as numbers.** That is what rattle-ptx does, so `Abi.antt` says it. Which of the two a type does depends on its layout alone, and the checker works it out by upstream's definitions.
- **A copy loads and stores by turns.** The rule for stores wants every number ready beforehand, and an enum can have more than there are registers for. So copies have a rule of their own: one load, one store, and nothing in between that a local has. The proof shows that a store never changes what is still to be loaded.
- **An array is a struct with many fields of one type.** Upstream lays it out so, and so do the checker and its proof. A function with an array of 16 numbers gets 16 loads and 16 stores for each copy, and the checker looks at each.

## 9. References

- NVIDIA: PTX ISA (state spaces, `ld`/`st`, `cvt`, rounding modifiers, `.func`/`.entry`, parameter state
  space); CUDA Driver API (modules, `cuLaunchKernel`, memory, HMM).
- Upstream: `logic/semantics/README.md`, `logic/semantics/language/src/Syntax.antt` (the whole MIR grammar),
  `Target.antt`, `compiler/backend/README.md`, `compiler/backend/refinement/README.md` and `function/README.md`,
  `compiler/backend/abi/ffi/README.md`, and `skills/rattle` and `skills/antt` at the repository's root.
- rattle-wasm: `src/compiler.rs`, `driver.rs`, `rvalue.rs`, `statement.rs`, `call.rs`, `parts.rs`.
- Related work: Lustig et al., "A Formal Analysis of the NVIDIA PTX Memory Consistency Model" (ASPLOS 2019);
  "CUDA au Coq"; ROCetta; TensorLean; GPUVerify; Faial; VerCors; CompCert and translation validation.
