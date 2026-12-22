/*
 * A stand-in for NVIDIA's driver, to test launcher/gpu_run without a GPU. It runs no PTX: a launch
 * copies the file that FAKE_CUDA_RESULTS names into the output, once it has checked the launch. If that is a
 * folder, the file is ENTRY_COUNT in it. With no such file the launch fails, as after a trap.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef unsigned long long CUdeviceptr;

int cuInit(unsigned flags) { return flags; }
int cuDeviceGet(int *device, int ordinal) { return *device = ordinal; }
int cuDeviceGetName(char *name, int length, int device) {
    snprintf(name, length, "fake device %d", device);
    return 0;
}
int cuDeviceGetAttribute(int *value, int attribute, int device) {
    (void)device;
    *value = attribute == 75 ? 7 : attribute == 76 ? 5 : getenv("FAKE_CUDA_HMM") != NULL;
    return 0;
}
int cuCtxCreate_v2(void **context, unsigned flags, int device) { *context = NULL; return flags + device; }
static size_t stack;
int cuCtxSetLimit(int limit, size_t value) { stack = value; return limit; }
int cuCtxGetLimit(size_t *value, int limit) { *value = stack; return limit; }
static int failed; /* FAKE_CUDA_ERROR, or what a trap gives */
int cuCtxSynchronize(void) { return failed; }
int cuModuleLoadDataEx(void **module, const void *image, unsigned count, int *options, void **values) {
    (void)count, (void)options, (void)values;
    *module = (void *)image;
    return 0;
}
static char launched[128];
int cuModuleGetFunction(void **function, void *module, const char *name) {
    char entry[256];
    snprintf(launched, sizeof launched, "%s", name);
    snprintf(entry, sizeof entry, ".entry %s(", name);
    *function = module;
    return strstr(module, entry) ? 0 : 500;
}
int cuMemAllocManaged(CUdeviceptr *pointer, size_t size, unsigned flags) {
    (void)flags;
    *pointer = (CUdeviceptr)malloc(size);
    return 0;
}
int cuGetErrorString(int error, const char **text) {
    *text = "a fake error";
    return error * 0;
}
int cuLaunchKernel(void *function, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz,
                   unsigned shared, void *stream, void **params, void **extra) {
    (void)function, (void)shared, (void)stream, (void)extra;
    const char *context = *(const char **)params[0];
    char *out = *(char **)params[1];
    unsigned n = *(unsigned *)params[2];
    char path[1024];
    snprintf(path, sizeof path, "%s/%s_%u", getenv("FAKE_CUDA_RESULTS"), launched, n);
    FILE *file = fopen(path, "rb");
    if (!file) file = fopen(getenv("FAKE_CUDA_RESULTS"), "rb");
    if (!context || gx * bx < n || gy * gz * by * bz != 1) return 1;
    int c = file ? fgetc(file) : EOF; /* a folder opens, and gives nothing */
    const char *error = getenv("FAKE_CUDA_ERROR");
    failed = c != EOF ? 0 : error ? atoi(error) : 719;
    if (!file) return 0;
    for (; c != EOF; c = fgetc(file)) *out++ = (char)c;
    fclose(file);
    return 0;
}
