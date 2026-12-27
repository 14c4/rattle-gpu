// The AnTT file that proves a function and all that it calls: for each its PTX as a term, the registers of each MIR
// local, the tables that they read, and the claim that refinement/src/Checker.antt accepts them. For what the file says, nothing here has to be trusted. AnTT prints the
// terms and compares them with the .ptx file, decodes the MIR itself, and runs the checker, which is proved. So a mistake
// here, or in the PTX, makes that file fail to check. Which kernel the file is about is only this program's word: another one's code, with its own proof, checks
// too. tests/refinement/whose.py asks for that.

/// Where a MIR local or a field of one is: in a register, with the type of its scalar as refinement/src/Abi.antt has it, or in those of its
/// fields. Unknown if it has no value, or one that the proofs don't have yet.
pub enum Place {
    Unknown,
    Single(&'static str, u32),
    /// An integer of 128 bits: the type of its high half, which has the sign, and the registers of its low and its high half.
    Halves(&'static str, u32, u32),
    Struct(Vec<Place>),
    /// In the function's frame, this far from its start, as rattle-ptx keeps an enum.
    Kept(u64),
}

fn write_place(place: &Place) -> String {
    match place {
        Place::Unknown => String::from("unknown"),
        Place::Single(scalar, number) => format!("single ({}, {})", scalar, number),
        Place::Halves(kind, low, high) => format!("halves (an_integer u64, {}) ({}, {})", low, kind, high),
        Place::Kept(offset) => format!("kept {}", offset),
        Place::Struct(fields) => {
            let mut parts: Vec<String> = Vec::new();
            for field in fields {
                parts.push(write_place(field));
            }
            format!("struct 0 (to_trees [ {} ])", parts.join(", "))
        }
    }
}

/// One function: what it was compiled from, its text in the .ptx file, and where its locals are.
pub struct Part<'t> {
    /// As upstream numbers it.
    pub id: u64,
    pub path: &'t str,
    /// Its generic arguments, as terms of AnTT.
    pub generic_args: Vec<String>,
    pub text: &'t str,
    pub places: &'t Vec<Place>,
}

/// A table of constants: its name and its text in the .ptx file, and the static of MIR that it holds, as upstream numbers it.
pub struct Table<'t> {
    pub name: &'t str,
    pub id: u64,
    pub text: &'t str,
}

/// It as a term, by its text.
fn table(table: &Table<'_>) -> Result<String, String> {
    if table.text.contains("generic(") {
        return no("a table that points to another", table.name);
    }
    let parts = table.text.strip_prefix(".global .align ").and_then(|it| it.split_once(" .b8 ")).zip(table.text.split_once("= {"));
    let Some(((align, _), (_, bytes))) = parts else {
        return no("a table with no bytes", table.name);
    };
    let bytes: Vec<&str> = bytes.trim_end_matches("};").split(",").map(|it| it.trim()).collect();
    Ok(format!("record {{ name = \"{}\"; id = {}; align = {}; bytes = [ {} ] }}", table.name, table.id, align, bytes.join(", ")))
}

const HEAD: &str = "
use Rattle.mir.specs.Bodies
use Rattle.mir.specs.Constants
use Rattle.mir.specs.Internal.Grammar
use Rattle.mir.specs.Internal.Nesting
use Rattle.mir.specs.Internal.Parser
use Rattle.mir.specs.Internal.Shape
use Rattle.mir.specs.Internal.Shapes
use Rattle.mir.specs.Internal.Sound
from RattleIeee.Float use binary32, binary64
from RattleLanguage.Syntax use
    Ty, i128, i16, i32, i64, i8, int, non_null, raw_pointer, u128, u16, u32, u64, u8, unit
from RattleLanguage.Types use
    a_const, array_of, instance_of, maybe_uninit_of, scalar, to_args, witness_of
from RattlePtx.Abi use a_bool, a_float, a_float_f32, a_maybe_nan, a_maybe_nan_f32, a_pointer, an_integer
from RattlePtx.Checker use halves, kept, single, struct, to_trees, unknown
from RattlePtx.Entry use IsNamed, a_number, a_struct, is_named, runs_kernel
from RattlePtx.Proved use Claim, accepts_claims, refines
from RattlePtx.Statement use Refines, Table
from RattlePtx.Syntax use
    f32, binary_f32, sqrt_f32, fma_f32, mov_b32_f32, mov_f32_b32, integer_to_f32, saturate_f32, f32_to_f64, f64_to_f32, compare_f32, real_f32,
    add, add_f64, add_u128, address_of_frame, address_of_global, answer, argument, arithmetic, b16, b32, b64, begin_call, binary, binary_constant, binary_f64, bits_and, bits_or,
    bits_xor, block, bra, bra_if, check_local, bra_unless, call, compare, compare_f64, convert, decimal, declare_answer, declare_argument, digits, div, div_f64, end_call,
    eq_f64, f64, field, fma_f64, ge_f64, global_to_generic, gt_f64, integer, integer_to_f64, is_eq, is_ge, is_gt, is_le, is_lt, is_ne, label, ld, ld_param, local_to_generic,
    le_f64, logical, lt_f64, mad_lo_u32, mad_lo_u64, mad_lo_u64_of, mov, mov_b64_f64, mov_constant, mov_f64_b64, mul_f64, mul_hi_u64, mul_lo, nan_f64, neu_f64, parameter, pred, read_block, read_block_size, read_thread, real,
    rem, ret, retval, saturate_f64, selp_0, selp_1, selp_1_0, selp_b64, setp_eq_b32, shl, shr, sqrt_f64, st, st_param, sub, sub_f64, sub_from_u32, trap, whole, word
from RattlePtx.Thread use RunsKernel
use RattlePtxFiles as Given
from std.Bool use false, true
from std.List use List, [], ◌∷◌
from std.Option use none, some
from std.Path use refl, ◌≡◌

";

// AnTT runs upstream's decoder of MIR, so it has to look inside.
const UNFOLDING: &str = "unfolding Parser.return Parser.◌>>=◌ Parser.take_bytes Parser.byte Parser.four_bytes Parser.u32 Parser.u64
    Parser.counted_bytes Parser.one_of Parser.option Parser.raw Parser.list Parser.items Parser.u128 Parser.i64
    Parser.pair Shape.end Shape.both Shape.one_of Shape.option Shape.bool Shape.has_u32 Shape.has_counted
    Shape.has_raw Shape.u32 Shape.u64 Shape.inner Shape.list Shape.accepts_all Shape.u128 Shape.i64
    Shape.counted_bytes Shape.single Sound.is_sound Bodies.body_of Nesting.nested Grammar.int_ty Grammar.ty
    Grammar.mode Grammar.binary_op Grammar.operand Grammar.place Grammar.projection Grammar.rvalue
    Grammar.statement Grammar.term Grammar.generics Grammar.entry Grammar.function Grammar.repr
    Grammar.type_definition Grammar.declaration Grammar.function_ref Grammar.generic_arg Grammar.format
    Grammar.unary_op Grammar.rounding Grammar.wide_op Grammar.bulk_op Grammar.ordering Grammar.intrinsic
    Grammar.mask Grammar.vector_op Grammar.abort_kind Grammar.arm Shapes.format Shapes.unary_op Shapes.int_ty
    Shapes.ty Shapes.mode Shapes.binary_op Shapes.operand Shapes.place Shapes.projection Shapes.rvalue
    Shapes.statement Shapes.term Shapes.generics Shapes.entry Shapes.function Shapes.repr Shapes.type_definition
    Shapes.declaration Shapes.function_ref Shapes.generic_arg Shapes.rounding Shapes.wide_op Shapes.bulk_op
    Shapes.ordering Shapes.intrinsic Shapes.mask Shapes.vector_op Shapes.abort_kind Shapes.arm Grammar.static
    Grammar.constant Shapes.static Shapes.constant Constants.constants_of
";

const ARITHMETIC: [(&str, &str); 5] = [("add.", "add"), ("sub.", "sub"), ("mul.lo.", "mul_lo"), ("div.", "div"), ("rem.", "rem")];

/// As PTX has the bits of a register, and as the model names those instructions.
const LOGICAL: [(&str, &str); 3] = [("and.", "bits_and"), ("or.", "bits_or"), ("xor.", "bits_xor")];

const COMPARISONS: [(&str, &str); 6] = [("eq", "is_eq"), ("ne", "is_ne"), ("lt", "is_lt"), ("le", "is_le"), ("gt", "is_gt"), ("ge", "is_ge")];

const FLOAT_COMPARISONS: [(&str, &str); 7] =
    [("eq", "eq_f64"), ("neu", "neu_f64"), ("lt", "lt_f64"), ("le", "le_f64"), ("gt", "gt_f64"), ("ge", "ge_f64"), ("nan", "nan_f64")];

/// PTX's integer types, and MIR's names for them, which the model has.
const TYPES: [(&str, &str); 8] =
    [("u8", "u8"), ("u16", "u16"), ("u32", "u32"), ("u64", "u64"), ("s8", "i8"), ("s16", "i16"), ("s32", "i32"), ("s64", "i64")];

fn found(table: &[(&'static str, &'static str)], text: &str) -> Option<&'static str> {
    for (own, name) in table {
        if *own == text {
            return Some(*name);
        }
    }
    None
}

/// One of 32 or 64 bits, which instructions compute with.
fn computed_type(suffix: &str) -> Option<&'static str> {
    if suffix.ends_with("32") || suffix.ends_with("64") { found(&TYPES, suffix) } else { None }
}

/// What the model calls an instruction with two sources.
fn operation(op: &str) -> Option<String> {
    for (prefix, name) in ARITHMETIC {
        if let Some(ty) = op.strip_prefix(prefix).and_then(|it| computed_type(it)) {
            return Some(format!("(arithmetic {} {})", name, ty));
        }
    }
    if op == "mul.hi.u64" {
        return Some(String::from("mul_hi_u64"));
    }
    for (prefix, name) in LOGICAL {
        if let Some(bits) = op.strip_prefix(prefix) {
            if bits == "b32" || bits == "b64" {
                return Some(format!("(logical {} {})", name, bits));
            }
        }
    }
    if op == "shl.b32" || op == "shl.b64" {
        return Some(format!("(shl {})", op.trim_start_matches("shl.")));
    }
    if let Some(ty) = op.strip_prefix("shr.").and_then(|it| computed_type(it)) {
        return Some(format!("(shr {})", ty));
    }
    let (comparison, ty) = op.strip_prefix("setp.")?.split_once(".")?;
    if ty == "f64" {
        return Some(format!("(compare_f64 {})", found(&FLOAT_COMPARISONS, comparison)?));
    }
    if ty == "f32" {
        return Some(format!("(compare_f32 {})", found(&FLOAT_COMPARISONS, comparison)?));
    }
    Some(format!("(compare {} {})", found(&COMPARISONS, comparison)?, computed_type(ty)?))
}

/// What a load or a store has in memory, by its suffix.
fn item(suffix: &str) -> Option<String> {
    if suffix == "f64" {
        return Some(String::from("real"));
    }
    if suffix == "f32" {
        return Some(String::from("real_f32"));
    }
    Some(format!("(integer {})", found(&TYPES, suffix)?))
}

/// Of two `.f64` or, with the same names, of two `.f32`.
const FLOAT_OPERATIONS: [(&str, &str, &str); 8] = [
    ("add.rn.f64", "binary_f64", "add_f64"),
    ("sub.rn.f64", "binary_f64", "sub_f64"),
    ("mul.rn.f64", "binary_f64", "mul_f64"),
    ("div.rn.f64", "binary_f64", "div_f64"),
    ("add.rn.f32", "binary_f32", "add_f64"),
    ("sub.rn.f32", "binary_f32", "sub_f64"),
    ("mul.rn.f32", "binary_f32", "mul_f64"),
    ("div.rn.f32", "binary_f32", "div_f64"),
];

/// How many lines a function has that is very long.
const LONG: usize = 2000;

/// The file for a function and all that it calls, in the order of the .ptx file, with the tables that they read. Fails if the model of PTX has no such instruction.
/// `entry` has the name of the entry around the first of them, that function's name in the .ptx file and what it gives. The entry is a
/// template, refinement/src/Entry.antt has it, and these three say which one it is.
pub fn write(parts: &Vec<Part<'_>>, tables: &Vec<Table<'_>>, entry: Option<(&str, &str, &str)>) -> Result<String, String> {
    let mut out = String::from("-- Written by rattle-ptx: that the PTX of these functions does what their MIR says. See refinement/README.md.\n");
    for part in parts {
        out.push_str(format!("--   {}\n", part.path).as_str());
    }
    out.push_str(HEAD);
    let mut names: Vec<String> = Vec::new();
    for part in parts {
        let name = format!("claim_{}", names.len());
        out.push_str(claim(name.as_str(), part)?.as_str());
        names.push(name);
    }
    out.push_str(format!("abbrev pub claims : List Claim\nclaims = [ {} ]\n", names.join(", ")).as_str());
    let mut found: Vec<String> = Vec::new();
    for table in tables {
        found.push(self::table(table)?);
    }
    let list = if found.is_empty() { String::from("[]") } else { format!("[ {} ]", found.join(", ")) };
    out.push_str(format!("\nabbrev pub tables : List Table\ntables = {}\n", list).as_str());
    out.push_str("\n-- What the checker says of the code. It takes the most time, so it is asked once.\n");
    out.push_str("accepted : accepts_claims Given.functions Given.types tables claims ≡ true\n");
    out.push_str(UNFOLDING);
    out.push_str("accepted = refl\n\npub theorem : Refines Given.ptx Given.functions Given.types\n");
    out.push_str(UNFOLDING);
    // For a very long function, AnTT would run the checker again to find the types, past its limit of steps. With the types given, it says less
    // exactly what is wrong with a wrong proof, so only such a function has them.
    let longest = parts.iter().map(|part| part.text.lines().count()).max().unwrap_or(0);
    let given = if longest > LONG { " {type_bytes = Given.types}" } else { "" };
    out.push_str(format!("theorem = refines Given.functions{} tables claims Given.others refl accepted refl λ _ _. refl\n", given).as_str());
    if let Some((name, callee, result)) = entry {
        out.push_str("\n-- And that each thread of a launch computes its index, calls the kernel with it, and stores the result.\n");
        out.push_str("pub entry_theorem : RunsKernel Given.ptx Given.functions Given.types\n");
        out.push_str(UNFOLDING);
        out.push_str("entry_theorem =\n    runs_kernel Given.functions Given.types tables claims");
        out.push_str(format!(" \"{}\" \"{}\" {} Given.others Given.others_too\n", name, callee, result).as_str());
        out.push_str("      refl refl refl accepted refl refl λ _ _. refl\n");
        // `RunsKernel` says that there is an entry for one of the functions. Whoever uses it has to know which.
        out.push_str("\n-- Those are these tables and functions, and this is the function that the entry calls.\n");
        out.push_str("pub entry_names : IsNamed Given.functions Given.types tables claims");
        out.push_str(format!(" \"{}\" \"{}\" {} entry_theorem\n", name, callee, result).as_str());
        out.push_str(UNFOLDING.replacen("unfolding ", "unfolding entry_theorem ", 1).as_str());
        out.push_str("entry_names =\n    is_named Given.functions Given.types tables claims");
        out.push_str(format!(" \"{}\" \"{}\" {} Given.others Given.others_too\n", name, callee, result).as_str());
        out.push_str("      refl refl refl accepted refl refl λ _ _. refl\n");
    }
    Ok(out)
}

fn claim(name: &str, part: &Part<'_>) -> Result<String, String> {
    let mut lines = part.text.lines();
    let mut header = "";
    while let Some(line) = lines.next() {
        if line.starts_with(".func ") {
            header = line;
            break;
        }
    }
    let Some(rest) = header.strip_prefix(".func ") else {
        return no("this header", header);
    };
    // A function with no result has none in its header.
    let (result, rest) = match rest.strip_prefix("(") {
        Some(rest) => {
            let Some((result, rest)) = rest.split_once(") ") else {
                return no("this header", header);
            };
            (format!("some ({})", kind(result, "retval")?), rest)
        }
        None => (String::from("none"), rest),
    };
    let Some((function, rest)) = rest.split_once("(") else {
        return no("this header", header);
    };
    let mut parameters: Vec<String> = Vec::new();
    if rest != ")" {
        for parameter in rest.trim_end_matches(')').split(", ") {
            let expected = format!("p{}", parameters.len());
            parameters.push(kind(parameter, expected.as_str())?);
        }
    }
    let mut counts = [String::from("0"), String::from("0"), String::from("0"), String::from("0"), String::from("0"), String::from("0")];
    let mut body: Vec<String> = Vec::new();
    let mut frame = String::from("0");
    // The `.param` variables that are one number, and not a struct's bytes.
    let mut numbers: Vec<&str> = Vec::new();
    for variable in header.trim_end_matches(')').split(".param ") {
        remember(variable.split(")").next().unwrap_or("").trim_end_matches(", "), &mut numbers);
    }
    while let Some(line) = lines.next() {
        if line == "{" || line == "}" || line.is_empty() {
            continue;
        }
        let line = line.trim();
        let count = |prefix: &str| line.strip_prefix(prefix).map(|it| String::from(it.trim_end_matches(">;")));
        if let Some(size) = line.strip_prefix(".local .align 16 .b8 __frame[") {
            frame = String::from(size.trim_end_matches("];"));
        } else if let Some(count) = count(".reg .pred %p<") {
            counts[0] = count;
        } else if let Some(count) = count(".reg .b32 %r<") {
            counts[1] = count;
        } else if let Some(count) = count(".reg .b64 %rd<") {
            counts[2] = count;
        } else if let Some(count) = count(".reg .f64 %fd<") {
            counts[3] = count;
        } else if let Some(count) = count(".reg .b16 %rs<") {
            counts[4] = count;
        } else if let Some(count) = count(".reg .f32 %f<") {
            counts[5] = count;
        } else {
            let line = line.trim_end_matches(';');
            if let Some(variable) = line.strip_prefix(".param ") {
                remember(variable, &mut numbers);
            }
            if line.contains("$Bulk") {
                return no("a bulk copy, fill or comparison", line);
            }
            if line.starts_with("add.cc.u64 ") {
                body.push(sum(line, lines.next().unwrap_or("").trim().trim_end_matches(';'))?);
                continue;
            }
            if line.starts_with("isspacep.local ") {
                body.push(stack_check(line, lines.next().unwrap_or("").trim().trim_end_matches(';'))?);
                continue;
            }
            body.push(instruction(line, &numbers)?);
        }
    }

    let mut out = format!("-- {}\nabbrev pub {} : Claim\n{} = record {{\n", part.path, name, name);
    out.push_str(format!("  id = {};\n  generic_args = [ {} ];\n", part.id, part.generic_args.join(", ")).replace("[  ]", "[]").as_str());
    out.push_str(format!("  code = record {{\n    name = \"{}\";\n    result = {};\n", function, result).as_str());
    out.push_str(format!("    parameters = [ {} ];\n", parameters.join(", ")).replace("[  ]", "[]").as_str());
    out.push_str(format!("    frame = {};\n", frame).as_str());
    out.push_str(format!("    p_count = {};\n    rs_count = {};\n    r_count = {};\n    rd_count = {};\n    fd_count = {};\n    f_count = {};\n", counts[0], counts[4], counts[1], counts[2], counts[3], counts[5]).as_str());
    out.push_str(format!("    body = [\n      {}\n    ];\n  }};\n", body.join(",\n      ")).as_str());
    let mut registers: Vec<String> = Vec::new();
    for place in part.places {
        registers.push(write_place(place));
    }
    // The pointer to the frame is kept as a local that MIR doesn't have.
    if frame != "0" {
        registers.push(String::from("single (a_pointer, 0)"));
    }
    // So are the zeros that a loop with a call adds. The code makes them from the thread's number, first of all.
    let begin = if frame != "0" { 2 } else { 0 };
    let made = (body.get(begin).and_then(|it| it.strip_prefix("read_thread ")), body.get(begin + 3).and_then(|it| it.strip_prefix("convert u64 u32 ")));
    if let (Some(narrow), Some(wide)) = made {
        if frame == "0" {
            registers.push(String::from("unknown"));
        }
        registers.push(format!("single (an_integer u32, {})", narrow));
        registers.push(format!("single (an_integer u64, {})", wide.split(' ').next().unwrap_or("")));
    }
    // The registers of each local of MIR.
    out.push_str(format!("  places = [\n    {}\n  ];\n}}\n\n", registers.join(",\n    ")).as_str());
    Ok(out)
}

/// Notes whether a `.param` variable is one number, by its declaration without `.param`. Each call has its own `a0` and `r`.
fn remember<'t>(variable: &'t str, numbers: &mut Vec<&'t str>) {
    let name = variable.split(" ").last().unwrap_or("").split("[").next().unwrap_or("");
    let mut others: Vec<&'t str> = Vec::new();
    for number in numbers.iter() {
        if *number != name {
            others.push(*number);
        }
    }
    if !variable.ends_with("]") {
        others.push(name);
    }
    *numbers = others;
}

/// How a `.param` variable of this name is declared.
fn kind(text: &str, name: &str) -> Result<String, String> {
    let Some(rest) = text.strip_prefix(".param .") else {
        return no("this parameter or result", text);
    };
    if let Some(rest) = rest.strip_prefix("align ") {
        if let Some((align, rest)) = rest.split_once(" .b8 ") {
            if let Some((own, size)) = rest.split_once("[") {
                if own == name {
                    return Ok(format!("block {} {}", align, size.trim_end_matches(']')));
                }
            }
        }
    } else if let Some((width, own)) = rest.split_once(" ") {
        if own == name && (width == "b32" || width == "b64" || width == "f64" || width == "f32") {
            return Ok(format!("word {}", width));
        }
    }
    no("this parameter or result", text)
}

/// A part of a `.param` variable, as `[name]` or `[name+8]`: the variable, what is there, and which part. A struct's have the type's suffix, as
/// `.u64`, and a number has `.b64` or `.b32`. A float has `.f64` or `.f32` in both, so `numbers` has the names
/// of the variables that are one number.
fn spot<'t>(text: &'t str, suffix: &str, numbers: &Vec<&str>) -> Result<(&'t str, String, String), String> {
    let inside = text.trim_start_matches('[').trim_end_matches(']');
    let (name, offset) = match inside.split_once("+") {
        Some((name, offset)) => (name, offset),
        None => (inside, "0"),
    };
    match suffix {
        "b32" if offset == "0" => Ok((name, String::from("(integer u32)"), String::from("whole"))),
        "b64" if offset == "0" => Ok((name, String::from("(integer u64)"), String::from("whole"))),
        "f64" if numbers.contains(&name) => Ok((name, String::from("real"), String::from("whole"))),
        "f32" if numbers.contains(&name) => Ok((name, String::from("real_f32"), String::from("whole"))),
        _ => match item(suffix) {
            Some(item) => Ok((name, item, format!("(field {})", offset))),
            None => no("this part of a parameter or result", text),
        },
    }
}

fn no<T>(what: &str, text: &str) -> Result<T, String> {
    Err(format!("the model of PTX in refinement/ doesn't have {}: {}", what, text))
}

/// A register's width and number.
fn register(text: &str) -> Result<(&'static str, &str), String> {
    if let Some(number) = text.strip_prefix("%rd") {
        return Ok(("b64", number));
    }
    if let Some(number) = text.strip_prefix("%p") {
        return Ok(("pred", number));
    }
    if let Some(number) = text.strip_prefix("%fd") {
        return Ok(("f64", number));
    }
    if let Some(number) = text.strip_prefix("%f") {
        return Ok(("f32", number));
    }
    if let Some(number) = text.strip_prefix("%rs") {
        return Ok(("b16", number));
    }
    match text.strip_prefix("%r") {
        Some(number) => Ok(("b32", number)),
        None => no("this register", text),
    }
}

/// `add.cc.u64` and the line after it, which has to be the `addc.u64` that takes its carry. The model has the two as one.
fn sum(line: &str, next: &str) -> Result<String, String> {
    let low: Vec<&str> = line.trim_start_matches("add.cc.u64 ").split(", ").collect();
    let Some(high) = next.strip_prefix("addc.u64 ") else {
        return no("a carry that goes anywhere else than into the next line's addc.u64", next);
    };
    let high: Vec<&str> = high.split(", ").collect();
    let mut found: Vec<&str> = Vec::new();
    for operand in [low[0], high[0], low[1], low[2], high[1], high[2]] {
        found.push(register(operand)?.1);
    }
    Ok(format!("add_u128 {}", found.join(" ")))
}

/// `isspacep.local` and the line after it, which has to trap if the answer is no. The model has the two as one.
fn stack_check(line: &str, next: &str) -> Result<String, String> {
    let Some((test, address)) = line.trim_start_matches("isspacep.local ").split_once(", ") else {
        return no("this check", line);
    };
    if next != format!("@!{} trap", test) {
        return no("a check whether an address is on the stack that doesn't trap", next);
    }
    Ok(format!("check_local {} {}", register(test)?.1, register(address)?.1))
}

fn instruction(line: &str, numbers: &Vec<&str>) -> Result<String, String> {
    if line == "ret" || line == "trap" {
        return Ok(String::from(line));
    }
    if line == "{" {
        return Ok(String::from("begin_call"));
    }
    if line == "}" {
        return Ok(String::from("end_call"));
    }
    if let Some(label) = line.strip_prefix("$L").and_then(|it| it.strip_suffix(":")) {
        return Ok(format!("label {}", label));
    }
    if let Some(label) = line.strip_prefix("bra $L") {
        return Ok(format!("bra {}", label));
    }
    if let Some((test, label)) = line.strip_prefix("@!").and_then(|it| it.split_once(" bra $L")) {
        return Ok(format!("bra_unless {} {}", register(test)?.1, label));
    }
    if let Some((test, label)) = line.strip_prefix("@").and_then(|it| it.split_once(" bra $L")) {
        return Ok(format!("bra_if {} {}", register(test)?.1, label));
    }
    if line.starts_with(".param ") {
        if let Ok(kind) = kind(line, "r") {
            return Ok(format!("declare_answer ({})", kind));
        }
        let name = line.split(" ").last().unwrap_or("").split("[").next().unwrap_or("");
        if let Some(number) = name.strip_prefix("a") {
            return Ok(format!("declare_argument {} ({})", number, kind(line, name)?));
        }
        return no("this declaration", line);
    }
    let Some((op, rest)) = line.split_once(" ") else {
        return no("this instruction", line);
    };
    if op == "call" {
        let (answers, rest) = match rest.strip_prefix("(r), ") {
            Some(rest) => (true, rest),
            None => (false, rest),
        };
        let Some((name, arguments)) = rest.split_once(", (") else {
            return no("this call", line);
        };
        let arguments = arguments.trim_end_matches(')');
        let count = if arguments.is_empty() { 0 } else { arguments.split(", ").count() };
        return Ok(format!("call \"{}\" {} {}", name, count, answers));
    }
    let operands: Vec<&str> = rest.split(", ").collect();
    if let Some(suffix) = op.strip_prefix("ld.param.") {
        let (name, item, spot) = spot(operands[1], suffix, numbers)?;
        let to = register(operands[0])?.1;
        let from = match name.strip_prefix("p") {
            Some(number) => format!("(parameter {})", number),
            None => String::from("answer"),
        };
        return Ok(format!("ld_param {} {} {} {}", item, to, from, spot));
    }
    if let Some(suffix) = op.strip_prefix("st.param.") {
        let (name, item, spot) = spot(operands[0], suffix, numbers)?;
        let from = register(operands[1])?.1;
        let to = match name.strip_prefix("a") {
            Some(number) => format!("(argument {})", number),
            None => String::from("retval"),
        };
        return Ok(format!("st_param {} {} {} {}", item, from, to, spot));
    }
    if op == "selp.b32" && operands.len() == 4 && operands[1] == "1" && operands[2] == "0" {
        return Ok(format!("selp_1_0 {} {}", register(operands[0])?.1, register(operands[3])?.1));
    }
    if (op == "selp.b32" || op == "selp.b64") && operands.len() == 4 && operands[1] == "0" && operands[2].starts_with("%") {
        let (width, to) = register(operands[0])?;
        return Ok(format!("selp_0 {} {} {} {}", width, to, register(operands[2])?.1, register(operands[3])?.1));
    }
    if op == "selp.b32" && operands.len() == 4 && operands[1] == "1" && operands[2].starts_with("%") {
        return Ok(format!("selp_1 {} {} {}", register(operands[0])?.1, register(operands[2])?.1, register(operands[3])?.1));
    }
    if op == "setp.eq.b32" && operands.len() == 3 && operands[2].starts_with("0x") {
        return Ok(format!("setp_eq_b32 {} {} (digits {})", register(operands[0])?.1, register(operands[1])?.1, operands[2]));
    }
    if op == "selp.b64" && operands.len() == 4 && operands[1].starts_with("%") && operands[2].starts_with("%") {
        let (to, one, other) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1);
        return Ok(format!("selp_b64 {} {} {} {}", to, one, other, register(operands[3])?.1));
    }
    if op == "sub.u32" && operands[1].starts_with(|it: char| it.is_ascii_digit()) && operands[2].starts_with("%") {
        return Ok(format!("sub_from_u32 {} {} {}", register(operands[0])?.1, operands[1], register(operands[2])?.1));
    }
    if let Some(item) = op.strip_prefix("ld.").and_then(|it| item(it)) {
        let to = register(operands[0])?.1;
        let place = operands[1].trim_start_matches('[').trim_end_matches(']');
        let (base, offset) = match place.split_once("+") {
            Some((base, offset)) => (base, offset),
            None => (place, "0"),
        };
        if offset.starts_with("-") {
            return no("a negative offset", line);
        }
        let (_, address) = register(base)?;
        return Ok(format!("ld {} {} {} {}", item, to, address, offset));
    }
    if let Some(item) = op.strip_prefix("st.").and_then(|it| item(it)) {
        let from = register(operands[1])?.1;
        let place = operands[0].trim_start_matches('[').trim_end_matches(']');
        let (base, offset) = match place.split_once("+") {
            Some((base, offset)) => (base, offset),
            None => (place, "0"),
        };
        let (_, address) = register(base)?;
        return Ok(format!("st {} {} {} {}", item, from, address, offset));
    }
    if op == "mov.u64" && operands[1] == "__frame" {
        return Ok(format!("address_of_frame {}", register(operands[0])?.1));
    }
    if op == "cvta.local.u64" {
        return Ok(format!("local_to_generic {} {}", register(operands[0])?.1, register(operands[1])?.1));
    }
    if let Some(types) = op.strip_prefix("cvt.") {
        let (to, from) = (register(operands[0])?.1, register(operands[1])?.1);
        if let Some(ty) = types.strip_prefix("rn.f64.").and_then(|it| computed_type(it)) {
            return Ok(format!("integer_to_f64 {} {} {}", ty, to, from));
        }
        if let Some(ty) = types.strip_prefix("rzi.sat.").and_then(|it| it.strip_suffix(".f64")).and_then(|it| found(&TYPES, it)) {
            return Ok(format!("saturate_f64 {} {} {}", ty, to, from));
        }
        match types {
            "f64.f32" => return Ok(format!("f32_to_f64 {} {}", to, from)),
            "rn.f32.f64" => return Ok(format!("f64_to_f32 {} {}", to, from)),
            _ => {}
        }
        if let Some(ty) = types.strip_prefix("rn.f32.").and_then(|it| computed_type(it)) {
            return Ok(format!("integer_to_f32 {} {} {}", ty, to, from));
        }
        if let Some(ty) = types.strip_prefix("rzi.sat.").and_then(|it| it.strip_suffix(".f32")).and_then(|it| found(&TYPES, it)) {
            return Ok(format!("saturate_f32 {} {} {}", ty, to, from));
        }
        if let Some((to_type, from_type)) = types.split_once(".") {
            if let (Some(to_type), Some(from_type)) = (found(&TYPES, to_type), found(&TYPES, from_type)) {
                return Ok(format!("convert {} {} {} {}", to_type, from_type, to, from));
            }
        }
        return no("this instruction", line);
    }
    // The name of a table. `.local` memory has a name too, and the model has none.
    if op == "mov.u64" && operands[1].starts_with("s_") {
        return Ok(format!("address_of_global {} \"{}\"", register(operands[0])?.1, operands[1]));
    }
    if op == "cvta.global.u64" {
        return Ok(format!("global_to_generic {} {}", register(operands[0])?.1, register(operands[1])?.1));
    }
    if op == "mad.lo.u64" && operands.len() == 4 && operands[2].starts_with(|it: char| it.is_ascii_digit()) {
        let (to, left, addend) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[3])?.1);
        return Ok(format!("mad_lo_u64 {} {} {} {}", to, left, operands[2], addend));
    }
    if op == "mad.lo.u64" && operands.len() == 4 && operands[2].starts_with("%") {
        let (to, left, right, addend) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1, register(operands[3])?.1);
        return Ok(format!("mad_lo_u64_of {} {} {} {}", to, left, right, addend));
    }
    if op == "mad.lo.u32" && operands.len() == 4 {
        let (to, left, right, addend) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1, register(operands[3])?.1);
        return Ok(format!("mad_lo_u32 {} {} {} {}", to, left, right, addend));
    }
    if op == "mov.u32" && operands[1] == "%tid.x" {
        return Ok(format!("read_thread {}", register(operands[0])?.1));
    }
    if op == "mov.b32" || op == "mov.b64" || op == "mov.f64" || op == "mov.f32" {
        let (width, to) = register(operands[0])?;
        if operands[1].starts_with("0x") {
            return Ok(format!("mov_constant {} {} (digits {})", width, to, operands[1]));
        }
        if let Some(bits) = operands[1].strip_prefix("0d").or_else(|| operands[1].strip_prefix("0f")) {
            return Ok(format!("mov_constant {} {} (digits 0x{})", width, to, bits));
        }
        if operands[1].starts_with(|it: char| it.is_ascii_digit()) {
            return Ok(format!("mov_constant {} {} (decimal {})", width, to, operands[1]));
        }
        let (from_width, from) = register(operands[1])?;
        // Between a float and its bits, `mov.b64` has one register of each kind.
        return match (op, width, from_width) {
            ("mov.b32", "b32", "b32") | ("mov.b64", "b64", "b64") | ("mov.f64", "f64", "f64") | ("mov.f32", "f32", "f32") => Ok(format!("mov {} {} {}", width, to, from)),
            ("mov.b64", "b64", "f64") => Ok(format!("mov_b64_f64 {} {}", to, from)),
            ("mov.b64", "f64", "b64") => Ok(format!("mov_f64_b64 {} {}", to, from)),
            ("mov.b32", "b32", "f32") => Ok(format!("mov_b32_f32 {} {}", to, from)),
            ("mov.b32", "f32", "b32") => Ok(format!("mov_f32_b32 {} {}", to, from)),
            _ => no("this instruction", line),
        };
    }
    if let Some(name) = operation(op) {
        let (to, left) = (register(operands[0])?.1, register(operands[1])?.1);
        if operands[2].starts_with("%") {
            return Ok(format!("binary {} {} {} {}", name, to, left, register(operands[2])?.1));
        }
        if operands[2].starts_with("-") {
            return no("a negative constant", line);
        }
        let constant = if operands[2].starts_with("0x") { "digits" } else { "decimal" };
        return Ok(format!("binary_constant {} {} {} ({} {})", name, to, left, constant, operands[2]));
    }
    if op == "sqrt.rn.f64" {
        return Ok(format!("sqrt_f64 {} {}", register(operands[0])?.1, register(operands[1])?.1));
    }
    if op == "sqrt.rn.f32" {
        return Ok(format!("sqrt_f32 {} {}", register(operands[0])?.1, register(operands[1])?.1));
    }
    if op == "fma.rn.f64" || op == "fma.rn.f32" {
        let (to, left, right, addend) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1, register(operands[3])?.1);
        let name = if op == "fma.rn.f64" { "fma_f64" } else { "fma_f32" };
        return Ok(format!("{} {} {} {} {}", name, to, left, right, addend));
    }
    for (text, instruction, name) in FLOAT_OPERATIONS {
        if op == text {
            let (to, left, right) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1);
            return Ok(format!("{} {} {} {} {}", instruction, name, to, left, right));
        }
    }
    no("this instruction", line)
}
