// The formulas are those of upstream's `fast` crate (examples/ray_tracer/fast), which has:
//   Copyright 2026 Anthropic PBC, and for the tests of balls: Copyright 2009-2021 Intel Corporation,
//   and for the dice: pbrt, Copyright(c) 1998-2020 Matt Pharr, Wenzel Jakob, and Greg Humphreys.
// SPDX-License-Identifier: Apache-2.0
// Changed for rattle-gpu: one ray in place of eight lanes, 289 throws in place of 256, every thing in place of a tree.

//! UNPROVEN. A pixel kernel for a speed test, and nothing else: it has no contract and no proof.
//!
//! `real.rs` says whether it computes in `f32` or in `f64`. All else is the same.

mod real;
mod shapes;
mod table;

use crate::real::Real;
use crate::shapes::{Ray, cast, land};
use crate::table::TURNS;
use optics::{Color, Point, Scene};

/// The slack that upstream's `fast` takes.
const EPSILON: Real = 3e-5;
/// No two places in a scene are this far apart.
const FAR: Real = 16.0;
const BOUNCES: usize = 4;
const THROWS: u16 = 17 * 17;
/// A die's 16 bits pick a step, and it stands for that step's middle. So this counts in half steps.
const HALF_STEP: Real = 0.5 / 65536.0;
/// The tone curve's 1/32, for the light of 289 paths.
const MIDTONE: Real = 289.0 / 32.0;

#[derive(Clone, Copy)]
pub struct Vec3 {
    pub x: Real,
    pub y: Real,
    pub z: Real,
}

const ZERO: Vec3 = Vec3 { x: 0.0, y: 0.0, z: 0.0 };

impl Vec3 {
    fn plus(self, v: Vec3) -> Vec3 {
        Vec3 { x: self.x + v.x, y: self.y + v.y, z: self.z + v.z }
    }

    fn minus(self, v: Vec3) -> Vec3 {
        Vec3 { x: self.x - v.x, y: self.y - v.y, z: self.z - v.z }
    }

    fn by(self, v: Vec3) -> Vec3 {
        Vec3 { x: self.x * v.x, y: self.y * v.y, z: self.z * v.z }
    }

    fn times(self, k: Real) -> Vec3 {
        Vec3 { x: self.x * k, y: self.y * k, z: self.z * k }
    }

    fn dot(self, v: Vec3) -> Real {
        self.z.mul_add(v.z, self.y.mul_add(v.y, self.x * v.x))
    }

    fn unit(self) -> Vec3 {
        self.times(1.0 / self.dot(self).sqrt())
    }
}

fn fixed(n: i16) -> Real {
    n as Real / 32768.0
}

fn point(p: Point) -> Vec3 {
    Vec3 { x: fixed(p.x), y: fixed(p.y), z: fixed(p.z) }
}

fn color(c: Color) -> Vec3 {
    Vec3 { x: c.red as Real / 255.0, y: c.green as Real / 255.0, z: c.blue as Real / 255.0 }
}

/// Which of the 289 faces of `TURNS` a throw shows on a die. Upstream's `plain` has this pattern.
fn face(throw: u16, i: u16) -> usize {
    let (slope, start) = (throw / 17, throw % 17);
    ((slope * i + start) % 17 * 17 + slope) as usize
}

/// A part of a full turn, with its cosine and sine.
#[derive(Clone, Copy)]
struct Turn {
    part: Real,
    cos: Real,
    sin: Real,
}

/// What the scene's noise adds to a pixel's dice.
struct Shifts {
    parts: [Real; 16],
    turns: [Turn; 5],
}

impl Shifts {
    fn new(noise: &[[u16; 16]], pixel: u32) -> Shifts {
        let shift = if noise.is_empty() { [0; 16] } else { noise[pixel as usize % noise.len()] };
        let mut parts = [0.0; 16];
        for i in 0..16 {
            parts[i] = (2 * shift[i] as u32 + 1) as Real * HALF_STEP;
        }
        let mut turns = [Turn { part: 0.0, cos: 1.0, sin: 0.0 }; 5];
        for k in 0..5 {
            // The dice 3, 5, 8, 11 and 14 are angles.
            let part = parts[if k == 0 { 3 } else { 3 * k + 2 }];
            let (sin, cos) = (real::TAU * part).sin_cos();
            turns[k] = Turn { part, cos, sin };
        }
        Shifts { parts, turns }
    }

    /// From 0 to 1. Nothing here rounds, since an `f32` has 24 bits and these numbers need 18.
    fn roll(&self, throw: u16, i: usize) -> Real {
        let sum = TURNS[face(throw, i as u16)][0] + self.parts[i];
        if 1.0 < sum { sum - 1.0 } else { sum }
    }

    /// The dice `i` and `i + 1` pick a point on the unit sphere. The noise turns all of a pixel's angles alike, so no path
    /// needs a sine of its own.
    fn sphere(&self, throw: u16, i: usize, k: usize) -> Vec3 {
        let [_, c, s] = TURNS[face(throw, i as u16 + 1)];
        let shift = self.turns[k];
        let cos = c * shift.cos - s * shift.sin;
        let sin = s * shift.cos + c * shift.sin;
        let depth = 2.0 * self.roll(throw, i);
        let radius = (depth * (2.0 - depth)).sqrt();
        Vec3 { x: radius * cos, y: radius * sin, z: 1.0 - depth }
    }
}

/// `gloss / 255`, moved to midway between two values of a die, so that comparing them is exact.
fn threshold(gloss: u8) -> Real {
    ((65536 * gloss as u32 + 127) / 255) as Real / 65536.0
}

fn path(scene: &Scene, shifts: &Shifts, throw: u16, first: Ray, sun: Ray, sun_color: Vec3) -> Vec3 {
    let (mut light, mut weight, mut ray) = (ZERO, Vec3 { x: 1.0, y: 1.0, z: 1.0 }, first);
    for bounce in 0..BOUNCES {
        let (t, number) = cast(&scene.things, ray, false);
        if !(t < FAR) {
            return light.plus(weight.by(color(scene.sky)));
        }
        // It started inside something, and sees nothing.
        if !(0.0 < t) {
            return light;
        }
        let thing = scene.things[number];
        let (spot, normal) = land(thing.shape, ray, t);
        light = light.plus(weight.by(color(thing.glow)));
        weight = weight.by(color(thing.color));
        let dice = 4 + 3 * bounce;
        let is_matte = threshold(thing.gloss) < shifts.roll(throw, dice + 2);
        if is_matte {
            let cosine = sun.toward.dot(normal);
            // A surface that faces away from the sun is dark whether or not it is shaded.
            if 0.0 < cosine {
                let (end, _) = cast(&scene.things, Ray { from: spot, ..sun }, true);
                if !(end < FAR) {
                    light = light.plus(weight.by(sun_color.times(cosine)));
                }
            }
        }
        if bounce + 1 < BOUNCES {
            let toward = if is_matte {
                normal.plus(shifts.sphere(throw, dice, bounce + 1))
            } else {
                ray.toward.minus(normal.times(2.0 * ray.toward.dot(normal)))
            };
            ray = Ray::aim(spot, toward);
        }
    }
    light
}

fn develop(total: Real) -> u8 {
    let tone = total / (total + MIDTONE);
    (255.0 * tone + 0.5) as u8
}

/// One pixel, for one thread.
pub fn pixel(scene: &Scene, at: u32) -> Color {
    let (x, y) = (at % scene.width as u32, at / scene.width as u32);
    let shifts = Shifts::new(&scene.noise, at);
    let (eye, corner) = (point(scene.camera.eye), point(scene.camera.corner));
    let (right, down) = (point(scene.camera.right), point(scene.camera.down));
    let (sun_center, sun_radius) = (point(scene.sun.center), fixed(scene.sun.radius));
    let sun_color = color(scene.sun.color);
    let mut total = ZERO;
    for throw in 0..THROWS {
        let across = (x as Real + shifts.roll(throw, 0)) / scene.width as Real;
        let along = (y as Real + shifts.roll(throw, 1)) / scene.height as Real;
        let first = Ray::aim(eye, corner.plus(right.times(across)).plus(down.times(along)));
        let sun = Ray::aim(eye, sun_center.plus(shifts.sphere(throw, 2, 0).times(sun_radius)));
        total = path(scene, &shifts, throw, first, sun, sun_color).plus(total);
    }
    Color { red: develop(total.x), green: develop(total.y), blue: develop(total.z) }
}
