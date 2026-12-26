// Copyright 2009-2021 Intel Corporation
// Copyright 2026 Anthropic PBC
// Copyright 2026 the rattle-gpu contributors
// pbrt is Copyright(c) 1998-2020 Matt Pharr, Wenzel Jakob, and Greg Humphreys (Apache License 2.0).
// SPDX-License-Identifier: Apache-2.0
//
// `cuda_same` and `cuda_unchecked`: kernels/bvh_pixel in C++, by hand. The same algorithm, the same memory and the same float operations in the
// same order, so with strict flags every pixel has the proved kernel's bytes.
//
// `checked` keeps each run-time check that the proved kernel's source has: the limit of steps, the lookups that may fail, and the loop over every
// thing for a ray that gave up. Without it they are gone, and so is what they cost.
#pragma once
#include "world.h"

namespace same {

// Upstream's min and max: a comparison and a choice. With a NaN they give the second.
HD float lesser(float a, float b) { return a < b ? a : b; }
HD float greater(float a, float b) { return b < a ? a : b; }

struct Rays {
    V3 from, toward, inverse;
    float t;
    uint64_t thing;

    HD void aim(V3 v) {
        toward = unit(V3{nonzero(v.x), nonzero(v.y), nonzero(v.z)});
        inverse = V3{1.0f / toward.x, 1.0f / toward.y, 1.0f / toward.z};
    }
    HD static V3 unit(V3 v) { return v * (1.0f / sqrtf(dot(v, v))); }
    HD static float nonzero(float x) { return x + (LIMIT < x ? NUDGE : 0.0f); }
    HD void start(V3 at, bool wanted) {
        from = at;
        t = wanted ? FAR_AWAY : 0.0f;
    }
    HD bool escaped() const { return !(t < FAR_AWAY); }
    HD bool hits() const { return 0.0f < t && t < FAR_AWAY; }
};

struct Meeting {
    bool met;
    float t;
};

HD Meeting before(float enter, float exit, float end) {
    float t = greater(enter, -0.0f);
    return Meeting{t < lesser(exit, end), t};
}

HD Meeting meet_block(const Box &box, const Rays &ray) {
    float ax = (box.low.x - ray.from.x) * ray.inverse.x, bx = (box.high.x - ray.from.x) * ray.inverse.x;
    float ay = (box.low.y - ray.from.y) * ray.inverse.y, by = (box.high.y - ray.from.y) * ray.inverse.y;
    float az = (box.low.z - ray.from.z) * ray.inverse.z, bz = (box.high.z - ray.from.z) * ray.inverse.z;
    float enter = greater(lesser(ax, bx), greater(lesser(ay, by), lesser(az, bz)));
    float exit = lesser(greater(ax, bx), lesser(greater(ay, by), greater(az, bz)));
    return before(enter, exit, ray.t);
}

HD Meeting meet_ball(const Box &box, const Rays &ray) {
    V3 center = (box.low + box.high) * 0.5f;
    float reach = (box.high.x - box.low.x) * 0.5f + WIDER;
    V3 ahead = center - ray.from;
    float middle = dot(ahead, ray.toward), back = -middle;
    V3 closest = V3{fmaf(ray.toward.x, back, ahead.x), fmaf(ray.toward.y, back, ahead.y), fmaf(ray.toward.z, back, ahead.z)};
    float square = reach * reach - dot(closest, closest);
    float half = sqrtf(square); // a NaN where the ray misses
    Meeting it = before(middle - half, middle + half, ray.t);
    return Meeting{GRAZE < square && it.met, it.t};
}

template <bool any> HD void stop(Rays &ray, Meeting it, uint64_t thing) {
    if (it.met) {
        ray.t = any ? 0.0f : it.t;
        if (!any) ray.thing = thing;
    }
}

struct Entry {
    uint32_t node;
    float t;
};
constexpr uint64_t DEPTH = 64;
constexpr uint32_t STEPS = 1u << 20;

// Shortens the ray to the thing in its way. If this gives false, the ray is as it was, and has to try every thing.
template <bool checked, bool any> HD bool walk(const World &world, Rays &given, Entry *stack) {
    Rays ray = given;
    uint64_t depth = 0;
    uint32_t node = 0;
    for (uint32_t step = 0; !checked || step < STEPS; step++) {
        if (checked && !(node < world.nodes.length)) return false;
        const Node &here = world.nodes.data[node];
        Entry next = {0, FAR_AWAY};
        bool deeper = false;
        for (int lane = 0; lane < 4; lane++) {
            const Branch &it = here.branches[lane];
            uint32_t kind = it.link % 4, index = it.link / 4;
            if (kind == NOTHING) break;
            Box box = it.bounds;
            if (kind == BALL) {
                stop<any>(ray, meet_ball(box, ray), index);
                continue;
            }
            Meeting met = meet_block(box, ray);
            if (kind == BLOCK) {
                stop<any>(ray, met, index);
            } else if (met.met) {
                Entry entry = {index, met.t};
                if (deeper) { // of two that are next, the nearer stays, and the other goes on the stack
                    if (entry.t < next.t) {
                        Entry other = next;
                        next = entry;
                        entry = other;
                    }
                    if (checked && !(depth < DEPTH)) return false;
                    stack[depth++] = entry;
                } else {
                    next = entry;
                    deeper = true;
                }
            }
        }
        while (!(deeper && next.t < ray.t)) {
            if (depth == 0) {
                given = ray;
                return true;
            }
            depth--;
            if (checked && !(depth < DEPTH)) return false;
            next = stack[depth];
            deeper = true;
        }
        node = next.node;
    }
    return false;
}

// The loop of kernels/f32_pixel, for a ray that couldn't get to the end of the tree.
template <bool any> HD void try_all(const World &world, Rays &ray) {
    for (uint64_t number = 0; number < world.solids.length; number++) {
        if (!(0.0f < ray.t)) return;
        Solid it = world.solids.data[number];
        if (it.has_points) stop<any>(ray, it.is_ball ? meet_ball(it.bounds, ray) : meet_block(it.bounds, ray), number);
    }
}

template <bool checked, bool any> HD void search(const World &world, Rays &ray, Entry *stack) {
    if (!(0.0f < ray.t)) return;
    COUNT_RAY();
    if (!walk<checked, any>(world, ray, stack) && checked) try_all<any>(world, ray);
}

// ---- Dice

template <bool checked> HD uint32_t shift(const World &world, uint32_t at, uint32_t i) {
    if (checked && world.noise.length == 0) return 1;
    return 2 * (uint32_t)world.noise.data[(uint64_t)at % world.noise.length][i] + 1;
}
HD float part(uint32_t halves) { return (float)halves * (0.5f / 65536.0f); }
HD uint32_t row(uint32_t face, uint32_t i) {
    uint32_t slope = face / 17, start = face % 17;
    return (slope * i + start) % 17 * 17 + slope;
}

struct Die {
    uint32_t i;
    float shift;

    HD float roll(const Turns *turns, uint32_t face) const {
        float sum = turns[row(face, i)].part + shift;
        return sum - (1.0f < sum ? 1.0f : 0.0f);
    }
};

struct Sphere {
    Die depth;
    float cos, sin; // of the noise's turn

    HD V3 roll(const Turns *turns, uint32_t face) const {
        const Turns &angle = turns[row(face, depth.i + 1)];
        float c = angle.cos * cos - angle.sin * sin;
        float s = angle.sin * cos + angle.cos * sin;
        float d = 2.0f * depth.roll(turns, face);
        float radius = sqrtf(d * (2.0f - d));
        return V3{radius * c, radius * s, 1.0f - d};
    }
};

template <bool checked> HD Die die(const World &world, uint32_t at, uint32_t i) { return Die{i, part(shift<checked>(world, at, i))}; }
// Rattle's sine and cosine of an `f32` are the nearest `f32`. Those of an `f64`, rounded, are the same for all 65,536 turns there are (check_cpu.py).
template <bool checked> HD Sphere sphere(const World &world, uint32_t at, uint32_t i) {
    double angle = (double)(TAU * part(shift<checked>(world, at, i + 1)));
    return Sphere{die<checked>(world, at, i), (float)::cos(angle), (float)::sin(angle)};
}

// ---- A pixel

// Moves the ray to where it lands, and gives the normal there.
HD V3 land(const Surface &it, Rays &ray, bool hit) {
    V3 point, normal;
    if (hit && 0.0f < it.round) {
        V3 center = (it.bounds.low + it.bounds.high) * 0.5f;
        float halfway = (it.bounds.high.x - it.bounds.low.x) * 0.5f;
        normal = Rays::unit(ray.toward * ray.t - (center - ray.from));
        point = center + normal * (halfway + HALFWAY);
    } else {
        V3 at = ray.from + ray.toward * ray.t;
        bool rx = 0.0f < ray.toward.x, ry = 0.0f < ray.toward.y, rz = 0.0f < ray.toward.z;
        float hx = rx ? it.bounds.low.x - at.x : at.x - it.bounds.high.x;
        float hy = ry ? it.bounds.low.y - at.y : at.y - it.bounds.high.y;
        float hz = rz ? it.bounds.low.z - at.z : at.z - it.bounds.high.z;
        bool on_x = greater(hy, hz) < hx, on_y = hz < hy;
        normal = V3{on_x ? (rx ? -1.0f : 1.0f) : 0.0f, !on_x && on_y ? (ry ? -1.0f : 1.0f) : 0.0f, !on_x && !on_y ? (rz ? -1.0f : 1.0f) : 0.0f};
        point = at + normal * (HALFWAY - greater(hx, greater(hy, hz)));
    }
    ray.start(point, hit);
    return normal;
}

// `total` is the light of all paths, and the tone curve's 1/32 is 289 / 32 of that.
HD uint8_t develop(float total) {
    float level = 255.0f * (total / (total + 289.0f / 32.0f)) + 0.5f;
    return (uint8_t)level;
}

template <bool checked> HD Rgb pixel(const World &world, uint32_t at) {
    const Turns *turns = world.turns;
    V3 eye = point(world.eye), corner = point(world.corner), right = point(world.right), down = point(world.down);
    float x = (float)(at % world.width), y = (float)(at / world.width), width = (float)world.width, height = (float)world.height;
    Die across = die<checked>(world, at, 0), along = die<checked>(world, at, 1);
    V3 sun_center = point(world.sun_center);
    float sun_radius = fixed_(world.sun_radius);
    Sphere on_sun = sphere<checked>(world, at, 2);
    Die gloss[4];
    for (int bounce = 0; bounce < 4; bounce++) gloss[bounce] = die<checked>(world, at, 6 + 3 * bounce);
    Sphere scatter[3];
    for (int bounce = 0; bounce < 3; bounce++) scatter[bounce] = sphere<checked>(world, at, 4 + 3 * bounce);
    V3 sky = color(world.sky), sunlight = color(world.sun_color);

    Entry stack[DEPTH];
    V3 total = all(0.0f);
    for (uint32_t face = 0; face < THROWS; face++) {
        V3 light = all(0.0f), weight = all(1.0f);
        Rays ray, sun;
        ray.thing = sun.thing = 0;
        ray.aim(corner + right * ((x + across.roll(turns, face)) / width) + down * ((y + along.roll(turns, face)) / height));
        ray.start(eye, true);
        sun.aim(sun_center + on_sun.roll(turns, face) * sun_radius);
        for (int bounce = 0; bounce < BOUNCES; bounce++) {
            search<checked, false>(world, ray, stack);
            light = light + weight * (ray.escaped() ? sky : all(0.0f));
            if (!ray.hits()) break;
            const Surface &it = !checked || ray.thing < world.surfaces.length ? world.surfaces.data[ray.thing] : world.none;
            V3 normal = land(it, ray, true);
            light = light + weight * it.glow;
            weight = weight * it.color;
            bool matte = it.gloss < gloss[bounce].roll(turns, face);
            sun.start(ray.from, matte && 0.0f < dot(sun.toward, normal));
            search<checked, true>(world, sun, stack);
            light = light + weight * (sunlight * (sun.escaped() ? dot(sun.toward, normal) : 0.0f));
            if (bounce + 1 < BOUNCES) {
                V3 out = scatter[bounce].roll(turns, face);
                ray.aim(matte ? normal + out : ray.toward - normal * (2.0f * dot(ray.toward, normal)));
            }
        }
        total = light + total;
    }
    return Rgb{develop(total.x), develop(total.y), develop(total.z)};
}

} // namespace same
