/*
 * A stand-in for NVIDIA's driver, to test bench.c and run.py without a GPU. It runs no PTX. A launch copies FAKE_CUDA_RESULTS/ENTRY.COUNT into the
 * output and takes as long as the file FAKE_CUDA_RESULTS/ENTRY.seconds says, or no time. FAKE_CUDA_DRIFT makes one byte of every second launch wrong.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef unsigned long long CUdeviceptr;
typedef struct {
    char name[64];
} Kernel;
static double now, *marks[8];
static int mark_count, launches;

int cuInit(unsigned flags) { return flags; }
int cuDriverGetVersion(int *version) { return *version = 13000, 0; }
int cuDeviceGet(int *device, int ordinal) { return *device = ordinal; }
int cuDeviceGetName(char *name, int length, int device) { return snprintf(name, length, "fake device %d", device) * 0; }
int cuDeviceGetAttribute(int *value, int attribute, int device) { return *value = attribute, device; }
int cuCtxCreate_v2(void **context, unsigned flags, int device) { return *context = NULL, (int)flags + device; }
int cuCtxSetLimit(int limit, size_t value) { return value ? limit : 1; }
int cuCtxSynchronize(void) { return 0; }
int cuModuleLoadDataEx(void **module, const void *image, unsigned count, int *options, void **values) {
    (void)count, (void)options, (void)values;
    *module = (void *)image;
    return strstr(image, ".version") ? 0 : 218;
}
int cuModuleGetFunction(void **function, void *module, const char *name) {
    char entry[256];
    Kernel *kernel = malloc(sizeof *kernel);
    snprintf(kernel->name, sizeof kernel->name, "%s", name);
    snprintf(entry, sizeof entry, ".entry %s(", name);
    *function = kernel;
    return strstr(module, entry) ? 0 : 500;
}
int cuMemAlloc_v2(CUdeviceptr *pointer, size_t size) { return *pointer = (CUdeviceptr)malloc(size), 0; }
int cuMemcpyHtoD_v2(CUdeviceptr to, const void *from, size_t size) { return memcpy((void *)to, from, size), 0; }
int cuMemcpyDtoH_v2(void *to, CUdeviceptr from, size_t size) { return memcpy(to, (void *)from, size), 0; }
int cuMemsetD8_v2(CUdeviceptr to, unsigned char value, size_t size) { return memset((void *)to, value, size), 0; }
int cuEventCreate(void **event, unsigned flags) { return *event = marks[mark_count++] = malloc(sizeof(double)), (int)flags; }
int cuEventRecord(void *event, void *stream) { return *(double *)event = now, stream != NULL; }
int cuEventElapsedTime(float *ms, void *from, void *to) { return *ms = (float)((*(double *)to - *(double *)from) * 1e3), 0; }
int cuGetErrorString(int error, const char **text) { return *text = "a fake error", error * 0; }
int cuLaunchKernel(void *function, unsigned gx, unsigned gy, unsigned gz, unsigned bx, unsigned by, unsigned bz, unsigned shared, void *stream, void **params,
                   void **extra) {
    (void)shared, (void)stream, (void)extra;
    const char *name = ((Kernel *)function)->name;
    if (strcmp(name, "nothing") == 0) return 0;
    char path[1024];
    char *out = *(char **)params[1];
    unsigned count = *(unsigned *)params[2];
    double took = 0;
    if (gx * bx < count || gy * gz * by * bz != 1) return 1;
    snprintf(path, sizeof path, "%s/%s.seconds", getenv("FAKE_CUDA_RESULTS"), name);
    FILE *file = fopen(path, "r");
    if (file) {
        if (fscanf(file, "%lf", &took) != 1) return 2;
        fclose(file);
    }
    now += took * (1 + 0.01 * (launches % 3));
    snprintf(path, sizeof path, "%s/%s.%u", getenv("FAKE_CUDA_RESULTS"), name, count);
    if (!(file = fopen(path, "rb"))) return 719;
    size_t got = fread(out, 1, 3 * (size_t)count, file);
    fclose(file);
    if (getenv("FAKE_CUDA_DRIFT") && launches % 2) out[1] ^= 1;
    launches++;
    return got == 3 * (size_t)count ? 0 : 719;
}
