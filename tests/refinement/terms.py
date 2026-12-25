"""How the terms of refinement/src/Syntax.antt are written in PTX, for the tests. AnTT compares every function's text with
Text.antt, which has the last word."""
import re

# Each instruction's term with `#` for its numbers, how it is written, and what the numbers are, in the term's order: a
# register that it writes (B for one bit, S for 16, R for 32, D for 64, W for a float's 64 or V for a float's 32), one that it reads (b, s, r, d, w or v), one that
# holds an address (a) with a constant offset (o), a table's name (t), a constant (c5 for a shift's amount, c32, c64 or a float's bits, cw and cv), a parameter that is a
# number (pr, pd, pw, pv) or a struct (q) with an offset in it (fr, fd, fw, fv), an argument (n), an array's alignment and size (k), or a label (l).
INSTRUCTIONS = {}

# MIR's name of each integer type, and PTX's.
TYPES = {f"{mir}{bits}": f"{ptx}{bits}" for mir, ptx in (("u", "u"), ("i", "s")) for bits in (8, 16, 32, 64)}


def bits_of(item):
    return int(item[1:]) if item in TYPES else 32 if item == "real_f32" else 64


def register(item):
    """The register for an item that is loaded or stored: its letter, and its prefix in PTX."""
    return ("w", "%fd") if item == "real" else ("v", "%f") if item == "real_f32" else ("d", "%rd") if bits_of(item) == 64 else ("r", "%r")


def exact(item):
    """The register of an instruction that computes with this type."""
    return {16: ("s", "%rs"), 32: ("r", "%r"), 64: ("d", "%rd")}[bits_of(item)]


def term_of(item):
    return item if item in ("real", "real_f32") else f"(integer {item})"


def add(term, text, kinds=""):
    INSTRUCTIONS[term] = (text, kinds)


ITEMS = {**TYPES, "real": "f64", "real_f32": "f32"}
WHOLE = {"u32": "b32", "u64": "b64", "real": "f64", "real_f32": "f32"}
for _item, _suffix in ITEMS.items():
    (_kind, _register), _term = register(_item), term_of(_item)
    if _item in WHOLE:
        _bits = WHOLE[_item]
        add(f"ld_param {_term} # (parameter #) whole", f"ld.param.{_bits} {_register}{{0}}, [p{{1}}];", f"{_kind.upper()} p{_kind}")
        add(f"ld_param {_term} # answer whole", f"ld.param.{_bits} {_register}{{0}}, [r];", _kind.upper())
        add(f"st_param {_term} # retval whole", f"st.param.{_bits} [retval], {_register}{{0}};", _kind)
        add(f"st_param {_term} # (argument #) whole", f"st.param.{_bits} [a{{1}}], {_register}{{0}};", f"{_kind} n")
    add(f"ld_param {_term} # (parameter #) (field #)", f"ld.param.{_suffix} {_register}{{0}}, [p{{1}}{{2:+}}];", f"{_kind.upper()} q f{_kind}")
    add(f"ld_param {_term} # answer (field #)", f"ld.param.{_suffix} {_register}{{0}}, [r{{1:+}}];", f"{_kind.upper()} f{_kind}")
    add(f"st_param {_term} # retval (field #)", f"st.param.{_suffix} [retval{{1:+}}], {_register}{{0}};", f"{_kind} f{_kind}")
    add(f"st_param {_term} # (argument #) (field #)", f"st.param.{_suffix} [a{{1}}{{2:+}}], {_register}{{0}};", f"{_kind} n f{_kind}")
    add(f"st {_term} # # #", f"st.{_suffix} [%rd{{1}}{{2:+}}], {_register}{{0}};", f"{_kind} a o")
    add(f"ld {_term} # # #", f"ld.{_suffix} {_register}{{0}}, [%rd{{1}}{{2:+}}];", f"{_kind.upper()} a o")

COMPUTED = [name for name in TYPES if bits_of(name) >= 32]
BITS = {"b32": ("r", "%r", "0x{2:08x}", "c32"), "b64": ("d", "%rd", "0x{2:016x}", "c64")}
for _name in COMPUTED:
    _kind, _register = exact(_name)
    for _term, _text in (("add", "add"), ("sub", "sub"), ("mul_lo", "mul.lo"), ("div", "div"), ("rem", "rem")):
        # Machine.antt leaves out a signed remainder, since the ISA leaves its sign to the machine.
        if _term == "rem" and _name[0] == "i":
            continue
        add(f"binary (arithmetic {_term} {_name}) # # #", f"{_text}.{TYPES[_name]} {_register}{{0}}, {_register}{{1}}, {_register}{{2}};", f"{_kind.upper()} {_kind} {_kind}")
    for _text in ("eq", "ne", "lt", "le", "gt", "ge"):
        add(f"binary (compare is_{_text} {_name}) # # #", f"setp.{_text}.{TYPES[_name]} %p{{0}}, {_register}{{1}}, {_register}{{2}};", f"B {_kind} {_kind}")
    add(f"binary (shr {_name}) # # #", f"shr.{TYPES[_name]} {_register}{{0}}, {_register}{{1}}, %r{{2}};", f"{_kind.upper()} {_kind} r")
    add(f"binary_constant (shr {_name}) # # (decimal #)", f"shr.{TYPES[_name]} {_register}{{0}}, {_register}{{1}}, {{2}};", f"{_kind.upper()} {_kind} c5")
for _name, (_kind, _register, _digits, _constant) in BITS.items():
    for _text in ("and", "or", "xor"):
        add(f"binary (logical bits_{_text} {_name}) # # #", f"{_text}.{_name} {_register}{{0}}, {_register}{{1}}, {_register}{{2}};", f"{_kind.upper()} {_kind} {_kind}")
        add(f"binary_constant (logical bits_{_text} {_name}) # # (digits #)", f"{_text}.{_name} {_register}{{0}}, {_register}{{1}}, {_digits};", f"{_kind.upper()} {_kind} {_constant}")
    add(f"binary (shl {_name}) # # #", f"shl.{_name} {_register}{{0}}, {_register}{{1}}, %r{{2}};", f"{_kind.upper()} {_kind} r")
    add(f"binary_constant (shl {_name}) # # (decimal #)", f"shl.{_name} {_register}{{0}}, {_register}{{1}}, {{2}};", f"{_kind.upper()} {_kind} c5")
    add(f"selp_0 {_name} # # #", f"selp.{_name} {_register}{{0}}, 0, {_register}{{1}}, %p{{2}};", f"{_kind.upper()} {_kind} b")
for _text in ("eq", "neu", "lt", "le", "gt", "ge", "nan"):
    add(f"binary (compare_f64 {_text}_f64) # # #", f"setp.{_text}.f64 %p{{0}}, %fd{{1}}, %fd{{2}};", "B w w")
    add(f"binary (compare_f32 {_text}_f64) # # #", f"setp.{_text}.f32 %p{{0}}, %f{{1}}, %f{{2}};", "B v v")
for _text in ("eq", "ne", "lt", "le", "gt", "ge"):
    add(f"binary_constant (compare is_{_text} u32) # # (decimal #)", f"setp.{_text}.u32 %p{{0}}, %r{{1}}, {{2}};", "B r c32")
add("binary_constant (arithmetic add u64) # # (decimal #)", "add.u64 %rd{0}, %rd{1}, {2};", "D d c64")

for _to in TYPES:
    for _from in TYPES:
        if bits_of(_to) > 8 and bits_of(_from) > 8:
            (_kind, _register), (_other, _source) = exact(_to), exact(_from)
            add(f"convert {_to} {_from} # #", f"cvt.{TYPES[_to]}.{TYPES[_from]} {_register}{{0}}, {_source}{{1}};", f"{_kind.upper()} {_other}")
    _kind, _register = exact(_to) if bits_of(_to) > 8 else ("s", "%rs")
    add(f"saturate_f64 {_to} # #", f"cvt.rzi.sat.{TYPES[_to]}.f64 {_register}{{0}}, %fd{{1}};", f"{_kind.upper()} w")
    add(f"saturate_f32 {_to} # #", f"cvt.rzi.sat.{TYPES[_to]}.f32 {_register}{{0}}, %f{{1}};", f"{_kind.upper()} v")
    if bits_of(_to) >= 32:
        add(f"integer_to_f32 {_to} # #", f"cvt.rn.f32.{TYPES[_to]} %f{{0}}, {_register}{{1}};", f"V {_kind}")
        add(f"integer_to_f64 {_to} # #", f"cvt.rn.f64.{TYPES[_to]} %fd{{0}}, {_register}{{1}};", f"W {_kind}")

INSTRUCTIONS.update({
    "mov b32 # #": ("mov.b32 %r{0}, %r{1};", "R r"),
    "mov b64 # #": ("mov.b64 %rd{0}, %rd{1};", "D d"),
    "mov f64 # #": ("mov.f64 %fd{0}, %fd{1};", "W w"),
    "mov_constant b32 # (digits #)": ("mov.b32 %r{0}, 0x{1:08x};", "R c32"),
    "mov_constant b32 # (decimal #)": ("mov.b32 %r{0}, {1};", "R c32"),
    "mov_constant b64 # (digits #)": ("mov.b64 %rd{0}, 0x{1:016x};", "D c64"),
    "mov_constant b64 # (decimal #)": ("mov.b64 %rd{0}, {1};", "D c64"),
    "mov_constant f64 # (digits #)": ("mov.f64 %fd{0}, 0d{1:016x};", "W cw"),
    "binary_f64 add_f64 # # #": ("add.rn.f64 %fd{0}, %fd{1}, %fd{2};", "W w w"),
    "binary_f64 sub_f64 # # #": ("sub.rn.f64 %fd{0}, %fd{1}, %fd{2};", "W w w"),
    "binary_f64 mul_f64 # # #": ("mul.rn.f64 %fd{0}, %fd{1}, %fd{2};", "W w w"),
    "binary_f64 div_f64 # # #": ("div.rn.f64 %fd{0}, %fd{1}, %fd{2};", "W w w"),
    "sqrt_f64 # #": ("sqrt.rn.f64 %fd{0}, %fd{1};", "W w"),
    "fma_f64 # # # #": ("fma.rn.f64 %fd{0}, %fd{1}, %fd{2}, %fd{3};", "W w w w"),
    "mov f32 # #": ("mov.f32 %f{0}, %f{1};", "V v"),
    "mov_constant f32 # (digits #)": ("mov.f32 %f{0}, 0f{1:08x};", "V cv"),
    "binary_f32 add_f64 # # #": ("add.rn.f32 %f{0}, %f{1}, %f{2};", "V v v"),
    "binary_f32 sub_f64 # # #": ("sub.rn.f32 %f{0}, %f{1}, %f{2};", "V v v"),
    "binary_f32 mul_f64 # # #": ("mul.rn.f32 %f{0}, %f{1}, %f{2};", "V v v"),
    "binary_f32 div_f64 # # #": ("div.rn.f32 %f{0}, %f{1}, %f{2};", "V v v"),
    "sqrt_f32 # #": ("sqrt.rn.f32 %f{0}, %f{1};", "V v"),
    "fma_f32 # # # #": ("fma.rn.f32 %f{0}, %f{1}, %f{2}, %f{3};", "V v v v"),
    "mov_b32_f32 # #": ("mov.b32 %r{0}, %f{1};", "R v"),
    "mov_f32_b32 # #": ("mov.b32 %f{0}, %r{1};", "V r"),
    "f32_to_f64 # #": ("cvt.f64.f32 %fd{0}, %f{1};", "W v"),
    "f64_to_f32 # #": ("cvt.rn.f32.f64 %f{0}, %fd{1};", "V w"),
    "mov_b64_f64 # #": ("mov.b64 %rd{0}, %fd{1};", "D w"),
    "mov_f64_b64 # #": ("mov.b64 %fd{0}, %rd{1};", "W d"),
    "address_of_global # #": ("mov.u64 %rd{0}, {1};", "D t"),
    "address_of_frame #": ("mov.u64 %rd{0}, __frame;", "D"),
    "local_to_generic # #": ("cvta.local.u64 %rd{0}, %rd{1};", "D d"),
    "global_to_generic # #": ("cvta.global.u64 %rd{0}, %rd{1};", "D d"),
    "mad_lo_u64 # # # #": ("mad.lo.u64 %rd{0}, %rd{1}, {2}, %rd{3};", "D d c64 d"),
    "mad_lo_u64_of # # # #": ("mad.lo.u64 %rd{0}, %rd{1}, %rd{2}, %rd{3};", "D d d d"),
    "mad_lo_u32 # # # #": ("mad.lo.u32 %r{0}, %r{1}, %r{2}, %r{3};", "R r r r"),
    "read_thread #": ("mov.u32 %r{0}, %tid.x;", "R"),
    "read_block #": ("mov.u32 %r{0}, %ctaid.x;", "R"),
    "read_block_size #": ("mov.u32 %r{0}, %ntid.x;", "R"),
    "binary mul_hi_u64 # # #": ("mul.hi.u64 %rd{0}, %rd{1}, %rd{2};", "D d d"),
    "add_u128 # # # # # #": ("add.cc.u64 %rd{0}, %rd{2}, %rd{3};\n    addc.u64 %rd{1}, %rd{4}, %rd{5};", "D D d d d d"),
    "sub_from_u32 # # #": ("sub.u32 %r{0}, {1}, %r{2};", "R c32 r"),
    "binary_constant (arithmetic sub u32) # # (decimal #)": ("sub.u32 %r{0}, %r{1}, {2};", "R r c32"),
    "binary_constant (logical bits_xor b32) # # (decimal #)": ("xor.b32 %r{0}, %r{1}, {2};", "R r c32"),
    "binary_constant (logical bits_and b32) # # (decimal #)": ("and.b32 %r{0}, %r{1}, {2};", "R r c32"),
    "selp_b64 # # # #": ("selp.b64 %rd{0}, %rd{1}, %rd{2}, %p{3};", "D d d b"),
    "binary_constant (compare is_eq u32) # # (digits #)": ("setp.eq.u32 %p{0}, %r{1}, 0x{2:08x};", "B r c32"),
    "binary_constant (compare is_eq u64) # # (digits #)": ("setp.eq.u64 %p{0}, %rd{1}, 0x{2:016x};", "B d c64"),
    "setp_eq_b32 # # (digits #)": ("setp.eq.b32 %p{0}, %r{1}, 0x{2:08x};", "B r c32"),
    "selp_1 # # #": ("selp.b32 %r{0}, 1, %r{1}, %p{2};", "R r b"),
    "selp_1_0 # #": ("selp.b32 %r{0}, 1, 0, %p{1};", "R b"),
    "begin_call": ("{{", ""),
    "end_call": ("}}", ""),
    "declare_argument # (word b32)": (".param .b32 a{0};", "n"),
    "declare_argument # (word b64)": (".param .b64 a{0};", "n"),
    "declare_argument # (word f64)": (".param .f64 a{0};", "n"),
    "declare_argument # (word f32)": (".param .f32 a{0};", "n"),
    "declare_argument # (block # #)": (".param .align {1} .b8 a{0}[{2}];", "n k k"),
    "declare_answer (word b32)": (".param .b32 r;", ""),
    "declare_answer (word b64)": (".param .b64 r;", ""),
    "declare_answer (word f64)": (".param .f64 r;", ""),
    "declare_answer (word f32)": (".param .f32 r;", ""),
    "declare_answer (block # #)": (".param .align {0} .b8 r[{1}];", "k k"),
    "ret": ("ret;", ""),
    "trap": ("trap;", ""),
    "check_local # #": ("isspacep.local %p{0}, %rd{1};\n    @!%p{0} trap;", "B d"),
    "label #": ("$L{0}:", "l"),
    "bra #": ("bra $L{0};", "l"),
    "bra_if # #": ("@%p{0} bra $L{1};", "b l"),
    "bra_unless # #": ("@!%p{0} bra $L{1};", "b l"),
})


class Offset(int):
    """`[p0]` for an offset of 0, and `[p0+8]` for 8."""

    def __format__(self, how):
        return ("" if self == 0 else f"+{int(self)}") if how == "+" else int(self).__format__(how)


class Name(str):
    """A table's name, which a term has in quotes."""

    def __str__(self):
        return f'"{self[:]}"'

    def __format__(self, how):
        return self[:]


def split(term):
    """An instruction's name in INSTRUCTIONS, and its numbers. A call's name is all of it."""
    if term.startswith("call "):
        return term, []
    values = []

    def number(found):
        values.append(Name(found[0][1:-1]) if found[0][0] == '"' else int(found[0], 0))
        return "#"

    return re.sub(r'"[^"]+"|(?<![\w])(0x[0-9a-f]+|\d+)(?![\w])', number, term), values


def joined(name, values):
    """The term again, from what `split` gives."""
    values = iter(values)
    return re.sub("#", lambda _: str(next(values)), name)


def written_as(term):
    if term.startswith("call "):
        name, count, answers = re.fullmatch(r'call "(\w+)" (\d+) (true|false)', term).groups()
        return f"call {'(r), ' if answers == 'true' else ''}{name}, ({', '.join(f'a{i}' for i in range(int(count)))});"
    name, values = split(term)
    return INSTRUCTIONS[name][0].format(*(value if isinstance(value, Name) else Offset(value) for value in values))


def declared(kind, name):
    """A `.param` variable, from its kind as a term."""
    words = kind.split()
    return f".param .{words[1]} {name}" if words[0] == "word" else f".param .align {words[1]} .b8 {name}[{words[2]}]"


def size_of(kind):
    words = kind.split()
    return int(words[1][1:]) // 8 if words[0] == "word" else int(words[2])


def function_text(name, result, parameters, p_count, rs_count, r_count, rd_count, fd_count, terms, frame=0, f_count=0):
    """As rattle-ptx writes a function. `result` is None if it has none."""
    given = ", ".join(declared(kind, f"p{i}") for i, kind in enumerate(parameters))
    counts = (("b32 %r", r_count), ("b64 %rd", rd_count), ("f32 %f", f_count), ("f64 %fd", fd_count), ("pred %p", p_count), ("b16 %rs", rs_count))
    registers = "".join(f"    .reg .{kind}<{count}>;\n" for kind, count in counts if count)
    body = "".join(("" if term.startswith("label ") else "    ") + f"{written_as(term)}\n" for term in terms)
    given_back = f"({declared(result, 'retval')}) " if result else ""
    return f".func {given_back}{name}({given})\n{{\n{f"    .local .align 16 .b8 __frame[{frame}];{chr(10)}" if frame else ""}{registers}{body}}}\n"
