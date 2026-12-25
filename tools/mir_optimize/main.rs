// mir-optimize: runs upstream's MIR optimizer over what `rattle verdict --mir` wrote, and writes the same kind of file, for `rattle-ptx --verdict`.
//
//   mir-optimize IN OUT
//
// ptxas inlines no function that rattle-ptx writes, so without this each sum of two floats that is a method is a call on the GPU. Upstream's
// optimizer inlines, splits structs and drops what isn't used. Its README says what is proved of it: if the program is safe, the new one is, and does only
// what the old one may do (`compiler/backend/passes/optimize`). No proof is checked when this tool is built, as with rattle-ptx.
// As upstream's `backend::build` does for a whole program, without what comes after the optimizer for an executable.
use base::{IdVec, ItemId};
use codegen::{Named, Unit};
use limits::CompilationConfig;
use mir::PackedFunction;
use mir_library::{Bodies, Declared, Defined, Hint, Library, Source};
use mir_optimizer::Budget;
use object::Rope;
use pool::Pool;
use std::process::ExitCode;

/// Upstream's `cli::mir_file::MirFile`.
type MirFile = ((CompilationConfig, ItemId), (IdVec<(), Unit>, Rope));

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(reason) => {
            eprintln!("mir-optimize: {}", reason);
            ExitCode::FAILURE
        }
    }
}

fn run() -> Result<(), &'static str> {
    let words: Vec<String> = std::env::args().collect();
    if words.len() != 3 {
        return Err("usage: mir-optimize IN OUT");
    }
    let Ok(input) = std::fs::read(words[1].as_str()) else {
        return Err("can't read the input");
    };
    let Ok(file) = encoding::from_bytes::<MirFile>(input.as_slice()) else {
        return Err("the input isn't what `rattle verdict --mir` writes");
    };
    let ((limits, main), (crates, hints)) = file;
    let Ok(hints) = encoding::list_from_bytes::<Bodies>(hints.to_vec().as_slice()) else {
        return Err("the input's hints are damaged");
    };
    let hints = Library::of_functions(hints.as_slice(), limits);

    // One thread, since the order of the optimizer's work can change what it writes.
    let pool = Pool::new(1);
    let (mut functions, mut declarations) = (Vec::new(), Vec::new());
    for unit in crates.as_slice() {
        for named in unit.functions() {
            functions.push(defined(named, &hints));
        }
        for named in unit.declarations() {
            declarations.push(Declared {
                id: named.id(),
                name: named.name().clone(),
                declaration: named.item().clone(),
            });
        }
    }
    let own = [Bodies::new(functions, declarations, Vec::new())];
    let library = Library::new(&own, limits);
    let lent = library.lend();
    let id = ItemId::root("the whole program");
    let rewrites = [mir_optimizer::rewrite(id, &own[0], lent, lent, Budget::large(), &pool)];
    let Ok(applied) = apply::apply(crates.as_slice(), &rewrites, limits) else {
        return Err("the optimizer's functions don't fit the program");
    };
    let folded = static_loads::fold_loads(&applied, &pool);

    let made: MirFile = ((limits, main), (IdVec::from_vec(folded), Rope::from_vec(Vec::new())));
    if std::fs::write(words[2].as_str(), encoding::to_bytes(&made)).is_err() {
        return Err("can't write the output");
    }
    Ok(())
}

/// The bodies are the program's own. The hints only say which to inline.
fn defined(named: &Named<PackedFunction>, hints: &Library<'_>) -> Defined {
    let known = hints.function(named.id());
    let hint = match hints.find(named.id()) {
        Some(source) => source.summary.hint,
        None => Hint::UNMARKED,
    };
    Defined {
        id: named.id(),
        name: named.name().clone(),
        header: known.and_then(|it| it.header.clone()),
        source: Some(Source::new(named.item().clone(), hint)),
    }
}
