//! UNPROVEN. What a ray meets first, by the tree. If the tree's stack is too small for a ray, that ray tries every thing.

use crate::cast::{Solid, cast};
use crate::rays::{Rays, Wanted};
use crate::tree::Tree;

pub fn search(tree: &Tree, solids: &[Solid], rays: &mut Rays, wanted: Wanted) {
    // Nothing is nearer than 0.
    if !rays.t.is_positive().any() {
        return;
    }
    let start = *rays;
    if !tree.walk(rays, wanted) {
        *rays = start;
        cast(solids, rays, wanted);
    }
}
