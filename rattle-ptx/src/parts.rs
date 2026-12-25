// Small structs and 128-bit integers in registers: one for each scalar, in place of a slot in the frame. After
// rattle-wasm's parts.rs.
//
// A MIR local has no address, so nothing else can see where it is. Its value is its fields' values: padding is
// uninitialized (upstream's logic/semantics/language/src/Layout/Shapes.antt), so nobody misses it.
//
// The type alone decides, so that a value and its copy, or a caller and its callee, always agree.

use crate::proof::Place;
use crate::emit::{Compiler, HALF, Kind, Lower, Scalar, Slot, bits_type, is_wide, kind_of, no};
use layout::{Concrete, View};
use mir::{Format, IntTy, Local, Operand, Ty};

/// The most scalars and bytes that a local in registers has.
const MOST_LEAVES: usize = 8;
const MOST_BYTES: u64 = 64;

/// A scalar in a value: where it is in the value's bytes, and its size.
#[derive(Clone, Copy)]
pub struct Leaf {
    pub offset: u64,
    pub size: u64,
    pub scalar: Scalar,
}

/// A scalar in a value, and its register.
#[derive(Clone, Copy)]
pub struct Part {
    leaf: Leaf,
    reg: u32,
}

impl<'p> Compiler<'p> {
    /// The scalars of a type whose locals are in registers, or None if they are in the frame.
    pub fn leaves(&mut self, ty: Concrete) -> Option<Vec<Leaf>> {
        if let Some(known) = self.leaves.get(&ty) {
            return known.clone();
        }
        let mut found: Vec<Leaf> = Vec::new();
        let answer = match self.gather(ty, 0, 16, &mut found) {
            Some(_) if !found.is_empty() => Some(found),
            _ => None,
        };
        self.leaves.insert(ty, answer.clone());
        answer
    }

    /// Adds the scalars of a type at an offset, and gives how many bytes they have together. `align` is the least of
    /// the types around it: a packed struct's fields can be anywhere, and a load or store has to be aligned.
    fn gather(&mut self, ty: Concrete, base: u64, align: u64, found: &mut Vec<Leaf>) -> Option<u64> {
        let info = match self.info(ty) {
            Ok(info) => info,
            Err(_) => return None,
        };
        if info.kind == Kind::Zero {
            return Some(0);
        }
        if info.size > MOST_BYTES {
            return None;
        }
        let align = if info.align < align { info.align } else { align };
        match self.types.view(ty) {
            View::Scalar(_) => {
                let scalar = match self.scalar(ty) {
                    Ok(scalar) => scalar,
                    Err(_) => return None,
                };
                if is_wide(scalar) {
                    add(found, Leaf { offset: base, size: 8, scalar: HALF }, align)?;
                    add(found, Leaf { offset: base + 8, size: 8, scalar: HALF }, align)?;
                } else {
                    add(found, Leaf { offset: base, size: info.size, scalar }, align)?;
                }
                Some(info.size)
            }
            View::MaybeUninit(inner) => {
                // Its bytes may be anything, those of the padding too, so there has to be none.
                let covered = self.gather(inner, base, align, found)?;
                if covered == info.size { Some(covered) } else { None }
            }
            View::Instance(_) => {
                let mut fields: Vec<(u64, Concrete)> = Vec::new();
                {
                    let shape = self.types.try_shape(ty)?;
                    if shape.variant_count() != 1 || shape.tag_of_variant(0).is_some() {
                        return None;
                    }
                    let count = shape.field_count(0)?;
                    let mut index = 0;
                    while index < count {
                        fields.push(shape.field(0, index)?);
                        index += 1;
                    }
                }
                let mut covered = 0;
                for (offset, field) in fields {
                    covered += self.gather(field, base + offset, align, found)?;
                }
                Some(covered)
            }
            _ => None,
        }
    }

    pub fn new_parts(&mut self, leaves: &Vec<Leaf>) -> usize {
        let mut parts: Vec<Part> = Vec::new();
        for leaf in leaves {
            let reg = self.new_reg(kind_of(leaf.scalar));
            parts.push(Part { leaf: *leaf, reg });
        }
        self.f.parts.push(parts);
        self.f.parts.len() - 1
    }

    /// A local's registers, if it has several, or one for a struct of one scalar.
    pub fn parts(&self, slot: Slot) -> Option<Vec<Part>> {
        match slot.parts {
            Some(index) => Some(self.f.parts[index].clone()),
            None => None,
        }
    }

    /// The registers of an operand whose type is kept in registers. A constant gets its own.
    pub fn operand_parts(&mut self, operand: Operand, ty: Concrete) -> Lower<Option<Vec<Part>>> {
        let bits = match operand {
            Operand::Copy(local) => {
                let slot = self.slot(local)?;
                return Ok(self.parts(slot));
            }
            Operand::Constant(_, bits) => bits as u128,
            Operand::WideConstant(_, bits) => bits,
        };
        let leaves = match self.leaves(ty) {
            Some(leaves) => leaves,
            None => return Ok(None),
        };
        let wide = match self.types.view(ty) {
            View::Scalar(_) => true,
            _ => false,
        };
        if bits != 0 && !wide {
            return no("an aggregate constant with bits");
        }
        let mut parts: Vec<Part> = Vec::new();
        for leaf in &leaves {
            let part = Part { leaf: *leaf, reg: self.new_reg(kind_of(leaf.scalar)) };
            // Only a 128-bit integer has bits, so what is left of them fits its half.
            self.set_constant(self.register(part).as_str(), leaf.scalar, bits >> (8 * leaf.offset % 128));
            parts.push(part);
        }
        Ok(Some(parts))
    }

    pub fn load_parts(&mut self, parts: &Vec<Part>, space: &str, base: &str, offset: u64) -> Lower<()> {
        for part in parts {
            let reg = self.register(*part);
            self.load_scalar_from(space, reg.as_str(), part.leaf.scalar, base, offset + part.leaf.offset)?;
        }
        Ok(())
    }

    pub fn store_parts(&mut self, parts: &Vec<Part>, space: &str, base: &str, offset: u64) -> Lower<()> {
        for part in parts {
            let reg = self.register(*part);
            self.store_scalar_to(space, reg.as_str(), part.leaf.scalar, base, offset + part.leaf.offset)?;
        }
        Ok(())
    }

    /// The register of the scalar at an offset.
    pub fn part_name(&self, parts: &Vec<Part>, offset: u64, scalar: Scalar) -> Lower<String> {
        for part in parts {
            if part.leaf.offset == offset {
                if part.leaf.scalar != scalar {
                    return no("a scalar in registers is used as another type");
                }
                return Ok(self.register(*part));
            }
        }
        no("a value in registers has no scalar at an offset")
    }

    pub fn move_to_part(&mut self, parts: &Vec<Part>, offset: u64, scalar: Scalar, reg: &str) -> Lower<()> {
        let to = self.part_name(parts, offset, scalar)?;
        self.move_register(kind_of(scalar), to.as_str(), reg);
        Ok(())
    }

    /// Writes an operand of type `ty` to the registers of the value that it is in, at an offset.
    pub fn fill_part(&mut self, parts: &Vec<Part>, offset: u64, source: Operand, ty: Concrete) -> Lower<()> {
        match self.info(ty)?.kind {
            Kind::Zero => Ok(()),
            Kind::Mem => match self.operand_parts(source, ty)? {
                Some(from) => {
                    for part in &from {
                        let reg = self.register(*part);
                        self.move_to_part(parts, offset + part.leaf.offset, part.leaf.scalar, reg.as_str())?;
                    }
                    Ok(())
                }
                None => no("a value in the frame is part of one in registers"),
            },
            _ => {
                let scalar = self.scalar(ty)?;
                let reg = self.value(source)?;
                self.move_to_part(parts, offset, scalar, reg.as_str())
            }
        }
    }

    /// Reads a field of type `ty`, at an offset in a value in registers, into a local.
    pub fn take_part(&mut self, target: Local, parts: &Vec<Part>, offset: u64, ty: Concrete) -> Lower<()> {
        let slot = self.slot(target)?;
        match slot.kind {
            Kind::Zero => Ok(()),
            Kind::Mem => match self.parts(slot) {
                Some(to) => {
                    for part in &to {
                        let from = self.part_name(parts, offset + part.leaf.offset, part.leaf.scalar)?;
                        let to = self.register(*part);
                        self.move_register(kind_of(part.leaf.scalar), to.as_str(), from.as_str());
                    }
                    Ok(())
                }
                None => no("a part of a value in registers is in the frame"),
            },
            _ => {
                let scalar = self.scalar(ty)?;
                let from = self.part_name(parts, offset, scalar)?;
                self.set(target, from.as_str())
            }
        }
    }

    /// Where a local is, for a proof.
    pub fn place_of(&mut self, slot: Slot) -> Place {
        match slot.kind {
            Kind::B32 | Kind::B64 | Kind::F64 | Kind::F32 => match self.scalar_name(slot.ty) {
                Some(name) => Place::Single(name, slot.reg),
                None => Place::Unknown,
            },
            Kind::Mem => match self.parts(slot) {
                Some(parts) => self.place_in(&parts, 0, slot.ty),
                None => match (self.types.view(slot.ty), slot.frame) {
                    (View::Instance(_) | View::Array(_, _), Some(offset)) => Place::Kept(offset),
                    _ => Place::Unknown,
                },
            },
            _ => Place::Unknown,
        }
    }

    /// What refinement/src/Abi.antt calls the type of a scalar, if it has it.
    fn scalar_name(&self, ty: Concrete) -> Option<&'static str> {
        let View::Scalar(scalar) = self.types.view(ty) else {
            return None;
        };
        match scalar {
            Ty::Bool => Some("a_bool"),
            Ty::RawPointer | Ty::NonNull => Some("a_pointer"),
            Ty::Float(Format::Binary64) => Some("a_float"),
            Ty::MaybeNan(Format::Binary64) => Some("a_maybe_nan"),
            Ty::Float(Format::Binary32) => Some("a_float_f32"),
            Ty::MaybeNan(Format::Binary32) => Some("a_maybe_nan_f32"),
            Ty::Usize => Some("an_integer u64"),
            Ty::Isize => Some("an_integer i64"),
            Ty::Int(int) => match int {
                IntTy::U8 => Some("an_integer u8"),
                IntTy::U16 => Some("an_integer u16"),
                IntTy::U32 => Some("an_integer u32"),
                IntTy::U64 => Some("an_integer u64"),
                IntTy::I8 => Some("an_integer i8"),
                IntTy::I16 => Some("an_integer i16"),
                IntTy::I32 => Some("an_integer i32"),
                IntTy::I64 => Some("an_integer i64"),
                _ => None,
            },
            _ => None,
        }
    }

    fn place_in(&mut self, parts: &Vec<Part>, base: u64, ty: Concrete) -> Place {
        if let View::Instance(_) = self.types.view(ty) {
            let mut fields: Vec<(u64, Concrete)> = Vec::new();
            {
                let Some(shape) = self.types.try_shape(ty) else {
                    return Place::Unknown;
                };
                let Some(count) = shape.field_count(0) else {
                    return Place::Unknown;
                };
                let mut index = 0;
                while index < count {
                    let Some(field) = shape.field(0, index) else {
                        return Place::Unknown;
                    };
                    fields.push(field);
                    index += 1;
                }
            }
            let mut places: Vec<Place> = Vec::new();
            for (offset, field) in fields {
                places.push(self.place_in(parts, base + offset, field));
            }
            return Place::Struct(places);
        }
        let Ok(scalar) = self.scalar(ty) else {
            return Place::Unknown;
        };
        let high = match scalar {
            Scalar::Int(IntTy::U128) => Some("an_integer u64"),
            Scalar::Int(IntTy::I128) => Some("an_integer i64"),
            _ => None,
        };
        if let Some(kind) = high {
            return match (register_at(parts, base), register_at(parts, base + 8)) {
                (Some(low), Some(high)) => Place::Halves(kind, low, high),
                _ => Place::Unknown,
            };
        }
        for part in parts {
            if part.leaf.offset == base && part.leaf.scalar == scalar {
                return match self.scalar_name(ty) {
                    Some(name) => Place::Single(name, part.reg),
                    None => Place::Unknown,
                };
            }
        }
        Place::Unknown
    }

    /// The kind and number of each register.
    pub fn registers(&self, parts: &Vec<Part>) -> Vec<(Kind, u32)> {
        let mut found: Vec<(Kind, u32)> = Vec::new();
        for part in parts {
            found.push((kind_of(part.leaf.scalar), part.reg));
        }
        found
    }

    fn register(&self, part: Part) -> String {
        self.name_of(kind_of(part.leaf.scalar), part.reg)
    }

    fn move_register(&mut self, kind: Kind, to: &str, from: &str) {
        if to != from {
            self.line(format!("mov.{} {}, {};", bits_type(kind), to, from).as_str());
        }
    }
}

fn register_at(parts: &Vec<Part>, offset: u64) -> Option<u32> {
    for part in parts {
        if part.leaf.offset == offset {
            return Some(part.reg);
        }
    }
    None
}

/// Adds a scalar, unless there are too many, it isn't aligned, or it overlaps another.
fn add(found: &mut Vec<Leaf>, leaf: Leaf, align: u64) -> Option<()> {
    if found.len() >= MOST_LEAVES || leaf.size > align || leaf.offset % leaf.size != 0 {
        return None;
    }
    for other in found.iter() {
        if leaf.offset < other.offset + other.size && other.offset < leaf.offset + leaf.size {
            return None;
        }
    }
    found.push(leaf);
    Some(())
}
