/*
 * gpu_run: runs a map kernel that rattle-ptx wrote, on an NVIDIA GPU, and checks it against the
 * CPU's answer.
 *
 *   gpu_run KERNEL.ptx ENTRY SCENE.dump [--managed] [--stack BYTES] [--block THREADS] [--out FILE.ppm] [--dry-run]
 *
 * SCENE.dump comes from tests/scene_dump (golden/stairs_64x48.dump, golden/stairs_320x240.dump): the bytes of a Scene and of the
 * buffers its Vecs own, at the addresses they had, and the pixels that the CPU renderer gave.
 * This program copies each region into fresh memory, rewrites the Scene's pointers to match, runs
 * the kernel once for each pixel, and compares every byte with the CPU's.
 *
 * Memory: with HMM (CU_DEVICE_ATTRIBUTE_PAGEABLE_MEMORY_ACCESS), the GPU reads plain malloc'd
 * memory, which is how a Rattle program would hand it its own &Scene. Without it, or with
 * --managed, everything goes in CUDA managed memory instead.
 *
 * Needs only a C compiler and NVIDIA's driver: libcuda is opened at run time, so no CUDA toolkit
 * is needed to build it.   cc -O2 -o gpu_run gpu_run.c -ldl
 */
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

/* The driver API, declared here so that no CUDA header is needed. Checked against cuda.h 12.9. */
typedef int CUresult;
typedef int CUdevice;
typedef struct CUctx_st *CUcontext;
typedef struct CUmod_st *CUmodule;
typedef struct CUfunc_st *CUfunction;
typedef struct CUstream_st *CUstream;
typedef unsigned long long CUdeviceptr;
#define CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR 75
#define CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR 76
#define CU_DEVICE_ATTRIBUTE_PAGEABLE_MEMORY_ACCESS 88
#define CU_LIMIT_STACK_SIZE 0x00
#define CU_MEM_ATTACH_GLOBAL 0x1
#define CU_JIT_INFO_LOG_BUFFER 3
#define CU_JIT_INFO_LOG_BUFFER_SIZE_BYTES 4
#define CU_JIT_ERROR_LOG_BUFFER 5
#define CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES 6

static CUresult (*cuInit)(unsigned int);
static CUresult (*cuDeviceGet)(CUdevice *, int);
static CUresult (*cuDeviceGetName)(char *, int, CUdevice);
static CUresult (*cuDeviceGetAttribute)(int *, int, CUdevice);
static CUresult (*cuCtxCreate)(CUcontext *, unsigned int, CUdevice);
static CUresult (*cuCtxSetLimit)(int, size_t);
static CUresult (*cuCtxGetLimit)(size_t *, int);
static CUresult (*cuCtxSynchronize)(void);
static CUresult (*cuModuleLoadDataEx)(CUmodule *, const void *, unsigned int, int *, void **);
static CUresult (*cuModuleGetFunction)(CUfunction *, CUmodule, const char *);
static CUresult (*cuMemAllocManaged)(CUdeviceptr *, size_t, unsigned int);
static CUresult (*cuLaunchKernel)(CUfunction, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned,
                                  unsigned, CUstream, void **, void **);
static CUresult (*cuGetErrorString)(CUresult, const char **);

static void *need(void *library, const char *name) {
    void *found = dlsym(library, name);
    if (!found) {
        fprintf(stderr, "gpu_run: libcuda has no %s\n", name);
        exit(2);
    }
    return found;
}

static void load_driver(void) {
    void *library = dlopen("libcuda.so.1", RTLD_NOW);
    if (!library) library = dlopen("libcuda.so", RTLD_NOW);
    if (!library) {
        fprintf(stderr, "gpu_run: can't open libcuda (is NVIDIA's driver installed?): %s\n", dlerror());
        exit(2);
    }
    *(void **)&cuInit = need(library, "cuInit");
    *(void **)&cuDeviceGet = need(library, "cuDeviceGet");
    *(void **)&cuDeviceGetName = need(library, "cuDeviceGetName");
    *(void **)&cuDeviceGetAttribute = need(library, "cuDeviceGetAttribute");
    *(void **)&cuCtxCreate = need(library, "cuCtxCreate_v2");
    *(void **)&cuCtxSetLimit = need(library, "cuCtxSetLimit");
    *(void **)&cuCtxGetLimit = need(library, "cuCtxGetLimit");
    *(void **)&cuCtxSynchronize = need(library, "cuCtxSynchronize");
    *(void **)&cuModuleLoadDataEx = need(library, "cuModuleLoadDataEx");
    *(void **)&cuModuleGetFunction = need(library, "cuModuleGetFunction");
    *(void **)&cuMemAllocManaged = need(library, "cuMemAllocManaged");
    *(void **)&cuLaunchKernel = need(library, "cuLaunchKernel");
    *(void **)&cuGetErrorString = need(library, "cuGetErrorString");
}

static void check(CUresult result, const char *what) {
    if (result == 0) return;
    const char *text = "unknown error";
    if (cuGetErrorString) cuGetErrorString(result, &text);
    fprintf(stderr, "gpu_run: %s failed: %s (%d)\n", what, text, result);
    exit(1);
}

/* ------------------------------------------------------------------ the dump */

typedef struct {
    char name[32];
    uint64_t address; /* where it was, in the process that wrote the dump */
    size_t length;
    unsigned char *bytes;
    unsigned char *copy; /* where it is now */
} Region;

static Region regions[8];
static int region_count;
static unsigned char *expected;
static size_t expected_length;
static unsigned width, height;

static int hex_value(int c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'f') return c - 'a' + 10;
    return -1;
}

static unsigned char *read_hex(FILE *file, size_t length) {
    unsigned char *out = malloc(length ? length : 1);
    for (size_t i = 0; i < length; i++) {
        int high = hex_value(fgetc(file)), low = hex_value(fgetc(file));
        if (high < 0 || low < 0) {
            fprintf(stderr, "gpu_run: the dump is damaged\n");
            exit(2);
        }
        out[i] = (unsigned char)(high * 16 + low);
    }
    fgetc(file); /* the newline */
    return out;
}

static void read_dump(const char *path) {
    FILE *file = fopen(path, "r");
    if (!file) {
        fprintf(stderr, "gpu_run: can't open %s\n", path);
        exit(2);
    }
    char word[32];
    while (fscanf(file, "%31s", word) == 1) {
        if (strcmp(word, "size") == 0) {
            if (fscanf(file, "%u %u", &width, &height) != 2) exit(2);
            fgetc(file);
        } else if (strcmp(word, "pixels") == 0) {
            fgetc(file);
            long start = ftell(file);
            size_t count = 0;
            while (hex_value(fgetc(file)) >= 0) count++;
            fseek(file, start, SEEK_SET);
            expected_length = count / 2;
            expected = read_hex(file, expected_length);
        } else {
            if (region_count == 8) exit(2);
            Region *r = &regions[region_count++];
            snprintf(r->name, sizeof r->name, "%s", word);
            unsigned long long address;
            size_t length;
            if (fscanf(file, "%llx %zu", &address, &length) != 2) exit(2);
            fgetc(file);
            r->address = address;
            r->length = length;
            r->bytes = read_hex(file, length);
        }
    }
    fclose(file);
    if (!expected || !width || !height || expected_length != (size_t)width * height * 3) {
        fprintf(stderr, "gpu_run: the dump has no size or pixels\n");
        exit(2);
    }
}

static void *allocate(size_t size, int managed) {
    if (!managed) return calloc(1, size ? size : 1);
    CUdeviceptr pointer;
    check(cuMemAllocManaged(&pointer, size ? size : 1, CU_MEM_ATTACH_GLOBAL), "cuMemAllocManaged");
    memset((void *)(uintptr_t)pointer, 0, size);
    return (void *)(uintptr_t)pointer;
}

/* Copies each region, then rewrites any aligned word of the scene that pointed into a region. */
static unsigned char *place_regions(int managed) {
    Region *scene = NULL;
    for (int i = 0; i < region_count; i++) {
        regions[i].copy = allocate(regions[i].length, managed);
        memcpy(regions[i].copy, regions[i].bytes, regions[i].length);
        if (strcmp(regions[i].name, "scene") == 0) scene = &regions[i];
    }
    if (!scene) {
        fprintf(stderr, "gpu_run: the dump has no scene\n");
        exit(2);
    }
    int moved = 0;
    for (size_t at = 0; at + 8 <= scene->length; at += 8) {
        uint64_t word;
        memcpy(&word, scene->copy + at, 8);
        for (int i = 0; i < region_count; i++) {
            Region *r = &regions[i];
            if (word >= r->address && word < r->address + (r->length ? r->length : 1)) {
                uint64_t now = (uint64_t)(uintptr_t)r->copy + (word - r->address);
                memcpy(scene->copy + at, &now, 8);
                moved++;
            }
        }
    }
    printf("regions: %d, pointers in the scene rewritten: %d\n", region_count, moved);
    return scene->copy;
}

static double seconds(void) {
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

static char *read_file(const char *path) {
    FILE *file = fopen(path, "rb");
    if (!file) {
        fprintf(stderr, "gpu_run: can't open %s\n", path);
        exit(2);
    }
    fseek(file, 0, SEEK_END);
    long size = ftell(file);
    fseek(file, 0, SEEK_SET);
    char *text = malloc(size + 1);
    if (fread(text, 1, size, file) != (size_t)size) exit(2);
    text[size] = 0;
    fclose(file);
    return text;
}

int main(int argc, char **argv) {
    if (argc < 4) {
        fprintf(stderr, "usage: gpu_run KERNEL.ptx ENTRY SCENE.dump [--managed] [--stack BYTES] [--block THREADS] [--out FILE.ppm] [--dry-run]\n");
        return 2;
    }
    const char *ptx_path = argv[1], *entry = argv[2], *dump_path = argv[3], *out_path = NULL;
    int force_managed = 0, dry_run = 0;
    size_t stack = 16384;
    unsigned block = 128;
    for (int i = 4; i < argc; i++) {
        if (strcmp(argv[i], "--managed") == 0) force_managed = 1;
        else if (strcmp(argv[i], "--dry-run") == 0) dry_run = 1;
        else if (strcmp(argv[i], "--stack") == 0 && i + 1 < argc) stack = strtoul(argv[++i], NULL, 10);
        else if (strcmp(argv[i], "--block") == 0 && i + 1 < argc) block = strtoul(argv[++i], NULL, 10);
        else if (strcmp(argv[i], "--out") == 0 && i + 1 < argc) out_path = argv[++i];
        else {
            fprintf(stderr, "gpu_run: unknown option %s\n", argv[i]);
            return 2;
        }
    }
    read_dump(dump_path);
    unsigned n = width * height;
    printf("scene: %ux%u, %u pixels\n", width, height, n);
    if (dry_run) {
        unsigned char *scene = place_regions(0);
        printf("dry run: the scene is at %p; no GPU was used\n", (void *)scene);
        return 0;
    }

    load_driver();
    check(cuInit(0), "cuInit");
    CUdevice device;
    check(cuDeviceGet(&device, 0), "cuDeviceGet");
    char name[256];
    check(cuDeviceGetName(name, sizeof name, device), "cuDeviceGetName");
    int major, minor, pageable;
    check(cuDeviceGetAttribute(&major, CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MAJOR, device), "attribute");
    check(cuDeviceGetAttribute(&minor, CU_DEVICE_ATTRIBUTE_COMPUTE_CAPABILITY_MINOR, device), "attribute");
    check(cuDeviceGetAttribute(&pageable, CU_DEVICE_ATTRIBUTE_PAGEABLE_MEMORY_ACCESS, device), "attribute");
    printf("device: %s, compute capability %d.%d, HMM (pageable memory access): %s\n", name, major, minor,
           pageable ? "yes" : "no");
    CUcontext context;
    check(cuCtxCreate(&context, 0, device), "cuCtxCreate");

    int managed = force_managed || !pageable;
    printf("memory: %s\n", managed ? "CUDA managed memory" : "plain host memory, through HMM");
    unsigned char *scene = place_regions(managed);
    unsigned char *out = allocate((size_t)n * 3, managed);

    char info_log[8192] = "", error_log[8192] = "";
    int options[] = {CU_JIT_INFO_LOG_BUFFER, CU_JIT_INFO_LOG_BUFFER_SIZE_BYTES, CU_JIT_ERROR_LOG_BUFFER,
                     CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES};
    void *values[] = {info_log, (void *)(uintptr_t)sizeof info_log, error_log, (void *)(uintptr_t)sizeof error_log};
    CUmodule module;
    char *ptx = read_file(ptx_path);
    double t0 = seconds();
    CUresult loaded = cuModuleLoadDataEx(&module, ptx, 4, options, values);
    if (info_log[0]) printf("JIT: %s\n", info_log);
    if (loaded != 0) {
        fprintf(stderr, "JIT error log: %s\n", error_log);
        check(loaded, "cuModuleLoadDataEx");
    }
    printf("PTX loaded and compiled by the driver in %.2f s\n", seconds() - t0);
    CUfunction function;
    check(cuModuleGetFunction(&function, module, entry), "cuModuleGetFunction");

    check(cuCtxSetLimit(CU_LIMIT_STACK_SIZE, stack), "cuCtxSetLimit(stack)");
    size_t got_stack;
    check(cuCtxGetLimit(&got_stack, CU_LIMIT_STACK_SIZE), "cuCtxGetLimit");
    printf("stack per thread: %zu bytes\n", got_stack);

    uint64_t context_pointer = (uint64_t)(uintptr_t)scene, out_pointer = (uint64_t)(uintptr_t)out;
    void *params[] = {&context_pointer, &out_pointer, &n};
    unsigned grid = (n + block - 1) / block;
    for (int run = 1; run <= 2; run++) {
        memset(out, 0, (size_t)n * 3);
        double t = seconds();
        check(cuLaunchKernel(function, grid, 1, 1, block, 1, 1, 0, NULL, params, NULL), "cuLaunchKernel");
        check(cuCtxSynchronize(), "the kernel (cuCtxSynchronize)");
        printf("run %d: %u blocks of %u threads, %.3f s\n", run, grid, block, seconds() - t);
    }

    size_t wrong = 0;
    for (size_t i = 0; i < (size_t)n * 3; i++) {
        if (out[i] != expected[i]) {
            if (wrong < 10)
                printf("  pixel %zu channel %zu: GPU %u, CPU %u\n", i / 3, i % 3, out[i], expected[i]);
            wrong++;
        }
    }
    if (out_path) {
        FILE *file = fopen(out_path, "wb");
        fprintf(file, "P6 %u %u 255\n", width, height);
        fwrite(out, 1, (size_t)n * 3, file);
        fclose(file);
        printf("wrote %s\n", out_path);
    }
    if (wrong == 0) {
        printf("PASS: all %zu bytes equal the CPU's\n", (size_t)n * 3);
        return 0;
    }
    printf("FAIL: %zu of %zu bytes differ from the CPU's\n", wrong, (size_t)n * 3);
    return 1;
}
