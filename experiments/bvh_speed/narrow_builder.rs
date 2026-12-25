//! UNPROVEN. Builds a tree for `kernel/narrow.rs`, on the CPU: two to a node by the surface area heuristic, and then as many as fit.

use lanes::Vectors;
use single::boxes::Boxes;
use single::cast::Solid;
use single::tree::{BALL, BLOCK, Branch, NODE, NOTHING, Tree};
use single::width::WIDTH;

/// Two parts, or a thing. `parts` and `leaf` say which.
struct Part {
    bounds: Boxes,
    leaf: u32,
    parts: Vec<Part>,
}

fn half_area(b: &Boxes) -> f32 {
    let size = b.high - b.low;
    let (x, y, z) = (size.x.get(0), size.y.get(0), size.z.get(0));
    x * y + y * z + z * x
}

/// Twice the middle of a box along an axis, in 2^-20.
fn middle(solids: &[Solid], number: usize, axis: usize) -> i64 {
    let b = solids[number].bounds;
    let (low, high) = if axis == 0 { (b.low.x, b.high.x) } else if axis == 1 { (b.low.y, b.high.y) } else { (b.low.z, b.high.z) };
    ((low.get(0) + high.get(0)) * 1048576.0) as i64
}

fn split(solids: &[Solid], items: &[usize]) -> Part {
    let mut bounds = Boxes::empty();
    for i in items {
        bounds = bounds.join(solids[*i].bounds);
    }
    if items.len() == 1 {
        let kind = if solids[items[0]].is_ball { BALL } else { BLOCK };
        return Part { bounds, leaf: 4 * items[0] as u32 + kind, parts: Vec::new() };
    }
    let (mut best, mut order, mut cut) = (f32::MAX, items.to_vec(), items.len() / 2);
    for axis in 0..3 {
        let mut sorted = items.to_vec();
        sorted.sort_by_key(|i| (middle(solids, *i, axis), *i));
        // What each cut costs on its right.
        let mut right = vec![0.0f32; sorted.len()];
        let mut hull = Boxes::empty();
        for k in 0..sorted.len() {
            let at = sorted.len() - 1 - k;
            hull = hull.join(solids[sorted[at]].bounds);
            right[at] = half_area(&hull) * (k + 1) as f32;
        }
        let mut hull = Boxes::empty();
        for at in 1..sorted.len() {
            hull = hull.join(solids[sorted[at - 1]].bounds);
            let cost = half_area(&hull) * at as f32 + right[at];
            if cost < best {
                best = cost;
                cut = at;
                order = sorted.clone();
            }
        }
    }
    let parts = vec![split(solids, &order[..cut]), split(solids, &order[cut..])];
    Part { bounds, leaf: 0, parts }
}

/// Gives a node's number. Its branches are the part's own parts, and theirs in place of the largest while there is room.
fn place(branches: &mut Vec<Branch>, part: Part) -> u32 {
    let start = branches.len();
    let far = Vectors::all(99.0);
    for _ in 0..WIDTH {
        branches.push(Branch { bounds: Boxes { low: far, high: far }, link: NOTHING });
    }
    let mut row = if part.parts.is_empty() { vec![part] } else { part.parts };
    while row.len() < WIDTH {
        let (mut largest, mut area) = (row.len(), -1.0);
        for k in 0..row.len() {
            if !row[k].parts.is_empty() && area < half_area(&row[k].bounds) {
                (largest, area) = (k, half_area(&row[k].bounds));
            }
        }
        if largest == row.len() {
            break;
        }
        let opened = row.remove(largest);
        for it in opened.parts {
            row.push(it);
        }
    }
    let mut lane = 0;
    for it in row {
        let bounds = it.bounds;
        let link = if it.parts.is_empty() { it.leaf } else { 4 * place(branches, it) + NODE };
        branches[start + lane] = Branch { bounds, link };
        lane += 1;
    }
    (start / WIDTH) as u32
}

pub fn build(_things: &[optics::Thing], solids: &[Solid]) -> Tree {
    let mut items = Vec::new();
    for number in 0..solids.len() {
        if solids[number].has_points {
            items.push(number);
        }
    }
    let mut branches = Vec::new();
    if items.is_empty() {
        for _ in 0..WIDTH {
            branches.push(Branch { bounds: Boxes::empty(), link: NOTHING });
        }
    } else {
        place(&mut branches, split(solids, &items));
    }
    Tree { branches }
}

/// The tree's buffers, for a dump: a name, where it is, and its size in bytes.
pub fn regions(tree: &Tree) -> Vec<(&'static str, usize, usize)> {
    vec![("branches", tree.branches.as_ptr() as usize, tree.branches.len() * std::mem::size_of::<Branch>())]
}
