//! UNPROVEN. What a ray meets first, by the tree. If the tree's stack is too small for a ray, that ray tries every thing.

use crate::cast::{Solid, cast};
use crate::rays::{Rays, Wanted};
use crate::tree::{Stack, Tree};

#[inline(always)]
pub fn search(tree: &Tree, solids: &[Solid], rays: &mut Rays, wanted: Wanted, stack: &mut Stack) {
    // Nothing is nearer than 0.
    if !rays.t.is_positive().any() {
        return;
    }
    if !tree.walk(rays, wanted, stack) {
        // It left the ray as it was.
        cast(solids, rays, wanted);
    }
}
