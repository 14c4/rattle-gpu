// A small MIR dumper. The reader and show.rs come from rattle-wasm (Apache-2.0).
mod show;

use base::{ItemId, Name};
use encoding::{Decoder, Encode};
use file_header::Header;
use limits::CompilationConfig;
use mir::{PackedDeclaration, PackedFunction};
use std::io::Write;

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.len() < 1 {
        eprintln!("usage: mirdump FILE.rtm [FILTER]");
        std::process::exit(2);
    }
    let filter = if args.len() > 1 { args[1].clone() } else { String::new() };
    let file = std::fs::read(args[0].as_str()).expect("can't read the file");
    let (header, rest) = Header::split(file.as_slice()).expect("no header");
    if header.kind != "mir".as_bytes() {
        eprintln!("not a MIR file");
        std::process::exit(1);
    }
    let (_, rest) = file_header::split_versions(rest).expect("damaged");
    let size = encoding::to_bytes(&CompilationConfig::default()).len();
    let (_, rest) = rest.split_at_checked(size).expect("damaged");
    let payload = encoding::strip_checksum(rest).expect("damaged");
    let mut input = Decoder::new(payload);
    let mut out = String::new();
    let count = input.read_count().expect("damaged");
    let mut index = 0;
    while index < count {
        let _id = ItemId::decode(&mut input).expect("damaged");
        let name = Name::decode(&mut input).expect("damaged");
        let item = PackedFunction::decode(&mut input).expect("damaged");
        if filter.is_empty() || name.as_str().contains(filter.as_str()) {
            out.push_str(format!("@id {:?}\n", _id).as_str());
            out.push_str(show::function(name.as_str(), &item.get()).as_str());
            out.push_str("\n");
        }
        index += 1;
    }
    let count = input.read_count().expect("damaged");
    let mut index = 0;
    while index < count {
        let _id = ItemId::decode(&mut input).expect("damaged");
        let name = Name::decode(&mut input).expect("damaged");
        let _item = PackedDeclaration::decode(&mut input).expect("damaged");
        out.push_str(format!("declaration {} {:?}\n", name.as_str(), _id).as_str());
        index += 1;
    }
    std::io::stdout().write_all(out.as_bytes()).unwrap();
}
