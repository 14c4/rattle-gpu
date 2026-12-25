//! UNPROVEN. Makes the branches of `kernel/full.rt`.

use lanes::Vectors;
use optics::Thing;
use single::boxes::Boxes;
use single::branch::Branch;
use single::tree::NOTHING;

pub fn nothing() -> Branch {
    let far = Vectors::all(99.0);
    Branch { bounds: Boxes { low: far, high: far }, link: NOTHING }
}

pub fn to_node(bounds: Boxes, link: u32) -> Branch {
    Branch { bounds, link }
}

pub fn to_thing(_things: &[Thing], bounds: Boxes, link: u32) -> Branch {
    Branch { bounds, link }
}
