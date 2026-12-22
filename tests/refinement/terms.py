"""How the terms of refinement/src/Syntax.antt are written in PTX, for the tests. AnTT compares every function's text with
Text.antt, which has the last word."""

# The operands of each instruction, in its constructor's order: a register that it writes (R, 32 bits, or D, 64), one that
# it reads (r or d), one that holds an address (a) with a constant offset (o), a parameter by its width (p32, p64), or a
# constant (c32, c64).
INSTRUCTIONS = {
    "ld_param b32": ("ld.param.b32", "R p32"),
    "ld_param b64": ("ld.param.b64", "D p64"),
    "ld b32": ("ld.u32", "R a o"),
    "ld b64": ("ld.u64", "D a o"),
    "cvt_u64_u32": ("cvt.u64.u32", "D r"),
    "mov b32": ("mov.b32", "R r"),
    "mov b64": ("mov.b64", "D d"),
    "mov_constant b32": ("mov.b32", "R c32"),
    "mov_constant b64": ("mov.b64", "D c64"),
    "binary add_u64": ("add.u64", "D d d"),
    "binary mul_lo_u64": ("mul.lo.u64", "D d d"),
    "binary div_u64": ("div.u64", "D d d"),
    "binary rem_u32": ("rem.u32", "R r r"),
    "binary shr_u32": ("shr.u32", "R r r"),
    "binary and_b32": ("and.b32", "R r r"),
    "binary xor_b32": ("xor.b32", "R r r"),
    "st_param b32": ("st.param.b32", "r"),
    "st_param b64": ("st.param.b64", "d"),
    "ret": ("ret", ""),
    "trap": ("trap", ""),
}


def split(term):
    """An instruction's name in INSTRUCTIONS, and its operands."""
    words = term.split()
    count = 1 if words[0] in INSTRUCTIONS else 2
    return " ".join(words[:count]), [int(word, 0) for word in words[count:]]


def written_as(term):
    name, values = split(term)
    op, kinds = INSTRUCTIONS[name]
    operands = []
    for kind, value in zip(kinds.split(), values, strict=True):
        if kind in "Rr":
            operands.append(f"%r{value}")
        elif kind in "Dda":
            operands.append(f"%rd{value}" if kind != "a" else f"[%rd{value}]")
        elif kind == "o":
            if value:
                operands[-1] = f"{operands[-1][:-1]}+{value}]"
        elif kind[0] == "p":
            operands.append(f"[p{value}]")
        else:
            operands.append(f"0x{value:0{int(kind[1:]) // 4}x}")
    if op.startswith("st.param"):
        operands.insert(0, "[retval]")
    return f"{op} {', '.join(operands)}".strip()


def function_text(name, result, widths, r_count, rd_count, terms):
    """As rattle-ptx writes a function."""
    parameters = ", ".join(f".param .b{width} p{i}" for i, width in enumerate(widths))
    registers = "".join(f"    .reg .{kind}<{count}>;\n" for kind, count in (("b32 %r", r_count), ("b64 %rd", rd_count)) if count)
    body = "".join(f"    {written_as(term)};\n" for term in terms)
    return f".func (.param .b{result} retval) {name}({parameters})\n{{\n{registers}{body}}}\n"
