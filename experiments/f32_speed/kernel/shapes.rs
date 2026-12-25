// Copyright 2009-2021 Intel Corporation
// Copyright 2026 Anthropic PBC
// SPDX-License-Identifier: Apache-2.0
// Changed for rattle-gpu: one ray in place of eight lanes.

//! UNPROVEN. Where a ray meets the scene, by the formulas of upstream's `fast`: rays.rt, boxes.rt, blocks.rt, balls.rt.

use crate::real::Real;
use crate::{EPSILON, FAR, Vec3, ZERO, fixed, point};
use optics::{Point, Shape, Thing};

/// A box reaches halfway through its shape's skin.
const HALFWAY: Real = EPSILON / 2.0;
/// Rays stop this far short of halfway, so that even a ball with no radius has a clear normal.
const WIDER: Real = EPSILON / 6.0;
/// If the square of half its chord is below this, a ray only grazes the skin, and misses.
const GRAZE: Real = 0.3 * EPSILON * EPSILON;
/// Both are for an `f32`'s rounding, in the `f64` version too.
const NUDGE: Real = 2.0 / 8388608.0;
const LIMIT: Real = -1.0 / 8388608.0;

/// `inverse` is 1 / `toward`.
#[derive(Clone, Copy)]
pub struct Ray {
    pub from: Vec3,
    pub toward: Vec3,
    pub inverse: Vec3,
}

/// So that no result is near zero.
fn nonzero(x: Real) -> Real {
    if LIMIT < x { x + NUDGE } else { x }
}

impl Ray {
    pub fn aim(from: Vec3, v: Vec3) -> Ray {
        let toward = Vec3 { x: nonzero(v.x), y: nonzero(v.y), z: nonzero(v.z) }.unit();
        let inverse = Vec3 { x: 1.0 / toward.x, y: 1.0 / toward.y, z: 1.0 / toward.z };
        Ray { from, toward, inverse }
    }

    /// When the ray enters a block, or `FAR` if it doesn't before `end`. It is 0 if it starts inside.
    fn meet_block(self, low: Point, high: Point, end: Real) -> Real {
        // A block that is inside out has no points.
        if high.x < low.x || high.y < low.y || high.z < low.z {
            return FAR;
        }
        let (ax, bx) = slab(low.x, high.x, self.from.x, self.inverse.x);
        let (ay, by) = slab(low.y, high.y, self.from.y, self.inverse.y);
        let (az, bz) = slab(low.z, high.z, self.from.z, self.inverse.z);
        before(ax.max(ay.max(az)), bx.min(by.min(bz)), end)
    }

    /// The same for a ball.
    fn meet_ball(self, center: Point, radius: i16, end: Real) -> Real {
        if radius < 0 {
            return FAR;
        }
        let reach = fixed(radius) + (HALFWAY + WIDER);
        let ahead = point(center).minus(self.from);
        let middle = ahead.dot(self.toward);
        let back = -middle;
        let closest = Vec3 {
            x: self.toward.x.mul_add(back, ahead.x),
            y: self.toward.y.mul_add(back, ahead.y),
            z: self.toward.z.mul_add(back, ahead.z),
        };
        let square = reach * reach - closest.dot(closest);
        if !(GRAZE < square) {
            return FAR;
        }
        let half = square.sqrt();
        before(middle - half, middle + half, end)
    }
}

fn slab(low: i16, high: i16, from: Real, inverse: Real) -> (Real, Real) {
    let a = (fixed(low) - HALFWAY - from) * inverse;
    let b = (fixed(high) + HALFWAY - from) * inverse;
    (a.min(b), a.max(b))
}

fn before(enter: Real, exit: Real, end: Real) -> Real {
    let t = enter.max(0.0);
    if t < exit.min(end) { t } else { FAR }
}

/// When the ray meets its first thing, and that thing's number. For a shadow (`any`), any thing will do.
pub fn cast(things: &[Thing], ray: Ray, any: bool) -> (Real, usize) {
    let (mut end, mut number) = (FAR, 0);
    for i in 0..things.len() {
        let t = match things[i].shape {
            Shape::Ball { center, radius } => ray.meet_ball(center, radius, end),
            Shape::Block { low, high } => ray.meet_block(low, high, end),
        };
        if t < end {
            if any {
                return (t, i);
            }
            (end, number) = (t, i);
        }
    }
    (end, number)
}

/// Where the next ray starts, and the normal there.
pub fn land(shape: Shape, ray: Ray, t: Real) -> (Vec3, Vec3) {
    match shape {
        Shape::Ball { center, radius } => {
            let center = point(center);
            let normal = ray.toward.times(t).minus(center.minus(ray.from)).unit();
            (center.plus(normal.times(fixed(radius) + EPSILON)), normal)
        }
        Shape::Block { low, high } => {
            let stop = ray.from.plus(ray.toward.times(t));
            let (nx, hx) = side(low.x, high.x, stop.x, ray.toward.x);
            let (ny, hy) = side(low.y, high.y, stop.y, ray.toward.y);
            let (nz, hz) = side(low.z, high.z, stop.z, ray.toward.z);
            let normal = if hy.max(hz) < hx {
                Vec3 { x: nx, ..ZERO }
            } else if hz < hy {
                Vec3 { y: ny, ..ZERO }
            } else {
                Vec3 { z: nz, ..ZERO }
            };
            let height = hx.max(hy.max(hz));
            (stop.plus(normal.times(HALFWAY - height)), normal)
        }
    }
}

/// The side of a slab that is turned to a ray, and how far above it the ray has stopped.
fn side(low: i16, high: i16, stop: Real, speed: Real) -> (Real, Real) {
    if 0.0 < speed {
        (-1.0, fixed(low) - HALFWAY - stop)
    } else {
        (1.0, stop - (fixed(high) + HALFWAY))
    }
}
