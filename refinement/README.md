# refinement: the PTX does what the MIR says

A theorem in AnTT, and what rattle-ptx needs to write proofs with it. `rattle-ptx --proof FILE.antt` gives a kernel its PTX
and a file that proves the kernel's function and every function that it calls. `--proof-of PATH` does that for another
function that the kernel leads to. Nobody writes anything by hand for a kernel, and rattle-ptx doesn't have to be trusted
for what a proof says: AnTT checks it. Which function it says that of is another matter, see [Which kernel it is](#which-kernel-it-is).

There are proofs for the 47 small kernels in [`kernels/`](../kernels/README.md), for the optimized `f32` pixel kernel (`kernels/f32_pixel/prove_ptx.py`), and for all 88 functions of the pixel kernel,
which `golden/pixel_proofs.txt` lists. `scripts/check.sh` checks all of it. [CLAIMS.md](../docs/CLAIMS.md) (C20 to C33)
has the exact claims, and [EVIDENCE.md](../docs/EVIDENCE.md) the results.

- To see what is claimed: [What a proof says](#what-a-proof-says), and [What it doesn't say](#what-it-doesnt-say)
- To check it for yourself: [What is trusted](#what-is-trusted), which is six files
- How it works: [the checker](#how-it-works), [floats and NaN](#floats-and-nan), [branches](#branches), [128-bit integers](#128-bit-integers),
  [frames and stores](#frames-and-stores), [enums and `switch`](#enums-and-switch), [tables](#tables), [the entry](#the-entry), [the whole file](#the-whole-file), [recursion](#recursion)
- To extend it: [What it covers](#what-it-covers), and [Working on it](#working-on-it), which says what each file proves

## What a proof says

Each `theorem` has the type `Refines ptx_file function_bytes type_bytes` (`src/Statement.antt`), for a set of functions that call only each other:

1. The `.ptx` file has, character for character, the text of a list of tables and PTX functions, with other text around them. For a kernel nothing else is in it: see [the whole file](#the-whole-file).
   Each table has the bytes, the size and the alignment of a static of MIR.
2. Each one's MIR is what upstream's own definition of the format makes of its bytes in the verdict's file.
3. In every program that has this MIR, declares these types and has its statics where the PTX has the tables, a call of any of them goes **as the MIR allows, from its
   start to its return, through every call that it makes**. Nothing is assumed of the functions that it calls.

Whatever the arguments and the memory are, if the caller passes them as the ABI says, the code never does anything undefined, reads
only memory that the MIR lets it read, and returns with a result that the MIR allows. If the MIR faults,
as on a bad pointer or an overflow, the theorem promises nothing. The verdict rules that out.

It comes in two steps. First each function by itself, by upstream's `Implements`, the statement that its x86 backends prove of each
function: it does what its MIR says, if each function that it calls returns as MIR allows. Then upstream's `functions_compose` joins
them, and no such assumption is left. That holds for functions that call themselves too, and those of `kernels/recursion` have a proof.

## How it works

`src/Checker.antt` is a small program that takes MIR and PTX and says yes or no. It runs the PTX with unknown numbers, and
asks of each MIR statement that the code puts the right expression in the right register, or one in each register of a struct, and disturbs no other local.
`src/Accepted.antt` proves, once for all functions, that a yes means what is above. For a call, the code has to store the arguments where the callee looks for them,
call the function that MIR calls, and take the answer from where the callee leaves it. The checker needs only the types of the callee's parameters for that.

So a kernel's own file is short: for each function the instructions as a term and the registers of each MIR local, and one line that has AnTT
run the checker. rattle-ptx writes it, and doesn't have to be trusted for what it says. A wrong term doesn't print as the `.ptx` file,
and with a wrong register or a wrong instruction the checker says no.

The checker takes any moves, constants and unused registers on the way to an expression, so it doesn't mind how
rattle-ptx picks those. It wants the operation itself to be the one that it knows for that MIR. A no says that the
checker doesn't see why the code is right, not that it is wrong.

`src/Example.antt` has a function that keeps a number in its frame, calls `line`, which does so too, and reads a table, and one call of it that meets everything the theorem assumes, of memory too, so it isn't true for lack of
calls. The call inside finds room, with the frame of `line` above its caller's. Both sides give 164.

## Floats and NaN

All of this is for `f64` and `f32` alike: `Machine.antt` has the rules for `.f32` beside those for `.f64`, by the same definitions of IEEE 754 with another format, and the checker and the proofs are for either format.

MIR has two types of `f64`. A `float` has 64 bits. A `maybe_nan` is a number, or one NaN that has no bits. Arithmetic gives a `maybe_nan`, and
where it becomes a `float` again, MIR may choose any NaN's bits.

- **The model of PTX** says every bit of a result that is a number, by upstream's definitions of IEEE 754, the ones that MIR's semantics uses.
  If the result is a NaN, the register may get any NaN, and a proof has to hold for each. So nothing is assumed of which NaN a GPU gives.
- **The checker** knows such a result only up to which NaN it is. The code may move it within the statement, and compute with it only in the next one. A register of a
  `float` has all its bits, and that of a `maybe_nan` the number, or any NaN for its NaN.
- **Where MIR chooses,** the proof picks the bits that the register has.
- **Negation and `abs`** change one bit, a NaN's too, and the proof is about exactly those bits.

So a proved function may return another NaN than the CPU does. Both are right by MIR. If a program looks at a NaN's bits, the two may go
different ways from there, and MIR allows both. Rattle's contracts hold for both, since they hold for whatever MIR may do.

`src/Floats.antt` has the lemmas. None is about how rounding works, since both sides round by the same definition. A mistake in that
definition would be on both sides, so no proof here can find it. The comparison with the simulator can, since that uses Python's floats, and so can the GPU.

## Branches

An `if` is `setp.ne.u32`, `@!%p bra` to a label, the first arm, `bra` to another label, the first label, the second arm, and the other label. MIR has it as a statement with two bodies, and then comes the
rest of the body around it.

- **The checker** goes through both arms and says of each where the code goes on: at its end, and at the end of each `block` that it exits to. Where two paths meet they have to go on at one
  place, past any labels and jumps. From there it checks the rest once, however many paths lead there. No path may run off the function's end without a return.
- **The proof** (`src/Joins.antt`) shows the rest right once too, and uses that for both arms. What is left to do after a body is a list, which is kept while a called function runs.
- **What it costs.** AnTT takes 0.65 s for a function of 128 `if`s in a row and 1.3 s for 256, of which 0.3 s are for starting. The pixel kernel has at most 24 in one.

## 128-bit integers

A `u128` has two registers, one for each half. It crosses a call in a `.param` array of 16 bytes that is aligned to 16, as two `.u64`: the low half at 0 and the high half at 8. In a struct both
are further on by the field's offset. `Abi.antt` says so (`HoldsHalves`), and each half has to be there as a `u64` by itself would be.

A `u64` as a `u128` is itself and a high half of 0, and a `u128` as a `u64` is its low half. `src/Wide.antt` has the rest:

- **A sum** is `add.cc.u64` of the low halves and `addc.u64` of the high ones on the next line. The carry between them is in no register, so the model has the two lines as one instruction, `add_u128`. Nothing can stand between them.
- **A product** is `mul.lo.u64` and `mul.hi.u64` of the low halves, and two of `mad.lo.u64` that add the other two products to the high half.
- **A shift** by `n` is made of shifts by `n`, `64 - n` and `n - 64`, and `|`, without a branch. One of the three amounts wraps, or is 64 or more, and then gives 0. The proof is for every amount below 128. With a sign, the code chooses by `selp.b64`.
- **An `i128`** has the same halves, and the high one is an `i64`. It can be made from a `u128`, shifted to the right, and cast to an `i64`. It can't cross a call, since `Abi.antt` doesn't say how.

Not covered: differences, comparisons, quotients, negation, `&`, `|` and `^` of 128 bits, sums that ask whether they overflowed, and a load of one from memory.

## Frames and stores

A reference to a struct puts it in memory. MIR makes a block for it (`with_storage`), and rattle-ptx gives that a place in the function's `.local` variable `__frame`. Its generic address is made once, at the function's start, and stays in one register.

- **In the model** each call has a frame somewhere on the thread's stack. It overlaps none of a call that is still under way, and nothing more is said of where it is, since ptxas puts most frames above their caller's (EVIDENCE.md, E44). A call for which there is no such place can't be run.
- **The checker** finds each block's place in the code and looks whether it is aligned, fits in the frame, and overlaps no block that is open. A store has to write each number of a struct once, at its field's place, from registers that were ready when the statement began. MIR may not store more than the fields: no number for
  a variant, as many enums have. Those are copied (see below).
- **The proof** keeps, for every point of a function, which blocks are open and that they are where the checker has them, through calls, `if`s, exits and returns (`src/Room.antt`, `Joins.antt`). A block is freed however its body is left, as in MIR. A store in MIR is one step, and `src/Storing.antt` shows that the code's stores leave the same bytes.
- **A load of a whole struct** is one step in MIR, and one load for each number in the code. The checker takes it if each number comes from its field's place and goes to its field's register. `src/Loading.antt` shows that the registers then have MIR's value.
- **A loop's body** is checked once, from the label where it begins. Every way that goes round again has to lead back there. `src/Joins.antt` has what that means, and `AtHead` in `src/Sound.antt` is what a proof keeps between two rounds. The theorem doesn't say that a loop ends: if MIR's doesn't, neither does the code's.
- **In a loop with a call** the code adds a zero to each integer that the loop assigns, made from the thread's number (DESIGN.md, section 4). `makes_so` and `skips_zeros` in `src/Code.antt` show that it is 0 and that adding it changes nothing.
- **Before a store through another pointer** the code asks whether that leads to the stack (`isspacep.local`), and traps if not. MIR would store. The model has no step after a check that fails, so **the theorem says nothing from there on**. The checker takes the check only right before the store, and for its address.
- **An array** is kept in the frame, as an enum is (see below). One value in every element is stored element by element, where MIR does it at once.

## Enums and `switch`

rattle-ptx keeps an enum in the function's frame, at a place that is its own for the whole call. A proof's file says how far from the frame's start (`kept 24`).

- **Between two statements** a proof has that the bytes there are some that MIR would store for the local's value. Those that MIR never writes, as between fields or behind a smaller variant, can be anything.
- **Making one** is a store of each field, and then of the tag, if the variant has one. An `Option` of a reference has a tag only for `None`: the reference is the tag of `Some`.
- **Making one of others,** such as a pair of two `Option`s, or `Some` of a struct that has an enum in it: each part comes from registers, or is copied from another local's place in the frame. If each part's place then has bytes that MIR would store for that part, MIR would read all of them as the whole
  (`src/Joined.antt`), and by `copies_lose` they are bytes that it would store for it. A NaN without bits in a part is no problem, since each part has its own.
- **It crosses a call** as numbers of its alignment's size, one after another (`LiesInBytes` in `src/Abi.antt`). So the code copies them, from the frame, and on the other side back into a frame.
- **A load of a whole one,** from anywhere that MIR lets it, and **a move** from one local to another are copies, too, for a value of any type that is kept in the frame: enums, arrays, and structs with too many numbers for registers. What MIR stores after a load may say less than what it loaded, such as which memory a pointer belongs to.
  Upstream's `copies_lose` says that nothing else changes, so the copy stands for the same value (`src/Kept.antt`). `src/Copies.antt` shows that a number that is still to be read is never overwritten. The checker takes no move of a local to itself, since the proof needs the two places apart.
- **An array that a call gives** goes from the `.param` variable to the local's place in the frame, one element after another. MIR has the value already, so it doesn't move (`numbers_land_so` in `src/Sound.antt`). The checker wants each element with the type that `Abi.antt` has for it. rattle-ptx copies all arrays as
  integers, so one of floats is refused, on both sides of the call.
- **A question for its variant** loads the tag, compares it with each variant's number, and chooses by `selp.b32`. The checker knows the whole of it as one expression.
- **A `switch`** is `setp.eq.b32` and `@%p bra` for each key, and then a `bra` to the last arm. MIR often has `unreachable` there, and the code a `trap`. The checker takes `unreachable` only with that.

Not covered: an enum of which more than two variants have a number, one in a struct that crosses a call and one that is taken out of another local in the frame and kept there.

**A NaN without bits** may go from a register into the frame. MIR writes a value whichever bits it chooses for its NaNs (upstream's `stored_with`), so the proof picks those that the code stored (`any_choice` in `src/Storing.antt`).

## Tables

MIR has a static for a table of constants, and finds its address with `static_pointer`. The PTX has a `.global` variable, whose name gives its address in the `.global` space (`mov.u64`), and
`cvta.global.u64` makes the generic one that `ld` takes. The theorem **assumes** that this is the address of MIR's static, for each table that the functions name: `has_tables` in `src/Statement.antt`.

- **What a load from a table gives** needs nothing new. When a call starts, memory has to hold what MIR's memory has, tables too, as with the scene. That is
  upstream's `Agree`.
- **The check wants the right name.** `tables` in a proof says which name is which static. The code has to use the name of the static that MIR asks for.
- **The numbers are checked.** AnTT decodes MIR's static, works out its bytes by upstream's definitions, and compares the text of the `.global` with them: every byte, the size and
  the alignment (`IsTable`). So rattle-ptx isn't trusted for a table's numbers, nor for which table is which. Bytes that no field uses have to be 0 in the file. MIR says nothing of them.
- **It is the only one.** The name has to be a PTX name, and it may not stand between any other `.global` and the next semicolon, not even in a function or a comment. MIR's static may not be
  one that a thread can write. No name and no static may be listed twice.
- **An element's address** is `mad.lo.u64`: the index times the element's size, and the array's address. If MIR's address is too large for a pointer, MIR is undefined.

## What it covers

Functions whose parameters and result are integers of 8 to 64 bits, signed or not, `u128`, `bool`, `f64` and `f32` of either type, pointers or structs of those, and a body of assignments, calls, `if`s, blocks, loops and
`return`s: calls of functions by name, generic ones too, moves, loads of any of these scalars through a pointer or of a struct's field or an array's element, the addresses of those, constant tables, and

- on integers `+`, `-`, `*`, wrapping or not, `/`, `%` of unsigned ones, `&`, `|`, `^`, shifts by less than the width, all six comparisons, and casts from any of them to any other;
- on `f64` and on `f32` `+`, `-`, `*`, `/`, `sqrt`, `mul_add`, negation, `abs`, all six comparisons, `is_nan`, and the way to its bits and back;
- from an integer to the nearest float, from a float to an integer by the `as` that stops at the ends of the range, and from `f32` to `f64` and back;
- on `bool` `|`, `&` and `!`;
- memory for a struct or a number in the function's frame, its address, and stores there of what is in registers;
- loads of whole structs, from anywhere that MIR lets them;
- functions with no result, and calls of them;
- enums in the function's frame: making one, also of others there, asking for its variant, there or in memory, taking a field, passing it on, giving it back, storing it, loading a whole one, and moving it to another local; and `switch` on an unsigned integer of 32 bits at most;
- arrays of numbers in the function's frame: one value in every element, a load of a whole one, a move, storing it, passing it on, giving it back, and getting one from a call (not of floats);
- elements of a slice, and an array as a slice, whose length comes from the array's type;
- a pointer's address as a number, and a pointer from a number, as `core::slice::element` does;
- on `u128` moves, calls, fields of structs in registers, constants, casts from `u64` and to it, `+` and `*`, wrapping or not, and shifts by less than 128; and on `i128` the shift to the right, and the casts from `u128` and to `i64`.

A local may be a struct that rattle-ptx keeps in registers, with structs in it too. The code can make one, copy it and
take its fields. `usize` counts as `u64`. rattle-ptx refuses to write a proof for a function with any other instruction.

Not covered: a panic, `^` and comparisons on `bool`, the store of a constant or of a `u128`, the rest of the arithmetic on `u128` and `i128`, `%` on signed integers, some enums (see above), an array as a parameter in the frame, one of floats that crosses a call, integers' negation, `!`, `abs`, rotations, bit counts, wrapping shifts and sums that stop at
the range's end, casts of a float that must be in range, a parameter or result with no size, and a call by way of a trait.

**One more operation** takes one line in each of about ten places, all by its neighbors' pattern: `Syntax`, `Text`, `Machine`,
`Checker`, `Meaning` (with a lemma in `Integers` or `Floats`), and the tables of `rattle-ptx/src/proof.rs` and
`tests/refinement/terms.py`. One that rattle-ptx writes as several instructions needs an expression for all of them.

## What is trusted

Read these six files, about 2,400 lines:

| File | What it says |
|---|---|
| `src/Syntax.antt` | The PTX instructions |
| `src/Text.antt` | How they, and tables, are written in a file, and what a name is. What else a kernel's file may have: its three-line header, a prototype of each function, empty lines and `//` comments |
| `src/Abi.antt` | How a value crosses a call: which numbers are where in a `.param` variable, by the type of each scalar. A small integer is sign- or zero-extended to 32 bits, and a `u128` is two `u64`, the low half first. An enum is the bytes that it has in memory. Between proved functions this isn't trusted, since the proof shows both sides of each call. For the first call it is an assumption about the `.entry` |
| `src/Machine.antt` | **What they do,** calls and returns among them. This is an assumption about ptxas, the driver and the GPU. No theorem covers it. `tests/refinement/model.py` compares it with `tools/ptxsim.py` on random functions that call each other. For floats: that `.rn.f64` and `.rn.f32` instructions follow IEEE 754 with subnormals, up to which NaN they give, and that moves, loads and stores keep every bit. For integers, conversions and tables, see below |
| `src/Statement.antt` | What the theorem means, and what it asks of the program and of the tables' addresses (`Contains`) |
| `src/Thread.antt` | The same for the `.entry`: what one thread of a launch does, and what the driver has to see to. And that nothing else is in a kernel's file (`RunsThreads`). Only the `entry_theorem` rests on it |

For integers and conversions, `Machine.antt` follows the PTX ISA 9.5, as read on NVIDIA's site. It assumes that:

- integer operations are those of two's complement, and a small integer loaded into a 32-bit register is extended by its sign;
- `cvt.rn.f64` and `cvt.rn.f32` of an integer round to the nearest, ties to even, and so does `cvt.rn.f32.f64`. `cvt.f64.f32` loses nothing;
- `.f32` instructions keep subnormals, as the ISA says of sm_20 and later without `.ftz`. The ISA leaves open which NaN they give, and so does the model;
- `cvt.rzi.sat` drops the fraction and stops at the ends of the range. What it gives for a NaN is left open, so no proof rests on it;
- a constant in an instruction stands for its number, in decimal as in base 16;
- `mul.hi.u64` gives the high 64 bits of the product of two unsigned numbers, `mad.lo.u64` the low 64 bits of a product and sum, `sub.u32` takes a constant as its first operand too, `selp.b64` gives its first register if the predicate holds, and else its second, and `selp.b32` does the same with 0 or 1 in place of the first;
- `setp.eq.b32` holds if all bits are the same;
- `%tid.x`, `%ctaid.x` and `%ntid.x` give the thread's number, its block's and the block's size, and never change. No function that has a proof reads the last two;
- `add.cc.u64` and the `addc.u64` on the next line add 128 bits: `d = a + b`, with the carry-out in a condition code, and `d = a + b + CC.CF`. "No other instructions access the condition code" (9.7.2);
- `bra` goes on at its label. With a guard `@!%p` it does so if the predicate doesn't hold, with `@%p` if it does, and else goes on after it. A label does nothing. The function has to have the label exactly once;
- a comparison with a NaN is false, but for `neu`, and `setp.nan` finds NaNs.

A division by zero, and the least integer by -1, can't be run in the model. Nor can a signed `rem`: the ISA leaves the sign of a negative number's remainder to the
machine, so nothing is assumed of it, and the checker refuses `%` on signed integers. No function of the pixel kernel has one.

For tables it assumes, from the same place:

- `mov.u64` of a variable's name gives its address in the `.global` space, and `cvta.global.u64` the generic address for one. Nothing is assumed of how the two numbers go together;
- `mad.lo.u64` gives the low 64 bits of a product and sum;
- a table stays where it is, and holds the bytes of its `.global` when a call starts. The driver has to put them there.

For frames and stores it assumes:

- `st` writes the register's low bytes, the least significant first. A misaligned one can't be run;
- `mov.u64` of `__frame` gives its address in the `.local` space, and `cvta.local.u64` the generic one;
- a call's frame is inside of the thread's stack, overlaps no frame of a call that is still under way, and its generic address is a multiple of 16. The ISA says only that `.local` variables are on the stack;
- every call finds such a place. If one doesn't, the theorem says nothing from there on;
- `isspacep.local` says yes for each pointer that the code asks about. The code goes on then, and nothing else is said of the check. Where it says no, the theorem says nothing from there on;
- when the first proved function is called, MIR has nothing on the stack outside of the frames of the calls under way. The `.entry` has nothing there.

Also trusted: upstream's semantics of MIR and its `Implements`; its definitions of IEEE 754 (`logic/semantics/ieee`), for MIR as before and now for PTX too; AnTT, with its native numbers and strings, which
`scripts/setup.sh` builds from upstream's source; `tests/refinement/run.py`, which copies the files into AnTT; and `tests/refinement/whose.py`, for the kernel that it asks AnTT about.

The other files are proof. AnTT checks them, so they can't make a theorem false.

## What it doesn't say

- For functions without an `.entry`, as `Refines` alone has them, nothing of the text around them. A comment could take a proved function out of the file, and `Refines` would still hold. A kernel's `entry_theorem` rules that out, see
  [the whole file](#the-whole-file).
- That ptxas and the driver take comments and empty lines for white space, and a prototype for no more than its function says. That is assumed of them.
- That the launcher loads the file of the proof. For the pixel kernel `gpu/ptx_hash.py` compares their SHA-256, which is a test and no proof. The optimized `f32` kernel has no launcher of its own yet.
- Nothing of what comes after a check for the stack that fails. The code traps there.
- Nothing of whether the stack is large enough (see "Recursion"). A call whose frame finds no room ends what the theorem says, and that the launch sets a large enough stack is
  assumed.
- For a kernel that gives an enum, an array, a number of 8 or 16 bits, an `f32`, or a struct with a float or a signed number in it, nothing of the `.entry` around it: how a thread picks the index, calls the function and stores the result.
- Nothing of the launch: that each index has one thread, and that threads don't disturb each other.
- Nothing of any other function. The pixel kernel has none, but rattle-ptx is still trusted for those of other kernels.
- Not which NaN comes out, nor that it is the CPU's.
- It assumes that the GPU sees the context at the address and with the bytes that MIR has. The launcher has to see to
  that.
- No theorem here joins these to Rattle's proofs of the contracts. Those are about the MIR, and these take the same MIR. For the pixel kernel,
  the proofs in `launch/` join them ([CLAIMS.md](../docs/CLAIMS.md), P13 and P14). For the others, a reader puts them together.

## The entry

A launch runs a kernel's `.entry` in each thread. `src/Thread.antt` says what that has to do, and `src/Entry.antt` proves it. For one thread:

- its index is `%ctaid.x * %ntid.x + %tid.x`, in 32 bits;
- if that isn't below the launch's count, it ends, and has written nothing;
- else it reaches the kernel's first instruction with the context and the index, and memory as it was. From there the theorem about the functions goes on. When the kernel has returned, the thread writes the bytes that MIR would store for the
  result to its own element of the array, and nothing anywhere else, and ends;
- on the way the entry does nothing that PTX leaves undefined, and reads no memory by itself.

**There is no checker for it.** rattle-ptx writes the same entry for every kernel, but for two names and how the result is moved. So `entry_of` in `src/Entry.antt` is that template, its instructions are run once in the proof, for any numbers, and for
a kernel AnTT only compares the text. A small test (`accepts_entry`) sees that the function that it calls takes a pointer and a `u32`, and gives what this entry stores.

**It covers kernels that give one number,** an integer of 32 or 64 bits or an `f64` of either type, **and kernels that give a struct** of integers without a sign, `bool`s and pointers, such as the ray tracer's color. Such a struct can have padding and other
structs in it. The entry loads its numbers from the call's answer one by one and stores each, and the test sees that these are all of the struct's numbers, each in its place. rattle-ptx writes the `entry_theorem` for these kernels, which has the functions'
theorem in it. Both rest on one answer of the checker, `accepted`, since that takes the most time.
`entry_names` says which function that entry calls, by its name in PTX, and that the theorem is about the tables and functions that the file lists.

It leaves out a struct with an `f64` in it: the entry loads each number as an integer, and the model of the ABI doesn't let a float be read as one. A signed number is only a gap in the proof.

**What it assumes** is what `Starts` lists, of the driver: where the thread begins, its parameters, that memory is as MIR has it, and a stack with nothing on it. It asks that the array is aligned and ends below 2⁶⁴, and that MIR calls the kernel
for a result of the kernel's own type. That each index has one thread, and that threads don't disturb each other, is about the launch, and isn't in it.

`src/EntryExample.antt` has a thread that meets all of this, so the theorem isn't true for lack of threads: thread 5 of block 2, in blocks of 8, in a launch of 30 results. It computes index 21, and AnTT, running the PTX, finds 164 in its element
and the elements beside it as they were. In a launch of 21 results the same thread ends after 10 instructions.
It also has structs that the test takes, one of them with padding, and wrong entries that it refuses.

## Which kernel it is

`RunsKernel` says that the entry calls one of the file's functions, and `entry_names` which, by the name that rattle-ptx gave it in PTX. Neither says which kernel of the program that is. So `half` of `kernels/integers` under the name of `add` has a proof too, and `run.py` accepts it.

`tests/refinement/whose.py` closes that. It finds a kernel's path in the verdict's file, `integers::add`, takes the id that stands there, and has AnTT accept that the entry of this proof has the kernel's name and calls the function with that id, which has no generic arguments. It is run for every kernel with a claim, and it has to refuse `half` as `add`.

For a proof of a function without an entry, as `--proof-of` writes, nothing says so. The 34 that `run.py` has are of the pixel kernel's functions, and that kernel's own proof has all of them, each reached from its entry by the calls in MIR.

## The whole file

`RunsThreads` in `src/Thread.antt`, a part of each kernel's `entry_theorem`, says what a kernel's `.ptx` file is, from its first character to its last. In this order:

1. the header, `.version 8.5`, `.target sm_75` and `.address_size 64`;
2. the tables;
3. a prototype of each function, which is the function's own first line with a `;`;
4. the functions, and then the `.entry`.

**Before, between and after these stand only empty lines and `//` comments** (`are_comments` in `src/Text.antt`). A comment has only letters, digits, spaces and `_ $ , - . / :` in it, and ends with its line. So no `/*` can begin anywhere, no line goes on in the next, and no
character ends the file early.

So another function, table, entry or prototype, another header, a proved function in a comment, or anything after the end leaves the file without a theorem. `tests/refinement/wrong_files.py` has 13 such files, which are tried on every kernel. **For each of them AnTT also checks why:** that the
statement from before (docs/EVIDENCE.md, E150) holds of the file, that the file is cut at the right places, and which of the pieces between aren't comments. So no file is refused only for how the test cuts it.

`Refines` says less, since it is also for single functions of a larger file, such as `dot` in the pixel kernel's.

## Recursion

A function that calls itself, or two that call each other, need nothing of their own (`kernels/recursion`). The checker looks at each function once, and at a call it needs only the types of the callee's parameters. `functions_compose` joins them.

**The stack matters more here,** since each call that is under way takes some, and nothing says how many there are:

- **The theorem gives no limit for the depth,** and doesn't say that a recursion ends. If MIR's doesn't, neither does the code's.
- **A call whose frame finds no room** has no step in the model. The theorem says nothing from there on.
- **The model counts only the frame that the PTX declares.** ptxas adds room for registers and the return, also to a function without a frame. In the model such a call always finds room, so there the theorem goes on where a GPU's stack may be full.
  That the stack is large enough for all of it is assumed of the launch (`src/Machine.antt`, at the top).

## Working on it

A new instruction goes into `Syntax.antt`, `Text.antt` and `Machine.antt`, straight from the PTX ISA, and into
`tests/refinement/terms.py`. `tests/refinement/model.py` fails without it.

`tests/refinement/run.py out/proved out/refinement` (after `scripts/check.sh`) lays out a project in `out/refinement/theorem`, and one for
each kernel, and runs `antt check` on them. To work on the proof, edit there, check with `antt check src/FILE.antt` in that
folder, format with `antt fmt src/*.antt`, and copy the files back.

`tests/refinement/survey.py out/proved out/refinement` then tries every function of the pixel kernel in about ten seconds, and says what stops each.

| File | What it proves |
|---|---|
| `src/Names.antt` | Whether two names are the same, by AnTT's own comparison of texts |
| `src/Checker.antt` | Nothing. It is the test |
| `src/Integers.antt` | Two's complement: what a register holds for an integer of each type, and what each operation makes of it |
| `src/Wide.antt` | Integers of 128 bits in two registers: what the sum with its carry, the product and the shifts leave in each |
| `src/Floats.antt` | What MIR and PTX say of floats is the same, up to which NaN an operation gives |
| `src/Code.antt` | When the code runs, the registers get what the checker's expressions stand for |
| `src/Types.antt` | What upstream computes of types and their layouts with the declarations of one file, it computes in every program that has those. So the checker runs upstream's own layout on the file |
| `src/Meaning.antt` | What upstream's semantics of MIR says of each assignment that the checker takes |
| `src/Crossing.antt` | What the code stores for a call is what the ABI asks for, and what the ABI promises is what the code finds |
| `src/Copies.antt` | A copy, number by number, leaves in one place what was in the other, and changes nothing else. So do numbers that aren't alike, computed one by one |
| `src/Joins.antt` | Where paths meet: if the rest is right from there, so is each path that leads there |
| `src/Room.antt` | What a function has done to memory since it began, and that each of its moves keeps its blocks and those of its callers. Adapted from upstream's `Proofs/Frame.antt` and `Moves.antt` |
| `src/Structs.antt` | A struct's bytes are those of its fields, an enum's those of a variant's, and an array's those of its elements, by upstream's layouts |
| `src/Loading.antt` | One load of MIR and the several of the code give a struct's registers the same value |
| `src/Kept.antt` | When the code has copied what MIR loaded, the copy holds bytes that MIR would store for the value, whatever its type |
| `src/Joined.antt` | A struct's or an enum's parts, side by side in memory, are read as the whole. Adapted from upstream's `Proofs/Layout.antt` |
| `src/Storing.antt` | One store of MIR and the several of the code leave the same bytes |
| `src/Pieces.antt` | The numbers in which an enum crosses a call are its bytes, and the other way around |
| `src/Variants.antt` | The variant that the code finds by an enum's tag is the one that MIR finds |
| `src/Sound.antt` | The two side by side, from a call's start or a callee's return to the next call or the function's own return |
| `src/Accepted.antt` | The theorem for one function, and then for all of them together |
| `src/Proved.antt` | The step from the checker's yes to `Refines`, which rattle-ptx's files use |
| `src/Entry.antt` | What the `.entry` does, for every kernel that gives one number or a struct of integers, and the step to `RunsKernel` |
| `src/Example.antt`, `src/EntryExample.antt` | That what the theorems assume can be met |
