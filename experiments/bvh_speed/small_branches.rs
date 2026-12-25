//! UNPROVEN. Makes the branches of `kernel/small.rt`.

use lanes::Floats;
use optics::{Shape, Thing};
use single::boxes::Boxes;
use single::branch::Branch;
use single::tree::NOTHING;

pub fn nothing() -> Branch {
    Branch { first: 0, second: 0, third: 0, link: NOTHING }
}

fn pack(it: [i32; 6], link: u32) -> Branch {
    for n in it {
        assert!(0 <= n && n < 65536);
    }
    let two = |low: i32, high: i32| low as u32 + 65536 * high as u32;
    Branch { first: two(it[0], it[1]), second: two(it[2], it[3]), third: two(it[4], it[5]), link }
}

/// The step at `x` or the next one below, in steps of 1/16384.
fn floor(x: Floats) -> i32 {
    let scaled = x.get(0) * 16384.0;
    let n = scaled as i32;
    if scaled < n as f32 { n - 1 } else { n }
}

pub fn to_node(b: Boxes, link: u32) -> Branch {
    let it = pack(
        [
            floor(b.low.x) + 32768,
            floor(b.low.y) + 32768,
            floor(b.low.z) + 32768,
            32767 - floor(-b.high.x),
            32767 - floor(-b.high.y),
            32767 - floor(-b.high.z),
        ],
        link,
    );
    let made = it.bounds(0);
    let holds = made.low.x.get(0) <= b.low.x.get(0) && made.low.y.get(0) <= b.low.y.get(0) && made.low.z.get(0) <= b.low.z.get(0)
        && b.high.x.get(0) <= made.high.x.get(0) && b.high.y.get(0) <= made.high.y.get(0) && b.high.z.get(0) <= made.high.z.get(0);
    assert!(holds);
    it
}

pub fn to_thing(things: &[Thing], b: Boxes, link: u32) -> Branch {
    let at = |n: i16| n as i32 + 32768;
    let it = match things[(link / 4) as usize].shape {
        Shape::Ball { center, radius } => pack([at(center.x), at(center.y), at(center.z), radius as i32, 0, 0], link),
        Shape::Block { low, high } => pack([at(low.x), at(low.y), at(low.z), at(high.x), at(high.y), at(high.z)], link),
    };
    let made = it.bounds(link % 4);
    let same = |x: Floats, y: Floats| x.get(0).to_bits() == y.get(0).to_bits();
    assert!(same(made.low.x, b.low.x) && same(made.low.y, b.low.y) && same(made.low.z, b.low.z));
    assert!(same(made.high.x, b.high.x) && same(made.high.y, b.high.y) && same(made.high.z, b.high.z));
    it
}
