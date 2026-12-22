"""How the terms of refinement/src/Syntax.antt are written in PTX, for the tests. AnTT compares every function's text with
Text.antt, which has the last word."""
import re

# Each instruction's term with `#` for its numbers, how it is written, and what the numbers are, in the term's order: a
# register that it writes (B for one bit, R for 32, D for 64 or W for a float's 64), one that it reads (b, r, d or w), one that
# holds an address (a) with a constant offset (o), a constant (c32, c64 or a float's bits, cw), a parameter that is a number
# (pr, pd, pw) or a struct (q) with an offset in it (fr, fd, fw), an argument (n), or an array's alignment and size (k).
INSTRUCTIONS = {
    "ld_param b32 # (parameter #) whole": ("ld.param.b32 %r{0}, [p{1}];", "R pr"),
    "ld_param b64 # (parameter #) whole": ("ld.param.b64 %rd{0}, [p{1}];", "D pd"),
    "ld_param f64 # (parameter #) whole": ("ld.param.f64 %fd{0}, [p{1}];", "W pw"),
    "ld_param b32 # (parameter #) (field #)": ("ld.param.u32 %r{0}, [p{1}{2:+}];", "R q fr"),
    "ld_param b64 # (parameter #) (field #)": ("ld.param.u64 %rd{0}, [p{1}{2:+}];", "D q fd"),
    "ld_param f64 # (parameter #) (field #)": ("ld.param.f64 %fd{0}, [p{1}{2:+}];", "W q fw"),
    "ld_param b32 # answer whole": ("ld.param.b32 %r{0}, [r];", "R"),
    "ld_param b64 # answer whole": ("ld.param.b64 %rd{0}, [r];", "D"),
    "ld_param f64 # answer whole": ("ld.param.f64 %fd{0}, [r];", "W"),
    "ld_param b32 # answer (field #)": ("ld.param.u32 %r{0}, [r{1:+}];", "R fr"),
    "ld_param b64 # answer (field #)": ("ld.param.u64 %rd{0}, [r{1:+}];", "D fd"),
    "ld_param f64 # answer (field #)": ("ld.param.f64 %fd{0}, [r{1:+}];", "W fw"),
    "ld b32 # # #": ("ld.u32 %r{0}, [%rd{1}{2:+}];", "R a o"),
    "ld b64 # # #": ("ld.u64 %rd{0}, [%rd{1}{2:+}];", "D a o"),
    "ld f64 # # #": ("ld.f64 %fd{0}, [%rd{1}{2:+}];", "W a o"),
    "cvt_u64_u32 # #": ("cvt.u64.u32 %rd{0}, %r{1};", "D r"),
    "mov b32 # #": ("mov.b32 %r{0}, %r{1};", "R r"),
    "mov b64 # #": ("mov.b64 %rd{0}, %rd{1};", "D d"),
    "mov f64 # #": ("mov.f64 %fd{0}, %fd{1};", "W w"),
    "mov_constant b32 # #": ("mov.b32 %r{0}, 0x{1:08x};", "R c32"),
    "mov_constant b64 # #": ("mov.b64 %rd{0}, 0x{1:016x};", "D c64"),
    "mov_constant f64 # #": ("mov.f64 %fd{0}, 0d{1:016x};", "W cw"),
    "binary add_u64 # # #": ("add.u64 %rd{0}, %rd{1}, %rd{2};", "D d d"),
    "binary mul_lo_u64 # # #": ("mul.lo.u64 %rd{0}, %rd{1}, %rd{2};", "D d d"),
    "binary div_u64 # # #": ("div.u64 %rd{0}, %rd{1}, %rd{2};", "D d d"),
    "binary rem_u32 # # #": ("rem.u32 %r{0}, %r{1}, %r{2};", "R r r"),
    "binary shr_u32 # # #": ("shr.u32 %r{0}, %r{1}, %r{2};", "R r r"),
    "binary and_b32 # # #": ("and.b32 %r{0}, %r{1}, %r{2};", "R r r"),
    "binary xor_b32 # # #": ("xor.b32 %r{0}, %r{1}, %r{2};", "R r r"),
    "binary eq_u64 # # #": ("setp.eq.u64 %p{0}, %rd{1}, %rd{2};", "B d d"),
    "binary_f64 add_f64 # # #": ("add.rn.f64 %fd{0}, %fd{1}, %fd{2};", "W w w"),
    "binary_f64 sub_f64 # # #": ("sub.rn.f64 %fd{0}, %fd{1}, %fd{2};", "W w w"),
    "binary_f64 mul_f64 # # #": ("mul.rn.f64 %fd{0}, %fd{1}, %fd{2};", "W w w"),
    "binary_f64 div_f64 # # #": ("div.rn.f64 %fd{0}, %fd{1}, %fd{2};", "W w w"),
    "sqrt_f64 # #": ("sqrt.rn.f64 %fd{0}, %fd{1};", "W w"),
    "fma_f64 # # # #": ("fma.rn.f64 %fd{0}, %fd{1}, %fd{2}, %fd{3};", "W w w w"),
    "mov_b64_f64 # #": ("mov.b64 %rd{0}, %fd{1};", "D w"),
    "mov_f64_b64 # #": ("mov.b64 %fd{0}, %rd{1};", "W d"),
    "bit_constant and_b64 # # #": ("and.b64 %rd{0}, %rd{1}, 0x{2:016x};", "D d c64"),
    "bit_constant xor_b64 # # #": ("xor.b64 %rd{0}, %rd{1}, 0x{2:016x};", "D d c64"),
    "add_constant # # #": ("add.u64 %rd{0}, %rd{1}, {2};", "D d c64"),
    "selp_1_0 # #": ("selp.b32 %r{0}, 1, 0, %p{1};", "R b"),
    "st_param b32 # retval whole": ("st.param.b32 [retval], %r{0};", "r"),
    "st_param b64 # retval whole": ("st.param.b64 [retval], %rd{0};", "d"),
    "st_param f64 # retval whole": ("st.param.f64 [retval], %fd{0};", "w"),
    "st_param b32 # retval (field #)": ("st.param.u32 [retval{1:+}], %r{0};", "r fr"),
    "st_param b64 # retval (field #)": ("st.param.u64 [retval{1:+}], %rd{0};", "d fd"),
    "st_param f64 # retval (field #)": ("st.param.f64 [retval{1:+}], %fd{0};", "w fw"),
    "st_param b32 # (argument #) whole": ("st.param.b32 [a{1}], %r{0};", "r n"),
    "st_param b64 # (argument #) whole": ("st.param.b64 [a{1}], %rd{0};", "d n"),
    "st_param f64 # (argument #) whole": ("st.param.f64 [a{1}], %fd{0};", "w n"),
    "st_param b32 # (argument #) (field #)": ("st.param.u32 [a{1}{2:+}], %r{0};", "r n fr"),
    "st_param b64 # (argument #) (field #)": ("st.param.u64 [a{1}{2:+}], %rd{0};", "d n fd"),
    "st_param f64 # (argument #) (field #)": ("st.param.f64 [a{1}{2:+}], %fd{0};", "w n fw"),
    "begin_call": ("{{", ""),
    "end_call": ("}}", ""),
    "declare_argument # (word b32)": (".param .b32 a{0};", "n"),
    "declare_argument # (word b64)": (".param .b64 a{0};", "n"),
    "declare_argument # (word f64)": (".param .f64 a{0};", "n"),
    "declare_argument # (block # #)": (".param .align {1} .b8 a{0}[{2}];", "n k k"),
    "declare_answer (word b32)": (".param .b32 r;", ""),
    "declare_answer (word b64)": (".param .b64 r;", ""),
    "declare_answer (word f64)": (".param .f64 r;", ""),
    "declare_answer (block # #)": (".param .align {0} .b8 r[{1}];", "k k"),
    "ret": ("ret;", ""),
    "trap": ("trap;", ""),
}


class Offset(int):
    """`[p0]` for an offset of 0, and `[p0+8]` for 8."""

    def __format__(self, how):
        return ("" if self == 0 else f"+{int(self)}") if how == "+" else int(self).__format__(how)


def split(term):
    """An instruction's name in INSTRUCTIONS, and its numbers. A call's name is all of it."""
    if term.startswith("call "):
        return term, []
    values = []

    def number(found):
        values.append(int(found[0], 0))
        return "#"

    return re.sub(r"(?<![\w])(0x[0-9a-f]+|\d+)(?![\w])", number, term), values


def joined(name, values):
    """The term again, from what `split` gives."""
    values = iter(values)
    return re.sub("#", lambda _: str(next(values)), name)


def written_as(term):
    if term.startswith("call "):
        name, count = re.fullmatch(r'call "(\w+)" (\d+)', term).groups()
        return f"call (r), {name}, ({', '.join(f'a{i}' for i in range(int(count)))});"
    name, values = split(term)
    return INSTRUCTIONS[name][0].format(*map(Offset, values))


def declared(kind, name):
    """A `.param` variable, from its kind as a term."""
    words = kind.split()
    return f".param .{words[1]} {name}" if words[0] == "word" else f".param .align {words[1]} .b8 {name}[{words[2]}]"


def size_of(kind):
    words = kind.split()
    return int(words[1][1:]) // 8 if words[0] == "word" else int(words[2])


def function_text(name, result, parameters, p_count, r_count, rd_count, fd_count, terms):
    """As rattle-ptx writes a function."""
    given = ", ".join(declared(kind, f"p{i}") for i, kind in enumerate(parameters))
    counts = (("b32 %r", r_count), ("b64 %rd", rd_count), ("f64 %fd", fd_count), ("pred %p", p_count))
    registers = "".join(f"    .reg .{kind}<{count}>;\n" for kind, count in counts if count)
    body = "".join(f"    {written_as(term)}\n" for term in terms)
    return f".func ({declared(result, 'retval')}) {name}({given})\n{{\n{registers}{body}}}\n"
