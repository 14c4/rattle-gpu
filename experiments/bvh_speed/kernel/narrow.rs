//! UNPROVEN. One ray goes down a tree with `WIDTH` boxes to a node, the nearest first. build.py writes `width.rs`.

use crate::boxes::Boxes;
use crate::rays::{FAR, Rays, Wanted};
use crate::width::WIDTH;

/// A link is 4 times an index, plus a kind. This kind leads to a node, whose branches are together.
pub const NODE: u32 = 0;
/// These two give the number of a thing, which fills the link's box.
pub const BLOCK: u32 = 1;
pub const BALL: u32 = 2;
/// For a place in a node that has no box. The ones after it have none either.
pub const NOTHING: u32 = 3;
const DEPTH: usize = 64;

#[derive(Clone, Copy)]
pub struct Branch {
    pub bounds: Boxes,
    pub link: u32,
}

pub struct Tree {
    /// `WIDTH` for each node. The root is the first node.
    pub branches: Vec<Branch>,
}

/// A node that is yet to be visited, and when the ray enters its box.
#[derive(Clone, Copy)]
pub struct Entry {
    node: u32,
    t: f32,
}

/// A pixel makes one, and all its rays use it. Making one for each ray costs more than the way down a small tree.
pub type Stack = [Entry; DEPTH];

pub fn stack() -> Stack {
    [Entry { node: 0, t: 0.0 }; DEPTH]
}

impl Tree {
    /// Shortens the ray to the thing in its way. False if the stack was too small, and then the ray is as it was.
    #[inline(always)]
    pub fn walk(&self, rays: &mut Rays, wanted: Wanted, stack: &mut Stack) -> bool {
        let mut ray = *rays;
        let mut depth = 0;
        let mut node = 0u32;
        loop {
            // The nearest of this node's goes next, with no turn on the stack. The others go there, in any order.
            let mut next = Entry { node: 0, t: FAR };
            let mut is_deeper = false;
            for lane in 0..WIDTH {
                let it = &self.branches[node as usize * WIDTH + lane];
                let link = it.link;
                let kind = link % 4;
                if kind == NOTHING {
                    break;
                }
                let bounds = it.bounds;
                if kind == BALL {
                    ray.stop(bounds.meet_ball(&ray), (link / 4) as usize, wanted);
                    continue;
                }
                let meeting = bounds.meet(&ray);
                if kind == BLOCK {
                    ray.stop(meeting, (link / 4) as usize, wanted);
                    continue;
                }
                if !meeting.met.any() {
                    continue;
                }
                let entry = Entry { node: link / 4, t: meeting.t.get(0) };
                if !is_deeper {
                    next = entry;
                    is_deeper = true;
                    continue;
                }
                if depth >= DEPTH {
                    return false;
                }
                if entry.t < next.t {
                    stack[depth] = next;
                    next = entry;
                } else {
                    stack[depth] = entry;
                }
                depth += 1;
            }
            // The next one that isn't behind what the ray has met. Nothing is, once a shadow ray has met a thing, since its time is 0.
            let t = ray.t.get(0);
            while !(is_deeper && next.t < t) {
                if depth == 0 {
                    *rays = ray;
                    return true;
                }
                depth -= 1;
                next = stack[depth];
                is_deeper = true;
            }
            node = next.node;
        }
    }
}
