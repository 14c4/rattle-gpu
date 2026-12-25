// Prints the statics and thread locals of a program, from what `rattle verdict --mir` writes. The reader is rattle-ptx's.
use base::{ItemId, Name};
use encoding::{Decoder, Encode};
use file_header::Header;
use limits::CompilationConfig;
use mir::{Declaration, PackedDeclaration, PackedFunction};

struct Unit {
    functions: Vec<(ItemId, Name, PackedFunction)>,
    declarations: Vec<(ItemId, Name, PackedDeclaration)>,
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let (_, units) = read_verdict(args[0].as_str()).expect("can't read the verdict");
    for unit in &units {
        for declaration in &unit.declarations {
            match declaration.2.get() {
                Declaration::Static(item) => {
                    println!("static {} {}", declaration.1.as_str(), if item.writable { "writable" } else { "read-only" });
                }
                Declaration::ThreadLocal(_) => println!("thread-local {} writable", declaration.1.as_str()),
                _ => {}
            }
        }
    }
}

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
