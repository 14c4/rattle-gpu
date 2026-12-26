// Copyright 2009-2021 Intel Corporation
// Copyright 2026 Anthropic PBC
// Copyright 2026 the rattle-gpu contributors
// SPDX-License-Identifier: Apache-2.0
//
// What the kernels read, byte for byte as Rattle lays out kernels/bvh_pixel's `World` (check_cpu.py compares pictures, which fail if an offset
// is wrong), and the arithmetic on vectors. Compiles for a GPU with nvcc, and for a CPU with any C++17 compiler.
#pragma once
#include <math.h>
#include <stddef.h>
#include <stdint.h>

#ifdef __CUDACC__
#define HD __host__ __device__ __forceinline__
#else
#define HD inline
#endif

// host.cpp counts the rays here. In a kernel on a GPU it's nothing.
#ifndef COUNT_RAY
#define COUNT_RAY()
#endif

struct V3 {
    float x, y, z;
};

HD V3 v3(float x, float y, float z) { return V3{x, y, z}; }
HD V3 all(float k) { return V3{k, k, k}; }
HD V3 operator+(V3 a, V3 b) { return V3{a.x + b.x, a.y + b.y, a.z + b.z}; }
HD V3 operator-(V3 a, V3 b) { return V3{a.x - b.x, a.y - b.y, a.z - b.z}; }
HD V3 operator*(V3 a, V3 b) { return V3{a.x * b.x, a.y * b.y, a.z * b.z}; }
HD V3 operator*(V3 a, float k) { return V3{a.x * k, a.y * k, a.z * k}; }
// Upstream's `dot`, with its two fused operations.
HD float dot(V3 a, V3 b) { return fmaf(a.z, b.z, fmaf(a.y, b.y, a.x * b.x)); }

struct Point {
    int16_t x, y, z;
};
struct Rgb {
    uint8_t red, green, blue;
};
template <class T> struct Vec { // Rattle's Vec
    const T *data;
    uint64_t capacity, length;
};
struct Box {
    V3 low, high;
};
struct Solid {
    uint8_t has_points, is_ball;
    Box bounds;
};
struct Surface {
    Box bounds;
    float round, gloss;
    V3 color, glow;
};
struct Branch {
    Box bounds;
    uint32_t link; // 4 times an index, plus a kind
};
struct Node {
    Branch branches[4];
};
struct Turns {
    float part, cos, sin;
};
enum Kind : uint32_t { NODE = 0, BLOCK = 1, BALL = 2, NOTHING = 3 };

// A scene, and what World::new makes of it.
struct World {
    Vec<uint8_t> things; // no kernel reads them
    Point sun_center;
    int16_t sun_radius;
    Rgb sun_color;
    uint8_t pad0;
    Rgb sky;
    uint8_t pad1;
    Point eye, corner, right, down;
    uint16_t width, height;
    uint32_t pad2;
    Vec<uint16_t[16]> noise;
    Vec<Solid> solids;
    Vec<Surface> surfaces;
    Surface none;
    Vec<Node> nodes;
    Turns turns[289];
    uint32_t pad3;
};
static_assert(sizeof(Solid) == 28 && sizeof(Surface) == 56 && sizeof(Node) == 112 && sizeof(Turns) == 12, "a layout differs from Rattle's");
static_assert(offsetof(World, sky) == 36 && offsetof(World, eye) == 40 && offsetof(World, width) == 64 && offsetof(World, noise) == 72 &&
                  offsetof(World, solids) == 96 && offsetof(World, surfaces) == 120 && offsetof(World, none) == 144 && offsetof(World, nodes) == 200 &&
                  offsetof(World, turns) == 224 && sizeof(World) == 3696,
              "a layout differs from Rattle's");

constexpr uint32_t THROWS = 289;
constexpr int BOUNCES = 4;
constexpr float EPSILON = 3e-5f;      // the slack of the proved kernel's contract
constexpr float HALFWAY = EPSILON / 2.0f;
constexpr float FAR_AWAY = 16.0f;     // no two places in a scene are this far apart
constexpr float NUDGE = 2.0f * 1.1920929e-7f;
constexpr float LIMIT = -1.1920929e-7f;
constexpr float WIDER = EPSILON / 6.0f;
constexpr float GRAZE = 0.3f * EPSILON * EPSILON;
constexpr float TAU = 6.28318530717958647692f;

HD float fixed_(int16_t n) { return (float)n / 32768.0f; }
HD V3 point(Point p) { return V3{fixed_(p.x), fixed_(p.y), fixed_(p.z)}; }
HD V3 color(Rgb c) { return V3{(float)c.red / 255.0f, (float)c.green / 255.0f, (float)c.blue / 255.0f}; }
