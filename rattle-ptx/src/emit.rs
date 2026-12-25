// MIR to PTX. One `.func` for each instance of a function, after monomorphization.
//
// Values:
//   - A scalar local is one virtual register. bool, u8, i8, u16, i16, u32 and i32 live in a .b32
//     register, zero-extended if unsigned and sign-extended if signed ("canonical"); bool is 0 or 1.
//     u64, i64, usize, isize and pointers are .b64; f32 and f64 are .f32 and .f64.
//   - A small struct, a u128 or an i128 is one such register for each scalar in it (parts.rs).
//   - Every other local (enums, arrays, larger structs) has a slot in the function's .local frame, at a
//     fixed offset from %rd0, a generic pointer to the frame.
//   - Memory is reached by generic loads and stores, so the same code reads the frame, the GPU's
//     memory and, under HMM, the host's.
// Calls:
//   - Every argument and the result travel in .param variables: a struct as one .b8 array.
//     ptxas needs the PTX ABI for recursion, and the ABI allows one result and no 8- or 16-bit
//     values across a call (docs/DESIGN.md, 4.3; docs/EVIDENCE.md, E2).
// Floats: only the IEEE-exact `.rn` forms, never `.approx` or `.ftz`.
// Stores: a thread may write only its own frame. A store that `frame_pointers` can't place there checks its
// address first, and traps if it is anywhere else, such as in the context.
// Anything unsupported becomes `trap;` and a line in the report.

use crate::parts::{Leaf, Part};
use crate::program::Program;
use crate::proof;
use base::ItemId;
use layout::{Concrete, Environment, Types, View};
use mir::{
    AbortKind, Arm, BinaryOp, Body, Constant, Declaration, Entry, Format, FunctionRef, GenericArg,
    Generics, ImplConstant, IntTy, Intrinsic, List, Local, Mode, Operand, Place, Projection, Rvalue, Statement, Ty,
    UnaryOp, WideOp, Rounding,
};
use std::collections::HashMap;

pub type Lower<T> = Result<T, String>;

pub fn no<T>(text: &str) -> Lower<T> {
    Err(String::from(text))
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Kind {
    Zero,
    B32,
    B64,
    F32,
    F64,
    Mem,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Scalar {
    Unit,
    Bool,
    Int(IntTy),
    Pointer,
    Float(Format),
}

#[derive(Clone, Copy)]
pub struct Info {
    pub kind: Kind,
    pub size: u64,
    pub align: u64,
}

#[derive(Clone, Copy)]
pub struct Slot {
    pub kind: Kind,
    pub size: u64,
    pub align: u64,
    pub reg: u32,
    /// Where it is in the frame. None if it isn't there.
    pub frame: Option<u64>,
    /// Its number in `Func::parts`, if it is in registers there.
    pub parts: Option<usize>,
    pub ty: Concrete,
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Ctl {
    Block(u32),
    Loop(u32),
    Other,
}

struct Inst {
    id: ItemId,
    args: Vec<Concrete>,
    name: String,
    params: Vec<Info>,
    result: Info,
    result_ty: Concrete,
    proto: String,
}

pub struct Func {
    name: String,
    env: Option<Environment>,
    locals: Vec<Slot>,
    /// The registers of each local that is in several.
    pub parts: Vec<Vec<Part>>,
    lines: Vec<String>,
    counts: [u32; 6],
    frame_top: u64,
    frame_max: u64,
    labels: u32,
    control: Vec<Ctl>,
    result: Info,
    /// Whether each local always points into this function's own frame.
    in_frame: Vec<bool>,
    /// How many loops with calls in them the statement is in.
    calling_loops: u32,
    /// The .b32 and .b64 registers with the zero of `keep_per_thread`, once a loop needs it.
    zeros: Option<(u32, u32)>,
}

impl Func {
    fn new() -> Func {
        Func {
            name: String::new(),
            env: None,
            locals: Vec::new(),
            parts: Vec::new(),
            lines: Vec::new(),
            // %rd0 is the frame pointer.
            counts: [0, 1, 0, 0, 0, 0],
            frame_top: 0,
            frame_max: 0,
            labels: 0,
            control: Vec::new(),
            result: Info {
                kind: Kind::Zero,
                size: 0,
                align: 1,
            },
            in_frame: Vec::new(),
            calling_loops: 0,
            zeros: None,
        }
    }
}

const R32: usize = 0;
const R64: usize = 1;
const RF32: usize = 2;
const RF64: usize = 3;
const RPRED: usize = 4;
const R16: usize = 5;
const PREFIX: [&str; 6] = ["%r", "%rd", "%f", "%fd", "%p", "%rs"];
const DECLARED: [&str; 6] = [".b32", ".b64", ".f32", ".f64", ".pred", ".b16"];
/// Either half of a 128-bit integer.
pub const HALF: Scalar = Scalar::Int(IntTy::U64);
const MOST_UNROLLED_BYTES: u64 = 4096;

pub struct Compiler<'p> {
    program: &'p Program,
    pub types: Types<'p>,
    /// The scalars of each type that is kept in registers, or None.
    pub leaves: HashMap<Concrete, Option<Vec<Leaf>>>,
    insts: Vec<Inst>,
    queue: Vec<usize>,
    bodies: Vec<String>,
    statics: HashMap<ItemId, String>,
    static_text: Vec<String>,
    /// The statics being written, each pointed to by the one before it.
    under_way: Vec<ItemId>,
    unsupported: Vec<String>,
    /// The registers of each function's locals, for a proof.
    places: Vec<Vec<proof::Place>>,
    pub f: Func,
}

/// A pointer in a static: where it is in the static's bytes, and the place in another static that it leads to.
struct Pointer {
    at: u64,
    name: String,
    offset: u64,
}

/// An item's id as upstream's proofs number it.
fn number_of(id: ItemId) -> u64 {
    let mut number: u64 = 0;
    for byte in encoding::to_bytes(&id).iter().rev() {
        number = number << 8 | *byte as u64;
    }
    number
}

pub fn scalar_of(ty: Ty) -> Option<Scalar> {
    match ty {
        Ty::Unit => Some(Scalar::Unit),
        Ty::Bool => Some(Scalar::Bool),
        Ty::Usize => Some(Scalar::Int(IntTy::U64)),
        Ty::Isize => Some(Scalar::Int(IntTy::I64)),
        Ty::RawPointer | Ty::NonNull => Some(Scalar::Pointer),
        Ty::Int(int) => Some(Scalar::Int(int)),
        Ty::Float(format) | Ty::MaybeNan(format) => Some(Scalar::Float(format)),
        Ty::Term(_) => None,
    }
}

pub fn kind_of(scalar: Scalar) -> Kind {
    match scalar {
        Scalar::Unit => Kind::Zero,
        Scalar::Bool => Kind::B32,
        Scalar::Int(int) => {
            if int.width() <= 32 {
                Kind::B32
            } else if int.width() == 64 {
                Kind::B64
            } else {
                Kind::Mem
            }
        }
        Scalar::Pointer => Kind::B64,
        Scalar::Float(Format::Binary32) => Kind::F32,
        Scalar::Float(Format::Binary64) => Kind::F64,
    }
}

fn is_signed(scalar: Scalar) -> bool {
    match scalar {
        Scalar::Int(int) => int.is_signed(),
        _ => false,
    }
}

fn width(scalar: Scalar) -> u32 {
    match scalar {
        Scalar::Bool => 1,
        Scalar::Int(int) => int.width(),
        Scalar::Pointer => 64,
        Scalar::Float(Format::Binary32) => 32,
        Scalar::Float(Format::Binary64) => 64,
        Scalar::Unit => 0,
    }
}

pub fn is_wide(scalar: Scalar) -> bool {
    matches!(scalar, Scalar::Int(IntTy::U128) | Scalar::Int(IntTy::I128))
}

/// The .param type of a scalar kind.
fn param_type(kind: Kind) -> &'static str {
    match kind {
        Kind::B32 => ".b32",
        Kind::B64 => ".b64",
        Kind::F32 => ".f32",
        Kind::F64 => ".f64",
        _ => ".b8",
    }
}

pub fn bits_type(kind: Kind) -> &'static str {
    match kind {
        Kind::B32 => "b32",
        Kind::B64 => "b64",
        Kind::F32 => "f32",
        Kind::F64 => "f64",
        _ => "b8",
    }
}

/// The suffix of an integer instruction for a scalar held in its register kind.
fn int_suffix(scalar: Scalar) -> &'static str {
    let wide = kind_of(scalar) == Kind::B64;
    match (is_signed(scalar), wide) {
        (true, true) => "s64",
        (true, false) => "s32",
        (false, true) => "u64",
        (false, false) => "u32",
    }
}

fn float_suffix(format: Format) -> &'static str {
    match format {
        Format::Binary32 => "f32",
        Format::Binary64 => "f64",
    }
}

fn memory_suffix(scalar: Scalar) -> Lower<&'static str> {
    match scalar {
        Scalar::Bool | Scalar::Int(IntTy::U8) => Ok("u8"),
        Scalar::Int(IntTy::I8) => Ok("s8"),
        Scalar::Int(IntTy::U16) => Ok("u16"),
        Scalar::Int(IntTy::I16) => Ok("s16"),
        Scalar::Int(IntTy::U32) => Ok("u32"),
        Scalar::Int(IntTy::I32) => Ok("s32"),
        Scalar::Int(IntTy::U64) | Scalar::Pointer => Ok("u64"),
        Scalar::Int(IntTy::I64) => Ok("s64"),
        Scalar::Float(Format::Binary32) => Ok("f32"),
        Scalar::Float(Format::Binary64) => Ok("f64"),
        _ => no("a scalar with no load or store"),
    }
}

/// A constant's bits as its register holds them.
fn canonical(scalar: Scalar, bits: u128) -> u64 {
    match scalar {
        Scalar::Bool => (bits & 1) as u64,
        Scalar::Int(int) => {
            let w = int.width();
            if w >= 64 {
                return bits as u64;
            }
            let masked = (bits as u64) & ((1u64 << w) - 1);
            if int.is_signed() && w < 32 {
                let shift = 32 - w;
                let extended = ((masked as u32) << shift) as i32 >> shift;
                return extended as u32 as u64;
            }
            masked
        }
        _ => bits as u64,
    }
}

fn class_index(kind: Kind) -> usize {
    match kind {
        Kind::B32 => R32,
        Kind::B64 => R64,
        Kind::F32 => RF32,
        _ => RF64,
    }
}

/// The largest constant offset from a register that a place leaves in its address. PTX's offsets are
/// signed and have 32 bits; this leaves room for the parts of a value there.
const MOST_OFFSET: i64 = 1 << 30;

fn ref_text(base: &str, offset: u64) -> String {
    if offset == 0 {
        format!("[{}]", base)
    } else {
        format!("[{}+{}]", base, offset as i64)
    }
}

fn write_number(bytes: &mut Vec<u8>, at: u64, size: u64, value: u128) {
    let le = value.to_le_bytes();
    let mut index = 0;
    while (index as u64) < size && index < 16 {
        bytes[(at as usize) + index] = le[index];
        index += 1;
    }
}

fn hex32(value: u64) -> String {
    format!("0x{:08x}", value as u32)
}

fn hex64(value: u64) -> String {
    format!("0x{:016x}", value)
}

fn sanitize(name: &str) -> String {
    let mut out = String::from("f_");
    for c in name.chars() {
        if (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' {
            out.push(c);
        } else {
            out.push('_');
        }
    }
    out
}

fn chunk(align: u64, size: u64, at: u64) -> u64 {
    let mut width = 8;
    while width > 1 && (align % width != 0 || at % width != 0 || size - at < width) {
        width /= 2;
    }
    width
}

/// Where a local is in the frame.
fn frame_of(slot: Slot) -> Lower<u64> {
    match slot.frame {
        Some(at) => Ok(at),
        None => no("a local in registers is used as one in the frame"),
    }
}

/// The bits of an integer type's greatest value.
fn greatest(scalar: Scalar) -> u128 {
    let w = width(scalar);
    if is_signed(scalar) { (1u128 << (w - 1)) - 1 } else { !0u128 >> (128 - w) }
}

/// The bits of an integer type's least value.
fn least(scalar: Scalar) -> u128 {
    if is_signed(scalar) { 1u128 << (width(scalar) - 1) } else { 0 }
}

fn is_comparison(operator: BinaryOp) -> bool {
    matches!(
        operator,
        BinaryOp::Eq | BinaryOp::Ne | BinaryOp::Lt | BinaryOp::Le | BinaryOp::Gt | BinaryOp::Ge
    )
}

/// The library's functions that print a message and abort.
fn is_panic(name: &str) -> bool {
    matches!(
        name,
        "core::panicking::abort"
            | "core::panicking::abort_at"
            | "core::panicking::failed_operator"
            | "core::panicking::failed_operator_at"
            | "std::rt::panic"
            | "std::rt::end_in_panic"
            | "std::rt::comparison_failed"
            | "std::rt::panic_with"
            | "std::rt::panic_with_note"
            | "std::rt::assertion_failed"
            | "std::rt::plain_comparison_failed"
    )
}

/// Whether a statement can jump out of the body it is in, so that the ones after it may not run. The
/// jumps to one of the `inside` Blocks and Loops around it stay there.
fn can_leave(statement: &Statement<'_>, inside: u32) -> bool {
    match statement {
        Statement::Return(_) => true,
        Statement::Exit(depth) => *depth >= inside,
        Statement::Block(body) | Statement::Loop(body) => any_leaves(body, inside + 1),
        Statement::WithStorage(_, _, body) => any_leaves(body, inside),
        Statement::WithWitness(_, _, _, _, body) => any_leaves(body, inside),
        Statement::Cond(_, on_true, on_false) => any_leaves(on_true, inside) || any_leaves(on_false, inside),
        Statement::Switch(_, arms, otherwise) => {
            for arm in arms.clone() {
                if any_leaves(&arm.body, inside) {
                    return true;
                }
            }
            any_leaves(otherwise, inside)
        }
        _ => false,
    }
}

/// Whether a body calls a function anywhere.
fn has_call(body: &Body<'_>) -> bool {
    for statement in body.clone() {
        let found = match &statement {
            Statement::Call(_, _, _) => true,
            Statement::Block(inner) | Statement::Loop(inner) => has_call(inner),
            Statement::WithStorage(_, _, inner) => has_call(inner),
            Statement::Cond(_, on_true, on_false) => has_call(on_true) || has_call(on_false),
            Statement::Switch(_, arms, otherwise) => {
                let mut found = has_call(otherwise);
                for arm in arms.clone() {
                    found = found || has_call(&arm.body);
                }
                found
            }
            _ => false,
        };
        if found {
            return true;
        }
    }
    false
}

/// Clears the locals that a body may point anywhere but into the function's own frame. A pointer to the
/// frame comes from `WithStorage`, and from there by copies, offsets and the addresses of parts. All else
/// that sets a local, such as a load or a call, may give any pointer.
fn frame_pointers(body: &Body<'_>, in_frame: &mut Vec<bool>, changed: &mut bool) {
    for statement in body.clone() {
        match &statement {
            Statement::Assign(target, rvalue) => {
                let from = match rvalue {
                    Rvalue::Operand(source) => Some(*source),
                    Rvalue::AddressOf(place) => Some(place.pointer),
                    Rvalue::Intrinsic(Intrinsic::Offset, operands) => operands.clone().next(),
                    _ => None,
                };
                if !points_to_frame(from, in_frame) {
                    clear(*target, in_frame, changed);
                }
            }
            Statement::Store(_, _) => {}
            Statement::WithStorage(_, _, inner) => frame_pointers(inner, in_frame, changed),
            Statement::Cond(_, on_true, on_false) => {
                frame_pointers(on_true, in_frame, changed);
                frame_pointers(on_false, in_frame, changed);
            }
            Statement::Switch(_, arms, otherwise) => {
                for arm in arms.clone() {
                    frame_pointers(&arm.body, in_frame, changed);
                }
                frame_pointers(otherwise, in_frame, changed);
            }
            Statement::Block(inner) | Statement::Loop(inner) => frame_pointers(inner, in_frame, changed),
            Statement::Vector(target, _)
            | Statement::Bulk(target, _, _)
            | Statement::Call(target, _, _)
            | Statement::ReadConstant(target, _, _, _) => clear(*target, in_frame, changed),
            // Refused, body and all.
            Statement::WithWitness(_, _, _, _, _) | Statement::Label(_) => {}
            Statement::Exit(_) | Statement::Return(_) | Statement::Abort(_) | Statement::Unreachable => {}
        }
    }
}

fn points_to_frame(source: Option<Operand>, in_frame: &Vec<bool>) -> bool {
    match source {
        Some(Operand::Copy(local)) => (local as usize) < in_frame.len() && in_frame[local as usize],
        _ => false,
    }
}

fn clear(local: Local, in_frame: &mut Vec<bool>, changed: &mut bool) {
    if (local as usize) < in_frame.len() && in_frame[local as usize] {
        in_frame[local as usize] = false;
        *changed = true;
    }
}

fn any_leaves(body: &Body<'_>, inside: u32) -> bool {
    for statement in body.clone() {
        if can_leave(&statement, inside) {
            return true;
        }
    }
    false
}

impl<'p> Compiler<'p> {
    pub fn new(program: &'p Program) -> Compiler<'p> {
        Compiler {
            program,
            types: Types::new(program.items()),
            leaves: HashMap::new(),
            insts: Vec::new(),
            queue: Vec::new(),
            bodies: Vec::new(),
            statics: HashMap::new(),
            static_text: Vec::new(),
            under_way: Vec::new(),
            unsupported: Vec::new(),
            places: Vec::new(),
            f: Func::new(),
        }
    }

    /// The AnTT file that proves each function of this name, and all that it calls, once `module` has compiled them. It
    /// is an error if one of them has an instruction that the model of PTX doesn't have. `entry` is the name of the entry that
    /// calls it, or empty. That gets a proof too, if it has one for what the function gives.
    pub fn proof(&self, path: &str, entry: &str) -> Lower<String> {
        if self.unsupported_count() > 0 {
            return no("some of it is refused");
        }
        let mut order: Vec<usize> = Vec::new();
        for (index, inst) in self.insts.iter().enumerate() {
            if self.program.function_name(inst.id).as_str() == path {
                order.push(index);
            }
        }
        if order.is_empty() {
            return no("the kernel doesn't call it");
        }
        let kernel = &self.insts[order[0]];
        let gives = self.given_by(kernel.result_ty, kernel.result);
        let around = if entry.is_empty() || gives.is_empty() { None } else { Some((entry, kernel.name.as_str(), gives.as_str())) };
        let mut paths: Vec<String> = Vec::new();
        let mut at = 0;
        while at < order.len() {
            for line in self.bodies[order[at]].lines() {
                let Some(called) = line.trim().strip_prefix("call ") else {
                    continue;
                };
                for (index, inst) in self.insts.iter().enumerate() {
                    if called.split(", ").any(|word| word == inst.name.as_str()) && !order.contains(&index) {
                        order.push(index);
                    }
                }
            }
            at += 1;
        }
        // As the .ptx file has them.
        order.sort();
        for index in &order {
            paths.push(self.program.function_name(self.insts[*index].id));
        }
        let mut parts: Vec<proof::Part<'_>> = Vec::new();
        for (index, path) in order.iter().zip(paths.iter()) {
            let inst = &self.insts[*index];
            let mut generic_args: Vec<String> = Vec::new();
            for arg in &inst.args {
                generic_args.push(self.term_of(*arg)?);
            }
            parts.push(proof::Part {
                id: number_of(inst.id),
                path: path.as_str(),
                generic_args,
                text: self.bodies[*index].as_str(),
                places: &self.places[*index],
            });
        }
        // The tables that these functions name, in the order of the .ptx file.
        let mut tables: Vec<proof::Table<'_>> = Vec::new();
        for (id, name) in &self.statics {
            let is_named = |part: &proof::Part<'_>| part.text.lines().any(|line| line.trim_end_matches(';').ends_with(format!(", {}", name).as_str()));
            if parts.iter().any(|part| is_named(part)) {
                // The theorem wants the name in no other `.global`.
                if self.static_text.iter().any(|text| text.contains(format!("generic({})", name).as_str())) {
                    return no("a table that another one points to");
                }
                for text in &self.static_text {
                    if text.contains(format!(" {}[", name).as_str()) {
                        tables.push(proof::Table { name: name.as_str(), id: number_of(*id), text: text.as_str() });
                    }
                }
            }
        }
        tables.sort_by_key(|table| self.static_text.iter().position(|text| text.as_str() == table.text));
        proof::write(&parts, &tables, around)
    }

    /// What a kernel gives, as refinement/src/Entry.antt has it: one number of 32 or 64 bits, or a struct of integers without
    /// a sign, `bool`s and pointers. Empty for all else, whose entry has no proof yet. A struct with a `u128` or a `MaybeUninit`
    /// looks like one of those here, and AnTT refuses its theorem.
    fn given_by(&self, ty: Concrete, info: Info) -> String {
        match self.scalar(ty) {
            Ok(Scalar::Int(int)) => {
                return match int.width() {
                    32 => String::from("(a_number b32)"),
                    64 => String::from("(a_number b64)"),
                    _ => String::new(),
                };
            }
            Ok(Scalar::Float(_)) => {
                return if info.kind == Kind::F64 { String::from("(a_number f64)") } else { String::new() };
            }
            Ok(_) => return String::new(),
            Err(_) => {}
        }
        // The entry has asked for these already.
        let known = match self.leaves.get(&ty) {
            Some(known) => known.clone(),
            None => None,
        };
        let Some(leaves) = known else {
            return String::new();
        };
        let mut pieces: Vec<String> = Vec::new();
        for leaf in &leaves {
            let covered = match leaf.scalar {
                Scalar::Bool | Scalar::Pointer => true,
                Scalar::Int(int) => !int.is_signed() && int.width() <= 64,
                _ => false,
            };
            if info.kind != Kind::Mem || !covered {
                return String::new();
            }
            pieces.push(format!("(integer u{}, {})", 8 * leaf.size, leaf.offset));
        }
        format!("(a_struct {} {} [ {} ])", info.align, info.size, pieces.join(", "))
    }

    /// A type as AnTT writes it, for a proof.
    fn term_of(&self, ty: Concrete) -> Lower<String> {
        match self.types.view(ty) {
            View::Scalar(scalar) => Ok(format!("scalar {}", match scalar {
                Ty::Unit => String::from("unit"),
                Ty::Bool => String::from("Ty.bool"),
                Ty::RawPointer => String::from("raw_pointer"),
                Ty::NonNull => String::from("non_null"),
                Ty::Usize => String::from("(int u64)"),
                Ty::Isize => String::from("(int i64)"),
                Ty::Int(int) => format!("(int {}{})", if int.is_signed() { "i" } else { "u" }, int.width()),
                Ty::Float(format) => format!("(Ty.float binary{})", if format == Format::Binary32 { 32 } else { 64 }),
                Ty::MaybeNan(format) => format!("(Ty.maybe_nan binary{})", if format == Format::Binary32 { 32 } else { 64 }),
                Ty::Term(_) => return no("a proof with this generic argument"),
            })),
            View::Array(element, count) => Ok(format!("array_of ({}) {}", self.term_of(element)?, count)),
            View::MaybeUninit(inner) => Ok(format!("maybe_uninit_of ({})", self.term_of(inner)?)),
            View::Const(number) => Ok(format!("a_const {}", number)),
            View::Instance(id) | View::Witness(id) => {
                let which = if matches!(self.types.view(ty), View::Instance(_)) { "instance_of" } else { "witness_of" };
                let mut arguments: Vec<String> = Vec::new();
                for argument in self.types.arguments_of(ty) {
                    arguments.push(self.term_of(argument)?);
                }
                let list = if arguments.is_empty() { String::from("[]") } else { format!("[ {} ]", arguments.join(", ")) };
                Ok(format!("{} {} (to_args {})", which, number_of(id), list))
            }
            View::Simd(_, _) => no("a proof with this generic argument"),
        }
    }

    pub fn unsupported_count(&self) -> usize {
        self.unsupported.len()
    }

    pub fn report(&self) -> String {
        let mut text = format!(
            "rattle-ptx: {} functions, {} statics, {} unsupported\n",
            self.insts.len(),
            self.statics.len(),
            self.unsupported.len()
        );
        let mut index = 0;
        while index < self.unsupported.len() {
            text.push_str("  unsupported: ");
            text.push_str(self.unsupported[index].as_str());
            text.push('\n');
            index += 1;
        }
        text
    }

    // ---------------------------------------------------------------- the module

    pub fn module(&mut self, kernel: ItemId, entry: &str) -> Lower<String> {
        let root = self.instance(kernel, Vec::new())?;
        while !self.queue.is_empty() {
            let next = self.queue.remove(0);
            self.compile(next);
        }
        let entry_text = self.entry(root, entry)?;
        let mut out = String::new();
        out.push_str("// Written by rattle-ptx from Rattle MIR. Proofs cover functions, not the whole file: see docs/CLAIMS.md.\n");
        // Turing, the oldest architecture with HMM. The driver compiles it for newer ones too.
        out.push_str(".version 8.5\n.target sm_75\n.address_size 64\n\n");
        let mut index = 0;
        while index < self.static_text.len() {
            out.push_str(self.static_text[index].as_str());
            out.push('\n');
            index += 1;
        }
        out.push('\n');
        index = 0;
        while index < self.insts.len() {
            out.push_str(self.insts[index].proto.as_str());
            out.push_str(";\n");
            index += 1;
        }
        out.push('\n');
        index = 0;
        while index < self.bodies.len() {
            out.push_str(self.bodies[index].as_str());
            out.push('\n');
            index += 1;
        }
        out.push_str(entry_text.as_str());
        Ok(out)
    }

    /// The type of each parameter of a function that isn't generic, or None if it isn't a scalar.
    fn parameter_scalars(&mut self, id: ItemId) -> Lower<Vec<Option<Scalar>>> {
        let function = match self.program.function(id) {
            Some(function) => function,
            None => return no("no body"),
        };
        let env = match self.types.instantiate(&function.generics, &[]) {
            Ok(env) => env,
            Err(_) => return no("the kernel is generic"),
        };
        let mut scalars: Vec<Option<Scalar>> = Vec::new();
        for parameter in function.parameters.clone() {
            let concrete = match env.resolve(parameter) {
                Ok(found) => found,
                Err(_) => return no("a parameter has no type"),
            };
            scalars.push(match self.types.view(concrete) {
                View::Scalar(ty) => scalar_of(ty),
                _ => None,
            });
        }
        Ok(scalars)
    }

    /// The kernel's entry: out[i] = kernel(context, i) for every i below n.
    fn entry(&mut self, root: usize, name: &str) -> Lower<String> {
        let scalars = self.parameter_scalars(self.insts[root].id)?;
        let result = self.insts[root].result;
        let pieces = self.pieces(self.insts[root].result_ty, result)?;
        // Not their kinds: a `u8` and an `i32` are in the same registers as a `u32`, and a `u64` as a pointer.
        if scalars.len() != 2 || scalars[0] != Some(Scalar::Pointer) || scalars[1] != Some(Scalar::Int(IntTy::U32)) {
            return no("the kernel isn't fn(&Context, u32) -> T");
        }
        if result.kind == Kind::Zero {
            return no("the kernel returns nothing");
        }
        let callee = self.insts[root].name.clone();
        // In the style of the functions, so that refinement/src/Text.antt can print it: only what differs between kernels
        // is the names, the result's size and how it is moved.
        let mut t = String::new();
        t.push_str("// For the index of each thread that is below p2: the result for the context at p0 goes into the array at p1.\n");
        t.push_str(format!(".visible .entry {}(.param .b64 p0, .param .b64 p1, .param .b32 p2)\n{{\n", name).as_str());
        t.push_str("    .reg .b32 %r<7>;\n    .reg .b64 %rd<6>;\n");
        match result.kind {
            Kind::F32 => t.push_str("    .reg .f32 %f<2>;\n"),
            Kind::F64 => t.push_str("    .reg .f64 %fd<2>;\n"),
            _ => {}
        }
        t.push_str("    .reg .pred %p<2>;\n");
        t.push_str("    ld.param.b64 %rd1, [p0];\n    ld.param.b64 %rd2, [p1];\n    ld.param.b32 %r1, [p2];\n");
        t.push_str("    mov.u32 %r2, %ctaid.x;\n    mov.u32 %r3, %ntid.x;\n    mov.u32 %r4, %tid.x;\n");
        t.push_str("    mad.lo.u32 %r5, %r2, %r3, %r4;\n    setp.ge.u32 %p1, %r5, %r1;\n    @%p1 bra $L0;\n");
        t.push_str(format!("    cvt.u64.u32 %rd3, %r5;\n    mad.lo.u64 %rd4, %rd3, {}, %rd2;\n", result.size).as_str());
        t.push_str("    {\n    .param .b64 a0;\n    st.param.b64 [a0], %rd1;\n    .param .b32 a1;\n    st.param.b32 [a1], %r5;\n");
        match result.kind {
            Kind::Mem => {
                t.push_str(format!("    .param .align {} .b8 r[{}];\n", result.align, result.size).as_str());
                t.push_str(format!("    call (r), {}, (a0, a1);\n", callee).as_str());
                for (at, w) in pieces {
                    let (reg, ty) = match w {
                        8 => ("%rd5", "u64"),
                        4 => ("%r6", "u32"),
                        2 => ("%r6", "u16"),
                        _ => ("%r6", "u8"),
                    };
                    let more = if at == 0 { String::new() } else { format!("+{}", at) };
                    t.push_str(format!("    ld.param.{} {}, [r{}];\n", ty, reg, more).as_str());
                    t.push_str(format!("    st.{} [%rd4{}], {};\n", ty, more, reg).as_str());
                }
            }
            kind => {
                let (reg, store) = match kind {
                    Kind::B32 => ("%r6", "u32"),
                    Kind::B64 => ("%rd5", "u64"),
                    Kind::F32 => ("%f1", "f32"),
                    _ => ("%fd1", "f64"),
                };
                t.push_str(format!("    .param {} r;\n", param_type(kind)).as_str());
                t.push_str(format!("    call (r), {}, (a0, a1);\n", callee).as_str());
                t.push_str(format!("    ld.param.{} {}, [r];\n", bits_type(kind), reg).as_str());
                let narrow = if kind == Kind::B32 && result.size < 4 {
                    if result.size == 1 { "u8" } else { "u16" }
                } else {
                    store
                };
                t.push_str(format!("    st.{} [%rd4], {};\n", narrow, reg).as_str());
            }
        }
        t.push_str("    }\n$L0:\n    ret;\n}\n");
        Ok(t)
    }

    // ---------------------------------------------------------------- types

    pub fn info(&mut self, ty: Concrete) -> Lower<Info> {
        let layout = match self.types.layout(ty) {
            Ok(layout) => layout,
            Err(_) => return no("a type has no layout"),
        };
        let size = layout.size();
        let align = layout.align();
        if size == 0 {
            return Ok(Info { kind: Kind::Zero, size, align });
        }
        let kind = match self.types.view(ty) {
            View::Scalar(scalar) => match scalar_of(scalar) {
                Some(found) => kind_of(found),
                None => return no("a scalar is a term"),
            },
            _ => Kind::Mem,
        };
        Ok(Info { kind, size, align })
    }

    pub fn scalar(&self, ty: Concrete) -> Lower<Scalar> {
        match self.types.view(ty) {
            View::Scalar(scalar) => match scalar_of(scalar) {
                Some(found) => Ok(found),
                None => no("a scalar is a term"),
            },
            _ => no("a value is not a scalar"),
        }
    }

    fn resolve(&self, ty: Ty) -> Lower<Concrete> {
        match &self.f.env {
            Some(env) => match env.resolve(ty) {
                Ok(found) => Ok(found),
                Err(_) => no("a type has no value here"),
            },
            None => no("no function is open"),
        }
    }

    fn lookup(&self, index: mir::TermIndex) -> Lower<Concrete> {
        match &self.f.env {
            Some(env) => match env.lookup(index) {
                Ok(found) => Ok(found),
                Err(_) => no("a term has no value here"),
            },
            None => no("no function is open"),
        }
    }

    fn scalar_of_ty(&self, ty: Ty) -> Lower<Scalar> {
        let concrete = self.resolve(ty)?;
        self.scalar(concrete)
    }

    fn field(&mut self, ty: Concrete, variant: u32, index: u64) -> Lower<(u64, Concrete)> {
        self.info(ty)?;
        match self.types.try_shape(ty) {
            Some(shape) => match shape.field(variant, index) {
                Some(found) => Ok(found),
                None => no("a variant has no such field"),
            },
            None => no("a type has no fields"),
        }
    }

    // ---------------------------------------------------------------- instances

    fn instance(&mut self, id: ItemId, args: Vec<Concrete>) -> Lower<usize> {
        let mut index = 0;
        while index < self.insts.len() {
            if self.insts[index].id == id && self.insts[index].args == args {
                return Ok(index);
            }
            index += 1;
        }
        let function = match self.program.function(id) {
            Some(function) => function,
            None => return Err(format!("no body for {}", self.program.item_name(id))),
        };
        let env = match self.types.instantiate(&function.generics, args.as_slice()) {
            Ok(env) => env,
            Err(_) => return no("a function's generic arguments do not fit"),
        };
        if !env.all_have_values() {
            return no("a function's terms have no values");
        }
        let mut params: Vec<Info> = Vec::new();
        for parameter in function.parameters.clone() {
            let concrete = match env.resolve(parameter) {
                Ok(found) => found,
                Err(_) => return no("a parameter has no type"),
            };
            params.push(self.info(concrete)?);
        }
        let result_ty = match env.resolve(function.result) {
            Ok(found) => found,
            Err(_) => return no("a result has no type"),
        };
        let result = self.info(result_ty)?;
        let name = format!("{}_{}", sanitize(self.program.function_name(id).as_str()), self.insts.len());
        let mut proto = String::from(".func ");
        match result.kind {
            Kind::Zero => {}
            Kind::Mem => proto.push_str(format!("(.param .align {} .b8 retval[{}]) ", result.align, result.size).as_str()),
            kind => proto.push_str(format!("(.param {} retval) ", param_type(kind)).as_str()),
        }
        proto.push_str(name.as_str());
        proto.push('(');
        let mut first = true;
        let mut position = 0;
        while position < params.len() {
            let p = params[position];
            if p.kind != Kind::Zero {
                if !first {
                    proto.push_str(", ");
                }
                first = false;
                if p.kind == Kind::Mem {
                    proto.push_str(format!(".param .align {} .b8 p{}[{}]", p.align, position, p.size).as_str());
                } else {
                    proto.push_str(format!(".param {} p{}", param_type(p.kind), position).as_str());
                }
            }
            position += 1;
        }
        proto.push(')');
        self.insts.push(Inst {
            id,
            args,
            name,
            params,
            result,
            result_ty,
            proto,
        });
        let index = self.insts.len() - 1;
        self.queue.push(index);
        Ok(index)
    }

    fn compile(&mut self, index: usize) {
        let id = self.insts[index].id;
        let args = self.insts[index].args.clone();
        let function = match self.program.function(id) {
            Some(function) => function,
            None => return,
        };
        let saved = std::mem::replace(&mut self.f, Func::new());
        self.f.name = self.program.function_name(id);
        self.f.result = self.insts[index].result;
        let prologue = match self.prepare(index, &args) {
            Ok(lines) => lines,
            Err(reason) => {
                let message = format!("{}: {}", self.f.name, reason);
                self.unsupported.push(message);
                Vec::new()
            }
        };
        match function.entry {
            Entry::Start => self.body(function.body.clone()),
            Entry::Resume(_, _, _) => {
                let message = format!("{}: coroutines are outside v0", self.f.name);
                self.unsupported.push(message);
                self.line("trap;");
            }
        }
        self.line("trap;");
        self.line("ret;");

        let mut t = String::new();
        t.push_str(format!("// {}\n", self.f.name).as_str());
        t.push_str(self.insts[index].proto.as_str());
        t.push_str("\n{\n");
        let frame = (self.f.frame_max + 15) / 16 * 16;
        if frame > 0 {
            t.push_str(format!("    .local .align 16 .b8 __frame[{}];\n", frame).as_str());
        }
        let mut kind = 0;
        while kind < 6 {
            if self.f.counts[kind] > 0 {
                t.push_str(format!("    .reg {} {}<{}>;\n", DECLARED[kind], PREFIX[kind], self.f.counts[kind]).as_str());
            }
            kind += 1;
        }
        if frame > 0 {
            t.push_str("    mov.u64 %rd0, __frame;\n    cvta.local.u64 %rd0, %rd0;\n");
        }
        if let Some((narrow, wide)) = self.f.zeros {
            // tid * tid + tid is even, which ptxas doesn't know.
            let (narrow, wide) = (self.name_of(Kind::B32, narrow), self.name_of(Kind::B64, wide));
            t.push_str(format!("    mov.u32 {}, %tid.x;\n    mad.lo.u32 {}, {}, {}, {};\n", narrow, narrow, narrow, narrow, narrow).as_str());
            t.push_str(format!("    and.b32 {}, {}, 1;\n    cvt.u64.u32 {}, {};\n", narrow, narrow, wide, narrow).as_str());
        }
        let mut position = 0;
        while position < prologue.len() {
            t.push_str("    ");
            t.push_str(prologue[position].as_str());
            t.push('\n');
            position += 1;
        }
        position = 0;
        while position < self.f.lines.len() {
            let text = self.f.lines[position].as_str();
            if text.ends_with(":") {
                t.push_str(text);
            } else {
                t.push_str("    ");
                t.push_str(text);
            }
            t.push('\n');
            position += 1;
        }
        t.push_str("}\n");
        let mut places: Vec<proof::Place> = Vec::new();
        let mut local = 0;
        while local < self.f.locals.len() {
            let place = self.place_of(self.f.locals[local]);
            places.push(place);
            local += 1;
        }
        self.places.push(places);
        self.bodies.push(t);
        self.f = saved;
    }

    /// Opens the function: locals for its parameters, loaded from .param space, and variables.
    fn prepare(&mut self, index: usize, args: &Vec<Concrete>) -> Lower<Vec<String>> {
        let id = self.insts[index].id;
        let function = match self.program.function(id) {
            Some(function) => function,
            None => return no("no body"),
        };
        let env = match self.types.instantiate(&function.generics, args.as_slice()) {
            Ok(env) => env,
            Err(_) => return no("a function's generic arguments do not fit"),
        };
        self.f.env = Some(env);
        let mut position: usize = 0;
        for parameter in function.parameters.clone() {
            let concrete = self.resolve(parameter)?;
            self.add_local(concrete)?;
            let slot = self.f.locals[position];
            match slot.kind {
                Kind::Zero => {}
                Kind::Mem => {
                    let from = format!("p{}", position);
                    self.load_value(slot, ".param", from.as_str(), 0)?;
                }
                kind => {
                    let reg = self.name_of(kind, slot.reg);
                    self.line(format!("ld.param.{} {}, [p{}];", bits_type(kind), reg, position).as_str());
                }
            }
            position += 1;
        }
        let parameters = position;
        for variable in function.variables.clone() {
            let concrete = self.resolve(variable)?;
            self.add_local(concrete)?;
        }
        // Starts from every variable and no parameter, and takes away until nothing changes.
        let mut in_frame: Vec<bool> = Vec::new();
        while in_frame.len() < self.f.locals.len() {
            in_frame.push(in_frame.len() >= parameters);
        }
        let mut changed = true;
        while changed {
            changed = false;
            frame_pointers(&function.body, &mut in_frame, &mut changed);
        }
        self.f.in_frame = in_frame;
        // The loads above went to the body's lines; move them to the prologue.
        let lines = std::mem::replace(&mut self.f.lines, Vec::new());
        Ok(lines)
    }

    fn add_local(&mut self, ty: Concrete) -> Lower<()> {
        let info = self.info(ty)?;
        let mut reg = 0;
        let mut frame = None;
        let mut parts = None;
        match info.kind {
            // Its address is never read or written, but there has to be one.
            Kind::Zero => frame = Some(0),
            Kind::Mem => match self.leaves(ty) {
                Some(leaves) => parts = Some(self.new_parts(&leaves)),
                None => frame = Some(self.frame_alloc(info.size, info.align)?),
            },
            kind => reg = self.new_reg(kind),
        }
        self.f.locals.push(Slot {
            kind: info.kind,
            size: info.size,
            align: info.align,
            reg,
            frame,
            parts,
            ty,
        });
        Ok(())
    }

    fn frame_alloc(&mut self, size: u64, align: u64) -> Lower<u64> {
        let align = if align == 0 { 1 } else { align };
        if align > 16 {
            return no("a value aligned to more than 16 bytes");
        }
        let start = (self.f.frame_top + align - 1) / align * align;
        self.f.frame_top = start + size;
        if self.f.frame_top > self.f.frame_max {
            self.f.frame_max = self.f.frame_top;
        }
        Ok(start)
    }

    // ---------------------------------------------------------------- registers and lines

    pub fn line(&mut self, text: &str) {
        self.f.lines.push(String::from(text));
    }

    pub fn label(&mut self) -> u32 {
        self.f.labels += 1;
        self.f.labels
    }

    pub fn new_reg(&mut self, kind: Kind) -> u32 {
        let class = class_index(kind);
        let number = self.f.counts[class];
        self.f.counts[class] += 1;
        number
    }

    pub fn name_of(&self, kind: Kind, number: u32) -> String {
        format!("{}{}", PREFIX[class_index(kind)], number)
    }

    pub fn temp(&mut self, kind: Kind) -> String {
        let number = self.new_reg(kind);
        self.name_of(kind, number)
    }

    pub fn pred(&mut self) -> String {
        let number = self.f.counts[RPRED];
        self.f.counts[RPRED] += 1;
        format!("%p{}", number)
    }

    fn reg16(&mut self) -> String {
        let number = self.f.counts[R16];
        self.f.counts[R16] += 1;
        format!("%rs{}", number)
    }

    pub fn slot(&self, local: Local) -> Lower<Slot> {
        if (local as usize) < self.f.locals.len() {
            Ok(self.f.locals[local as usize])
        } else {
            no("a local is out of range")
        }
    }

    fn local_reg(&self, local: Local) -> Lower<String> {
        let slot = self.slot(local)?;
        match slot.kind {
            Kind::Zero | Kind::Mem => no("a local in memory is used as a scalar"),
            kind => Ok(self.name_of(kind, slot.reg)),
        }
    }

    // ---------------------------------------------------------------- operands

    fn operand_type(&self, operand: Operand) -> Lower<Concrete> {
        match operand {
            Operand::Copy(local) => Ok(self.slot(local)?.ty),
            Operand::Constant(ty, _) => self.resolve(ty),
            Operand::WideConstant(ty, _) => self.resolve(ty),
        }
    }

    fn operand_scalar(&self, operand: Operand) -> Lower<Scalar> {
        let ty = self.operand_type(operand)?;
        self.scalar(ty)
    }

    /// A register holding a scalar operand.
    pub fn value(&mut self, operand: Operand) -> Lower<String> {
        match operand {
            Operand::Copy(local) => self.local_reg(local),
            Operand::Constant(ty, bits) => {
                let scalar = self.scalar_of_ty(ty)?;
                self.constant(scalar, bits as u128)
            }
            Operand::WideConstant(ty, bits) => {
                let scalar = self.scalar_of_ty(ty)?;
                self.constant(scalar, bits)
            }
        }
    }

    fn constant(&mut self, scalar: Scalar, bits: u128) -> Lower<String> {
        let reg = match kind_of(scalar) {
            Kind::Zero | Kind::Mem => return no("a constant in memory is used as a scalar"),
            kind => self.temp(kind),
        };
        self.set_constant(reg.as_str(), scalar, bits);
        Ok(reg)
    }

    pub fn set_constant(&mut self, reg: &str, scalar: Scalar, bits: u128) {
        let kind = kind_of(scalar);
        let literal = match kind {
            Kind::B32 => hex32(canonical(scalar, bits)),
            Kind::B64 => hex64(bits as u64),
            Kind::F32 => format!("0f{:08x}", bits as u32),
            _ => format!("0d{:016x}", bits as u64),
        };
        self.line(format!("mov.{} {}, {};", bits_type(kind), reg, literal).as_str());
    }

    /// The generic address of a value in memory: a base register and a constant offset. A value in registers has
    /// none, so whoever asks has to have dealt with those first.
    fn address(&mut self, operand: Operand) -> Lower<(String, u64)> {
        match operand {
            Operand::Copy(local) => {
                let slot = self.slot(local)?;
                match slot.kind {
                    Kind::Mem | Kind::Zero => Ok((String::from("%rd0"), frame_of(slot)?)),
                    _ => no("a scalar is read as a value in memory"),
                }
            }
            Operand::Constant(ty, bits) => self.constant_in_memory(ty, bits as u128),
            Operand::WideConstant(ty, bits) => self.constant_in_memory(ty, bits),
        }
    }

    /// A constant aggregate or wide integer, written to a fresh frame slot.
    fn constant_in_memory(&mut self, ty: Ty, bits: u128) -> Lower<(String, u64)> {
        let concrete = self.resolve(ty)?;
        let info = self.info(concrete)?;
        let at = self.frame_alloc(info.size, info.align)?;
        let is_int = match self.types.view(concrete) {
            View::Scalar(_) => true,
            _ => false,
        };
        if is_int && info.size == 16 {
            let lo = self.temp(Kind::B64);
            let hi = self.temp(Kind::B64);
            self.line(format!("mov.b64 {}, {};", lo, hex64(bits as u64)).as_str());
            self.line(format!("mov.b64 {}, {};", hi, hex64((bits >> 64) as u64)).as_str());
            self.line(format!("st.u64 [%rd0+{}], {};", at, lo).as_str());
            self.line(format!("st.u64 [%rd0+{}], {};", at + 8, hi).as_str());
        } else if bits == 0 {
            self.zero_bytes("%rd0", at, info.size, info.align);
        } else {
            return no("an aggregate constant with bits");
        }
        Ok((String::from("%rd0"), at))
    }

    // ---------------------------------------------------------------- memory

    /// Copies bytes in the widest pieces that the alignment allows. A space is "" (generic) or
    /// ".param", whose base is the name of a .param variable.
    fn copy_bytes(&mut self, from_space: &str, from: &str, from_at: u64, to_space: &str, to: &str, to_at: u64, size: u64, align: u64) {
        let mut at = 0;
        while at < size {
            let w = chunk(align, size, at);
            let (kind, ty) = match w {
                8 => (Kind::B64, "u64"),
                4 => (Kind::B32, "u32"),
                2 => (Kind::B32, "u16"),
                _ => (Kind::B32, "u8"),
            };
            let reg = self.temp(kind);
            let source = ref_text(from, from_at + at);
            let target = ref_text(to, to_at + at);
            self.line(format!("ld{}.{} {}, {};", from_space, ty, reg, source).as_str());
            self.line(format!("st{}.{} {}, {};", to_space, ty, target, reg).as_str());
            at += w;
        }
    }

    fn zero_bytes(&mut self, to: &str, to_at: u64, size: u64, align: u64) {
        let mut at = 0;
        while at < size {
            let w = chunk(align, size, at);
            let ty = match w {
                8 => "u64",
                4 => "u32",
                2 => "u16",
                _ => "u8",
            };
            let target = ref_text(to, to_at + at);
            let reg = if w == 8 { self.temp(Kind::B64) } else { self.temp(Kind::B32) };
            let bits = if w == 8 { "b64" } else { "b32" };
            self.line(format!("mov.{} {}, 0;", bits, reg).as_str());
            self.line(format!("st.{} {}, {};", ty, target, reg).as_str());
            at += w;
        }
    }

    fn load_scalar(&mut self, reg: &str, scalar: Scalar, base: &str, offset: u64) -> Lower<()> {
        self.load_scalar_from("", reg, scalar, base, offset)
    }

    pub fn load_scalar_from(&mut self, space: &str, reg: &str, scalar: Scalar, base: &str, offset: u64) -> Lower<()> {
        let suffix = memory_suffix(scalar)?;
        let at = ref_text(base, offset);
        self.line(format!("ld{}.{} {}, {};", space, suffix, reg, at).as_str());
        Ok(())
    }

    fn store_scalar(&mut self, reg: &str, scalar: Scalar, base: &str, offset: u64) -> Lower<()> {
        self.store_scalar_to("", reg, scalar, base, offset)
    }

    pub fn store_scalar_to(&mut self, space: &str, reg: &str, scalar: Scalar, base: &str, offset: u64) -> Lower<()> {
        let suffix = match memory_suffix(scalar)? {
            "s8" => "u8",
            "s16" => "u16",
            "s32" => "u32",
            "s64" => "u64",
            other => other,
        };
        let at = ref_text(base, offset);
        self.line(format!("st{}.{} {}, {};", space, suffix, at, reg).as_str());
        Ok(())
    }

    /// Reads a local's whole value from memory or a .param variable.
    fn load_value(&mut self, slot: Slot, space: &str, base: &str, offset: u64) -> Lower<()> {
        match self.parts(slot) {
            Some(parts) => self.load_parts(&parts, space, base, offset),
            None => {
                self.copy_bytes(space, base, offset, "", "%rd0", frame_of(slot)?, slot.size, slot.align);
                Ok(())
            }
        }
    }

    /// Writes a value that isn't a scalar to memory or a .param variable. Its type alone decides the size of
    /// each piece, so that both sides of a call agree on them.
    fn store_value(&mut self, operand: Operand, ty: Concrete, space: &str, base: &str, offset: u64) -> Lower<()> {
        match self.operand_parts(operand, ty)? {
            Some(parts) => self.store_parts(&parts, space, base, offset),
            None => {
                let info = self.info(ty)?;
                let (from, at) = self.address(operand)?;
                self.copy_bytes("", from.as_str(), at, space, base, offset, info.size, info.align);
                Ok(())
            }
        }
    }

    /// Copies a whole value that isn't a scalar into a local.
    fn copy_value(&mut self, slot: Slot, source: Operand) -> Lower<()> {
        if let Some(parts) = self.parts(slot) {
            return self.fill_part(&parts, 0, source, slot.ty);
        }
        let home = frame_of(slot)?;
        let (from, at) = self.address(source)?;
        if from.as_str() != "%rd0" || at != home {
            self.copy_bytes("", from.as_str(), at, "", "%rd0", home, slot.size, slot.align);
        }
        Ok(())
    }

    /// The offset and size of each piece in which a value travels through a .param variable.
    fn pieces(&mut self, ty: Concrete, info: Info) -> Lower<Vec<(u64, u64)>> {
        let mut found: Vec<(u64, u64)> = Vec::new();
        if let Some(leaves) = self.leaves(ty) {
            for leaf in &leaves {
                found.push((leaf.offset, leaf.size));
            }
            return Ok(found);
        }
        let mut at = 0;
        while at < info.size {
            let w = chunk(info.align, info.size, at);
            found.push((at, w));
            at += w;
        }
        Ok(found)
    }

    /// Moves a register into a scalar at an offset in a local.
    fn set_part(&mut self, slot: Slot, offset: u64, scalar: Scalar, reg: &str) -> Lower<()> {
        match self.parts(slot) {
            Some(parts) => self.move_to_part(&parts, offset, scalar, reg),
            None => self.store_scalar(reg, scalar, "%rd0", frame_of(slot)? + offset),
        }
    }

    /// Writes an operand of type `ty` to memory.
    fn store_operand(&mut self, operand: Operand, ty: Concrete, base: &str, offset: u64) -> Lower<()> {
        let info = self.info(ty)?;
        match info.kind {
            Kind::Zero => Ok(()),
            Kind::Mem => self.store_value(operand, ty, "", base, offset),
            _ => {
                let scalar = self.scalar(ty)?;
                let reg = self.value(operand)?;
                self.store_scalar(reg.as_str(), scalar, base, offset)
            }
        }
    }

    /// Reads a value of type `ty` from memory into a local.
    fn load_into(&mut self, target: Local, ty: Concrete, base: &str, offset: u64) -> Lower<()> {
        let slot = self.slot(target)?;
        let info = self.info(ty)?;
        match slot.kind {
            Kind::Zero => Ok(()),
            Kind::Mem => {
                if info.size != slot.size {
                    return no("a value and its local have different sizes");
                }
                self.load_value(slot, "", base, offset)
            }
            kind => {
                let scalar = self.scalar(ty)?;
                let reg = self.name_of(kind, slot.reg);
                self.load_scalar(reg.as_str(), scalar, base, offset)
            }
        }
    }

    /// A place's address: a base register and a constant offset, its type, and whether it may be at any
    /// address. A PTX load or store has to be aligned to its size.
    fn place(&mut self, place: &Place<'_>) -> Lower<(String, u64, Concrete, bool)> {
        let mut base = self.value(place.pointer)?;
        let mut copied = false;
        let mut ty = self.resolve(place.ty)?;
        let mut offset: u64 = 0;
        let mut unaligned = false;
        for projection in place.projections.clone() {
            match projection {
                Projection::Field(variant, index) => {
                    let (more, field) = self.field(ty, variant, index as u64)?;
                    offset = offset.wrapping_add(more);
                    ty = field;
                }
                Projection::Element(index) => {
                    let element = match self.types.view(ty) {
                        View::Array(element, _) | View::Simd(element, _) => element,
                        _ => return no("an index into a type that is not an array"),
                    };
                    let size = self.info(element)?.size;
                    self.scaled(index, size, &mut base, &mut copied, &mut offset)?;
                    ty = element;
                }
                Projection::Further(count) => {
                    let size = self.info(ty)?.size;
                    self.scaled(count, size, &mut base, &mut copied, &mut offset)?;
                }
                Projection::Unaligned => unaligned = true,
            }
        }
        if (offset as i64) < -MOST_OFFSET || (offset as i64) > MOST_OFFSET {
            let next = self.temp(Kind::B64);
            self.line(format!("add.u64 {}, {}, {};", next, base, hex64(offset)).as_str());
            base = next;
            offset = 0;
        }
        Ok((base, offset, ty, unaligned))
    }

    fn scaled(&mut self, count: Operand, size: u64, base: &mut String, copied: &mut bool, offset: &mut u64) -> Lower<()> {
        match count {
            Operand::Constant(_, bits) => {
                *offset = offset.wrapping_add(bits.wrapping_mul(size));
                Ok(())
            }
            _ => {
                if size == 0 {
                    return Ok(());
                }
                let reg = self.value(count)?;
                let scalar = self.operand_scalar(count)?;
                let wide = if kind_of(scalar) == Kind::B64 {
                    reg
                } else {
                    let t = self.temp(Kind::B64);
                    let from = if is_signed(scalar) { "s32" } else { "u32" };
                    let to = if is_signed(scalar) { "s64" } else { "u64" };
                    self.line(format!("cvt.{}.{} {}, {};", to, from, t, reg).as_str());
                    t
                };
                let next = self.temp(Kind::B64);
                self.line(format!("mad.lo.u64 {}, {}, {}, {};", next, wide, size, base).as_str());
                *base = next;
                *copied = true;
                Ok(())
            }
        }
    }

    // ---------------------------------------------------------------- enums

    /// The variant of an enum value in memory, as a u32 register.
    fn variant_at(&mut self, base: &str, offset: u64, ty: Concrete) -> Lower<String> {
        self.info(ty)?;
        let mut tags: Vec<(u32, u64)> = Vec::new();
        let (count, untagged, tag_offset, tag_size) = match self.types.try_shape(ty) {
            Some(shape) => {
                let count = shape.variant_count();
                let mut variant = 0;
                while variant < count {
                    match shape.tag_of_variant(variant) {
                        Some(number) => tags.push((variant, number)),
                        None => {}
                    }
                    variant += 1;
                }
                (count, shape.untagged(), shape.tag().offset(), shape.tag().size())
            }
            None => return no("a type has no variants"),
        };
        let _ = count;
        let result = self.temp(Kind::B32);
        let otherwise = match untagged {
            Some(variant) => variant,
            None => 0,
        };
        self.line(format!("mov.b32 {}, {};", result, otherwise).as_str());
        if tags.is_empty() {
            return Ok(result);
        }
        let (kind, load) = match tag_size {
            1 => (Kind::B32, "u8"),
            2 => (Kind::B32, "u16"),
            4 => (Kind::B32, "u32"),
            8 => (Kind::B64, "u64"),
            _ => return no("a tag of an odd size"),
        };
        let tag = self.temp(kind);
        let at = ref_text(base, offset + tag_offset);
        self.line(format!("ld.{} {}, {};", load, tag, at).as_str());
        let mut index = 0;
        while index < tags.len() {
            let (variant, number) = tags[index];
            let p = self.pred();
            if kind == Kind::B64 {
                self.line(format!("setp.eq.u64 {}, {}, {};", p, tag, hex64(number)).as_str());
            } else {
                self.line(format!("setp.eq.u32 {}, {}, {};", p, tag, hex32(number)).as_str());
            }
            self.line(format!("selp.b32 {}, {}, {}, {};", result, variant, result, p).as_str());
            index += 1;
        }
        Ok(result)
    }

    fn write_tag(&mut self, base: &str, offset: u64, ty: Concrete, variant: u32) -> Lower<()> {
        let found = match self.types.try_shape(ty) {
            Some(shape) => match shape.tag_of_variant(variant) {
                Some(number) => Some((number, shape.tag().offset(), shape.tag().size())),
                None => None,
            },
            None => None,
        };
        let (number, tag_offset, tag_size) = match found {
            Some(found) => found,
            None => return Ok(()),
        };
        let at = ref_text(base, offset + tag_offset);
        if tag_size == 8 {
            let reg = self.temp(Kind::B64);
            self.line(format!("mov.b64 {}, {};", reg, hex64(number)).as_str());
            self.line(format!("st.u64 {}, {};", at, reg).as_str());
            return Ok(());
        }
        let store = match tag_size {
            1 => "u8",
            2 => "u16",
            4 => "u32",
            _ => return no("a tag of an odd size"),
        };
        let reg = self.temp(Kind::B32);
        self.line(format!("mov.b32 {}, {};", reg, hex32(number)).as_str());
        self.line(format!("st.{} {}, {};", store, at, reg).as_str());
        Ok(())
    }

    // ---------------------------------------------------------------- statements

    /// Whether every way through a body ends in a panic or an abort. The launch then fails, so nobody
    /// sees what the body computes first, and it can trap at once. That leaves out the code that
    /// formats and prints a panic's message, which a GPU has no use for.
    fn always_fails(&self, body: Body<'_>) -> bool {
        for statement in body {
            match &statement {
                Statement::Abort(_) => return true,
                Statement::Call(_, FunctionRef::Function(id, _), _) => {
                    if is_panic(self.program.function_name(*id).as_str()) {
                        return true;
                    }
                }
                Statement::WithStorage(_, _, inner) | Statement::Block(inner) => {
                    if self.always_fails(inner.clone()) {
                        return true;
                    }
                }
                Statement::Cond(_, on_true, on_false) => {
                    if self.always_fails(on_true.clone()) && self.always_fails(on_false.clone()) {
                        return true;
                    }
                }
                _ => {}
            }
            if can_leave(&statement, 0) {
                return false;
            }
        }
        false
    }

    fn body(&mut self, body: Body<'_>) {
        if self.always_fails(body.clone()) {
            self.line("trap;");
            return;
        }
        for statement in body {
            self.guarded(&statement);
        }
    }

    fn guarded(&mut self, statement: &Statement<'_>) {
        let mark = self.f.lines.len();
        let control = self.f.control.len();
        // What a statement keeps in the frame beside the locals is read before it ends, so the next one
        // can use the same bytes.
        let top = self.f.frame_top;
        let done = self.statement(statement);
        self.f.frame_top = top;
        if self.f.calling_loops > 0 && done.is_ok() {
            match statement {
                Statement::Assign(target, _) | Statement::Call(target, _, _) | Statement::Bulk(target, _, _) | Statement::ReadConstant(target, _, _, _) => {
                    self.keep_per_thread(*target)
                }
                _ => {}
            }
        }
        match done {
            Ok(()) => {}
            Err(reason) => {
                self.f.lines.truncate(mark);
                self.f.control.truncate(control);
                self.line("trap;");
                let message = format!("{}: {}", self.f.name, reason);
                self.unsupported.push(message);
            }
        }
    }

    /// Mixes a zero into a local's integers that ptxas can't tell from another number, different in each thread.
    ///
    /// ptxas keeps a value that it takes to be the same in all 32 threads of a warp in one uniform register for
    /// all of them. For a loop's counter that holds only while the threads go around together. Threads that
    /// come back from a call at different times each add to the one counter, and the loop ends early
    /// (docs/EVIDENCE.md, E27). A value that changes in such a loop is one that the loop assigns, so with this
    /// none of them is uniform.
    fn keep_per_thread(&mut self, target: Local) {
        let slot = match self.slot(target) {
            Ok(slot) => slot,
            Err(_) => return,
        };
        let registers = match self.parts(slot) {
            Some(parts) => self.registers(&parts),
            None => vec![(slot.kind, slot.reg)],
        };
        for (kind, reg) in registers {
            if kind != Kind::B32 && kind != Kind::B64 {
                continue;
            }
            let zeros = self.zeros();
            let name = self.name_of(kind, reg);
            if kind == Kind::B64 {
                self.line(format!("add.u64 {}, {}, {};", name, name, self.name_of(kind, zeros.1)).as_str());
            } else {
                self.line(format!("add.u32 {}, {}, {};", name, name, self.name_of(kind, zeros.0)).as_str());
            }
        }
    }

    /// The registers with the zero of `keep_per_thread`, which the function sets first of all.
    pub fn zeros(&mut self) -> (u32, u32) {
        let zeros = match self.f.zeros {
            Some(zeros) => zeros,
            None => (self.new_reg(Kind::B32), self.new_reg(Kind::B64)),
        };
        self.f.zeros = Some(zeros);
        zeros
    }

    /// Traps if a pointer about to be written, whose address is in `base`, isn't into the thread's own frames. Every
    /// thread shares all other memory.
    pub fn check_frame(&mut self, pointer: Operand, base: &str) {
        if !points_to_frame(Some(pointer), &self.f.in_frame) {
            let p = self.pred();
            self.line(format!("isspacep.local {}, {};", p, base).as_str());
            self.line(format!("@!{} trap;", p).as_str());
        }
    }

    fn statement(&mut self, statement: &Statement<'_>) -> Lower<()> {
        match statement {
            Statement::Assign(target, rvalue) => self.assign(*target, rvalue),
            Statement::Store(place, source) => {
                let (base, offset, ty, unaligned) = self.place(place)?;
                if self.info(ty)?.size > 0 {
                    self.check_frame(place.pointer, base.as_str());
                }
                if !unaligned {
                    return self.store_operand(*source, ty, base.as_str(), offset);
                }
                let info = self.info(ty)?;
                let at = self.frame_alloc(info.size, info.align)?;
                self.store_operand(*source, ty, "%rd0", at)?;
                self.copy_bytes("", "%rd0", at, "", base.as_str(), offset, info.size, 1);
                Ok(())
            }
            Statement::Call(target, callee, operands) => self.call(*target, callee, operands),
            Statement::WithStorage(target, ty, body) => {
                let concrete = self.resolve(*ty)?;
                let info = self.info(concrete)?;
                let at = self.frame_alloc(info.size, info.align)?;
                // A value with no size still has an address, and it isn't null, so there has to be a frame.
                if self.f.frame_max == 0 {
                    self.f.frame_max = 1;
                }
                let reg = self.local_reg(*target)?;
                self.line(format!("add.u64 {}, %rd0, {};", reg, at).as_str());
                self.body(body.clone());
                Ok(())
            }
            Statement::Cond(test, on_true, on_false) => {
                let reg = self.value(*test)?;
                let p = self.pred();
                let otherwise = self.label();
                let done = self.label();
                self.line(format!("setp.ne.u32 {}, {}, 0;", p, reg).as_str());
                self.line(format!("@!{} bra $L{};", p, otherwise).as_str());
                self.f.control.push(Ctl::Other);
                self.body(on_true.clone());
                self.line(format!("bra $L{};", done).as_str());
                self.line(format!("$L{}:", otherwise).as_str());
                self.body(on_false.clone());
                self.line(format!("$L{}:", done).as_str());
                self.f.control.pop();
                Ok(())
            }
            Statement::Switch(source, arms, otherwise) => self.switch(*source, arms, otherwise),
            Statement::Block(body) => {
                let end = self.label();
                self.f.control.push(Ctl::Block(end));
                self.body(body.clone());
                self.f.control.pop();
                self.line(format!("$L{}:", end).as_str());
                Ok(())
            }
            Statement::Loop(body) => {
                let top = self.label();
                self.line(format!("$L{}:", top).as_str());
                self.f.control.push(Ctl::Loop(top));
                let calls = has_call(body) as u32;
                self.f.calling_loops += calls;
                self.body(body.clone());
                self.f.calling_loops -= calls;
                self.f.control.pop();
                self.line(format!("bra $L{};", top).as_str());
                Ok(())
            }
            Statement::Exit(depth) => {
                let mut wanted = *depth;
                let mut position = self.f.control.len();
                while position > 0 {
                    position -= 1;
                    match self.f.control[position] {
                        Ctl::Other => {}
                        Ctl::Block(end) => {
                            if wanted == 0 {
                                self.line(format!("bra $L{};", end).as_str());
                                return Ok(());
                            }
                            wanted -= 1;
                        }
                        Ctl::Loop(top) => {
                            if wanted == 0 {
                                self.line(format!("bra $L{};", top).as_str());
                                return Ok(());
                            }
                            wanted -= 1;
                        }
                    }
                }
                no("an exit leaves the function")
            }
            Statement::Return(source) => self.return_(*source),
            Statement::Abort(kind) => {
                let _ = match kind {
                    AbortKind::UserAbort => 0,
                    _ => 1,
                };
                self.line("trap;");
                Ok(())
            }
            Statement::Unreachable => {
                self.line("trap;");
                Ok(())
            }
            Statement::Vector(_, _) => no("vector operations are outside v0"),
            Statement::Bulk(target, op, operands) => self.bulk(*target, *op, operands),
            Statement::ReadConstant(target, GenericArg::Known(witness), trait_id, index) => {
                let witness = self.lookup(*witness)?;
                self.read_constant(*target, witness, *trait_id, *index)
            }
            Statement::ReadConstant(_, _, _, _) => no("reading a table's constant is outside v0"),
            Statement::WithWitness(_, _, _, _, _) => no("opening a table is outside v0"),
            Statement::Label(_) => no("coroutines are outside v0"),
        }
    }

    fn return_(&mut self, source: Operand) -> Lower<()> {
        let result = self.f.result;
        match result.kind {
            Kind::Zero => {}
            Kind::Mem => {
                let ty = self.operand_type(source)?;
                self.store_value(source, ty, ".param", "retval", 0)?;
            }
            kind => {
                let reg = self.value(source)?;
                self.line(format!("st.param.{} [retval], {};", bits_type(kind), reg).as_str());
            }
        }
        self.line("ret;");
        Ok(())
    }

    fn switch(&mut self, source: Operand, arms: &List<'_, Arm<'_>>, otherwise: &Body<'_>) -> Lower<()> {
        let scalar = self.operand_scalar(source)?;
        let kind = kind_of(scalar);
        if kind != Kind::B32 && kind != Kind::B64 {
            return no("a switch on a value that is not an integer of 64 bits or fewer");
        }
        let reg = self.value(source)?;
        let w = width(scalar);
        let done = self.label();
        let other = self.label();
        let mut targets: Vec<u32> = Vec::new();
        for arm in arms.clone() {
            let target = self.label();
            targets.push(target);
            for key in arm.keys.clone() {
                let key = if w < 128 { key & ((1u128 << w) - 1) } else { key };
                let p = self.pred();
                if kind == Kind::B64 {
                    self.line(format!("setp.eq.b64 {}, {}, {};", p, reg, hex64(key as u64)).as_str());
                } else {
                    self.line(format!("setp.eq.b32 {}, {}, {};", p, reg, hex32(canonical(scalar, key))).as_str());
                }
                self.line(format!("@{} bra $L{};", p, target).as_str());
            }
        }
        self.line(format!("bra $L{};", other).as_str());
        self.f.control.push(Ctl::Other);
        let mut index = 0;
        for arm in arms.clone() {
            self.line(format!("$L{}:", targets[index]).as_str());
            self.body(arm.body.clone());
            self.line(format!("bra $L{};", done).as_str());
            index += 1;
        }
        self.line(format!("$L{}:", other).as_str());
        self.body(otherwise.clone());
        self.f.control.pop();
        self.line(format!("$L{}:", done).as_str());
        Ok(())
    }

    // ---------------------------------------------------------------- calls

    fn known_all(&self, sources: &List<'_, GenericArg>) -> Lower<Vec<Concrete>> {
        let mut found: Vec<Concrete> = Vec::new();
        for source in sources.clone() {
            match source {
                GenericArg::Known(term) => found.push(self.lookup(term)?),
                _ => return no("a generic argument read from a table is outside v0"),
            }
        }
        Ok(found)
    }

    /// Loads a trait's constant from the static that holds it.
    fn read_constant(&mut self, target: Local, witness: Concrete, trait_id: ItemId, index: u32) -> Lower<()> {
        let id = match self.types.view(witness) {
            View::Witness(id) => id,
            _ => return no("a trait's constant isn't found"),
        };
        let mut place = None;
        match self.types.declaration(id) {
            Some(Declaration::Impl(found)) if found.trait_id == trait_id => {
                let mut position = 0;
                for constant in found.constants.clone() {
                    if position == index {
                        place = Some(constant);
                    }
                    position += 1;
                }
            }
            _ => {}
        }
        let holder = match place {
            Some(ImplConstant::InStatic(holder)) => holder,
            Some(_) => return no("a trait's constant from a parameter is outside v0"),
            None => return no("a trait's constant isn't found"),
        };
        let name = self.static_name(holder)?;
        let from = self.temp(Kind::B64);
        self.line(format!("mov.u64 {}, {};", from, name).as_str());
        self.line(format!("cvta.global.u64 {}, {};", from, from).as_str());
        let ty = self.slot(target)?.ty;
        self.load_into(target, ty, from.as_str(), 0)
    }

    fn call(&mut self, target: Local, callee: &FunctionRef<'_>, operands: &List<'_, Operand>) -> Lower<()> {
        let (id, args) = match callee {
            FunctionRef::Function(id, generic) => (*id, self.known_all(generic)?),
            FunctionRef::Method(GenericArg::Known(witness), trait_id, index, generic) => {
                let witness = self.lookup(*witness)?;
                let (id, mut args) = match self.types.method(witness, *trait_id, *index) {
                    Ok(found) => found,
                    Err(_) => return no("a trait's method isn't found"),
                };
                for more in self.known_all(generic)? {
                    args.push(more);
                }
                (id, args)
            }
            FunctionRef::Method(_, _, _, _) => return no("method calls through a table are outside v0"),
            FunctionRef::Indirect(_) => return no("calls through a pointer are outside v0"),
            FunctionRef::IndirectC(_) => return no("foreign functions can't run on the GPU"),
        };
        let index = self.instance(id, args)?;
        let params = self.insts[index].params.clone();
        let result = self.insts[index].result;
        let name = self.insts[index].name.clone();
        let mut sources: Vec<Operand> = Vec::new();
        for operand in operands.clone() {
            sources.push(operand);
        }
        if sources.len() != params.len() {
            return no("a call with the wrong number of arguments");
        }
        // Scalars are read before the scope opens, so constants get their registers first.
        let mut regs: Vec<String> = Vec::new();
        let mut position = 0;
        while position < sources.len() {
            match params[position].kind {
                Kind::Zero | Kind::Mem => regs.push(String::new()),
                _ => {
                    let reg = self.value(sources[position])?;
                    regs.push(reg);
                }
            }
            position += 1;
        }
        self.line("{");
        let mut list = String::new();
        position = 0;
        while position < sources.len() {
            let p = params[position];
            let arg = format!("a{}", position);
            match p.kind {
                Kind::Zero => {}
                Kind::Mem => {
                    self.line(format!(".param .align {} .b8 {}[{}];", p.align, arg, p.size).as_str());
                    let ty = self.operand_type(sources[position])?;
                    self.store_value(sources[position], ty, ".param", arg.as_str(), 0)?;
                }
                kind => {
                    self.line(format!(".param {} {};", param_type(kind), arg).as_str());
                    self.line(format!("st.param.{} [{}], {};", bits_type(kind), arg, regs[position]).as_str());
                }
            }
            if p.kind != Kind::Zero {
                if !list.is_empty() {
                    list.push_str(", ");
                }
                list.push_str(arg.as_str());
            }
            position += 1;
        }
        let slot = self.slot(target)?;
        match result.kind {
            Kind::Zero => self.line(format!("call {}, ({});", name, list).as_str()),
            Kind::Mem => {
                self.line(format!(".param .align {} .b8 r[{}];", result.align, result.size).as_str());
                self.line(format!("call (r), {}, ({});", name, list).as_str());
                if slot.kind == Kind::Mem {
                    self.load_value(slot, ".param", "r", 0)?;
                }
            }
            kind => {
                self.line(format!(".param {} r;", param_type(kind)).as_str());
                self.line(format!("call (r), {}, ({});", name, list).as_str());
                if slot.kind == kind {
                    let reg = self.name_of(kind, slot.reg);
                    self.line(format!("ld.param.{} {}, [r];", bits_type(kind), reg).as_str());
                }
            }
        }
        self.line("}");
        Ok(())
    }

    // ---------------------------------------------------------------- rvalues

    fn assign(&mut self, target: Local, rvalue: &Rvalue<'_>) -> Lower<()> {
        let slot = self.slot(target)?;
        if slot.kind == Kind::Zero {
            // There is no value to compute, but there may be an effect. So what is dropped is listed, and all
            // else is refused: an atomic store gives `()` too.
            return match rvalue {
                Rvalue::Load(place) => {
                    self.place(place)?;
                    Ok(())
                }
                Rvalue::Operand(_) | Rvalue::Construct(_, _, _) | Rvalue::Extract(_, _, _) => Ok(()),
                Rvalue::Intrinsic(intrinsic, _) => match intrinsic {
                    Intrinsic::Select(_)
                    | Intrinsic::Repeat(_)
                    | Intrinsic::BlackBox(_)
                    | Intrinsic::Transmute(_, _)
                    | Intrinsic::Prefetch
                    | Intrinsic::SpinLoop
                    | Intrinsic::Fence => Ok(()),
                    _ => no("this intrinsic is outside v0"),
                },
                _ => no("this rvalue, of a type with no size, is outside v0"),
            };
        }
        match rvalue {
            Rvalue::Operand(source) => match slot.kind {
                Kind::Mem => self.copy_value(slot, *source),
                kind => {
                    let reg = self.value(*source)?;
                    let to = self.name_of(kind, slot.reg);
                    self.line(format!("mov.{} {}, {};", bits_type(kind), to, reg).as_str());
                    Ok(())
                }
            },
            Rvalue::Unary(operator, ty, source) => {
                let scalar = self.scalar_of_ty(*ty)?;
                if is_wide(scalar) {
                    return self.wide_unary(*operator, *source, slot);
                }
                let reg = self.unary(*operator, scalar, *source)?;
                self.set(target, reg.as_str())
            }
            Rvalue::Binary(operator, ty, left, right) => {
                let scalar = self.scalar_of_ty(*ty)?;
                if is_wide(scalar) && !is_comparison(*operator) && *operator != BinaryOp::ThreeWay {
                    return self.wide_binary(*operator, scalar, *left, *right, slot);
                }
                let reg = self.binary(*operator, scalar, *left, *right)?;
                self.set(target, reg.as_str())
            }
            Rvalue::MulAdd(Mode::Strict | Mode::AnyNan, ty, a, b, c) => {
                let scalar = self.scalar_of_ty(*ty)?;
                let format = match scalar {
                    Scalar::Float(format) => format,
                    _ => return no("a fused multiply-add on integers"),
                };
                let (ra, rb, rc) = (self.value(*a)?, self.value(*b)?, self.value(*c)?);
                let kind = kind_of(scalar);
                let out = self.temp(kind);
                self.line(format!("fma.rn.{} {}, {}, {}, {};", float_suffix(format), out, ra, rb, rc).as_str());
                self.set(target, out.as_str())
            }
            Rvalue::Cast(from, to, source) => self.cast(*from, *to, *source, slot),
            Rvalue::TruncatingCast(from, to, source) => self.cast(*from, *to, *source, slot),
            Rvalue::RoundingCast(Mode::Strict | Mode::AnyNan, from, to, source) => self.cast(*from, *to, *source, slot),
            Rvalue::SaturatingCast(from, to, source) => {
                let origin = self.scalar_of_ty(*from)?;
                let goal = self.scalar_of_ty(*to)?;
                let format = match origin {
                    Scalar::Float(format) => format,
                    _ => return no("a saturating cast from an integer is outside v0"),
                };
                let reg = self.value(*source)?;
                let clamped = self.temp(kind_of(goal));
                let suffix = match memory_suffix(goal)? {
                    "f32" | "f64" => return no("a saturating cast to a float"),
                    other => other,
                };
                if width(goal) < 32 {
                    // Into a 16-bit register at the target's width, which clamps; then widen.
                    let narrow = self.reg16();
                    self.line(format!("cvt.rzi.sat.{}.{} {}, {};", suffix, float_suffix(format), narrow, reg).as_str());
                    let widen = if is_signed(goal) { "cvt.s32.s16" } else { "cvt.u32.u16" };
                    self.line(format!("{} {}, {};", widen, clamped, narrow).as_str());
                } else {
                    self.line(format!("cvt.rzi.sat.{}.{} {}, {};", suffix, float_suffix(format), clamped, reg).as_str());
                }
                // MIR gives 0 for a NaN. What cvt gives depends on the types, and isn't always 0.
                let p = self.pred();
                let out = self.temp(kind_of(goal));
                let bits = if kind_of(goal) == Kind::B64 { "b64" } else { "b32" };
                self.line(format!("setp.nan.{} {}, {}, {};", float_suffix(format), p, reg, reg).as_str());
                self.line(format!("selp.{} {}, 0, {}, {};", bits, out, clamped, p).as_str());
                self.set(target, out.as_str())
            }
            Rvalue::BitCast(_, _, source) => {
                let reg = self.value(*source)?;
                let kind = slot.kind;
                let to = self.name_of(kind, slot.reg);
                let bits = if kind == Kind::B64 || kind == Kind::F64 { "b64" } else { "b32" };
                self.line(format!("mov.{} {}, {};", bits, to, reg).as_str());
                Ok(())
            }
            Rvalue::ChooseBits(_, source) => {
                // A NaN may take any bits, and the register's are among them.
                let reg = self.value(*source)?;
                self.set(target, reg.as_str())
            }
            Rvalue::Construct(ty, variant, sources) => {
                let concrete = self.resolve(*ty)?;
                let info = self.info(concrete)?;
                if info.kind != Kind::Mem {
                    // A one-field value that is a scalar.
                    let mut index = 0;
                    for source in sources.clone() {
                        if index == 0 {
                            let reg = self.value(source)?;
                            self.set(target, reg.as_str())?;
                        }
                        index += 1;
                    }
                    return Ok(());
                }
                if let Some(parts) = self.parts(slot) {
                    let mut index: u64 = 0;
                    for source in sources.clone() {
                        let (offset, field) = self.field(concrete, *variant, index)?;
                        self.fill_part(&parts, offset, source, field)?;
                        index += 1;
                    }
                    return Ok(());
                }
                let mut aliased = false;
                for source in sources.clone() {
                    if source == Operand::Copy(target) {
                        aliased = true;
                    }
                }
                let home = frame_of(slot)?;
                let at = if aliased { self.frame_alloc(info.size, info.align)? } else { home };
                let mut index: u64 = 0;
                for source in sources.clone() {
                    let (offset, field) = self.field(concrete, *variant, index)?;
                    self.store_operand(source, field, "%rd0", at + offset)?;
                    index += 1;
                }
                self.write_tag("%rd0", at, concrete, *variant)?;
                if aliased {
                    self.copy_bytes("", "%rd0", at, "", "%rd0", home, info.size, info.align);
                }
                Ok(())
            }
            Rvalue::Extract(source, variant, index) => {
                let ty = self.operand_type(*source)?;
                let (offset, field) = self.field(ty, *variant, *index as u64)?;
                if let Some(parts) = self.operand_parts(*source, ty)? {
                    return self.take_part(target, &parts, offset, field);
                }
                let (base, at) = self.address(*source)?;
                self.load_into(target, field, base.as_str(), at + offset)
            }
            Rvalue::VariantOf(source) => {
                let ty = self.operand_type(*source)?;
                let (base, at) = self.address(*source)?;
                let reg = self.variant_at(base.as_str(), at, ty)?;
                self.set(target, reg.as_str())
            }
            Rvalue::Load(place) => {
                let (base, offset, ty, unaligned) = self.place(place)?;
                if !unaligned {
                    return self.load_into(target, ty, base.as_str(), offset);
                }
                let info = self.info(ty)?;
                let at = self.frame_alloc(info.size, info.align)?;
                self.copy_bytes("", base.as_str(), offset, "", "%rd0", at, info.size, 1);
                self.load_into(target, ty, "%rd0", at)
            }
            Rvalue::AddressOf(place) => {
                let (base, offset, _, _) = self.place(place)?;
                let out = self.temp(Kind::B64);
                self.line(format!("add.u64 {}, {}, {};", out, base, offset as i64).as_str());
                self.set(target, out.as_str())
            }
            Rvalue::VariantAt(place) => {
                let (base, offset, ty, unaligned) = self.place(place)?;
                if unaligned {
                    return no("an unaligned enum's variant is outside v0");
                }
                let reg = self.variant_at(base.as_str(), offset, ty)?;
                self.set(target, reg.as_str())
            }
            Rvalue::SizeOf(ty) => {
                let concrete = self.resolve(*ty)?;
                let size = self.info(concrete)?.size;
                let reg = self.constant(Scalar::Int(IntTy::U64), size as u128)?;
                self.set(target, reg.as_str())
            }
            Rvalue::AlignOf(ty) => {
                let concrete = self.resolve(*ty)?;
                let align = self.info(concrete)?.align;
                let reg = self.constant(Scalar::Int(IntTy::U64), align as u128)?;
                self.set(target, reg.as_str())
            }
            Rvalue::ConstValue(index) => {
                let concrete = self.lookup(*index)?;
                let number = match self.types.view(concrete) {
                    View::Const(number) => number,
                    _ => return no("a term is not a number"),
                };
                let reg = self.constant(Scalar::Int(IntTy::U64), number as u128)?;
                self.set(target, reg.as_str())
            }
            Rvalue::StaticPointer(id) => {
                let name = self.static_name(*id)?;
                let out = self.temp(Kind::B64);
                self.line(format!("mov.u64 {}, {};", out, name).as_str());
                self.line(format!("cvta.global.u64 {}, {};", out, out).as_str());
                self.set(target, out.as_str())
            }
            Rvalue::Intrinsic(intrinsic, operands) => self.intrinsic(target, intrinsic, operands),
            _ => no("this rvalue is outside v0"),
        }
    }

    /// Moves a register into a scalar local.
    pub fn set(&mut self, target: Local, reg: &str) -> Lower<()> {
        let slot = self.slot(target)?;
        match slot.kind {
            Kind::Zero => Ok(()),
            Kind::Mem => no("a scalar is assigned to a value in memory"),
            kind => {
                let to = self.name_of(kind, slot.reg);
                self.line(format!("mov.{} {}, {};", bits_type(kind), to, reg).as_str());
                Ok(())
            }
        }
    }

    /// Brings a 32-bit register back to its canonical form for a narrow type.
    fn normalize(&mut self, reg: &str, scalar: Scalar) {
        let w = width(scalar);
        if kind_of(scalar) != Kind::B32 || w >= 32 {
            return;
        }
        if is_signed(scalar) {
            let shift = 32 - w;
            self.line(format!("shl.b32 {}, {}, {};", reg, reg, shift).as_str());
            self.line(format!("shr.s32 {}, {}, {};", reg, reg, shift).as_str());
        } else {
            let mask = (1u64 << w) - 1;
            self.line(format!("and.b32 {}, {}, {};", reg, reg, hex32(mask)).as_str());
        }
    }

    fn unary(&mut self, operator: UnaryOp, scalar: Scalar, source: Operand) -> Lower<String> {
        let reg = self.value(source)?;
        let kind = kind_of(scalar);
        match scalar {
            Scalar::Float(format) => {
                let f = float_suffix(format);
                match operator {
                    // Only the sign bit changes, even a NaN's. PTX's neg and abs may give any NaN.
                    UnaryOp::Neg => Ok(self.sign_bit(reg.as_str(), format, "xor", 0x8000_0000_0000_0000)),
                    UnaryOp::Abs(Mode::Strict) => {
                        Ok(self.sign_bit(reg.as_str(), format, "and", 0x7fff_ffff_ffff_ffff))
                    }
                    UnaryOp::Sqrt(Mode::Strict | Mode::AnyNan) => {
                        let out = self.temp(kind);
                        self.line(format!("sqrt.rn.{} {}, {};", f, out, reg).as_str());
                        Ok(out)
                    }
                    UnaryOp::IsNan => {
                        let p = self.pred();
                        let out = self.temp(Kind::B32);
                        self.line(format!("setp.nan.{} {}, {}, {};", f, p, reg, reg).as_str());
                        self.line(format!("selp.b32 {}, 1, 0, {};", out, p).as_str());
                        Ok(out)
                    }
                    UnaryOp::ToWhole(Mode::Strict | Mode::AnyNan, way) => {
                        let out = self.temp(kind);
                        let round = match way {
                            Rounding::TowardZero | Rounding::TiesAway => "rzi",
                            Rounding::TowardNegative => "rmi",
                            Rounding::TowardPositive => "rpi",
                            Rounding::TiesEven => "rni",
                        };
                        self.line(format!("cvt.{}.{}.{} {}, {};", round, f, f, out, reg).as_str());
                        if way == Rounding::TiesAway {
                            // PTX has no such rounding. The fraction is exact, so if it is a half or
                            // more, the answer is one further from zero.
                            let (rest, further, p) = (self.temp(kind), self.temp(kind), self.pred());
                            let (half, one) = match format {
                                Format::Binary32 => ("0f3f000000", "0f3f800000"),
                                Format::Binary64 => ("0d3fe0000000000000", "0d3ff0000000000000"),
                            };
                            self.line(format!("sub.rn.{} {}, {}, {};", f, rest, reg, out).as_str());
                            let rest = self.sign_bit(rest.as_str(), format, "and", 0x7fff_ffff_ffff_ffff);
                            self.line(format!("setp.ge.{} {}, {}, {};", f, p, rest, half).as_str());
                            self.line(format!("mov.{} {}, {};", f, further, one).as_str());
                            let step = self.copy_sign(further.as_str(), reg.as_str(), format);
                            self.line(format!("add.rn.{} {}, {}, {};", f, further, out, step).as_str());
                            self.line(format!("selp.{} {}, {}, {}, {};", f, out, further, out, p).as_str());
                        }
                        Ok(out)
                    }
                    UnaryOp::Canonical => {
                        let nan = match format {
                            Format::Binary32 => "0f7fc00000",
                            Format::Binary64 => "0d7ff8000000000000",
                        };
                        let (p, out) = (self.pred(), self.temp(kind));
                        self.line(format!("setp.nan.{} {}, {}, {};", f, p, reg, reg).as_str());
                        self.line(format!("selp.{} {}, {}, {}, {};", f, out, nan, reg, p).as_str());
                        Ok(out)
                    }
                    _ => no("this float operation is outside v0"),
                }
            }
            Scalar::Bool => match operator {
                UnaryOp::Not => {
                    let out = self.temp(Kind::B32);
                    self.line(format!("xor.b32 {}, {}, 1;", out, reg).as_str());
                    Ok(out)
                }
                _ => no("this operation on a bool is outside v0"),
            },
            Scalar::Int(_) => {
                let b = if kind == Kind::B64 { "b64" } else { "b32" };
                let out = self.temp(kind);
                match operator {
                    UnaryOp::Neg => {
                        let s = if kind == Kind::B64 { "s64" } else { "s32" };
                        self.line(format!("neg.{} {}, {};", s, out, reg).as_str());
                    }
                    UnaryOp::Not => self.line(format!("not.{} {}, {};", b, out, reg).as_str()),
                    UnaryOp::Abs(mode @ (Mode::Strict | Mode::Wrapping | Mode::Saturating)) => {
                        // (a ^ s) - s, where s is all ones if a is negative. The PTX ISA doesn't say
                        // what abs gives for the least integer.
                        let (s, last) = if kind == Kind::B64 { ("s64", 63) } else { ("s32", 31) };
                        let sign = self.temp(kind);
                        self.line(format!("shr.{} {}, {}, {};", s, sign, reg, last).as_str());
                        self.line(format!("xor.{} {}, {}, {};", b, out, reg, sign).as_str());
                        self.line(format!("sub.{} {}, {}, {};", s, out, out, sign).as_str());
                        self.normalize(out.as_str(), scalar);
                        if mode == Mode::Saturating {
                            // Only the least integer's comes out negative.
                            let p = self.pred();
                            self.line(format!("setp.lt.{} {}, {}, 0;", s, p, out).as_str());
                            let most = self.constant(scalar, greatest(scalar))?;
                            self.line(format!("selp.{} {}, {}, {}, {};", b, out, most, out, p).as_str());
                        }
                        return Ok(out);
                    }
                    UnaryOp::TrailingZeros => {
                        // The ones of ~a & (a - 1). A bit just past a narrow type's stops the count.
                        let (from, below) = (self.temp(kind), self.temp(kind));
                        let guard = if width(scalar) < 32 { 1u64 << width(scalar) } else { 0 };
                        self.line(format!("or.{} {}, {}, {};", b, from, reg, guard).as_str());
                        self.line(format!("sub.{} {}, {}, 1;", if kind == Kind::B64 { "u64" } else { "u32" }, below, from).as_str());
                        self.line(format!("not.{} {}, {};", b, from, from).as_str());
                        self.line(format!("and.{} {}, {}, {};", b, from, from, below).as_str());
                        if kind == Kind::B64 {
                            let narrow = self.temp(Kind::B32);
                            self.line(format!("popc.b64 {}, {};", narrow, from).as_str());
                            self.line(format!("cvt.u64.u32 {}, {};", out, narrow).as_str());
                        } else {
                            self.line(format!("popc.b32 {}, {};", out, from).as_str());
                        }
                        return Ok(out);
                    }
                    UnaryOp::ReverseBits => {
                        self.line(format!("brev.{} {}, {};", b, out, reg).as_str());
                        if width(scalar) < 32 {
                            self.line(format!("shr.u32 {}, {}, {};", out, out, 32 - width(scalar)).as_str());
                        }
                    }
                    UnaryOp::SwapBytes => {
                        // Swaps halves, then the halves of those, down to bytes.
                        self.line(format!("mov.{} {}, {};", b, out, reg).as_str());
                        let mut step = width(scalar) / 2;
                        while step >= 8 {
                            let mask: u64 = match step {
                                32 => 0x0000_0000_ffff_ffff,
                                16 => 0x0000_ffff_0000_ffff,
                                _ => 0x00ff_00ff_00ff_00ff,
                            };
                            let mask = if kind == Kind::B64 { hex64(mask) } else { hex32(mask) };
                            let (low, high) = (self.temp(kind), self.temp(kind));
                            self.line(format!("and.{} {}, {}, {};", b, low, out, mask).as_str());
                            self.line(format!("shl.{} {}, {}, {};", b, low, low, step).as_str());
                            self.line(format!("shr.{} {}, {}, {};", b, high, out, step).as_str());
                            self.line(format!("and.{} {}, {}, {};", b, high, high, mask).as_str());
                            self.line(format!("or.{} {}, {}, {};", b, out, low, high).as_str());
                            step /= 2;
                        }
                    }
                    UnaryOp::CountOnes => {
                        if kind == Kind::B64 {
                            let narrow = self.temp(Kind::B32);
                            self.line(format!("popc.b64 {}, {};", narrow, reg).as_str());
                            self.line(format!("cvt.u64.u32 {}, {};", out, narrow).as_str());
                        } else {
                            let masked = self.temp(Kind::B32);
                            self.line(format!("mov.b32 {}, {};", masked, reg).as_str());
                            if width(scalar) < 32 {
                                let mask = (1u64 << width(scalar)) - 1;
                                self.line(format!("and.b32 {}, {}, {};", masked, masked, hex32(mask)).as_str());
                            }
                            self.line(format!("popc.b32 {}, {};", out, masked).as_str());
                        }
                        return Ok(out);
                    }
                    UnaryOp::LeadingZeros => {
                        if kind == Kind::B64 {
                            let narrow = self.temp(Kind::B32);
                            self.line(format!("clz.b64 {}, {};", narrow, reg).as_str());
                            self.line(format!("cvt.u64.u32 {}, {};", out, narrow).as_str());
                            return Ok(out);
                        }
                        let w = width(scalar);
                        let masked = self.temp(Kind::B32);
                        self.line(format!("mov.b32 {}, {};", masked, reg).as_str());
                        if w < 32 {
                            let mask = (1u64 << w) - 1;
                            self.line(format!("and.b32 {}, {}, {};", masked, masked, hex32(mask)).as_str());
                        }
                        self.line(format!("clz.b32 {}, {};", out, masked).as_str());
                        if w < 32 {
                            self.line(format!("sub.u32 {}, {}, {};", out, out, 32 - w).as_str());
                        }
                        return Ok(out);
                    }
                    _ => return no("this integer operation is outside v0"),
                }
                self.normalize(out.as_str(), scalar);
                Ok(out)
            }
            _ => no("an operation on a pointer"),
        }
    }

    /// The first float with the second one's sign.
    fn copy_sign(&mut self, value: &str, sign: &str, format: Format) -> String {
        let (kind, float, bits, mask) = match format {
            Format::Binary32 => (Kind::B32, Kind::F32, "b32", hex32(0x8000_0000)),
            Format::Binary64 => (Kind::B64, Kind::F64, "b64", hex64(0x8000_0000_0000_0000)),
        };
        let size = self.sign_bit(value, format, "and", 0x7fff_ffff_ffff_ffff);
        let (low, high, out) = (self.temp(kind), self.temp(kind), self.temp(float));
        self.line(format!("mov.{} {}, {};", bits, low, size).as_str());
        self.line(format!("mov.{} {}, {};", bits, high, sign).as_str());
        self.line(format!("and.{} {}, {}, {};", bits, high, high, mask).as_str());
        self.line(format!("or.{} {}, {}, {};", bits, low, low, high).as_str());
        self.line(format!("mov.{} {}, {};", bits, out, low).as_str());
        out
    }

    /// Combines a float's bits with a mask, whose high half serves a 32-bit float.
    fn sign_bit(&mut self, reg: &str, format: Format, op: &str, mask: u64) -> String {
        let (kind, float, bits, mask) = match format {
            Format::Binary32 => (Kind::B32, Kind::F32, "b32", hex32(mask >> 32)),
            Format::Binary64 => (Kind::B64, Kind::F64, "b64", hex64(mask)),
        };
        let raw = self.temp(kind);
        let out = self.temp(float);
        self.line(format!("mov.{} {}, {};", bits, raw, reg).as_str());
        self.line(format!("{}.{} {}, {}, {};", op, bits, raw, raw, mask).as_str());
        self.line(format!("mov.{} {}, {};", bits, out, raw).as_str());
        out
    }

    fn binary(&mut self, operator: BinaryOp, scalar: Scalar, left: Operand, right: Operand) -> Lower<String> {
        let kind = kind_of(scalar);
        if is_wide(scalar) {
            return self.wide_comparison(operator, scalar, left, right);
        }
        let a = self.value(left)?;
        if operator == BinaryOp::ThreeWay {
            // -1, 0 or 1, as an i8.
            let b = self.value(right)?;
            let ty = if scalar == Scalar::Pointer { "u64" } else { int_suffix(scalar) };
            let (less, more) = (self.pred(), self.pred());
            let out = self.temp(Kind::B32);
            self.line(format!("setp.lt.{} {}, {}, {};", ty, less, a, b).as_str());
            self.line(format!("setp.gt.{} {}, {}, {};", ty, more, a, b).as_str());
            self.line(format!("selp.b32 {}, 1, 0, {};", out, more).as_str());
            self.line(format!("selp.b32 {}, 0xffffffff, {}, {};", out, out, less).as_str());
            return Ok(out);
        }
        if is_comparison(operator) {
            let b = self.value(right)?;
            let p = self.pred();
            let out = self.temp(Kind::B32);
            let ty = match scalar {
                Scalar::Float(format) => float_suffix(format),
                Scalar::Bool => "u32",
                Scalar::Pointer => "u64",
                _ => int_suffix(scalar),
            };
            let is_float = matches!(scalar, Scalar::Float(_));
            let cmp = match operator {
                BinaryOp::Eq => "eq",
                // A NaN is unequal to everything, itself included.
                BinaryOp::Ne => {
                    if is_float {
                        "neu"
                    } else {
                        "ne"
                    }
                }
                BinaryOp::Lt => "lt",
                BinaryOp::Le => "le",
                BinaryOp::Gt => "gt",
                _ => "ge",
            };
            self.line(format!("setp.{}.{} {}, {}, {};", cmp, ty, p, a, b).as_str());
            self.line(format!("selp.b32 {}, 1, 0, {};", out, p).as_str());
            return Ok(out);
        }
        let b = self.value(right)?;
        let out = self.temp(kind);
        match scalar {
            Scalar::Float(format) => {
                let f = float_suffix(format);
                match operator {
                    BinaryOp::CopySign => return Ok(self.copy_sign(a.as_str(), b.as_str(), format)),
                    BinaryOp::Min(Mode::Strict | Mode::AnyNan) | BinaryOp::Max(Mode::Strict | Mode::AnyNan) => {
                        // A tie gives the first, and a NaN gives way. PTX's own puts -0 below +0.
                        let (is_nan, better) = (self.pred(), self.pred());
                        let cmp = if matches!(operator, BinaryOp::Min(_)) { "lt" } else { "gt" };
                        self.line(format!("setp.nan.{} {}, {}, {};", f, is_nan, a, a).as_str());
                        self.line(format!("setp.{}.{} {}, {}, {};", cmp, f, better, b, a).as_str());
                        self.line(format!("selp.{} {}, {}, {}, {};", f, out, b, a, better).as_str());
                        self.line(format!("selp.{} {}, {}, {}, {};", f, out, b, out, is_nan).as_str());
                        return Ok(out);
                    }
                    _ => {}
                }
                let op = match operator {
                    BinaryOp::Add(Mode::Strict | Mode::AnyNan) => "add.rn",
                    BinaryOp::Sub(Mode::Strict | Mode::AnyNan) => "sub.rn",
                    BinaryOp::Mul(Mode::Strict | Mode::AnyNan) => "mul.rn",
                    BinaryOp::Div(Mode::Strict | Mode::AnyNan) => "div.rn",
                    _ => return no("this float operation is outside v0"),
                };
                self.line(format!("{}.{} {}, {}, {};", op, f, out, a, b).as_str());
                Ok(out)
            }
            Scalar::Bool => {
                let op = match operator {
                    BinaryOp::BitAnd => "and",
                    BinaryOp::BitOr => "or",
                    BinaryOp::BitXor => "xor",
                    _ => return no("this operation on bools is outside v0"),
                };
                self.line(format!("{}.b32 {}, {}, {};", op, out, a, b).as_str());
                Ok(out)
            }
            Scalar::Int(_) => {
                let s = int_suffix(scalar);
                let bits = if kind == Kind::B64 { "b64" } else { "b32" };
                match operator {
                    BinaryOp::Add(Mode::Saturating) | BinaryOp::Sub(Mode::Saturating) | BinaryOp::Mul(Mode::Saturating) => {
                        let op = match operator {
                            BinaryOp::Add(_) => WideOp::OverflowingAdd,
                            BinaryOp::Sub(_) => WideOp::OverflowingSub,
                            _ => WideOp::OverflowingMul,
                        };
                        let (wrapped, over) = self.overflowing(op, scalar, a.as_str(), b.as_str())?;
                        let bound = if is_signed(scalar) {
                            // The exact result has the sign of a, or for a product of a ^ b.
                            let (most, low) = (self.constant(scalar, greatest(scalar))?, self.constant(scalar, least(scalar))?);
                            let (sign, p, bound) = (self.temp(kind), self.pred(), self.temp(kind));
                            if op == WideOp::OverflowingMul {
                                self.line(format!("xor.{} {}, {}, {};", bits, sign, a, b).as_str());
                            } else {
                                self.line(format!("mov.{} {}, {};", bits, sign, a).as_str());
                            }
                            self.line(format!("setp.lt.{} {}, {}, 0;", s, p, sign).as_str());
                            self.line(format!("selp.{} {}, {}, {}, {};", bits, bound, low, most, p).as_str());
                            bound
                        } else if op == WideOp::OverflowingSub {
                            self.constant(scalar, 0)?
                        } else {
                            self.constant(scalar, greatest(scalar))?
                        };
                        self.line(format!("selp.{} {}, {}, {}, {};", bits, out, bound, wrapped, over).as_str());
                        return Ok(out);
                    }
                    BinaryOp::RotateLeft | BinaryOp::RotateRight => {
                        // Two shifts of the bits, by n and by -n modulo the width.
                        let w = width(scalar);
                        let n = self.shift_amount(right, b.as_str(), Mode::Wrapping, w)?;
                        let (back, low, high) = (self.temp(Kind::B32), self.temp(kind), self.temp(kind));
                        self.line(format!("sub.u32 {}, 0, {};", back, n).as_str());
                        self.line(format!("and.b32 {}, {}, {};", back, back, w - 1).as_str());
                        let from = self.temp(kind);
                        if w < 32 {
                            self.line(format!("and.b32 {}, {}, {};", from, a, hex32((1u64 << w) - 1)).as_str());
                        } else {
                            self.line(format!("mov.{} {}, {};", bits, from, a).as_str());
                        }
                        let (left_by, right_by) = if operator == BinaryOp::RotateLeft { (&n, &back) } else { (&back, &n) };
                        self.line(format!("shl.{} {}, {}, {};", bits, high, from, left_by).as_str());
                        self.line(format!("shr.{} {}, {}, {};", bits, low, from, right_by).as_str());
                        self.line(format!("or.{} {}, {}, {};", bits, out, high, low).as_str());
                    }
                    BinaryOp::BitNand => {
                        self.line(format!("and.{} {}, {}, {};", bits, out, a, b).as_str());
                        self.line(format!("not.{} {}, {};", bits, out, out).as_str());
                    }
                    BinaryOp::Add(Mode::Strict) | BinaryOp::Add(Mode::Wrapping) => {
                        self.line(format!("add.{} {}, {}, {};", s, out, a, b).as_str());
                    }
                    BinaryOp::Sub(Mode::Strict) | BinaryOp::Sub(Mode::Wrapping) => {
                        self.line(format!("sub.{} {}, {}, {};", s, out, a, b).as_str());
                    }
                    BinaryOp::Mul(Mode::Strict) | BinaryOp::Mul(Mode::Wrapping) => {
                        self.line(format!("mul.lo.{} {}, {}, {};", s, out, a, b).as_str());
                    }
                    BinaryOp::Div(Mode::Strict) => self.line(format!("div.{} {}, {}, {};", s, out, a, b).as_str()),
                    BinaryOp::Rem(Mode::Strict) => self.line(format!("rem.{} {}, {}, {};", s, out, a, b).as_str()),
                    BinaryOp::Min(Mode::Strict) => self.line(format!("min.{} {}, {}, {};", s, out, a, b).as_str()),
                    BinaryOp::Max(Mode::Strict) => self.line(format!("max.{} {}, {}, {};", s, out, a, b).as_str()),
                    BinaryOp::BitAnd => self.line(format!("and.{} {}, {}, {};", bits, out, a, b).as_str()),
                    BinaryOp::BitOr => self.line(format!("or.{} {}, {}, {};", bits, out, a, b).as_str()),
                    BinaryOp::BitXor => self.line(format!("xor.{} {}, {}, {};", bits, out, a, b).as_str()),
                    BinaryOp::Shl(mode @ (Mode::Strict | Mode::Wrapping)) => {
                        let amount = self.shift_amount(right, b.as_str(), mode, width(scalar))?;
                        self.line(format!("shl.{} {}, {}, {};", bits, out, a, amount).as_str());
                    }
                    BinaryOp::Shr(mode @ (Mode::Strict | Mode::Wrapping)) => {
                        let amount = self.shift_amount(right, b.as_str(), mode, width(scalar))?;
                        let shift = if is_signed(scalar) {
                            if kind == Kind::B64 { "s64" } else { "s32" }
                        } else if kind == Kind::B64 {
                            "u64"
                        } else {
                            "u32"
                        };
                        self.line(format!("shr.{} {}, {}, {};", shift, out, a, amount).as_str());
                    }
                    _ => return no("this integer operation is outside v0"),
                }
                self.normalize(out.as_str(), scalar);
                Ok(out)
            }
            _ => no("arithmetic on a pointer"),
        }
    }

    /// A sum, difference or product that wraps, and a predicate that says whether it did.
    fn overflowing(&mut self, op: WideOp, scalar: Scalar, a: &str, b: &str) -> Lower<(String, String)> {
        let kind = kind_of(scalar);
        let name = match op {
            WideOp::OverflowingAdd => "add",
            WideOp::OverflowingSub => "sub",
            WideOp::OverflowingMul => "mul.lo",
            _ => return no("not an operation that overflows"),
        };
        let signed = is_signed(scalar);
        let s = int_suffix(scalar);
        let over = self.pred();
        let out = self.temp(kind);
        if width(scalar) < 32 {
            // The exact result fits 32 bits, so it wrapped if normalizing changes it.
            let exact = self.temp(kind);
            self.line(format!("{}.{} {}, {}, {};", name, s, exact, a, b).as_str());
            self.line(format!("mov.b32 {}, {};", out, exact).as_str());
            self.normalize(out.as_str(), scalar);
            self.line(format!("setp.ne.b32 {}, {}, {};", over, out, exact).as_str());
            return Ok((out, over));
        }
        if width(scalar) == 32 {
            // The same in 64 bits.
            let (widen, s) = if signed { ("cvt.s64.s32", "s64") } else { ("cvt.u64.u32", "u64") };
            let (x, y) = (self.temp(Kind::B64), self.temp(Kind::B64));
            let (exact, back) = (self.temp(Kind::B64), self.temp(Kind::B64));
            self.line(format!("{} {}, {};", widen, x, a).as_str());
            self.line(format!("{} {}, {};", widen, y, b).as_str());
            self.line(format!("{}.{} {}, {}, {};", name, s, exact, x, y).as_str());
            self.line(format!("cvt.u32.u64 {}, {};", out, exact).as_str());
            self.line(format!("{} {}, {};", widen, back, out).as_str());
            self.line(format!("setp.ne.b64 {}, {}, {};", over, back, exact).as_str());
            return Ok((out, over));
        }
        self.line(format!("{}.{} {}, {}, {};", name, s, out, a, b).as_str());
        match (op, signed) {
            (WideOp::OverflowingAdd, false) => {
                self.line(format!("setp.lt.u64 {}, {}, {};", over, out, a).as_str());
            }
            (WideOp::OverflowingSub, false) => {
                self.line(format!("setp.lt.u64 {}, {}, {};", over, a, b).as_str());
            }
            (WideOp::OverflowingAdd, true) | (WideOp::OverflowingSub, true) => {
                self.sign_overflow(op, a, b, out.as_str(), over.as_str());
            }
            _ => {
                // The high half is all copies of the low half's sign, or zero.
                let high = self.temp(Kind::B64);
                self.line(format!("mul.hi.{} {}, {}, {};", s, high, a, b).as_str());
                if signed {
                    let sign = self.temp(Kind::B64);
                    self.line(format!("shr.s64 {}, {}, 63;", sign, out).as_str());
                    self.line(format!("setp.ne.b64 {}, {}, {};", over, high, sign).as_str());
                } else {
                    self.line(format!("setp.ne.b64 {}, {}, 0;", over, high).as_str());
                }
            }
        }
        Ok((out, over))
    }

    /// Whether a signed sum or difference overflowed, from the .b64 registers with the signs: a sum if
    /// the result's sign is neither operand's, a difference if a and b differ and the result isn't a's.
    fn sign_overflow(&mut self, op: WideOp, a: &str, b: &str, result: &str, over: &str) {
        let (x, y) = (self.temp(Kind::B64), self.temp(Kind::B64));
        self.line(format!("xor.b64 {}, {}, {};", x, a, result).as_str());
        let other = if op == WideOp::OverflowingAdd { result } else { a };
        self.line(format!("xor.b64 {}, {}, {};", y, b, other).as_str());
        self.line(format!("and.b64 {}, {}, {};", x, x, y).as_str());
        self.line(format!("setp.lt.s64 {}, {}, 0;", over, x).as_str());
    }

    /// Arithmetic with two results, into the two fields of a struct.
    fn two_results(&mut self, op: WideOp, pair: Ty, sources: &Vec<Operand>, slot: Slot) -> Lower<()> {
        let concrete = self.resolve(pair)?;
        if slot.kind != Kind::Mem {
            return no("two results for a scalar");
        }
        let scalar = self.operand_scalar(sources[0])?;
        let (first, first_ty) = self.field(concrete, 0, 0)?;
        let (second, second_ty) = self.field(concrete, 0, 1)?;
        let (first_scalar, second_scalar) = (self.scalar(first_ty)?, self.scalar(second_ty)?);
        if op == WideOp::WideningMul {
            let (low, high) = self.widening_mul(scalar, sources)?;
            self.set_part(slot, first, first_scalar, low.as_str())?;
            return self.set_part(slot, second, second_scalar, high.as_str());
        }
        if sources.len() != 2 {
            return no("a sum or difference with a carry is outside v0");
        }
        let flag = self.temp(Kind::B32);
        if is_wide(scalar) {
            let name = match op {
                WideOp::OverflowingAdd => "add",
                WideOp::OverflowingSub => "sub",
                _ => return no("this 128-bit operation is outside v0"),
            };
            let (alo, ahi) = self.halves(sources[0])?;
            let (blo, bhi) = self.halves(sources[1])?;
            let (lo, hi) = (self.temp(Kind::B64), self.temp(Kind::B64));
            self.line(format!("{}.cc.u64 {}, {}, {};", name, lo, alo, blo).as_str());
            if is_signed(scalar) {
                self.line(format!("{}c.u64 {}, {}, {};", name, hi, ahi, bhi).as_str());
                let over = self.pred();
                self.sign_overflow(op, ahi.as_str(), bhi.as_str(), hi.as_str(), over.as_str());
                self.line(format!("selp.b32 {}, 1, 0, {};", flag, over).as_str());
            } else {
                // A sum's last carry is 1, and a difference's last borrow makes 0 - 0 all ones.
                self.line(format!("{}c.cc.u64 {}, {}, {};", name, hi, ahi, bhi).as_str());
                let carry = self.temp(Kind::B64);
                self.line(format!("{}c.u64 {}, 0, 0;", name, carry).as_str());
                self.line(format!("cvt.u32.u64 {}, {};", flag, carry).as_str());
                self.line(format!("and.b32 {}, {}, 1;", flag, flag).as_str());
            }
            self.set_part(slot, first, HALF, lo.as_str())?;
            self.set_part(slot, first + 8, HALF, hi.as_str())?;
        } else {
            let (a, b) = (self.value(sources[0])?, self.value(sources[1])?);
            let (out, over) = self.overflowing(op, scalar, a.as_str(), b.as_str())?;
            self.set_part(slot, first, first_scalar, out.as_str())?;
            self.line(format!("selp.b32 {}, 1, 0, {};", flag, over).as_str());
        }
        self.set_part(slot, second, second_scalar, flag.as_str())
    }

    /// Both halves of a product, to which a `u64`'s may add two more numbers.
    fn widening_mul(&mut self, scalar: Scalar, sources: &Vec<Operand>) -> Lower<(String, String)> {
        let kind = kind_of(scalar);
        if is_wide(scalar) {
            return no("a 128-bit widening product is outside v0");
        }
        if sources.len() != 2 && (sources.len() != 4 || scalar != Scalar::Int(IntTy::U64)) {
            return no("a widening product with more to add is outside v0");
        }
        let (a, b) = (self.value(sources[0])?, self.value(sources[1])?);
        let s = int_suffix(scalar);
        let (low, high) = (self.temp(kind), self.temp(kind));
        self.line(format!("mul.lo.{} {}, {}, {};", s, low, a, b).as_str());
        if width(scalar) < 32 {
            self.line(format!("shr.{} {}, {}, {};", s, high, low, width(scalar)).as_str());
            return Ok((low, high));
        }
        self.line(format!("mul.hi.{} {}, {}, {};", s, high, a, b).as_str());
        let mut index = 2;
        while index < sources.len() {
            let more = self.value(sources[index])?;
            self.line(format!("add.cc.u64 {}, {}, {};", low, low, more).as_str());
            self.line(format!("addc.u64 {}, {}, 0;", high, high).as_str());
            index += 1;
        }
        Ok((low, high))
    }

    /// A shift amount as a u32 register. MIR's strict shifts have amounts below the width, and its
    /// wrapping shifts take the amount modulo the width, where PTX's shifts would clamp it.
    fn shift_amount(&mut self, operand: Operand, reg: &str, mode: Mode, bits: u32) -> Lower<String> {
        let scalar = self.operand_scalar(operand)?;
        let amount = match kind_of(scalar) {
            Kind::B32 => String::from(reg),
            Kind::B64 => {
                let out = self.temp(Kind::B32);
                self.line(format!("cvt.u32.u64 {}, {};", out, reg).as_str());
                out
            }
            _ => return no("a shift amount that is not an integer of 64 bits or fewer"),
        };
        Ok(self.wrapped_amount(amount, mode, bits))
    }

    fn wrapped_amount(&mut self, amount: String, mode: Mode, bits: u32) -> String {
        if mode != Mode::Wrapping {
            return amount;
        }
        let out = self.temp(Kind::B32);
        self.line(format!("and.b32 {}, {}, {};", out, amount, bits - 1).as_str());
        out
    }

    // ---------------------------------------------------------------- casts

    fn cast(&mut self, from: Ty, to: Ty, source: Operand, slot: Slot) -> Lower<()> {
        let origin = self.scalar_of_ty(from)?;
        let goal = self.scalar_of_ty(to)?;
        if is_wide(origin) || is_wide(goal) {
            return self.wide_cast(origin, goal, source, slot);
        }
        let reg = self.value(source)?;
        let kind = kind_of(goal);
        if slot.kind != kind {
            return no("a cast's result has another kind than its local");
        }
        let to_reg = self.name_of(kind, slot.reg);
        match (origin, goal) {
            (Scalar::Float(a), Scalar::Float(b)) => {
                if a == b {
                    self.line(format!("mov.{} {}, {};", float_suffix(a), to_reg, reg).as_str());
                } else if b == Format::Binary32 {
                    self.line(format!("cvt.rn.f32.f64 {}, {};", to_reg, reg).as_str());
                } else {
                    self.line(format!("cvt.f64.f32 {}, {};", to_reg, reg).as_str());
                }
                Ok(())
            }
            (Scalar::Float(a), _) => {
                // MIR's plain and rounding casts to an integer take whole numbers that fit.
                let s = int_suffix(goal);
                self.line(format!("cvt.rzi.{}.{} {}, {};", s, float_suffix(a), to_reg, reg).as_str());
                self.normalize(to_reg.as_str(), goal);
                Ok(())
            }
            (_, Scalar::Float(b)) => {
                let s = int_suffix(origin);
                self.line(format!("cvt.rn.{}.{} {}, {};", float_suffix(b), s, to_reg, reg).as_str());
                Ok(())
            }
            _ => {
                let a = kind_of(origin);
                match (a, kind) {
                    (Kind::B32, Kind::B32) | (Kind::B64, Kind::B64) => {
                        self.line(format!("mov.{} {}, {};", bits_type(kind), to_reg, reg).as_str());
                    }
                    (Kind::B32, Kind::B64) => {
                        let conversion = if is_signed(origin) { "cvt.s64.s32" } else { "cvt.u64.u32" };
                        self.line(format!("{} {}, {};", conversion, to_reg, reg).as_str());
                    }
                    (Kind::B64, Kind::B32) => {
                        self.line(format!("cvt.u32.u64 {}, {};", to_reg, reg).as_str());
                    }
                    _ => return no("a cast between these kinds is outside v0"),
                }
                self.normalize(to_reg.as_str(), goal);
                Ok(())
            }
        }
    }

    // ---------------------------------------------------------------- 128-bit integers

    /// The two halves of a wide value, as .b64 registers. They may be a local's own, so they are only read.
    fn halves(&mut self, operand: Operand) -> Lower<(String, String)> {
        if let Operand::Copy(local) = operand {
            let slot = self.slot(local)?;
            if let Some(parts) = self.parts(slot) {
                return Ok((self.part_name(&parts, 0, HALF)?, self.part_name(&parts, 8, HALF)?));
            }
        }
        let lo = self.temp(Kind::B64);
        let hi = self.temp(Kind::B64);
        match operand {
            Operand::Constant(_, bits) => {
                self.line(format!("mov.b64 {}, {};", lo, hex64(bits)).as_str());
                self.line(format!("mov.b64 {}, 0;", hi).as_str());
            }
            Operand::WideConstant(_, bits) => {
                self.line(format!("mov.b64 {}, {};", lo, hex64(bits as u64)).as_str());
                self.line(format!("mov.b64 {}, {};", hi, hex64((bits >> 64) as u64)).as_str());
            }
            Operand::Copy(_) => {
                let (base, at) = self.address(operand)?;
                self.line(format!("ld.u64 {}, {};", lo, ref_text(base.as_str(), at)).as_str());
                self.line(format!("ld.u64 {}, {};", hi, ref_text(base.as_str(), at + 8)).as_str());
            }
        }
        Ok((lo, hi))
    }

    fn store_halves(&mut self, slot: Slot, lo: &str, hi: &str) -> Lower<()> {
        if slot.kind != Kind::Mem || slot.size != 16 {
            return no("a wide result into a local that is not 16 bytes in memory");
        }
        self.set_part(slot, 0, HALF, lo)?;
        self.set_part(slot, 8, HALF, hi)
    }

    fn wide_unary(&mut self, operator: UnaryOp, source: Operand, slot: Slot) -> Lower<()> {
        let (alo, ahi) = self.halves(source)?;
        let (lo, hi) = (self.temp(Kind::B64), self.temp(Kind::B64));
        match operator {
            UnaryOp::Not => {
                self.line(format!("not.b64 {}, {};", lo, alo).as_str());
                self.line(format!("not.b64 {}, {};", hi, ahi).as_str());
            }
            UnaryOp::Neg => {
                self.line(format!("sub.cc.u64 {}, 0, {};", lo, alo).as_str());
                self.line(format!("subc.u64 {}, 0, {};", hi, ahi).as_str());
            }
            _ => return no("this 128-bit operation is outside v0"),
        }
        self.store_halves(slot, lo.as_str(), hi.as_str())
    }

    /// A comparison of 128-bit integers, as a 0/1 register, or -1, 0 or 1 for a three-way one.
    fn wide_comparison(&mut self, operator: BinaryOp, scalar: Scalar, left: Operand, right: Operand) -> Lower<String> {
        let (alo, ahi) = self.halves(left)?;
        let (blo, bhi) = self.halves(right)?;
        let out = self.temp(Kind::B32);
        if operator == BinaryOp::Eq || operator == BinaryOp::Ne {
            let (x, y, p) = (self.temp(Kind::B64), self.temp(Kind::B64), self.pred());
            self.line(format!("xor.b64 {}, {}, {};", x, alo, blo).as_str());
            self.line(format!("xor.b64 {}, {}, {};", y, ahi, bhi).as_str());
            self.line(format!("or.b64 {}, {}, {};", x, x, y).as_str());
            let cmp = if operator == BinaryOp::Eq { "eq" } else { "ne" };
            self.line(format!("setp.{}.b64 {}, {}, 0;", cmp, p, x).as_str());
            self.line(format!("selp.b32 {}, 1, 0, {};", out, p).as_str());
            return Ok(out);
        }
        // -1, 0 or 1: from the low halves, unless the high ones differ.
        let high = if is_signed(scalar) { "s64" } else { "u64" };
        for (cmp, ty, a, b, gives) in [
            ("ne", "u64", &alo, &blo, "1"),
            ("lt", "u64", &alo, &blo, "0xffffffff"),
            ("gt", high, &ahi, &bhi, "1"),
            ("lt", high, &ahi, &bhi, "0xffffffff"),
        ] {
            let p = self.pred();
            self.line(format!("setp.{}.{} {}, {}, {};", cmp, ty, p, a, b).as_str());
            let otherwise = if cmp == "ne" { String::from("0") } else { out.clone() };
            self.line(format!("selp.b32 {}, {}, {}, {};", out, gives, otherwise, p).as_str());
        }
        let cmp = match operator {
            BinaryOp::ThreeWay => return Ok(out),
            BinaryOp::Lt => "lt",
            BinaryOp::Le => "le",
            BinaryOp::Gt => "gt",
            BinaryOp::Ge => "ge",
            _ => return no("not a comparison"),
        };
        let p = self.pred();
        self.line(format!("setp.{}.s32 {}, {}, 0;", cmp, p, out).as_str());
        self.line(format!("selp.b32 {}, 1, 0, {};", out, p).as_str());
        Ok(out)
    }

    fn wide_binary(&mut self, operator: BinaryOp, scalar: Scalar, left: Operand, right: Operand, slot: Slot) -> Lower<()> {
        let (alo, ahi) = self.halves(left)?;
        let lo = self.temp(Kind::B64);
        let hi = self.temp(Kind::B64);
        match operator {
            BinaryOp::Add(Mode::Strict) | BinaryOp::Add(Mode::Wrapping) => {
                let (blo, bhi) = self.halves(right)?;
                self.line(format!("add.cc.u64 {}, {}, {};", lo, alo, blo).as_str());
                self.line(format!("addc.u64 {}, {}, {};", hi, ahi, bhi).as_str());
            }
            BinaryOp::Sub(Mode::Strict) | BinaryOp::Sub(Mode::Wrapping) => {
                let (blo, bhi) = self.halves(right)?;
                self.line(format!("sub.cc.u64 {}, {}, {};", lo, alo, blo).as_str());
                self.line(format!("subc.u64 {}, {}, {};", hi, ahi, bhi).as_str());
            }
            BinaryOp::Mul(Mode::Strict) | BinaryOp::Mul(Mode::Wrapping) => {
                let (blo, bhi) = self.halves(right)?;
                self.line(format!("mul.lo.u64 {}, {}, {};", lo, alo, blo).as_str());
                self.line(format!("mul.hi.u64 {}, {}, {};", hi, alo, blo).as_str());
                self.line(format!("mad.lo.u64 {}, {}, {}, {};", hi, alo, bhi, hi).as_str());
                self.line(format!("mad.lo.u64 {}, {}, {}, {};", hi, ahi, blo, hi).as_str());
            }
            BinaryOp::BitAnd | BinaryOp::BitOr | BinaryOp::BitXor => {
                let (blo, bhi) = self.halves(right)?;
                let op = match operator {
                    BinaryOp::BitAnd => "and",
                    BinaryOp::BitOr => "or",
                    _ => "xor",
                };
                self.line(format!("{}.b64 {}, {}, {};", op, lo, alo, blo).as_str());
                self.line(format!("{}.b64 {}, {}, {};", op, hi, ahi, bhi).as_str());
            }
            BinaryOp::Shl(mode @ (Mode::Strict | Mode::Wrapping)) => {
                // n below 128. PTX clamps a shift of 64 or more to all zeros, and a "negative"
                // u32 amount is huge, so each term is zero where it doesn't apply.
                let n = self.wide_amount(right, mode)?;
                let (left_of, n_minus) = self.amount_pair(n.as_str());
                let t1 = self.temp(Kind::B64);
                let t2 = self.temp(Kind::B64);
                let t3 = self.temp(Kind::B64);
                self.line(format!("shl.b64 {}, {}, {};", lo, alo, n).as_str());
                self.line(format!("shl.b64 {}, {}, {};", t1, ahi, n).as_str());
                self.line(format!("shr.u64 {}, {}, {};", t2, alo, left_of).as_str());
                self.line(format!("shl.b64 {}, {}, {};", t3, alo, n_minus).as_str());
                self.line(format!("or.b64 {}, {}, {};", hi, t1, t2).as_str());
                self.line(format!("or.b64 {}, {}, {};", hi, hi, t3).as_str());
            }
            BinaryOp::Shr(mode @ (Mode::Strict | Mode::Wrapping)) => {
                let n = self.wide_amount(right, mode)?;
                let (left_of, n_minus) = self.amount_pair(n.as_str());
                let t1 = self.temp(Kind::B64);
                let t2 = self.temp(Kind::B64);
                if is_signed(scalar) {
                    // Below 64: (lo >> n) | (hi << (64 - n)); else hi >> (n - 64), arithmetic.
                    let small = self.temp(Kind::B64);
                    let large = self.temp(Kind::B64);
                    let p = self.pred();
                    self.line(format!("shr.s64 {}, {}, {};", hi, ahi, n).as_str());
                    self.line(format!("shr.u64 {}, {}, {};", t1, alo, n).as_str());
                    self.line(format!("shl.b64 {}, {}, {};", t2, ahi, left_of).as_str());
                    self.line(format!("or.b64 {}, {}, {};", small, t1, t2).as_str());
                    self.line(format!("shr.s64 {}, {}, {};", large, ahi, n_minus).as_str());
                    self.line(format!("setp.lt.u32 {}, {}, 64;", p, n).as_str());
                    self.line(format!("selp.b64 {}, {}, {}, {};", lo, small, large, p).as_str());
                } else {
                    let t3 = self.temp(Kind::B64);
                    self.line(format!("shr.u64 {}, {}, {};", hi, ahi, n).as_str());
                    self.line(format!("shr.u64 {}, {}, {};", t1, alo, n).as_str());
                    self.line(format!("shl.b64 {}, {}, {};", t2, ahi, left_of).as_str());
                    self.line(format!("shr.u64 {}, {}, {};", t3, ahi, n_minus).as_str());
                    self.line(format!("or.b64 {}, {}, {};", lo, t1, t2).as_str());
                    self.line(format!("or.b64 {}, {}, {};", lo, lo, t3).as_str());
                }
            }
            _ => return no("this 128-bit operation is outside v0"),
        }
        self.store_halves(slot, lo.as_str(), hi.as_str())
    }

    fn wide_amount(&mut self, operand: Operand, mode: Mode) -> Lower<String> {
        let scalar = self.operand_scalar(operand)?;
        if is_wide(scalar) {
            let (lo, _) = self.halves(operand)?;
            let out = self.temp(Kind::B32);
            self.line(format!("cvt.u32.u64 {}, {};", out, lo).as_str());
            return Ok(self.wrapped_amount(out, mode, 128));
        }
        let reg = self.value(operand)?;
        self.shift_amount(operand, reg.as_str(), mode, 128)
    }

    /// 64 - n and n - 64, as u32 registers that wrap.
    fn amount_pair(&mut self, n: &str) -> (String, String) {
        let left_of = self.temp(Kind::B32);
        let n_minus = self.temp(Kind::B32);
        self.line(format!("sub.u32 {}, 64, {};", left_of, n).as_str());
        self.line(format!("sub.u32 {}, {}, 64;", n_minus, n).as_str());
        (left_of, n_minus)
    }

    fn wide_cast(&mut self, origin: Scalar, goal: Scalar, source: Operand, slot: Slot) -> Lower<()> {
        match (is_wide(origin), is_wide(goal)) {
            (true, true) => {
                let (lo, hi) = self.halves(source)?;
                self.store_halves(slot, lo.as_str(), hi.as_str())
            }
            (true, false) => {
                let (lo, _) = self.halves(source)?;
                match slot.kind {
                    Kind::B64 => {
                        let to = self.name_of(Kind::B64, slot.reg);
                        self.line(format!("mov.b64 {}, {};", to, lo).as_str());
                        Ok(())
                    }
                    Kind::B32 => {
                        let to = self.name_of(Kind::B32, slot.reg);
                        self.line(format!("cvt.u32.u64 {}, {};", to, lo).as_str());
                        self.normalize(to.as_str(), goal);
                        Ok(())
                    }
                    _ => no("a cast from a wide integer to this kind is outside v0"),
                }
            }
            (false, true) => {
                if matches!(origin, Scalar::Float(_)) {
                    return no("a cast from a float to a wide integer is outside v0");
                }
                let reg = self.value(source)?;
                let lo = self.temp(Kind::B64);
                let hi = self.temp(Kind::B64);
                if kind_of(origin) == Kind::B64 {
                    self.line(format!("mov.b64 {}, {};", lo, reg).as_str());
                } else if is_signed(origin) {
                    self.line(format!("cvt.s64.s32 {}, {};", lo, reg).as_str());
                } else {
                    self.line(format!("cvt.u64.u32 {}, {};", lo, reg).as_str());
                }
                if is_signed(origin) {
                    self.line(format!("shr.s64 {}, {}, 63;", hi, lo).as_str());
                } else {
                    self.line(format!("mov.b64 {}, 0;", hi).as_str());
                }
                self.store_halves(slot, lo.as_str(), hi.as_str())
            }
            _ => no("not a wide cast"),
        }
    }

    // ---------------------------------------------------------------- intrinsics

    fn intrinsic(&mut self, target: Local, intrinsic: &Intrinsic<'_>, operands: &List<'_, Operand>) -> Lower<()> {
        let mut sources: Vec<Operand> = Vec::new();
        for operand in operands.clone() {
            sources.push(operand);
        }
        match intrinsic {
            // A pointer's address, and a pointer with another address: the bits don't change.
            Intrinsic::Addr | Intrinsic::ExposeProvenance => {
                let reg = self.value(sources[0])?;
                self.set(target, reg.as_str())
            }
            Intrinsic::WithAddr => {
                let reg = self.value(sources[1])?;
                self.set(target, reg.as_str())
            }
            Intrinsic::WithExposedProvenance => {
                let reg = self.value(sources[0])?;
                self.set(target, reg.as_str())
            }
            Intrinsic::Wide(op, pair) => {
                let slot = self.slot(target)?;
                self.two_results(*op, *pair, &sources, slot)
            }
            Intrinsic::Offset => {
                let (pointer, bytes) = (self.value(sources[0])?, self.value(sources[1])?);
                let out = self.temp(Kind::B64);
                self.line(format!("add.u64 {}, {}, {};", out, pointer, bytes).as_str());
                self.set(target, out.as_str())
            }
            Intrinsic::Distance => {
                let (to, from) = (self.value(sources[0])?, self.value(sources[1])?);
                let out = self.temp(Kind::B64);
                self.line(format!("sub.s64 {}, {}, {};", out, to, from).as_str());
                self.set(target, out.as_str())
            }
            Intrinsic::Select(ty) => {
                let concrete = self.resolve(*ty)?;
                let info = self.info(concrete)?;
                let slot = self.slot(target)?;
                let test = self.value(sources[0])?;
                let p = self.pred();
                self.line(format!("setp.ne.u32 {}, {}, 0;", p, test).as_str());
                match info.kind {
                    Kind::Zero => Ok(()),
                    Kind::Mem => {
                        // Refused for a value in registers. The library alone can write this, for numbers and pointers.
                        let home = frame_of(slot)?;
                        // Chooses an address, then copies from it.
                        let (a, a_at) = self.address(sources[1])?;
                        let (b, b_at) = self.address(sources[2])?;
                        let (x, y, from) = (self.temp(Kind::B64), self.temp(Kind::B64), self.temp(Kind::B64));
                        self.line(format!("add.u64 {}, {}, {};", x, a, a_at).as_str());
                        self.line(format!("add.u64 {}, {}, {};", y, b, b_at).as_str());
                        self.line(format!("selp.b64 {}, {}, {}, {};", from, x, y, p).as_str());
                        self.copy_bytes("", from.as_str(), 0, "", "%rd0", home, info.size, info.align);
                        Ok(())
                    }
                    kind => {
                        let (a, b) = (self.value(sources[1])?, self.value(sources[2])?);
                        let out = self.temp(kind);
                        self.line(format!("selp.{} {}, {}, {}, {};", bits_type(kind), out, a, b, p).as_str());
                        self.set(target, out.as_str())
                    }
                }
            }
            Intrinsic::Transmute(from, to) => {
                // Stored as one type and loaded as the other.
                let (old, new) = (self.resolve(*from)?, self.resolve(*to)?);
                let (old_info, new_info) = (self.info(old)?, self.info(new)?);
                let align = if old_info.align > new_info.align { old_info.align } else { new_info.align };
                let at = self.frame_alloc(old_info.size, align)?;
                self.store_operand(sources[0], old, "%rd0", at)?;
                self.load_into(target, new, "%rd0", at)
            }
            Intrinsic::Repeat(ty) => {
                let array = self.resolve(*ty)?;
                let slot = self.slot(target)?;
                let info = self.info(array)?;
                if info.kind == Kind::Zero {
                    return Ok(());
                }
                if slot.kind != Kind::Mem {
                    return no("a repeat into a scalar");
                }
                let (element, count) = match self.types.view(array) {
                    View::Array(element, count) => (element, count),
                    _ => return no("a repeat into a type that is not an array"),
                };
                let size = self.info(element)?.size;
                if size * count > MOST_UNROLLED_BYTES {
                    return no("a repeat larger than this backend unrolls");
                }
                let home = frame_of(slot)?;
                let mut index = 0;
                while index < count {
                    self.store_operand(sources[0], element, "%rd0", home + index * size)?;
                    index += 1;
                }
                Ok(())
            }
            Intrinsic::BlackBox(_) => {
                let slot = self.slot(target)?;
                match slot.kind {
                    Kind::Zero => Ok(()),
                    Kind::Mem => self.copy_value(slot, sources[0]),
                    _ => {
                        let reg = self.value(sources[0])?;
                        self.set(target, reg.as_str())
                    }
                }
            }
            _ => no("this intrinsic is outside v0"),
        }
    }

    // ---------------------------------------------------------------- statics

    fn static_name(&mut self, id: ItemId) -> Lower<String> {
        match self.statics.get(&id) {
            Some(name) => return Ok(name.clone()),
            None => {}
        }
        let found = match self.program.find_static(id) {
            Some(found) => found,
            None => return Err(format!("no static {}", self.program.item_name(id))),
        };
        // Every thread would share it.
        if found.writable {
            return no("a static that a thread can write is outside v0");
        }
        let generics = Generics {
            parameter_count: 0,
            terms: found.terms.clone(),
        };
        let env = match self.types.instantiate(&generics, &[]) {
            Ok(env) => env,
            Err(_) => return no("a static's terms have no values"),
        };
        let ty = match env.resolve(found.ty) {
            Ok(ty) => ty,
            Err(_) => return no("a static's type has no value"),
        };
        let info = self.info(ty)?;
        let mut bytes: Vec<u8> = Vec::new();
        bytes.resize(info.size as usize, 0);
        // A name has to be declared before another static points to it, so those that this one leads to come first.
        if self.under_way.contains(&id) {
            return no("a static that leads back to itself is outside v0");
        }
        let mut pointers: Vec<Pointer> = Vec::new();
        self.under_way.push(id);
        let written = self.write_constant(&mut bytes, &mut pointers, 0, &found.initial, &env);
        self.under_way.pop();
        written?;
        let name = format!("s_{}_{}", sanitize(self.program.item_name(id).as_str()), self.statics.len());
        let mut text = format!(".global .align {} .{} {}[{}]", if info.align == 0 { 1 } else { info.align }, if pointers.is_empty() { "b8" } else { "u8" }, name, if info.size == 0 { 1 } else { info.size });
        if info.size > 0 {
            text.push_str(" = {");
            let mut index = 0;
            while index < bytes.len() {
                if index > 0 {
                    text.push_str(", ");
                }
                if index % 16 == 0 {
                    text.push_str("\n    ");
                }
                match pointers.iter().find(|pointer| pointer.at <= index as u64 && (index as u64) < pointer.at + 8) {
                    // PTX takes a pointer in an array of bytes as one byte of the address at a time.
                    Some(pointer) => {
                        let mask = 0xffu64 << (8 * (index as u64 - pointer.at));
                        text.push_str(format!("0x{:X}(generic({})+{})", mask, pointer.name, pointer.offset).as_str());
                    }
                    None => text.push_str(format!("{}", bytes[index]).as_str()),
                }
                index += 1;
            }
            text.push_str("}");
        }
        text.push(';');
        self.static_text.push(text);
        self.statics.insert(id, name.clone());
        Ok(name)
    }

    fn write_constant(&mut self, bytes: &mut Vec<u8>, pointers: &mut Vec<Pointer>, at: u64, constant: &Constant<'_>, env: &Environment) -> Lower<()> {
        match constant {
            Constant::Scalar(ty, bits) => {
                let concrete = match env.resolve(*ty) {
                    Ok(found) => found,
                    Err(_) => return no("a constant's type has no value"),
                };
                let info = self.info(concrete)?;
                if info.kind == Kind::Zero {
                    return Ok(());
                }
                write_number(bytes, at, info.size, *bits);
                Ok(())
            }
            Constant::Aggregate(ty, variant, fields) => {
                let concrete = match env.resolve(*ty) {
                    Ok(found) => found,
                    Err(_) => return no("a constant's type has no value"),
                };
                let info = self.info(concrete)?;
                if info.kind == Kind::Zero {
                    return Ok(());
                }
                match fields.as_bytes() {
                    Some(raw) => {
                        let is_array = matches!(self.types.view(concrete), View::Array(_, _));
                        if is_array && raw.len() > 0 {
                            let (first, _) = self.field(concrete, *variant, 0)?;
                            let mut index = 0;
                            while index < raw.len() {
                                bytes[(at + first) as usize + index] = raw[index];
                                index += 1;
                            }
                        } else {
                            let mut index = 0;
                            while index < raw.len() {
                                let (offset, _) = self.field(concrete, *variant, index as u64)?;
                                bytes[(at + offset) as usize] = raw[index];
                                index += 1;
                            }
                        }
                    }
                    None => {
                        let mut index: u64 = 0;
                        for field in fields.clone() {
                            let (offset, _) = self.field(concrete, *variant, index)?;
                            self.write_constant(bytes, pointers, at + offset, &field, env)?;
                            index += 1;
                        }
                    }
                }
                let found = match self.types.try_shape(concrete) {
                    Some(shape) => match shape.tag_of_variant(*variant) {
                        Some(number) => Some((number, shape.tag().offset(), shape.tag().size())),
                        None => None,
                    },
                    None => None,
                };
                match found {
                    Some((number, offset, size)) => write_number(bytes, at + offset, size, number as u128),
                    None => {}
                }
                Ok(())
            }
            Constant::Repeat(ty, count, repeated) => {
                let concrete = match env.resolve(*ty) {
                    Ok(found) => found,
                    Err(_) => return no("a constant's type has no value"),
                };
                let element = match self.types.view(concrete) {
                    View::Array(element, _) => element,
                    _ => return no("a repeated constant that is not an array"),
                };
                let size = self.info(element)?.size;
                let value = repeated.get();
                let mut index: u64 = 0;
                while index < *count {
                    self.write_constant(bytes, pointers, at + index * size, &value, env)?;
                    index += 1;
                }
                Ok(())
            }
            Constant::Static(id, offset) => {
                let name = self.static_name(*id)?;
                pointers.push(Pointer { at, name, offset: *offset });
                Ok(())
            }
            Constant::Function(_, _) => no("a static that holds a function is outside v0"),
            Constant::Table(_) => no("a static that holds a table is outside v0"),
        }
    }
}
