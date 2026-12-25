// Copyright 2026 the rattle-gpu contributors
// SPDX-License-Identifier: Apache-2.0
//
// The entries. build.py compiles this file once for each kernel, with its name in KERNEL. All take what rattle-ptx's take, so that bench.c launches
// them alike: the scene, the picture, and how many pixels it has. For one of cuda_best's designs build.py also sets TRAVERSAL, REGENERATE and TILED.
#include "best.h"
#include "same.h"

#define ENTRY(name, call)                                                                                                                            \
    extern "C" __global__ void name(const World *world, Rgb *out, uint32_t count) {                                                                  \
        uint32_t at = blockIdx.x * blockDim.x + threadIdx.x;                                                                                         \
        if (at < count) out[at] = call;                                                                                                              \
    }

#if defined(KERNEL_cuda_same)
ENTRY(cuda_same, same::pixel<true>(*world, at))
#elif defined(KERNEL_cuda_unchecked)
ENTRY(cuda_unchecked, same::pixel<false>(*world, at))
#elif defined(TRAVERSAL)
extern "C" __global__ void cuda_best(const best::Input *input, Rgb *out, uint32_t count) {
    uint32_t at = blockIdx.x * blockDim.x + threadIdx.x;
    if (at >= count) return;
    const best::Input in = *input;
    if (TILED) at = best::tile(at, in.width, in.height);
    out[at] = best::pixel<best::TRAVERSAL, REGENERATE>(in, at);
}
#endif
