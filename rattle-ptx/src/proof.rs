// The AnTT file that proves one function: its PTX as a term, the registers of each MIR local, and the claim
// that refinement/src/Checker.antt accepts them. Nothing here has to be trusted. AnTT prints the term and
// compares it with the .ptx file, decodes the MIR itself, and runs the checker, which is proved. So a mistake
// here, or in the PTX, makes that file fail to check.

/// Where a MIR local or a field of one is: in a register, which has 64 bits or 32, or in those of its fields. Unknown if
/// it has no value, or one that the proofs don't have yet.
pub enum Place {
    Unknown,
    Single(bool, u32),
    Struct(Vec<Place>),
}

fn write_place(place: &Place) -> String {
    match place {
        Place::Unknown => String::from("unknown"),
        Place::Single(wide, number) => format!("single ({}, {})", if *wide { "b64" } else { "b32" }, number),
        Place::Struct(fields) => {
            let mut parts: Vec<String> = Vec::new();
            for field in fields {
                parts.push(write_place(field));
            }
            format!("struct 0 (to_trees [ {} ])", parts.join(", "))
        }
    }
}

const HEAD: &str = "
use Rattle.mir.specs.Bodies
use Rattle.mir.specs.Internal.Grammar
use Rattle.mir.specs.Internal.Nesting
use Rattle.mir.specs.Internal.Parser
use Rattle.mir.specs.Internal.Shape
use Rattle.mir.specs.Internal.Shapes
use Rattle.mir.specs.Internal.Sound
from RattlePtx.Checker use Places, single, struct, to_trees, unknown
from RattlePtx.Proved use refines
from RattlePtx.Statement use Refines
from RattlePtx.Syntax use
    Function, add_u64, and_b32, b32, b64, binary, cvt_u64_u32, div_u64, ld, ld_param, mov, mov_constant,
    mul_lo_u64, rem_u32, ret, shr_u32, st_param, trap, xor_b32
use RattlePtxFiles as Given
from std.List use [], ◌∷◌
from std.Path use refl

";

// AnTT runs upstream's decoder of MIR, so it has to look inside.
const THEOREM: &str = "
pub theorem : Refines Given.ptx Given.mir Given.types
unfolding Parser.return Parser.◌>>=◌ Parser.take_bytes Parser.byte Parser.four_bytes Parser.u32
    Parser.u64 Parser.counted_bytes Parser.one_of Parser.option Parser.raw Parser.list Parser.items
    Shape.end Shape.both Shape.one_of Shape.option Shape.bool Shape.has_u32 Shape.has_counted
    Shape.has_raw Shape.u32 Shape.u64 Shape.inner Shape.list Shape.accepts_all Sound.is_sound
    Bodies.body_of Nesting.nested Grammar.int_ty Grammar.ty Grammar.mode Grammar.binary_op
    Grammar.operand Grammar.place Grammar.projection Grammar.rvalue Grammar.statement Grammar.term
    Grammar.generics Grammar.entry Grammar.function Grammar.repr Grammar.type_definition
    Grammar.declaration Shapes.int_ty Shapes.ty Shapes.mode Shapes.binary_op Shapes.operand
    Shapes.place Shapes.projection Shapes.rvalue Shapes.statement Shapes.term Shapes.generics
    Shapes.entry Shapes.function Shapes.repr Shapes.type_definition Shapes.declaration
theorem = refines {before = Given.before} {after = Given.after} code places refl refl
";

const OPERATIONS: [(&str, &str); 7] = [
    ("add.u64", "add_u64"),
    ("mul.lo.u64", "mul_lo_u64"),
    ("div.u64", "div_u64"),
    ("rem.u32", "rem_u32"),
    ("shr.u32", "shr_u32"),
    ("and.b32", "and_b32"),
    ("xor.b32", "xor_b32"),
];

/// The file for a function, given its text in the .ptx file. Fails if the model of PTX has no such instruction.
pub fn write(function: &str, text: &str, places: &Vec<Place>) -> Result<String, String> {
    let mut lines = text.lines();
    let mut header = "";
    while let Some(line) = lines.next() {
        if line.starts_with(".func ") {
            header = line;
            break;
        }
    }
    let Some(rest) = header.strip_prefix(".func (.param .") else {
        return no("a function with no result", header);
    };
    let Some((result, rest)) = rest.split_once(" retval) ") else {
        return no("a result that isn't a number", header);
    };
    let Some((name, rest)) = rest.split_once("(") else {
        return no("this header", header);
    };
    let mut parameters: Vec<String> = Vec::new();
    for parameter in rest.trim_end_matches(')').split(", ") {
        match parameter.strip_prefix(".param .").and_then(|it| it.split_once(" ")) {
            Some((width, _)) if is_width(width) => parameters.push(String::from(width)),
            _ => return no("this parameter", parameter),
        }
    }
    if !is_width(result) {
        return no("this result", result);
    }
    let mut counts = [String::from("0"), String::from("0")];
    let mut body: Vec<String> = Vec::new();
    for line in lines {
        let line = line.trim();
        if line == "{" || line == "}" || line.is_empty() {
            continue;
        }
        let line = line.trim_end_matches(';');
        if let Some(count) = line.strip_prefix(".reg .b32 %r<") {
            counts[0] = String::from(count.trim_end_matches('>'));
        } else if let Some(count) = line.strip_prefix(".reg .b64 %rd<") {
            counts[1] = String::from(count.trim_end_matches('>'));
        } else {
            body.push(instruction(line)?);
        }
    }

    let mut out = format!("-- Written by rattle-ptx: that the PTX of `{}` does what its MIR says. See refinement/README.md.\n", function);
    out.push_str(HEAD);
    out.push_str("abbrev pub code : Function\ncode = record {\n");
    out.push_str(format!("  name = \"{}\";\n  result = {};\n", name, result).as_str());
    out.push_str(format!("  parameters = [ {} ];\n", parameters.join(", ")).as_str());
    out.push_str(format!("  r_count = {};\n  rd_count = {};\n", counts[0], counts[1]).as_str());
    out.push_str(format!("  body = [\n    {}\n  ];\n}}\n", body.join(",\n    ")).as_str());
    let mut registers: Vec<String> = Vec::new();
    for place in places {
        registers.push(write_place(place));
    }
    out.push_str("\n-- The registers of each local of MIR.\nabbrev pub places : Places\n");
    out.push_str(format!("places = [\n    {}\n  ]\n", registers.join(",\n    ")).as_str());
    out.push_str(THEOREM);
    Ok(out)
}

fn no<T>(what: &str, text: &str) -> Result<T, String> {
    Err(format!("the model of PTX in refinement/ doesn't have {}: {}", what, text))
}

fn is_width(text: &str) -> bool {
    text == "b32" || text == "b64"
}

/// A register's width and number.
fn register(text: &str) -> Result<(&'static str, &str), String> {
    if let Some(number) = text.strip_prefix("%rd") {
        return Ok(("b64", number));
    }
    match text.strip_prefix("%rs") {
        None => match text.strip_prefix("%r") {
            Some(number) => Ok(("b32", number)),
            None => no("this register", text),
        },
        Some(_) => no("this register", text),
    }
}

fn instruction(line: &str) -> Result<String, String> {
    if line == "ret" || line == "trap" {
        return Ok(String::from(line));
    }
    let Some((op, rest)) = line.split_once(" ") else {
        return no("this instruction", line);
    };
    let operands: Vec<&str> = rest.split(", ").collect();
    if op == "ld.param.b32" || op == "ld.param.b64" {
        let (width, to) = register(operands[0])?;
        let parameter = operands[1].trim_start_matches("[p").trim_end_matches(']');
        return Ok(format!("ld_param {} {} {}", width, to, parameter));
    }
    if op == "st.param.b32" || op == "st.param.b64" {
        let (width, from) = register(operands[1])?;
        return Ok(format!("st_param {} {}", width, from));
    }
    if op == "ld.u32" || op == "ld.u64" {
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
    if op == "mov.b32" || op == "mov.b64" {
        let (width, to) = register(operands[0])?;
        if operands[1].starts_with("0x") {
            return Ok(format!("mov_constant {} {} {}", width, to, operands[1]));
        }
        return Ok(format!("mov {} {} {}", width, to, register(operands[1])?.1));
    }
    for (text, name) in OPERATIONS {
        if op == text {
            let (to, left, right) = (register(operands[0])?.1, register(operands[1])?.1, register(operands[2])?.1);
            return Ok(format!("binary {} {} {} {}", name, to, left, right));
        }
    }
    no("this instruction", line)
}
