//! Takes the place of upstream's `compiler/backend/hooks`, and prints each version of a function that the MIR optimizer goes through. It only reads what it is shown.
//! trace.py puts tools/mirdump/show.rs beside it, and patches the names of the passes into the optimizer.

pub mod show;

use base::{ItemId, Name};
use mir::{BodyBuf, PackedFunction};
use std::cell::Cell;

thread_local! {
    static PASS: Cell<&'static str> = Cell::new("?");
}

fn print(text: &str) {
    println!("{}", text);
}

/// The next version is this pass's.
pub fn pass(name: &'static str) {
    PASS.set(name);
}

pub fn optimizing() {
    print("== a try");
}

pub fn inlining() {
    PASS.set("inline");
}

pub fn shown(name: &str, body: &BodyBuf) {
    print(format!("-- {}\n{}", name, show::whole(&body.as_body())).as_str());
}

pub fn rewritten(old: &BodyBuf, new: &BodyBuf) {
    let (before, after) = (show::whole(&old.as_body()), show::whole(&new.as_body()));
    if before == after {
        print(format!("-- {}: no change", PASS.get()).as_str());
    } else {
        print(format!("-- {}\n{}", PASS.get(), after).as_str());
    }
}

pub fn optimized(id: &ItemId, name: &Name, function: &PackedFunction) {
    print(format!("-- finish\n@id {:?}\n{}", id, show::function(name.as_str(), &function.get())).as_str());
}
