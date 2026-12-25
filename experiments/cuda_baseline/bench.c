/*
 * bench: times one kernel on one scene, on an NVIDIA GPU. run.py starts it, a new process each time, and does the statistics.
 *
 *   bench KERNEL.ptx ENTRY SCENE.dump --out PICTURE.rgb [--launches COUNT] [--warm COUNT] [--block THREADS] [--stack BYTES] [--ends COUNT]
 *   bench --probe FILE.ptx...        what the device and the driver are, and which of the files the driver compiles
 *
 * Unlike launcher/gpu_run.c, which tests kernels, it puts everything in the GPU's own memory and copies it there and back itself, so that no page
 * moves while a kernel runs. KERNEL.ptx may be a .cubin too. The driver compiles the PTX, with its cache off.
 *
 * It prints one line of JSON. Every time is in seconds, and each is one of these:
 *   gpu        between two events of the driver, before and after the kernel. This is the kernel's time
 *   host       from the launch until the CPU knows that it has ended
 *   upload, download    of the scene, and of the picture, each until it's done
 *   compile    the driver's, from PTX to a module
 *   cold       from PTX and a scene in the CPU's memory to a picture there, for the first launch: compile, upload, kernel, download
 *   warm       the same without compiling, once everything has run
 *   empty_gpu, empty_host   as gpu and host, for a kernel that does nothing
 * `same_output` says whether every launch, timed or not, gave the bytes that --out has.
 *
 * Needs only a C compiler and NVIDIA's driver.   cc -O2 -o bench bench.c -ldl
 */
#define _GNU_SOURCE
#include "dump.h"
#include <dlfcn.h>
#include <time.h>

/* The driver API, declared here so that no CUDA header is needed. Checked against cuda.h 13.0. */
typedef int CUresult;
typedef int CUdevice;
typedef void *CUcontext, *CUmodule, *CUfunction, *CUstream, *CUevent;
typedef unsigned long long CUdeviceptr;

#define DRIVER(X)                                                                                                                                    \
    X(cuInit, "cuInit", (unsigned))                                                                                                                  \
    X(cuDriverGetVersion, "cuDriverGetVersion", (int *))                                                                                             \
    X(cuDeviceGet, "cuDeviceGet", (CUdevice *, int))                                                                                                 \
    X(cuDeviceGetName, "cuDeviceGetName", (char *, int, CUdevice))                                                                                   \
    X(cuDeviceGetAttribute, "cuDeviceGetAttribute", (int *, int, CUdevice))                                                                          \
    X(cuCtxCreate, "cuCtxCreate_v2", (CUcontext *, unsigned, CUdevice))                                                                              \
    X(cuCtxSetLimit, "cuCtxSetLimit", (int, size_t))                                                                                                 \
    X(cuCtxSynchronize, "cuCtxSynchronize", (void))                                                                                                  \
    X(cuModuleLoadDataEx, "cuModuleLoadDataEx", (CUmodule *, const void *, unsigned, int *, void **))                                                \
    X(cuModuleGetFunction, "cuModuleGetFunction", (CUfunction *, CUmodule, const char *))                                                            \
    X(cuMemAlloc, "cuMemAlloc_v2", (CUdeviceptr *, size_t))                                                                                          \
    X(cuMemcpyHtoD, "cuMemcpyHtoD_v2", (CUdeviceptr, const void *, size_t))                                                                          \
    X(cuMemcpyDtoH, "cuMemcpyDtoH_v2", (void *, CUdeviceptr, size_t))                                                                                \
    X(cuMemsetD8, "cuMemsetD8_v2", (CUdeviceptr, unsigned char, size_t))                                                                             \
    X(cuEventCreate, "cuEventCreate", (CUevent *, unsigned))                                                                                         \
    X(cuEventRecord, "cuEventRecord", (CUevent, CUstream))                                                                                           \
    X(cuEventElapsedTime, "cuEventElapsedTime", (float *, CUevent, CUevent))                                                                         \
    X(cuLaunchKernel, "cuLaunchKernel",                                                                                                              \
      (CUfunction, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, CUstream, void **, void **))                                \
    X(cuGetErrorString, "cuGetErrorString", (CUresult, const char **))
#define DECLARE(name, symbol, arguments) static CUresult(*name) arguments;
DRIVER(DECLARE)

static void check(CUresult result, const char *what) {
    if (!result) return;
    const char *text = "unknown error";
    if (cuGetErrorString) cuGetErrorString(result, &text);
    fprintf(stderr, "bench: %s failed: %s (%d)\n", what, text, result);
    exit(1);
}

static void load_driver(void) {
    void *library = dlopen("libcuda.so.1", RTLD_NOW);
    if (!library) {
        fprintf(stderr, "bench: can't open libcuda (is NVIDIA's driver installed?): %s\n", dlerror());
        exit(3);
    }
#define FIND(name, symbol, arguments)                                                                                                                \
    if (!(*(void **)&name = dlsym(library, symbol))) {                                                                                               \
        fprintf(stderr, "bench: libcuda has no %s\n", symbol);                                                                                       \
        exit(3);                                                                                                                                     \
    }
    DRIVER(FIND)
    void *newer = dlsym(library, "cuEventElapsedTime_v2");
    if (newer) *(void **)&cuEventElapsedTime = newer;
}

static double seconds(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

static char *read_file(const char *path) {
    FILE *file = fopen(path, "rb");
    if (!file) {
        perror(path);
        exit(2);
    }
    fseek(file, 0, SEEK_END);
    long size = ftell(file);
    rewind(file);
    char *text = (char *)calloc(size + 1, 1);
    if (fread(text, 1, size, file) != (size_t)size) exit(2);
    fclose(file);
    return text;
}

static CUresult load(CUmodule *module, const char *image, char *log, size_t length) {
    int options[] = {5, 6}; /* CU_JIT_ERROR_LOG_BUFFER, and its size */
    void *values[] = {log, (void *)(uintptr_t)length};
    log[0] = 0;
    return cuModuleLoadDataEx(module, image, 2, options, values);
}

static int attribute(CUdevice device, int which) {
    int value = -1;
    check(cuDeviceGetAttribute(&value, which, device), "cuDeviceGetAttribute");
    return value;
}

static CUevent before, after;

typedef struct {
    double gpu, host;
} Took;

static Took launch(CUfunction function, unsigned grid, unsigned block, void **params) {
    Took took;
    float ms = 0;
    check(cuCtxSynchronize(), "cuCtxSynchronize");
    double start = seconds();
    check(cuEventRecord(before, NULL), "cuEventRecord");
    check(cuLaunchKernel(function, grid, 1, 1, block, 1, 1, 0, NULL, params, NULL), "cuLaunchKernel");
    check(cuEventRecord(after, NULL), "cuEventRecord");
    check(cuCtxSynchronize(), "the kernel");
    took.host = seconds() - start;
    check(cuEventElapsedTime(&ms, before, after), "cuEventElapsedTime");
    took.gpu = ms / 1e3;
    return took;
}

static double upload(const Dump *dump) {
    double start = seconds();
    for (int i = 0; i < dump->region_count; i++) check(cuMemcpyHtoD(dump->regions[i].copy, dump->regions[i].bytes, dump->regions[i].length), "cuMemcpyHtoD");
    check(cuCtxSynchronize(), "the upload");
    return seconds() - start;
}

static double download(void *to, CUdeviceptr from, size_t length) {
    double start = seconds();
    check(cuMemcpyDtoH(to, from, length), "cuMemcpyDtoH");
    return seconds() - start;
}

static void print_list(const char *name, const double *values, int count) {
    printf(", \"%s\": [", name);
    for (int i = 0; i < count; i++) printf("%s%.9f", i ? ", " : "", values[i]);
    printf("]");
}

static const char NOTHING[] = ".version 8.5\n.target sm_75\n.address_size 64\n.visible .entry nothing(.param .b64 a, .param .b64 b, .param .b32 c)\n{\n    ret;\n}\n";
enum { MOST = 64 };

int main(int argc, char **argv) {
    int probe = argc > 1 && strcmp(argv[1], "--probe") == 0;
    if (argc < (probe ? 2 : 4)) {
        fprintf(stderr, "usage: bench KERNEL.ptx ENTRY SCENE.dump --out PICTURE.rgb [--launches COUNT] [--warm COUNT] [--block THREADS] [--stack BYTES] [--ends COUNT]\n"
                        "       bench --probe FILE.ptx...\n");
        return 2;
    }
    const char *out_path = NULL;
    int launches = 4, warm = 1, ends = 3; /* ends says how often to measure `warm` */
    unsigned block = 128;
    size_t stack = 16384;
    for (int i = 4; !probe && i < argc; i += 2) {
        long value = i + 1 < argc ? atol(argv[i + 1]) : 0;
        if (i + 1 == argc) return fprintf(stderr, "bench: %s needs a value\n", argv[i]), 2;
        if (strcmp(argv[i], "--out") == 0) out_path = argv[i + 1];
        else if (strcmp(argv[i], "--launches") == 0 && value > 0 && value <= MOST) launches = value;
        else if (strcmp(argv[i], "--warm") == 0 && value > 0 && value <= MOST) warm = value;
        else if (strcmp(argv[i], "--ends") == 0 && value >= 0 && value <= MOST) ends = value;
        else if (strcmp(argv[i], "--block") == 0 && value > 0) block = value;
        else if (strcmp(argv[i], "--stack") == 0 && value > 0) stack = value;
        else return fprintf(stderr, "bench: what is %s %s?\n", argv[i], argv[i + 1]), 2;
    }
    if (!probe && !out_path) return fprintf(stderr, "bench: --out is needed\n"), 2;

    setenv("CUDA_CACHE_DISABLE", "1", 1);
    load_driver();
    check(cuInit(0), "cuInit");
    CUdevice device;
    CUcontext context;
    char name[256] = "", log[8192];
    int version = 0;
    check(cuDeviceGet(&device, 0), "cuDeviceGet");
    check(cuDeviceGetName(name, sizeof name, device), "cuDeviceGetName");
    check(cuDriverGetVersion(&version), "cuDriverGetVersion");
    check(cuCtxCreate(&context, 0, device), "cuCtxCreate");
    printf("{\"device\": \"%s\", \"cuda\": \"%d.%d\", \"capability\": \"%d.%d\", \"multiprocessors\": %d, \"clock_khz\": %d, \"time_limit\": %d", name, version / 1000,
           version % 1000 / 10, attribute(device, 75), attribute(device, 76), attribute(device, 16), attribute(device, 13), attribute(device, 17));
    if (probe) {
        printf(", \"loads\": {");
        for (int i = 2; i < argc; i++) {
            CUmodule module;
            CUresult result = load(&module, read_file(argv[i]), log, sizeof log);
            printf("%s\"%s\": %s", i > 2 ? ", " : "", argv[i], result ? "false" : "true");
            if (result) fprintf(stderr, "%s: error %d\n%s\n", argv[i], result, log);
        }
        printf("}}\n");
        return 0;
    }

    Dump dump = read_dump(argv[3]);
    char *image = read_file(argv[1]);
    unsigned count = dump.width * dump.height, grid = (count + block - 1) / block;
    size_t length = 3 * (size_t)count;
    unsigned char *picture = (unsigned char *)malloc(length), *first = (unsigned char *)malloc(length);
    CUmodule module, nothing_module;
    CUfunction function, nothing;
    check(load(&nothing_module, NOTHING, log, sizeof log), "loading an empty kernel");
    check(cuModuleGetFunction(&nothing, nothing_module, "nothing"), "cuModuleGetFunction");
    check(cuEventCreate(&before, 0), "cuEventCreate");
    check(cuEventCreate(&after, 0), "cuEventCreate");
    check(cuCtxSetLimit(0, stack), "cuCtxSetLimit(stack)");
    for (int i = 0; i < dump.region_count; i++) {
        CUdeviceptr copy;
        check(cuMemAlloc(&copy, dump.regions[i].length), "cuMemAlloc");
        dump.regions[i].copy = copy;
    }
    point_to_copies(&dump);
    CUdeviceptr out;
    check(cuMemAlloc(&out, length), "cuMemAlloc");
    void *params[] = {&dump.regions[0].copy, &out, &count};

    double gpu[MOST], host[MOST], down[MOST], warm_gpu[MOST], whole[MOST], empty_gpu[MOST], empty_host[MOST];
    int same = 1;
    check(cuMemsetD8(out, 0xa5, length), "cuMemsetD8");
    double start = seconds();
    CUresult loaded = load(&module, image, log, sizeof log);
    if (loaded) fprintf(stderr, "%s\n", log);
    check(loaded, "cuModuleLoadDataEx");
    double compile = seconds() - start;
    check(cuModuleGetFunction(&function, module, argv[2]), "cuModuleGetFunction");
    double uploaded = upload(&dump);
    warm_gpu[0] = launch(function, grid, block, params).gpu;
    download(first, out, length);
    double cold = seconds() - start;
    /* The cold launch was the first of those that only warm up. */
    for (int i = 1 - warm; i < launches; i++) {
        /* So that a pixel that nobody wrote can't pass for the last launch's. */
        check(cuMemsetD8(out, i & 1 ? 0xa5 : 0x5a, length), "cuMemsetD8");
        Took took = launch(function, grid, block, params);
        memset(picture, 0, length);
        double downloaded = download(picture, out, length);
        same &= memcmp(picture, first, length) == 0;
        if (i < 0) {
            warm_gpu[i + warm] = took.gpu;
            continue;
        }
        gpu[i] = took.gpu;
        host[i] = took.host;
        down[i] = downloaded;
    }
    for (int i = 0; i < ends; i++) {
        check(cuMemsetD8(out, 0xa5, length), "cuMemsetD8");
        check(cuCtxSynchronize(), "cuCtxSynchronize");
        start = seconds();
        upload(&dump);
        launch(function, grid, block, params);
        download(picture, out, length);
        whole[i] = seconds() - start;
        same &= memcmp(picture, first, length) == 0;
    }
    for (int i = 0; i < launches; i++) {
        Took took = launch(nothing, grid, block, params);
        empty_gpu[i] = took.gpu;
        empty_host[i] = took.host;
    }
    printf(", \"width\": %u, \"height\": %u, \"blocks\": %u, \"block\": %u, \"stack\": %zu, \"compile\": %.9f, \"upload\": %.9f, \"cold\": %.9f", dump.width, dump.height,
           grid, block, stack, compile, uploaded, cold);
    print_list("warm_up_gpu", warm_gpu, warm);
    print_list("gpu", gpu, launches);
    print_list("host", host, launches);
    print_list("download", down, launches);
    print_list("warm", whole, ends);
    print_list("empty_gpu", empty_gpu, launches);
    print_list("empty_host", empty_host, launches);
    printf(", \"same_output\": %s}\n", same ? "true" : "false");
    FILE *file = fopen(out_path, "wb");
    if (!file || fwrite(first, 1, length, file) != length || fclose(file)) return perror(out_path), 1;
    return 0;
}
