// The AnTT file that proves a function and all that it calls: for each its PTX as a term, the registers of each MIR
// local, and the claim that refinement/src/Checker.antt accepts them. Nothing here has to be trusted. AnTT prints the
// terms and compares them with the .ptx file, decodes the MIR itself, and runs the checker, which is proved. So a mistake
// here, or in the PTX, makes that file fail to check.

/// Where a MIR local or a field of one is: in a register, whose width is `b32`, `b64` or `f64`, or in those of its fields. Unknown if
/// it has no value, or one that the proofs don't have yet.
pub enum Place {
    Unknown,
    Single(&'static str, u32),
    Struct(Vec<Place>),
}

fn write_place(place: &Place) -> String {
    match place {
        Place::Unknown => String::from("unknown"),
        Place::Single(width, number) => format!("single ({}, {})", width, number),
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

const HEAD: &str = "
use Rattle.mir.specs.Bodies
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
from RattlePtx.Checker use single, struct, to_trees, unknown
from RattlePtx.Proved use Claim, refines
from RattlePtx.Statement use Refines
from RattlePtx.Syntax use
    add_constant, add_f64, add_u64, and_b32, and_b64, answer, argument, b32, b64, begin_call, binary, binary_f64, bit_constant,
    block, call, cvt_u64_u32, declare_answer, declare_argument, div_f64, div_u64, end_call, eq_u64, f64, field, fma_f64,
    ld, ld_param, mov, mov_b64_f64, mov_constant, mov_f64_b64, mul_f64, mul_lo_u64, parameter, pred, rem_u32, ret, retval,
    selp_1_0, shr_u32, sqrt_f64, st_param, sub_f64, trap, whole, word, xor_b32, xor_b64
use RattlePtxFiles as Given
from std.List use List, [], ◌∷◌
from std.Path use refl

";

// AnTT runs upstream's decoder of MIR, so it has to look inside.
const THEOREM: &str = "
pub theorem : Refines Given.ptx Given.functions Given.types
unfolding Parser.return Parser.◌>>=◌ Parser.take_bytes Parser.byte Parser.four_bytes Parser.u32 Parser.u64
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
    Shapes.ordering Shapes.intrinsic Shapes.mask Shapes.vector_op Shapes.abort_kind Shapes.arm
";

const OPERATIONS: [(&str, &str); 8] = [
    ("add.u64", "add_u64"),
    ("mul.lo.u64", "mul_lo_u64"),
    ("div.u64", "div_u64"),
    ("rem.u32", "rem_u32"),
    ("shr.u32", "shr_u32"),
    ("and.b32", "and_b32"),
    ("xor.b32", "xor_b32"),
    ("setp.eq.u64", "eq_u64"),
];

const FLOAT_OPERATIONS: [(&str, &str); 4] = [
    ("add.rn.f64", "add_f64"),
    ("sub.rn.f64", "sub_f64"),
    ("mul.rn.f64", "mul_f64"),
    ("div.rn.f64", "div_f64"),
];

/// The file for a function and all that it calls, in the order of the .ptx file. Fails if the model of PTX has no such instruction.
pub fn write(parts: &Vec<Part<'_>>) -> Result<String, String> {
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
    out.push_str(THEOREM);
    out.push_str("theorem = refines Given.functions claims Given.others refl refl\n");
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
    let Some(rest) = header.strip_prefix(".func (") else {
        return no("a function with no result", header);
    };
    let Some((result, rest)) = rest.split_once(") ") else {
        return no("this header", header);
    };
    let result = kind(result, "retval")?;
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
    let mut counts = [String::from("0"), String::from("0"), String::from("0"), String::from("0")];
    let mut body: Vec<String> = Vec::new();
    // The `.param` variables that are one number, and not a struct's bytes.
    let mut numbers: Vec<&str> = Vec::new();
    for variable in header.trim_end_matches(')').split(".param ") {
        remember(variable.split(")").next().unwrap_or("").trim_end_matches(", "), &mut numbers);
    }
    for line in lines {
        if line == "{" || line == "}" || line.is_empty() {
            continue;
        }
        let line = line.trim();
        let count = |prefix: &str| line.strip_prefix(prefix).map(|it| String::from(it.trim_end_matches(">;")));
        if let Some(count) = count(".reg .pred %p<") {
            counts[0] = count;
        } else if let Some(count) = count(".reg .b32 %r<") {
            counts[1] = count;
        } else if let Some(count) = count(".reg .b64 %rd<") {
            counts[2] = count;
        } else if let Some(count) = count(".reg .f64 %fd<") {
            counts[3] = count;
        } else {
            let line = line.trim_end_matches(';');
            if let Some(variable) = line.strip_prefix(".param ") {
                remember(variable, &mut numbers);
            }
            body.push(instruction(line, &numbers)?);
        }
    }

    let mut out = format!("-- {}\nabbrev pub {} : Claim\n{} = record {{\n", part.path, name, name);
    out.push_str(format!("  id = {};\n  generic_args = [ {} ];\n", part.id, part.generic_args.join(", ")).replace("[  ]", "[]").as_str());
    out.push_str(format!("  code = record {{\n    name = \"{}\";\n    result = {};\n", function, result).as_str());
    out.push_str(format!("    parameters = [ {} ];\n", parameters.join(", ")).replace("[  ]", "[]").as_str());
    out.push_str(format!("    p_count = {};\n    r_count = {};\n    rd_count = {};\n    fd_count = {};\n", counts[0], counts[1], counts[2], counts[3]).as_str());
    out.push_str(format!("    body = [\n      {}\n    ];\n  }};\n", body.join(",\n      ")).as_str());
    let mut registers: Vec<String> = Vec::new();
    for place in part.places {
        registers.push(write_place(place));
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
        if own == name && (width == "b32" || width == "b64" || width == "f64") {
            return Ok(format!("word {}", width));
        }
    }
    no("this parameter or result", text)
}

/// A part of a `.param` variable, as `[name]` or `[name+8]`: the variable, and which part. A struct's have `.u64`
/// and `.u32`, and a number has `.b64` or `.b32`. A float has `.f64` in both, so `numbers` has the names
/// of the variables that are one number.
fn spot<'t>(text: &'t str, suffix: &str, numbers: &Vec<&str>) -> Result<(&'t str, &'static str, String), String> {
    let inside = text.trim_start_matches('[').trim_end_matches(']');
    let (name, offset) = match inside.split_once("+") {
        Some((name, offset)) => (name, offset),
        None => (inside, "0"),
    };
    match suffix {
        "b32" if offset == "0" => Ok((name, "b32", String::from("whole"))),
        "b64" if offset == "0" => Ok((name, "b64", String::from("whole"))),
        "f64" if numbers.contains(&name) => Ok((name, "f64", String::from("whole"))),
        "f64" => Ok((name, "f64", format!("(field {})", offset))),
        "u32" => Ok((name, "b32", format!("(field {})", offset))),
        "u64" => Ok((name, "b64", format!("(field {})", offset))),
        _ => no("this part of a parameter or result", text),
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
    match text.strip_prefix("%rs") {
        None => match text.strip_prefix("%r") {
            Some(number) => Ok(("b32", number)),
            None => no("this register", text),
        },
        Some(_) => no("this register", text),
    }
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
        let Some((name, arguments)) = rest.strip_prefix("(r), ").and_then(|it| it.split_once(", (")) else {
            return no("a call with no answer", line);
        };
        let arguments = arguments.trim_end_matches(')');
        let count = if arguments.is_empty() { 0 } else { arguments.split(", ").count() };
        return Ok(format!("call \"{}\" {}", name, count));
    }
    let operands: Vec<&str> = rest.split(", ").collect();
    if let Some(suffix) = op.strip_prefix("ld.param.") {
        let (name, width, spot) = spot(operands[1], suffix, numbers)?;
        let (own, to) = register(operands[0])?;
        let from = match name.strip_prefix("p") {
            Some(number) => format!("(parameter {})", number),
            None => String::from("answer"),
        };
        if own != width {
            return no("this instruction", line);
        }
        return Ok(format!("ld_param {} {} {} {}", width, to, from, spot));
    }
    if let Some(suffix) = op.strip_prefix("st.param.") {
        let (name, width, spot) = spot(operands[0], suffix, numbers)?;
        let (own, from) = register(operands[1])?;
        let to = match name.strip_prefix("a") {
            Some(number) => format!("(argument {})", number),
            None => String::from("retval"),
        };
        if own != width {
            return no("this instruction", line);
        }
        return Ok(format!("st_param {} {} {} {}", width, from, to, spot));
    }
    if op == "selp.b32" && operands.len() == 4 && operands[1] == "1" && operands[2] == "0" {
        return Ok(format!("selp_1_0 {} {}", register(operands[0])?.1, register(operands[3])?.1));
    }
    if op == "ld.u32" || op == "ld.u64" || op == "ld.f64" {
        let (width, to) = register(operands[0])?;
        let place = operands[1].trim_start_matches('[').trim_end_matches(']');
        let (base, offset) = match place.split_once("+") {
            Some((base, offset)) => (base, offset),
            None => (place, "0"),
        };
        if offset.starts_with("-") {
            return no("a negative offset", line);
        }
        let (_, address) = register(base)?;
        return Ok(format!("ld {} {} {} {}", width, to, address, offset));
    }
    if op == "cvt.u64.u32" {
        return Ok(format!("cvt_u64_u32 {} {}", register(operands[0])?.1, register(operands[1])?.1));
    }
    if op == "mov.b32" || op == "mov.b64" || op == "mov.f64" {
        let (width, to) = register(operands[0])?;
        if operands[1].starts_with("0x") {
            return Ok(format!("mov_constant {} {} {}", width, to, operands[1]));
        }
        if let Some(bits) = operands[1].strip_prefix("0d") {
            return Ok(format!("mov_constant {} {} 0x{}", width, to, bits));
        }
        let (from_width, from) = register(operands[1])?;
        // Between a float and its bits, `mov.b64` has one register of each kind.
        return match (op, width, from_width) {
            ("mov.b32", "b32", "b32") | ("mov.b64", "b64", "b64") | ("mov.f64", "f64", "f64") => Ok(format!("mov {} {} {}", width, to, from)),
            ("mov.b64", "b64", "f64") => Ok(format!("mov_b64_f64 {} {}", to, from)),
            ("mov.b64", "f64", "b64") => Ok(format!("mov_f64_b64 {} {}", to, from)),
            _ => no("this instruction", line),
        };
    }
    if op == "add.u64" && operands.len() == 3 && !operands[2].starts_with("%") && !operands[2].starts_with("-") {
        return Ok(format!("add_constant {} {} {}", register(operands[0])?.1, register(operands[1])?.1, operands[2]));
    }
    for (text, name) in OPERATIONS {
        if op == text {
            let (to, left, right) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1);
            return Ok(format!("binary {} {} {} {}", name, to, left, right));
        }
    }
    if op == "sqrt.rn.f64" {
        return Ok(format!("sqrt_f64 {} {}", register(operands[0])?.1, register(operands[1])?.1));
    }
    if op == "fma.rn.f64" {
        let (to, left, right, addend) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1, register(operands[3])?.1);
        return Ok(format!("fma_f64 {} {} {} {}", to, left, right, addend));
    }
    if (op == "and.b64" || op == "xor.b64") && operands[2].starts_with("0x") {
        let name = if op == "and.b64" { "and_b64" } else { "xor_b64" };
        return Ok(format!("bit_constant {} {} {} {}", name, register(operands[0])?.1, register(operands[1])?.1, operands[2]));
    }
    for (text, name) in FLOAT_OPERATIONS {
        if op == text {
            let (to, left, right) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1);
            return Ok(format!("binary_f64 {} {} {} {}", name, to, left, right));
        }
    }
    no("this instruction", line)
}
