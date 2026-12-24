/*
 * A stand-in for NVIDIA's driver, to test launcher/pixel_launch.c without a GPU. It runs no PTX.
 *   FAKE_CUDA_FAIL     the name of a function that fails, with error 999 (cuCtxSynchronize: 719, as after a trap)
 *   FAKE_CUDA_MEMORY   a file for all that the launch can see: its parameters, and each block of managed memory
 *   FAKE_CUDA_RESULTS  the bytes that the kernel gives are in the file with this name, _ and the count
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define FAIL(name)                                                                          \
    do {                                                                                    \
        const char *fails = getenv("FAKE_CUDA_FAIL");                                       \
        if (fails && strcmp(fails, name) == 0) return strcmp(name, "cuCtxSynchronize") ? 999 : 719; \
    } while (0)

static struct { unsigned char *at; size_t size; } blocks[16];
static int block_count;
static size_t stack = 1024;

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
int cuCtxDestroy_v2(void *context) { FAIL("cuCtxDestroy"); return context != blocks; }
int cuCtxSetLimit(int limit, size_t value) { FAIL("cuCtxSetLimit"); stack = value; return limit; }
int cuCtxGetLimit(size_t *value, int limit) { FAIL("cuCtxGetLimit"); *value = stack; return limit; }
int cuCtxSynchronize(void) { FAIL("cuCtxSynchronize"); return 0; }
int cuModuleLoadDataEx(void **module, const void *image, unsigned count, int *options, void **values) {
    (void)count, (void)options, (void)values;
    FAIL("cuModuleLoadDataEx");
    *module = (void *)(size_t)image;
    return 0;
}
int cuModuleGetFunction(void **function, void *module, const char *name) {
    FAIL("cuModuleGetFunction");
    char entry[64];
    snprintf(entry, sizeof entry, ".entry %s(", name);
    *function = module;
    return strstr(module, entry) ? 0 : 500;
}
int cuMemAllocManaged(unsigned long long *pointer, size_t size, unsigned flags) {
    FAIL("cuMemAllocManaged");
    if (!size || flags != 1 || block_count == 16) return 1;
    blocks[block_count].at = malloc(size);
    blocks[block_count].size = size;
    memset(blocks[block_count].at, 0xa5, size); /* so that a byte which nobody wrote shows */
    *pointer = (size_t)blocks[block_count++].at;
    return 0;
}
int cuLaunchKernel(void *function, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz,
                   unsigned shared, void *stream, void **parameters, void **extra) {
    FAIL("cuLaunchKernel");
    unsigned long long scene = *(unsigned long long *)parameters[0], out = *(unsigned long long *)parameters[1];
    unsigned count = *(unsigned *)parameters[2];
    if (!function || shared || stream || extra || !gx || gy * gz * by * bz != 1 || (unsigned long long)gx * bx < count) return 1;
    const char *path = getenv("FAKE_CUDA_MEMORY");
    FILE *file = path ? fopen(path, "w") : NULL;
    if (file) {
        fprintf(file, "launch %llx %llx %u %u %u\n", scene, out, count, gx, bx);
        for (int i = 0; i < block_count; i++) {
            fprintf(file, "block %llx ", (unsigned long long)(size_t)blocks[i].at);
            for (size_t j = 0; j < blocks[i].size; j++) fprintf(file, "%02x", blocks[i].at[j]);
            fprintf(file, "\n");
        }
        fclose(file);
    }
    path = getenv("FAKE_CUDA_RESULTS");
    char results[1024];
    snprintf(results, sizeof results, "%s_%u", path ? path : "", count);
    file = path ? fopen(results, "rb") : NULL;
    if (file) {
        size_t got = fread((void *)(size_t)out, 1, 3ull * count, file);
        fclose(file);
        if (got != 3ull * count) return 1;
    }
    return 0;
}
