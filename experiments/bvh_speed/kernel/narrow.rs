//! UNPROVEN. One ray goes down a tree with `WIDTH` boxes to a node, the nearest first. build.py writes `width.rs`.

use crate::boxes::Boxes;
use crate::rays::{Rays, Wanted};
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
struct Entry {
    node: u32,
    t: f32,
}

impl Tree {
    /// Shortens the ray to the thing in its way. False if the stack was too small, and then the ray is of no use.
    pub fn walk(&self, rays: &mut Rays, wanted: Wanted) -> bool {
        let mut stack = [Entry { node: 0, t: 0.0 }; DEPTH];
        let mut depth = 0;
        let mut node = 0u32;
        loop {
            let bottom = depth;
            for lane in 0..WIDTH {
                let Branch { bounds, link } = self.branches[node as usize * WIDTH + lane];
                let kind = link % 4;
                if kind == NOTHING {
                    break;
                }
                if kind == BALL {
                    let meeting = bounds.meet_ball(rays);
                    if meeting.met.any() {
                        rays.stop(meeting, (link / 4) as usize, wanted);
                    }
                    continue;
                }
                let meeting = bounds.meet(rays);
                if !meeting.met.any() {
                    continue;
                }
                if kind == BLOCK {
                    rays.stop(meeting, (link / 4) as usize, wanted);
                    continue;
                }
                if depth >= DEPTH {
                    return false;
                }
                // Of this node's, the nearest ends on top.
                let t = meeting.t.get(0);
                let mut place = depth;
                while place > bottom && stack[place - 1].t < t {
                    stack[place] = stack[place - 1];
                    place -= 1;
                }
                stack[place] = Entry { node: link / 4, t };
                depth += 1;
            }
            // The next one that isn't behind what the ray has met. Nothing is, once a shadow ray has met a thing, since its time is 0.
            loop {
                if depth == 0 {
                    return true;
                }
                depth -= 1;
                if stack[depth].t < rays.t.get(0) {
                    node = stack[depth].node;
                    break;
                }
            }
        }
    }
}
