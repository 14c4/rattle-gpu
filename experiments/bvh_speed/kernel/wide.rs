// Copyright 2026 Anthropic PBC
// SPDX-License-Identifier: Apache-2.0
// Changed for rattle-gpu: this is lone.rt and tree.rt of upstream's `fast` (examples/ray_tracer/fast/src), with one box at a time in place of eight.

//! UNPROVEN. One ray goes down the tree that upstream's `fast` builds: 8 boxes to a node.

use crate::balls::Balls;
use crate::boxes::Boxes;
use crate::rays::{Rays, Wanted};
use lanes::{Floats, Vectors};

const LANES: usize = 8;
/// A link is 8 times an index, plus a kind: 0 leads to a node, and 1 to 4 to that many rows of balls.
const NODE: usize = 0;
const ROWS: usize = 4;
/// These two give the number of a thing, which fills the link's box.
const BLOCK: usize = 5;
const BALL: usize = 6;
const DEPTH: usize = 64;

/// One coordinate of every box in a node, or of every ball in a row.
pub type Plane = [f32; LANES];

pub struct Tree {
    pub boxes: Vec<[Plane; 6]>,
    pub links: Vec<[usize; LANES]>,
    pub balls: Vec<[Plane; 4]>,
    pub numbers: Vec<[usize; LANES]>,
    pub root: usize,
}

/// A link that is yet to be followed, and when the ray enters its box.
#[derive(Clone, Copy)]
pub struct Entry {
    link: usize,
    t: f32,
}

/// A pixel makes one, and all its rays use it, as in upstream's.
pub type Stack = [Entry; DEPTH];

pub fn stack() -> Stack {
    [Entry { link: 0, t: 0.0 }; DEPTH]
}

#[inline(always)]
fn vectors(x: f32, y: f32, z: f32) -> Vectors {
    Vectors { x: Floats::all(x), y: Floats::all(y), z: Floats::all(z) }
}

impl Tree {
    #[inline(always)]
    fn box_at(&self, node: usize, lane: usize) -> Boxes {
        let it = &self.boxes[node];
        Boxes { low: vectors(it[0][lane], it[1][lane], it[2][lane]), high: vectors(it[3][lane], it[4][lane], it[5][lane]) }
    }

    /// Shortens the ray to the thing in its way. False if the stack was too small, and then the ray is as it was.
    #[inline(always)]
    pub fn walk(&self, rays: &mut Rays, wanted: Wanted, stack: &mut Stack) -> bool {
        let mut ray = *rays;
        let mut depth = 0;
        let mut link = self.root;
        loop {
            if link % 8 == NODE {
                let node = link / 8;
                for lane in 0..LANES {
                    let meeting = self.box_at(node, lane).meet(&ray);
                    if !meeting.met.any() {
                        continue;
                    }
                    let below = self.links[node][lane];
                    let kind = below % 8;
                    if kind <= ROWS {
                        if depth >= DEPTH {
                            return false;
                        }
                        // The nearer of the last two goes on top, as upstream has it.
                        let entry = Entry { link: below, t: meeting.t.get(0) };
                        if depth > 0 && stack[depth - 1].t < entry.t {
                            stack[depth] = stack[depth - 1];
                            stack[depth - 1] = entry;
                        } else {
                            stack[depth] = entry;
                        }
                        depth += 1;
                    } else if kind == BLOCK {
                        ray.stop(meeting, below / 8, wanted);
                    } else if kind == BALL {
                        ray.stop(self.box_at(node, lane).meet_ball(&ray), below / 8, wanted);
                    }
                }
            } else {
                for row in link / 8..link / 8 + link % 8 {
                    for lane in 0..LANES {
                        let it = &self.balls[row];
                        let ball = Balls { center: vectors(it[0][lane], it[1][lane], it[2][lane]), reach: Floats::all(it[3][lane]) };
                        let meeting = ball.meet(&ray);
                        if meeting.met.any() {
                            ray.stop(meeting, self.numbers[row][lane], wanted);
                        }
                    }
                }
            }
            // The next one that isn't behind what the ray has met. Nothing is, once a shadow ray has met a thing, since its time is 0.
            loop {
                if depth == 0 {
                    *rays = ray;
                    return true;
                }
                depth -= 1;
                if stack[depth].t < ray.t.get(0) {
                    link = stack[depth].link;
                    break;
                }
            }
        }
    }
}
