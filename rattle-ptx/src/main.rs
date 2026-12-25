// rattle-ptx: compiles one Rattle function, and everything it calls, from MIR to PTX.
//
// The function is the body of a map kernel: `fn(context: &C, index: u32) -> T`. The PTX module
// gets an entry that runs it for every index below `n` and stores each result in `out[index]`.
//
// No theorem covers this program itself. In place of that, --proof writes an AnTT file with the PTX, which proves that
// the kernel's function and all that it calls do what their MIR says, if AnTT accepts it. See refinement/README.md.
// The MIR reader follows rattle-wasm (https://github.com/mikamika06/rattle-wasm), Apache-2.0.

mod bulk;
mod emit;
mod launch;
mod parts;
mod program;
mod proof;

use base::{ItemId, Name};
use crate::program::Program;
use encoding::{Decoder, Encode};
use file_header::Header;
use limits::CompilationConfig;
use mir::{PackedDeclaration, PackedFunction};
use std::io::Write;
use std::process::ExitCode;

const USAGE: &str = "usage: rattle-ptx --kernel PATH --entry NAME --output FILE.ptx MIR...
       rattle-ptx --kernel PATH --entry NAME --output FILE.ptx [--proof FILE.antt [--proof-of PATH]]
                  [--launch CRATE=FILE.antt] --verdict FILE

MIR is what `rattle mir` writes for each crate, which nobody has proved. The --verdict FILE is what
`rattle verdict --mir` writes: the MIR of a whole program, all of which the verdict covers.
--proof writes the proof that the kernel's function does what its MIR says, with all that it calls, for
tests/refinement/run.py to check. --proof-of names another function in place of the kernel's, one that it leads to. A proof
is refused if one of the functions has more than integers, structs of them, loads, calls, branches and returns.
--launch writes what a launch of the kernel gives, by the name of the kernel's own `ensures`, for the specs/ of CRATE,
which imports the launcher. See gpu/specs/Given.antt for what that crate has to have.";

struct Unit {
    functions: Vec<(ItemId, Name, PackedFunction)>,
    declarations: Vec<(ItemId, Name, PackedDeclaration)>,
}

fn main() -> ExitCode {
    match run() {
        Ok(code) => code,
        Err(report) => {
            let _ = std::io::stderr().write_all(format!("{}\n", report).as_bytes());
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<ExitCode, String> {
    let Ok(given) = std::env::try_args() else {
        return Err(String::from("error: can't read the arguments as UTF-8"));
    };
    let mut words: Vec<String> = Vec::new();
    for word in given.skip(1) {
        words.push(word);
    }
    let mut kernel = String::new();
    let mut entry = String::new();
    let mut output = String::new();
    let mut verdict = String::new();
    let mut proof = String::new();
    let mut proved = String::new();
    let mut launch = String::new();
    let mut inputs: Vec<String> = Vec::new();
    let mut at = 0;
    while at < words.len() {
        let word = words[at].as_str();
        if word == "--kernel" || word == "--entry" || word == "--output" || word == "--verdict" || word == "--proof" || word == "--proof-of" || word == "--launch" {
            if at + 1 >= words.len() {
                return Err(String::from(USAGE));
            }
            if word == "--kernel" {
                kernel = words[at + 1].clone();
            } else if word == "--entry" {
                entry = words[at + 1].clone();
            } else if word == "--proof" {
                proof = words[at + 1].clone();
            } else if word == "--proof-of" {
                proved = words[at + 1].clone();
            } else if word == "--launch" {
                launch = words[at + 1].clone();
            } else if word == "--verdict" {
                verdict = words[at + 1].clone();
            } else {
                output = words[at + 1].clone();
            }
            at += 2;
        } else {
            inputs.push(words[at].clone());
            at += 1;
        }
    }
    // Only a verdict has the MIR of a kernel whose contract is proved.
    if !launch.is_empty() && verdict.is_empty() {
        return Err(String::from(USAGE));
    }
    if kernel.is_empty() || entry.is_empty() || output.is_empty() || inputs.is_empty() == verdict.is_empty() {
        return Err(String::from(USAGE));
    }

    let mut limits = CompilationConfig::default();
    let mut units: Vec<Unit> = Vec::new();
    for path in &inputs {
        let (found, unit) = read_unit(path.as_str())?;
        limits = found;
        units.push(unit);
    }
    if !verdict.is_empty() {
        (limits, units) = read_verdict(verdict.as_str())?;
    }
    let mut program = Program::new(limits);
    let mut kernel_id: Option<ItemId> = None;
    for unit in &units {
        for function in &unit.functions {
            if function.1.as_str() == kernel.as_str() {
                kernel_id = Some(function.0);
            }
            program.add_function(function.0, function.1.as_str(), function.2.clone());
        }
        for declaration in &unit.declarations {
            program.add_declaration(declaration.0, declaration.1.as_str(), declaration.2.clone());
        }
    }
    let Some(kernel_id) = kernel_id else {
        return Err(format!("error: no function is named {}", kernel));
    };

    let mut compiler = emit::Compiler::new(&program);
    let text = compiler.module(kernel_id, entry.as_str())?;
    if std::fs::write(output.as_str(), text.as_bytes()).is_err() {
        return Err(format!("error: can't write {}", output));
    }
    let report = compiler.report();
    let _ = std::io::stderr().write_all(report.as_bytes());
    if compiler.unsupported_count() > 0 {
        return Ok(ExitCode::FAILURE);
    }
    if !proof.is_empty() {
        // The entry is around the kernel, so only the kernel's own proof has it.
        if proved.is_empty() {
            proved = kernel.clone();
        }
        let around = if proved == kernel { entry.as_str() } else { "" };
        let written = match compiler.proof(proved.as_str(), around) {
            Ok(written) => written,
            Err(reason) => return Err(format!("error: no proof of {}: {}", proved, reason)),
        };
        if std::fs::write(proof.as_str(), written.as_bytes()).is_err() {
            return Err(format!("error: can't write {}", proof));
        }
    }
    if !launch.is_empty() {
        let Some((owner, path)) = launch.as_str().split_once("=") else {
            return Err(String::from(USAGE));
        };
        let written = launch::launch(kernel.as_str(), owner)?;
        if std::fs::write(path, written.as_bytes()).is_err() {
            return Err(format!("error: can't write {}", path));
        }
    }
    Ok(ExitCode::SUCCESS)
}

fn read_unit(path: &str) -> Result<(CompilationConfig, Unit), String> {
    let Ok(file) = std::fs::read(path) else {
        return Err(format!("error: can't read {}", path));
    };
    let Some((header, rest)) = Header::split(file.as_slice()) else {
        return Err(damaged(path));
    };
    if header.kind != "mir".as_bytes() {
        return Err(format!("error: {} is not a MIR file, as `rattle mir` writes", path));
    }
    let Some((_, rest)) = file_header::split_versions(rest) else {
        return Err(damaged(path));
    };
    let size = encoding::to_bytes(&CompilationConfig::default()).len();
    let Some((first, rest)) = rest.split_at_checked(size) else {
        return Err(damaged(path));
    };
    let Ok(limits) = encoding::from_bytes::<CompilationConfig>(first) else {
        return Err(damaged(path));
    };
    let Ok(payload) = encoding::strip_checksum(rest) else {
        return Err(damaged(path));
    };
    let mut input = Decoder::new(payload);
    match decode_unit(&mut input) {
        Some(unit) => Ok((limits, unit)),
        None => Err(damaged(path)),
    }
}

/// Upstream's `cli::mir_file::MirFile`: the limits and `main`, then the crates, and then hints for
/// upstream's own optimizers, which this leaves alone. The checksum covers all of it.
fn read_verdict(path: &str) -> Result<(CompilationConfig, Vec<Unit>), String> {
    let Ok(file) = std::fs::read(path) else {
        return Err(format!("error: can't read {}", path));
    };
    // What `rattle mir` writes, and an executable, are not proved MIR.
    if Header::split(file.as_slice()).is_some() || file.as_slice().starts_with(b"\x7fELF") {
        return Err(format!("error: {} is not what `rattle verdict --mir` writes", path));
    }
    let Ok(payload) = encoding::strip_checksum(file.as_slice()) else {
        return Err(damaged(path));
    };
    match decode_verdict(&mut Decoder::new(payload)) {
        Some(found) => Ok(found),
        None => Err(damaged(path)),
    }
}

fn decode_verdict(input: &mut Decoder<'_>) -> Option<(CompilationConfig, Vec<Unit>)> {
    let limits = CompilationConfig::decode(input).ok()?;
    ItemId::decode(input).ok()?;
    let count = input.read_count().ok()?;
    let mut units: Vec<Unit> = Vec::new();
    let mut index = 0;
    while index < count {
        units.push(decode_unit(input)?);
        index += 1;
    }
    Some((limits, units))
}

fn decode_unit(input: &mut Decoder<'_>) -> Option<Unit> {
    let mut functions: Vec<(ItemId, Name, PackedFunction)> = Vec::new();
    let count = input.read_count().ok()?;
    let mut index = 0;
    while index < count {
        let id = ItemId::decode(input).ok()?;
        let name = Name::decode(input).ok()?;
        let item = PackedFunction::decode(input).ok()?;
        functions.push((id, name, item));
        index += 1;
    }
    let mut declarations: Vec<(ItemId, Name, PackedDeclaration)> = Vec::new();
    let count = input.read_count().ok()?;
    let mut index = 0;
    while index < count {
        let id = ItemId::decode(input).ok()?;
        let name = Name::decode(input).ok()?;
        let item = PackedDeclaration::decode(input).ok()?;
        declarations.push((id, name, item));
        index += 1;
    }
    Some(Unit {
        functions,
        declarations,
    })
}

fn damaged(path: &str) -> String {
    format!("error: {} is damaged or was written by another version of the compiler", path)
}
