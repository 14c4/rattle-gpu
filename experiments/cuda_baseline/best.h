// Copyright 2009-2021 Intel Corporation
// Copyright 2026 Anthropic PBC
// Copyright 2026 the rattle-gpu contributors
// pbrt is Copyright(c) 1998-2020 Matt Pharr, Wenzel Jakob, and Greg Humphreys (Apache License 2.0).
// SPDX-License-Identifier: Apache-2.0
//
// `cuda_best`: the same picture as one would write it for CUDA, with no wish to be proved. It takes the same 289 throws of the same dice, the same
// four bounces, the same boxes with their skin and the same rules for where a ray starts and lands. All else is free: how the scene lies in memory,
// how a ray goes down the tree, in which order the threads take pixels and paths, and how the compiler rounds.
//
// The 32 threads of a warp take 8 by 4 pixels. How a ray goes down the tree is what run.py's `tune` chooses:
//   WIDE4          by hand, on four boxes to a node
//   CUBQL2         NVIDIA's cuBQL on two boxes to a node, with its query for the nearest thing, for shadows too. A leaf leads to a thing by its number
//   CUBQL2_LEAN    the same, but a node is two loads of 16 bytes, the things lie in the leaves' order, and a shadow ray takes cuBQL's query for any thing
//   CUBQL2_EARLY   as CUBQL2_LEAN, but the test of a leaf's box is the test of its thing, so that no thing is loaded and tested after it
//   CUBQL4, CUBQL4_LEAN, CUBQL4_EARLY   the same on four boxes to a node. There cuBQL has one query for both
#pragma once
#include "world.h"
#include <string.h>
#include "cuBQL/traversal/fixedAnyShapeQuery_device.h"
#include "cuBQL/traversal/shrinkingRayQuery_device.h"
#include "cuBQL/traversal/wideShrinkingRayQuery_device.h"

namespace best {

struct alignas(16) F4 {
    float x, y, z, w;
};
struct alignas(16) U4 {
    uint32_t x, y, z, w;
};

#ifdef __CUDA_ARCH__
#define ROUGH(x) (x)
HD F4 load(const F4 *at) {
    float4 it = __ldg((const float4 *)at);
    return F4{it.x, it.y, it.z, it.w};
}
HD U4 load(const U4 *at) {
    uint4 it = __ldg((const uint4 *)at);
    return U4{it.x, it.y, it.z, it.w};
}
HD uint32_t bits(float x) { return __float_as_uint(x); }
HD float inverse_root(float x) { return rsqrtf(x); }
HD float lesser(float a, float b) { return fminf(a, b); }
HD float greater(float a, float b) { return fmaxf(a, b); }
HD void turn(float part, float *sin, float *cos) { sincospif(2.0f * part, sin, cos); }
#else
HD F4 load(const F4 *at) { return *at; }
HD U4 load(const U4 *at) { return *at; }
HD uint32_t bits(float x) {
    uint32_t y;
    memcpy(&y, &x, 4);
    return y;
}
#ifndef ROUGH
#define ROUGH(x) (x) // check_cpu.py puts errors of a few units in the last place here
#endif
HD float inverse_root(float x) { return ROUGH(1.0f / sqrtf(x)); }
HD float lesser(float a, float b) { return a < b ? a : b; }
HD float greater(float a, float b) { return a > b ? a : b; }
HD void turn(float part, float *sin, float *cos) {
    double angle = 6.283185307179586476925 * (double)part;
    *sin = (float)::sin(angle);
    *cos = (float)::cos(angle);
}
#endif

// Four boxes, by axis. A link is that of world.h's Branch.
struct Wide {
    F4 low_x, low_y, low_z, high_x, high_y, high_z;
    U4 link;
};
// cuBQL's nodes, as its bvh.h lays them out.
struct alignas(16) Binary {
    struct Admin {
        uint64_t offset : 48, count : 16;
    };
    Box bounds;
    Admin admin;
};
// The same bytes, loaded as two times 16.
struct alignas(16) Loaded {
    using Admin = Binary::Admin;
    Box bounds;
    Admin admin;

    HD Loaded(const Loaded &at) {
        F4 a = load((const F4 *)&at), b = load((const F4 *)&at + 1);
        bounds = Box{{a.x, a.y, a.z}, {a.w, b.x, b.y}};
        uint64_t both = (uint64_t)bits(b.w) << 32 | bits(b.z);
        admin.offset = both & 0xffffffffffffull;
        admin.count = both >> 48;
    }
};
struct alignas(16) Four {
    struct alignas(16) Child {
        Box bounds;
        uint64_t valid : 1, offset : 45, count : 16;
    } children[4];
};
static_assert(sizeof(Wide) == 112 && sizeof(Binary) == 32 && sizeof(Four) == 128, "a layout isn't what it should be");
// A thing's box, in `low.w` whether it's a ball, and in `high.w` the bits of its number. They lie by number, or for a LEAN tree in the order of the
// leaves. An EARLY tree has none: a leaf's offset is twice the thing's number, plus 1 for a ball.
struct Prim {
    F4 low, high;
};
struct Paint {
    F4 low_round, high_gloss, color, glow;
};

// What convert.cpp makes of a World. The trees that a kernel doesn't use aren't there.
struct Input {
    const Wide *wide;
    const Binary *binary;
    const Four *four;
    const uint32_t *prim_ids;
    const Prim *prims;
    const Paint *paints;
    const F4 *turns;
    const uint16_t (*noise)[16];
    uint32_t noise_length, width, height, unused;
    V3 eye, corner, right, down, sun_center, sky, sunlight; // right and down are those of one pixel
    float sun_radius;
};

// convert.cpp refuses a tree with which a ray could need more.
constexpr int STACK = 48;

enum Traversal { CUBQL2, CUBQL2_LEAN, CUBQL2_EARLY, CUBQL4, CUBQL4_LEAN, CUBQL4_EARLY, WIDE4 };

struct Ray {
    V3 from, toward, inverse, moved; // moved is -from * inverse
    float t;
    uint32_t thing;

    HD void aim(V3 v) {
        toward = unit(V3{nonzero(v.x), nonzero(v.y), nonzero(v.z)});
        inverse = V3{ROUGH(1.0f / toward.x), ROUGH(1.0f / toward.y), ROUGH(1.0f / toward.z)};
    }
    HD static V3 unit(V3 v) { return v * inverse_root(dot(v, v)); }
    HD static float nonzero(float x) { return LIMIT < x ? x + NUDGE : x; }
    HD void start(V3 at) {
        from = at;
        moved = V3{-at.x * inverse.x, -at.y * inverse.y, -at.z * inverse.z};
        t = FAR_AWAY;
        thing = 0;
    }
};

// Whether a ray meets a box before `end`, and when. It says 0 if it starts inside.
HD bool meet_box(V3 low, V3 high, const Ray &ray, float end, float &t) {
    float ax = fmaf(low.x, ray.inverse.x, ray.moved.x), bx = fmaf(high.x, ray.inverse.x, ray.moved.x);
    float ay = fmaf(low.y, ray.inverse.y, ray.moved.y), by = fmaf(high.y, ray.inverse.y, ray.moved.y);
    float az = fmaf(low.z, ray.inverse.z, ray.moved.z), bz = fmaf(high.z, ray.inverse.z, ray.moved.z);
    t = greater(greater(lesser(ax, bx), lesser(ay, by)), greater(lesser(az, bz), 0.0f));
    return t < lesser(lesser(greater(ax, bx), greater(ay, by)), lesser(greater(az, bz), end));
}

HD bool meet_ball(V3 low, V3 high, const Ray &ray, float end, float &t) {
    float reach = (high.x - low.x) * 0.5f + WIDER;
    V3 ahead = (low + high) * 0.5f - ray.from;
    float middle = dot(ahead, ray.toward);
    V3 closest = V3{fmaf(ray.toward.x, -middle, ahead.x), fmaf(ray.toward.y, -middle, ahead.y), fmaf(ray.toward.z, -middle, ahead.z)};
    float square = reach * reach - dot(closest, closest);
    if (!(GRAZE < square)) return false;
    float half = ROUGH(sqrtf(square));
    t = greater(middle - half, 0.0f);
    return t < lesser(middle + half, end);
}

HD bool meet_prim(const Prim *prims, uint32_t thing, const Ray &ray, float end, float &t) {
    F4 low = load(&prims[thing].low), high = load(&prims[thing].high);
    V3 a = V3{low.x, low.y, low.z}, b = V3{high.x, high.y, high.z};
    return low.w != 0.0f ? meet_ball(a, b, ray, end, t) : meet_box(a, b, ray, end, t);
}

// Shortens the ray to the first thing in its way. With `any`, says whether there is one, and stops at the first that it finds.
template <bool any> HD bool walk_cubql2(const Input &in, Ray &ray) {
    bool found = false;
    auto node = [&](const Binary &it, float &t) { return meet_box(it.bounds.low, it.bounds.high, ray, ray.t, t); };
    auto leaf = [&](const uint32_t *things, uint32_t count) {
        for (uint32_t i = 0; i < count; i++) {
            float t;
            if (!meet_prim(in.prims, things[i], ray, ray.t, t)) continue;
            found = true;
            ray.t = any ? 0.0f : t; // at 0, cuBQL finds nothing on its stack that is nearer
            ray.thing = things[i];
        }
        return ray.t;
    };
    cuBQL::shrinkingRayQuery::device::forEachLeaf(leaf, in.binary, in.prim_ids, node, ray.t);
    return found;
}

template <bool any> HD bool walk_cubql4(const Input &in, Ray &ray) {
    bool found = false;
    auto node = [&](const Four::Child &it, float &t) { return meet_box(it.bounds.low, it.bounds.high, ray, ray.t, t); };
    auto leaf = [&](const uint32_t *things, uint32_t count) {
        for (uint32_t i = 0; i < count; i++) {
            float t;
            if (!meet_prim(in.prims, things[i], ray, ray.t, t)) continue;
            found = true;
            ray.t = t;
            ray.thing = things[i];
            if (any) return CUBQL_TERMINATE_TRAVERSAL;
        }
        return ray.t > 0.0f ? CUBQL_CONTINUE_TRAVERSAL : CUBQL_TERMINATE_TRAVERSAL;
    };
    cuBQL::shrinkingRayQuery::wideDevice::forEachLeaf<Four, 4, float>(leaf, in.four, in.prim_ids, node);
    return found;
}

// The things of a leaf, which lie side by side.
template <bool any> HD bool meet_leaf(const Input &in, uint64_t first, uint32_t count, Ray &ray) {
    bool found = false;
    for (uint64_t i = first; i < first + count; i++) {
        F4 low = load(&in.prims[i].low), high = load(&in.prims[i].high);
        V3 a = V3{low.x, low.y, low.z}, b = V3{high.x, high.y, high.z};
        float t;
        if (!(low.w != 0.0f ? meet_ball(a, b, ray, ray.t, t) : meet_box(a, b, ray, ray.t, t))) continue;
        found = true;
        if (any) return true;
        ray.t = t;
        ray.thing = bits(high.w);
    }
    return found;
}

// For an EARLY tree: a node's box, or a leaf's thing. Meeting a thing shortens the ray.
template <bool any> HD bool meet_either(const Box &box, uint64_t offset, bool is_leaf, Ray &ray, float &t) {
    if (!(is_leaf && offset % 2 == 1 ? meet_ball(box.low, box.high, ray, ray.t, t) : meet_box(box.low, box.high, ray, ray.t, t))) return false;
    if (is_leaf && !any) {
        ray.t = t;
        ray.thing = (uint32_t)(offset / 2);
    }
    return true;
}

template <bool any, bool early> HD bool walk_cubql2_lean(const Input &in, Ray &ray) {
    const Loaded *nodes = (const Loaded *)in.binary;
    // cuBQL adds a leaf's offset to a pointer. Nothing is there, and only the difference counts.
    const uint32_t *ids = in.prim_ids;
    bool found = false;
    if (any) {
        auto node = [&](const Loaded &it) {
            float t;
            return early ? meet_either<true>(it.bounds, it.admin.offset, it.admin.count != 0, ray, t) : meet_box(it.bounds.low, it.bounds.high, ray, ray.t, t);
        };
        auto leaf = [&](const uint32_t *at, uint32_t count) {
            found = early || meet_leaf<true>(in, at - ids, count, ray);
            return found ? CUBQL_TERMINATE_TRAVERSAL : CUBQL_CONTINUE_TRAVERSAL;
        };
        cuBQL::fixedAnyShapeQuery::device::forEachLeaf(leaf, nodes, ids, node);
        return found;
    }
    auto node = [&](const Loaded &it, float &t) {
        return early ? meet_either<false>(it.bounds, it.admin.offset, it.admin.count != 0, ray, t) : meet_box(it.bounds.low, it.bounds.high, ray, ray.t, t);
    };
    auto leaf = [&](const uint32_t *at, uint32_t count) {
        if (!early) meet_leaf<false>(in, at - ids, count, ray);
        return ray.t;
    };
    cuBQL::shrinkingRayQuery::device::forEachLeaf(leaf, nodes, ids, node, ray.t);
    return ray.t < FAR_AWAY;
}

template <bool any, bool early> HD bool walk_cubql4_lean(const Input &in, Ray &ray) {
    const uint32_t *ids = in.prim_ids;
    bool found = false;
    auto node = [&](const Four::Child &it, float &t) {
        if (!early) return meet_box(it.bounds.low, it.bounds.high, ray, ray.t, t);
        if (!meet_either<any>(it.bounds, it.offset, it.count != 0, ray, t)) return false;
        if (it.count == 0) return true;
        t = 0.0f; // a shadow ray that has met a thing goes there next, and ends
        return any;
    };
    auto leaf = [&](const uint32_t *at, uint32_t count) {
        found = early || meet_leaf<any>(in, at - ids, count, ray);
        return any && found ? CUBQL_TERMINATE_TRAVERSAL : CUBQL_CONTINUE_TRAVERSAL;
    };
    cuBQL::shrinkingRayQuery::wideDevice::forEachLeaf<Four, 4, float>(leaf, in.four, ids, node);
    return any ? found : ray.t < FAR_AWAY;
}

template <bool any> HD bool walk_wide4(const Input &in, Ray &ray) {
    struct Entry {
        uint32_t node;
        float t;
    } stack[STACK];
    int depth = 0;
    uint32_t node = 0;
    bool found = false;
    for (;;) {
        const Wide *at = &in.wide[node];
        F4 lx = load(&at->low_x), ly = load(&at->low_y), lz = load(&at->low_z), hx = load(&at->high_x), hy = load(&at->high_y), hz = load(&at->high_z);
        U4 links = load(&at->link);
        const float low_x[4] = {lx.x, lx.y, lx.z, lx.w}, low_y[4] = {ly.x, ly.y, ly.z, ly.w}, low_z[4] = {lz.x, lz.y, lz.z, lz.w};
        const float high_x[4] = {hx.x, hx.y, hx.z, hx.w}, high_y[4] = {hy.x, hy.y, hy.z, hy.w}, high_z[4] = {hz.x, hz.y, hz.z, hz.w};
        const uint32_t link[4] = {links.x, links.y, links.z, links.w};
        Entry next = {0, FAR_AWAY};
        bool deeper = false;
#pragma unroll
        for (int lane = 0; lane < 4; lane++) {
            uint32_t kind = link[lane] & 3;
            if (kind == NOTHING) break;
            V3 low = V3{low_x[lane], low_y[lane], low_z[lane]}, high = V3{high_x[lane], high_y[lane], high_z[lane]};
            float t;
            if (!(kind == BALL ? meet_ball(low, high, ray, ray.t, t) : meet_box(low, high, ray, ray.t, t))) continue;
            if (kind != NODE) {
                if (any) return true;
                found = true;
                ray.t = t;
                ray.thing = link[lane] >> 2;
                continue;
            }
            Entry entry = {link[lane] >> 2, t};
            if (deeper) {
                Entry later = entry.t < next.t ? next : entry;
                next = entry.t < next.t ? entry : next;
                stack[depth++] = later;
            } else {
                next = entry;
                deeper = true;
            }
        }
        while (!(deeper && next.t < ray.t)) {
            if (depth == 0) return found;
            next = stack[--depth];
            deeper = true;
        }
        node = next.node;
    }
}

template <Traversal traversal, bool any> HD bool walk(const Input &in, Ray &ray) {
    COUNT_RAY();
    if constexpr (traversal == CUBQL2) return walk_cubql2<any>(in, ray);
    else if constexpr (traversal == CUBQL2_LEAN || traversal == CUBQL2_EARLY) return walk_cubql2_lean<any, traversal == CUBQL2_EARLY>(in, ray);
    else if constexpr (traversal == CUBQL4) return walk_cubql4<any>(in, ray);
    else if constexpr (traversal == CUBQL4_LEAN || traversal == CUBQL4_EARLY) return walk_cubql4_lean<any, traversal == CUBQL4_EARLY>(in, ray);
    else return walk_wide4<any>(in, ray);
}

// ---- Dice

HD float part(const uint16_t *noise, int i) { return (float)(2 * (uint32_t)noise[i] + 1) * (0.5f / 65536.0f); }
HD uint32_t row(uint32_t slope, uint32_t start, uint32_t i) { return (slope * i + start) % 17 * 17 + slope; }

// A pixel's dice for one throw.
struct Throw {
    const F4 *turns;
    uint32_t slope, start;

    HD Throw(const F4 *turns, uint32_t face) : turns(turns), slope(face / 17), start(face % 17) {}
    HD float roll(uint32_t i, float shift) const {
        float sum = load(&turns[row(slope, start, i)]).x + shift;
        return 1.0f < sum ? sum - 1.0f : sum;
    }
    HD V3 sphere(uint32_t i, V3 shift) const { // shift is that of the depth, and the cosine and sine of the angle's
        F4 angle = load(&turns[row(slope, start, i + 1)]);
        float d = 2.0f * roll(i, shift.x), radius = ROUGH(sqrtf(d * (2.0f - d)));
        return V3{radius * (angle.y * shift.y - angle.z * shift.z), radius * (angle.z * shift.y + angle.y * shift.z), 1.0f - d};
    }
};

HD V3 sphere_shift(const uint16_t *noise, int i) {
    float sin, cos;
    turn(part(noise, i + 1), &sin, &cos);
    return V3{part(noise, i), cos, sin};
}

// ---- A pixel

// Where the ray lands, and the normal there.
HD V3 land(const F4 &low_round, const F4 &high_gloss, const Ray &ray, V3 &normal) {
    V3 low = V3{low_round.x, low_round.y, low_round.z}, high = V3{high_gloss.x, high_gloss.y, high_gloss.z};
    if (low_round.w != 0.0f) {
        V3 center = (low + high) * 0.5f;
        normal = Ray::unit(ray.toward * ray.t - (center - ray.from));
        return center + normal * ((high.x - low.x) * 0.5f + HALFWAY);
    }
    V3 at = ray.from + ray.toward * ray.t;
    float hx = ray.toward.x > 0.0f ? low.x - at.x : at.x - high.x;
    float hy = ray.toward.y > 0.0f ? low.y - at.y : at.y - high.y;
    float hz = ray.toward.z > 0.0f ? low.z - at.z : at.z - high.z;
    float height = greater(hx, greater(hy, hz));
    normal = all(0.0f);
    if (greater(hy, hz) < hx) normal.x = ray.toward.x > 0.0f ? -1.0f : 1.0f;
    else if (hz < hy) normal.y = ray.toward.y > 0.0f ? -1.0f : 1.0f;
    else normal.z = ray.toward.z > 0.0f ? -1.0f : 1.0f;
    return at + normal * (HALFWAY - height);
}

HD uint8_t develop(float total) { return (uint8_t)(255.0f * ROUGH(total / (total + 289.0f / 32.0f)) + 0.5f); }

// Thread `at` of a launch takes this pixel. A picture whose width isn't a multiple of 8, and the rows left over, go by rows.
HD uint32_t tile(uint32_t at, uint32_t width, uint32_t height) {
    uint32_t band = at / (4 * width), within = at % (4 * width);
    if (width % 8 != 0 || 4 * band + 4 > height) return at;
    uint32_t column = within / 32, lane = within % 32;
    return (4 * band + lane / 8) * width + 8 * column + lane % 8;
}

struct Path {
    V3 light, weight;
    Ray ray, sun;
};

template <Traversal traversal> HD Rgb pixel(const Input &in, uint32_t at) {
    const uint16_t *noise = in.noise[at % in.noise_length];
    float x = (float)(at % in.width), y = (float)(at / in.width);
    float across = part(noise, 0), along = part(noise, 1);
    V3 on_sun = sphere_shift(noise, 2);
    V3 scatter[3] = {sphere_shift(noise, 4), sphere_shift(noise, 7), sphere_shift(noise, 10)};
    float gloss[4] = {part(noise, 6), part(noise, 9), part(noise, 12), part(noise, 15)};
    V3 total = all(0.0f);

    auto begin = [&](uint32_t face, Path &it) {
        Throw dice(in.turns, face);
        it.light = all(0.0f);
        it.weight = all(1.0f);
        it.ray.aim(in.corner + in.right * (x + dice.roll(0, across)) + in.down * (y + dice.roll(1, along)));
        it.ray.start(in.eye);
        it.sun.aim(in.sun_center + dice.sphere(2, on_sun) * in.sun_radius);
    };
    // One bounce. It says whether the path goes on.
    auto step = [&](uint32_t face, int bounce, Path &it) {
        if (!walk<traversal, false>(in, it.ray)) {
            it.light = it.light + it.weight * in.sky;
            return false;
        }
        if (!(it.ray.t > 0.0f)) return false; // it started inside something
        const Paint *paint = &in.paints[it.ray.thing];
        F4 low_round = load(&paint->low_round), high_gloss = load(&paint->high_gloss), color = load(&paint->color), glow = load(&paint->glow);
        Throw dice(in.turns, face);
        V3 normal, point = land(low_round, high_gloss, it.ray, normal);
        it.light = it.light + it.weight * V3{glow.x, glow.y, glow.z};
        it.weight = it.weight * V3{color.x, color.y, color.z};
        bool matte = high_gloss.w < dice.roll(6 + 3 * bounce, gloss[bounce]);
        float cosine = dot(it.sun.toward, normal);
        if (matte && 0.0f < cosine) {
            it.sun.start(point);
            if (!walk<traversal, true>(in, it.sun)) it.light = it.light + it.weight * (in.sunlight * cosine);
        }
        if (bounce + 1 == BOUNCES) return false;
        it.ray.aim(matte ? normal + dice.sphere(4 + 3 * bounce, scatter[bounce]) : it.ray.toward - normal * (2.0f * dot(it.ray.toward, normal)));
        it.ray.start(point);
        return true;
    };

    Path path;
    for (uint32_t face = 0; face < THROWS; face++) {
        begin(face, path);
        for (int bounce = 0; step(face, bounce, path); bounce++) {}
        total = total + path.light;
    }
    return Rgb{develop(total.x), develop(total.y), develop(total.z)};
}

} // namespace best
