/*
 * A stand-in for NVIDIA's driver, to test launcher/sum_launch.c without a GPU. It runs no PTX: it computes what the two kernels' contracts say, from the memory that a launch finds.
 *   FAKE_CUDA_FAIL    the name of a function that fails, with error 999
 *   FAKE_CUDA_FAIL_AT which call of it fails, from 1 (default: the first)
 *   FAKE_CUDA_MEMORY  a file for what each launch finds and leaves, for a few bytes only
 *   FAKE_CUDA_LOW     memory at an address that isn't a multiple of 8
 *   FAKE_CUDA_PLACE   memory at this address, where there is none: the launcher mustn't use it
 *   FAKE_CUDA_STACK   the largest stack that a thread can have, in bytes, whatever the launcher asks for
 *
 * It ends the program with 70 if the launcher breaks what launch/sums/Promises.antt says of it, and says how: a launch begins before the last one has ended, or somebody has written to the
 * program's memory between two launches or after the last one. A launch does its work only when the launcher waits for it, so one that isn't waited for leaves what was there.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int calls(const char *name) {
    static struct { const char *name; int count; } seen[16];
    for (int i = 0; i < 16; i++) {
        if (!seen[i].name) seen[i].name = name;
        if (!strcmp(seen[i].name, name)) return ++seen[i].count;
    }
    return 0;
}
#define FAIL(name)                                                                          \
    do {                                                                                    \
        const char *fails = getenv("FAKE_CUDA_FAIL"), *at = getenv("FAKE_CUDA_FAIL_AT");     \
        if (calls(name) == (at ? atoi(at) : 1) && fails && !strcmp(fails, name)) return 999; \
    } while (0)

static _Noreturn void broken(const char *how) {
    fprintf(stderr, "fake driver: %s\n", how);
    exit(70);
}

static struct { unsigned char *at, *kept; size_t size; } blocks[16];
static int block_count, launched, ended;
static size_t stack = 1024;
static const char *entries[2] = {"sum_bytes", "sum_words"};
static struct { int entry; uint64_t context, out; unsigned count, gx, bx; } waiting;

static void remember(void) {
    for (int i = 0; i < block_count; i++) {
        if (!blocks[i].kept) blocks[i].kept = malloc(blocks[i].size);
        memcpy(blocks[i].kept, blocks[i].at, blocks[i].size);
    }
}
static void compare(const char *how) {
    for (int i = 0; i < block_count; i++)
        if (!blocks[i].kept || memcmp(blocks[i].kept, blocks[i].at, blocks[i].size)) broken(how);
}
static void write_memory(const char *when) {
    const char *path = getenv("FAKE_CUDA_MEMORY");
    FILE *file = path ? fopen(path, "a") : NULL;
    if (!file) return;
    fprintf(file, "%s %s %llx %llx %u %u %u\n", when, entries[waiting.entry], (unsigned long long)waiting.context, (unsigned long long)waiting.out, waiting.count, waiting.gx, waiting.bx);
    for (int i = 0; i < block_count; i++) {
        fprintf(file, "block %llx ", (unsigned long long)(size_t)blocks[i].at);
        for (size_t j = 0; j < blocks[i].size; j++) fprintf(file, "%02x", blocks[i].at[j]);
        fprintf(file, "\n");
    }
    fclose(file);
}

int cuInit(unsigned flags) { FAIL("cuInit"); return (int)flags; }
int cuDeviceGet(int *device, int ordinal) { FAIL("cuDeviceGet"); return *device = ordinal; }
int cuDeviceGetName(char *name, int length, int device) {
    FAIL("cuDeviceGetName");
    snprintf(name, (size_t)length, "a fake device %d", device);
    return 0;
}
int cuCtxCreate_v2(void **context, unsigned flags, int device) {
    FAIL("cuCtxCreate");
    *context = blocks;
    return (int)flags + device;
}
int cuCtxDestroy_v2(void *context) {
    if (waiting.count) broken("the memory is given back while a launch runs");
    if (ended) compare("somebody has written to the program's memory after the last launch");
    for (int i = 0; i < block_count; i++) { free(blocks[i].at); free(blocks[i].kept); }
    memset(blocks, 0, sizeof blocks);
    block_count = launched = ended = 0;
    FAIL("cuCtxDestroy");
    return context != blocks;
}
int cuCtxSetLimit(int limit, size_t value) { FAIL("cuCtxSetLimit"); stack = value; return limit; }
int cuCtxGetLimit(size_t *value, int limit) {
    FAIL("cuCtxGetLimit");
    const char *most = getenv("FAKE_CUDA_STACK");
    *value = most && strtoull(most, NULL, 0) < stack ? strtoull(most, NULL, 0) : stack;
    return limit;
}
int cuModuleLoadDataEx(void **module, const void *image, unsigned count, int *options, void **values) {
    (void)count, (void)options, (void)values;
    FAIL("cuModuleLoadDataEx");
    *module = (void *)(size_t)image;
    return 0;
}
int cuModuleGetFunction(void **function, void *module, const char *name) {
    FAIL("cuModuleGetFunction");
    for (int i = 0; i < 2; i++) {
        char entry[64];
        snprintf(entry, sizeof entry, ".entry %s(", entries[i]);
        if (!strcmp(name, entries[i]) && strstr(module, entry)) { *function = &entries[i]; return 0; }
    }
    return 500;
}
int cuMemAllocManaged(unsigned long long *pointer, size_t size, unsigned flags) {
    FAIL("cuMemAllocManaged");
    if (launched) broken("memory is asked for after the first launch");
    if (!size || flags != 1 || block_count == 16) return 1;
    unsigned char *at = malloc(size);
    if (!at) return 2;
    memset(at, 0xa5, size); /* so that a byte which nobody wrote shows */
    blocks[block_count].at = at;
    blocks[block_count++].size = size;
    const char *place = getenv("FAKE_CUDA_PLACE");
    *pointer = place ? strtoull(place, NULL, 0) : (size_t)at + (getenv("FAKE_CUDA_LOW") ? 4 : 0);
    return 0;
}
int cuLaunchKernel(void *function, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz,
                   unsigned shared, void *stream, void **parameters, void **extra) {
    FAIL("cuLaunchKernel");
    if (waiting.count) broken("a launch begins before the one before it has ended");
    if (launched) compare("somebody has written to the program's memory between two launches");
    waiting.entry = (int)((const char **)function - entries);
    waiting.context = *(uint64_t *)parameters[0];
    waiting.out = *(uint64_t *)parameters[1];
    waiting.count = *(unsigned *)parameters[2];
    waiting.gx = gx, waiting.bx = bx;
    if (shared || stream || extra || !gx || gy * gz * by * bz != 1 || !waiting.count || (uint64_t)gx * bx < waiting.count || (uint64_t)gx * bx >> 32) {
        waiting.count = 0; /* refused, so nothing runs */
        return 1;
    }
    launched++;
    write_memory("before");
    return 0;
}
static int fails(void) { FAIL("cuCtxSynchronize"); return 0; }
int cuCtxSynchronize(void) {
    int error = fails();
    if (error) waiting.count = 0; /* as after a trap: the launch is over, and has left nothing */
    if (!waiting.count) return error;
    uint64_t *out = (uint64_t *)(size_t)waiting.out, from = ((uint64_t *)(size_t)waiting.context)[0], length = ((uint64_t *)(size_t)waiting.context)[1];
    for (uint64_t i = 0; i < waiting.count; i++) {
        uint64_t sum = 0;
        for (uint64_t at = i * 256; at < i * 256 + 256 && at < length; at++)
            sum += waiting.entry ? ((uint64_t *)(size_t)from)[at] : ((unsigned char *)(size_t)from)[at];
        out[i] = sum;
    }
    ended++;
    write_memory("after");
    waiting.count = 0;
    remember();
    return 0;
}
