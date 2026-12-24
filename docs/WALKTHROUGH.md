# Walkthrough: one kernel, from source to proof

`double` is the smallest kernel here. It multiplies a number that all threads share, the context, by the thread's index.

## 1. The function and its contract

From [`kernels/double/src/main.rt`](../kernels/double/src/main.rt):

```rust
#[total]
pub fn double(context: &u32, index: u32) -> u64
    ensures { result ≡ specs.scaled context.now index }
{
    *context as u64 * index as u64
}
```

The `ensures` line is the contract. `specs.scaled` is a definition in
[`specs/Lib.antt`](../kernels/double/specs/Lib.antt), and says `factor * index` for whole numbers of any size. `#[total]` says that
the function always returns. Rattle proves both, about the MIR that it makes from this source.

## 2. The PTX

`rattle-ptx` compiles that MIR. This is the function in [`golden/proved/double.ptx`](../golden/proved/double.ptx), with
comments added:

```
.func (.param .b64 retval) f_double__double_0(.param .b64 p0, .param .b32 p1)
{
    .reg .b32 %r<3>;
    .reg .b64 %rd<12>;
    ld.param.b64 %rd1, [p0];          // the context's address
    ld.param.b32 %r0, [p1];           // the index
    ld.u32 %r1, [%rd1];               // the context's value
    cvt.u64.u32 %rd3, %r1;            // both to 64 bits
    cvt.u64.u32 %rd4, %r0;
    mul.lo.u64 %rd11, %rd3, %rd4;     // the product
    mov.b64 %rd2, %rd11;
    st.param.b64 [retval], %rd2;      // the result
    ret;
    trap;                             // never reached
    ret;
}
```

After it, the file has a `.entry`. It works out the thread's index, calls this function and stores the result. The entry has
no proof yet.

## 3. The proof

With `--proof`, `rattle-ptx` also writes a file for AnTT, a proof assistant. It has the instructions above as a term, and says
which register holds which variable of the MIR. Its theorem says, in short:

> The `.ptx` file has this function's text, character for character. In every program with this MIR, a call of the function
> goes as the MIR allows, until it returns.

AnTT checks it in three steps: it prints the instructions and compares them with the `.ptx` file, decodes the MIR's bytes, and
runs a [checker](../refinement/README.md#how-it-works) that goes through both side by side. That the checker's yes means what
the theorem says is itself proven, once for all kernels. So a mistake in `rattle-ptx`, in the code or in the proof, can't lead to
an accepted proof of something false.

What the theorem rests on is what each PTX instruction does, which
[`Machine.antt`](../refinement/src/Machine.antt) says. That is an assumption about NVIDIA's tools and the GPU. `double` has also
given the CPU's bytes for 1,024 indices on a real GPU.

## 4. Break it

Take the multiplication and make it an addition: `add.u64 %rd11, %rd3, %rd4`.

**A test finds this** if it tries the right input. `python3 tools/demo.py` shows it in a simulator, in a few seconds.

**The proof finds it without trying any:**

- With the changed `.ptx` file and the proof as it was, the text differs, and there is no theorem.
- With the proof changed too, so that the text matches, the checker says no: the register doesn't hold what the MIR says.

`tests/refinement/run.py` does this for each kernel, for many instructions. For `double` the checker refuses all 65 changed
instructions that change a result in the simulator, and 132 changed bytes of the MIR. It still accepts the code if the product
goes through another free register, since the meaning is the same.

To see AnTT's answers yourself, after `scripts/setup.sh` and `scripts/check.sh`:

```sh
python3.13 tools/demo.py --proof
```

## Where to go from here

- [What a proof says](../refinement/README.md#what-a-proof-says), exactly, and [what it doesn't](../refinement/README.md#what-it-doesnt-say)
- [What is trusted](../refinement/README.md#what-is-trusted): the five files to read
- [The other small kernels](../kernels/README.md), one for each feature that the proofs cover
- [CLAIMS.md](CLAIMS.md), for what all of this adds up to
