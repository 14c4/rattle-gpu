//! Takes the place of upstream's `compiler/backend/hooks`, and prints each version of a function that the MIR optimizer goes through. It only reads what it is shown.
//! trace.py puts tools/mirdump/show.rs beside it, and patches the names of the passes into the optimizer.

pub mod show;

use base::{ItemId, Name};
use mir::{BodyBuf, Entry, Function, Generics, List, PackedFunction, TermBuf, Ty};
use std::cell::Cell;

thread_local! {
    static PASS: Cell<&'static str> = Cell::new("?");
}

fn print(text: &str) {
    println!("{}", text);
}

/// With RECORD set, each version is printed as bytes too, for launch/optimized/derive: as the body of a function that has nothing else.
fn record(what: &str, function: &PackedFunction) {
    if std::env::var("RECORD").is_ok() {
        // `to_bytes` puts the length first, in four bytes, and a checksum last, in eight.
        let bytes = encoding::to_bytes(function);
        println!("@@ {} {:?}", what, &bytes.as_slice()[4..bytes.len() - 8]);
    }
}

fn record_body(body: &BodyBuf) {
    record("body", &PackedFunction::new(&Function {
        generics: Generics { parameter_count: 0, terms: List::empty() },
        parameters: List::empty(),
        result: Ty::Unit,
        variables: List::empty(),
        entry: Entry::Start,
        body: body.as_body(),
    }));
}

pub fn terms(what: &str, function: &Function<'_>) {
    if std::env::var("RECORD").is_ok() {
        println!("{} {:?}", what, function.generics.terms);
    }
}

/// How many locals the function has after a pass.
pub fn locals(count: u32) {
    if std::env::var("RECORD").is_ok() {
        println!("@@ locals {}", count);
    }
}

/// What each generic parameter and each term of the source's function is, as numbers of the terms that `header` prints.
pub fn environment(terms: &[u32]) {
    if std::env::var("RECORD").is_ok() {
        println!("@@ environment {:?}", terms);
    }
}

/// What the version that comes next keeps in new locals, each with its type and what it becomes, and the first local after all of these: locals of their fields, or variables of locals.
pub fn plan(parts: &str, first_temporary: u32) {
    if std::env::var("RECORD").is_ok() {
        println!("@@ parts {} {}", first_temporary, parts);
    }
}

/// What all the versions between the first and the last have but for their bodies. Those that come earlier have the first of these locals.
pub fn header(terms: &TermBuf, locals: &[Ty], parameter_count: u32, result: Ty) {
    let count = parameter_count as usize;
    if std::env::var("RECORD").is_ok() {
        println!("@@ terms {:?}", terms.as_list());
    }
    record("header", &PackedFunction::new(&Function {
        generics: Generics { parameter_count: 0, terms: terms.as_list() },
        parameters: List::new(&locals[..count]),
        result,
        variables: List::new(&locals[count..]),
        entry: Entry::Start,
        body: BodyBuf::new().as_body(),
    }));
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
    record_body(body);
}

pub fn rewritten(old: &BodyBuf, new: &BodyBuf) {
    let (before, after) = (show::whole(&old.as_body()), show::whole(&new.as_body()));
    if before == after {
        print(format!("-- {}: no change", PASS.get()).as_str());
    } else {
        print(format!("-- {}\n{}", PASS.get(), after).as_str());
        record_body(new);
    }
}

pub fn optimized(id: &ItemId, name: &Name, function: &PackedFunction) {
    terms("@@ finished", &function.get());
    print(format!("-- finish\n@id {:?}\n{}", id, show::function(name.as_str(), &function.get())).as_str());
}
