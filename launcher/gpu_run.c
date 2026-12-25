/*
 * gpu_run: runs a map kernel that rattle-ptx wrote, on an NVIDIA GPU, and checks it against the
 * CPU's answer.
 *
 *   gpu_run KERNEL.ptx ENTRY FILE.dump [--managed] [--stack BYTES] [--block THREADS] [--runs COUNT] [--no-optimizer] [--out FILE.ppm] [--dry-run]
 *
 * FILE.dump is one of two forms, which tools/ptxsim.py (class Dump) describes and reads too:
 *   - a scene, from tests/scene_dump (golden/stairs_64x48.dump, golden/stairs_320x240.dump): the
 *     bytes of a Scene and of the buffers its Vecs own, at the addresses they had, and the pixels
 *     that the CPU renderer gave
 *   - a kernel, from tests/kernels or kernels/filter (golden/kernels, golden/filter, golden/panics):
 *     the bytes of a context and of any buffer it points to, and the CPU's result for each index, or
 *     `panics` if the launch has to fail
 * This program copies each region into fresh memory, rewrites the pointers that the dump lists in the first, runs the
 * kernel once for each index, and compares every byte with the CPU's. Any NaN equals any other, since
 * MIR lets arithmetic give any NaN, and x86's differs from NVIDIA's.
 *
 * --runs says how many times to run the kernel, which is twice if nothing else is said. --no-optimizer has the driver compile the
 * PTX without optimizing it. If a wrong result is right then, the driver's optimizer is the first suspect.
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
#define CUDA_ERROR_LAUNCH_FAILED 719 /* what a trap gave on an RTX 4080 SUPER */
#define CU_LIMIT_STACK_SIZE 0x00
#define CU_MEM_ATTACH_GLOBAL 0x1
#define CU_JIT_INFO_LOG_BUFFER 3
#define CU_JIT_INFO_LOG_BUFFER_SIZE_BYTES 4
#define CU_JIT_ERROR_LOG_BUFFER 5
#define CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES 6
#define CU_JIT_OPTIMIZATION_LEVEL 7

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

#define MOST_REGIONS 16
static Region regions[MOST_REGIONS];
static int region_count;
static size_t pointers[MOST_REGIONS]; /* where in the first region they are */
static int pointer_count;
static unsigned char *expected;
static size_t expected_length;
static unsigned width, height; /* of a scene */
static unsigned count;
static char scalars[64][4] = {"u8", "u8", "u8"}; /* the scalars in one result, in order */
static int scalar_count = 3;
static size_t element = 3; /* the bytes in one result */
static int has_to_fail;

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

static size_t scalar_size(const char *scalar) {
    int bits = atoi(scalar + 1);
    if (!strchr("usf", scalar[0]) || (bits != 8 && bits != 16 && bits != 32 && bits != 64)) {
        fprintf(stderr, "gpu_run: the dump has an unknown scalar, %s\n", scalar);
        exit(2);
    }
    return bits / 8;
}

/* Reads a list such as "f64,s32*2". */
static void read_scalars(char *text) {
    scalar_count = 0;
    element = 0;
    for (char *part = strtok(text, ","); part; part = strtok(NULL, ",")) {
        char *star = strchr(part, '*');
        int times = star ? atoi(star + 1) : 1;
        if (star) *star = 0;
        for (int i = 0; i < times; i++) {
            if (scalar_count == 64 || strlen(part) > 3) {
                fprintf(stderr, "gpu_run: the dump's results have too many scalars\n");
                exit(2);
            }
            strcpy(scalars[scalar_count++], part);
            element += scalar_size(part);
        }
    }
}

static int is_nan(const char *scalar, const unsigned char *bytes) {
    if (strcmp(scalar, "f64") == 0) {
        double x;
        memcpy(&x, bytes, 8);
        return x != x;
    }
    if (strcmp(scalar, "f32") == 0) {
        float x;
        memcpy(&x, bytes, 4);
        return x != x;
    }
    return 0;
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
            count = width * height;
        } else if (strcmp(word, "kernel") == 0) {
            char list[256];
            if (fscanf(file, "%*s %u %255s", &count, list) != 2) exit(2);
            fgetc(file);
            read_scalars(list);
        } else if (strcmp(word, "pointers") == 0) {
            if (fscanf(file, "%d", &pointer_count) != 1 || pointer_count < 0 || pointer_count > MOST_REGIONS) exit(2);
            for (int i = 0; i < pointer_count; i++)
                if (fscanf(file, "%zu", &pointers[i]) != 1) exit(2);
            fgetc(file);
        } else if (strcmp(word, "panics") == 0) {
            has_to_fail = 1;
        } else if (strcmp(word, "pixels") == 0 || strcmp(word, "results") == 0) {
            fgetc(file);
            long start = ftell(file);
            size_t digits = 0;
            while (hex_value(fgetc(file)) >= 0) digits++;
            fseek(file, start, SEEK_SET);
            expected_length = digits / 2;
            expected = read_hex(file, expected_length);
        } else {
            if (region_count == MOST_REGIONS) exit(2);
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
    if (has_to_fail) {
        expected_length = count * element;
        expected = calloc(expected_length + 1, 1);
    }
    if (!expected || !count || !region_count || expected_length != count * element) {
        fprintf(stderr, "gpu_run: the dump has no context, count or results, or they don't fit\n");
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

/* Copies each region, and gives the address of the first, the context. The dump says where that one
 * points to the others: a number in it can equal a region's address, so it can't be told from a pointer. */
static unsigned char *place_regions(int managed) {
    Region *scene = &regions[0];
    for (int i = 0; i < region_count; i++) {
        regions[i].copy = allocate(regions[i].length, managed);
        memcpy(regions[i].copy, regions[i].bytes, regions[i].length);
    }
    if (region_count == 1) return scene->copy;
    for (int p = 0; p < pointer_count; p++) {
        uint64_t word = 0;
        int found = 0;
        if (pointers[p] + 8 <= scene->length) memcpy(&word, scene->copy + pointers[p], 8);
        for (int i = 1; i < region_count && !found; i++) {
            Region *r = &regions[i];
            if (word >= r->address && word < r->address + r->length) {
                uint64_t now = (uint64_t)(uintptr_t)r->copy + (word - r->address);
                memcpy(scene->copy + pointers[p], &now, 8);
                found = 1;
            }
        }
        if (!found) {
            fprintf(stderr, "gpu_run: the dump has a pointer that leads to no region\n");
            exit(2);
        }
    }
    if (!pointer_count) {
        fprintf(stderr, "gpu_run: the dump has regions that nothing points to\n");
        exit(2);
    }
    printf("regions: %d, pointers in the context rewritten: %d\n", region_count, pointer_count);
    return scene->copy;
}

/* Prints the first values that differ from the CPU's, and gives how many do. */
static size_t compare(const unsigned char *out) {
    size_t wrong = 0;
    size_t at = 0;
    for (size_t i = 0; i < count; i++) {
        for (int s = 0; s < scalar_count; s++) {
            size_t size = scalar_size(scalars[s]);
            if (memcmp(out + at, expected + at, size) != 0
                && !(is_nan(scalars[s], out + at) && is_nan(scalars[s], expected + at))) {
                if (wrong < 10) {
                    uint64_t got = 0, want = 0;
                    memcpy(&got, out + at, size);
                    memcpy(&want, expected + at, size);
                    printf("  index %zu, scalar %d (%s): GPU 0x%llx, CPU 0x%llx\n", i, s, scalars[s],
                           (unsigned long long)got, (unsigned long long)want);
                }
                wrong++;
            }
            at += size;
        }
    }
    return wrong;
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
        fprintf(stderr, "usage: gpu_run KERNEL.ptx ENTRY FILE.dump [--managed] [--stack BYTES] [--block THREADS] [--runs COUNT] [--no-optimizer] [--out FILE.ppm] [--dry-run]\n");
        return 2;
    }
    const char *ptx_path = argv[1], *entry = argv[2], *dump_path = argv[3], *out_path = NULL;
    int force_managed = 0, dry_run = 0, no_optimizer = 0, runs = 2;
    size_t stack = 16384;
    unsigned block = 128;
    for (int i = 4; i < argc; i++) {
        if (strcmp(argv[i], "--managed") == 0) force_managed = 1;
        else if (strcmp(argv[i], "--dry-run") == 0) dry_run = 1;
        else if (strcmp(argv[i], "--stack") == 0 && i + 1 < argc) stack = strtoul(argv[++i], NULL, 10);
        else if (strcmp(argv[i], "--block") == 0 && i + 1 < argc) block = strtoul(argv[++i], NULL, 10);
        else if (strcmp(argv[i], "--no-optimizer") == 0) no_optimizer = 1;
        else if (strcmp(argv[i], "--runs") == 0 && i + 1 < argc && atoi(argv[i + 1]) > 0) runs = atoi(argv[++i]);
        else if (strcmp(argv[i], "--out") == 0 && i + 1 < argc) out_path = argv[++i];
        else {
            fprintf(stderr, "gpu_run: unknown option %s\n", argv[i]);
            return 2;
        }
    }
    read_dump(dump_path);
    unsigned n = count;
    if (width) printf("image: %ux%u, %u pixels\n", width, height, n);
    else printf("kernel: %u results of %zu bytes\n", n, element);
    if (out_path && !width) {
        fprintf(stderr, "gpu_run: --out writes an image, and these results aren't one\n");
        return 2;
    }
    if (dry_run) {
        unsigned char *scene = place_regions(0);
        printf("dry run: the context is at %p; no GPU was used\n", (void *)scene);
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
    unsigned char *out = allocate(expected_length, managed);

    char info_log[8192] = "", error_log[8192] = "";
    int options[] = {CU_JIT_INFO_LOG_BUFFER, CU_JIT_INFO_LOG_BUFFER_SIZE_BYTES, CU_JIT_ERROR_LOG_BUFFER,
                     CU_JIT_ERROR_LOG_BUFFER_SIZE_BYTES, CU_JIT_OPTIMIZATION_LEVEL};
    void *values[] = {info_log, (void *)(uintptr_t)sizeof info_log, error_log, (void *)(uintptr_t)sizeof error_log,
                      (void *)(uintptr_t)0};
    CUmodule module;
    char *ptx = read_file(ptx_path);
    double t0 = seconds();
    CUresult loaded = cuModuleLoadDataEx(&module, ptx, no_optimizer ? 5 : 4, options, values);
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
    size_t wrong = 0;
    for (int run = 1; run <= runs && wrong == 0; run++) {
        /* So that a result nobody wrote can't pass for the CPU's zero, nor for the last run's. */
        memset(out, run % 2 ? 0xa5 : 0x5a, expected_length);
        double t = seconds();
        check(cuLaunchKernel(function, grid, 1, 1, block, 1, 1, 0, NULL, params, NULL), "cuLaunchKernel");
        CUresult finished = cuCtxSynchronize();
        if (has_to_fail) {
            const char *text = "unknown error";
            cuGetErrorString(finished, &text);
            /* Others, such as a bad address or a timeout, are failures of another kind. */
            int trapped = finished == CUDA_ERROR_LAUNCH_FAILED;
            printf("%s: the kernel has to trap, and the launch gave: %s (%d)\n", trapped ? "PASS" : "FAIL", text, finished);
            return trapped ? 0 : 1;
        }
        check(finished, "the kernel (it may have panicked, which is a trap)");
        printf("run %d: %u blocks of %u threads, %.6f s\n", run, grid, block, seconds() - t);
        wrong = compare(out);
    }

    if (out_path) {
        FILE *file = fopen(out_path, "wb");
        fprintf(file, "P6 %u %u 255\n", width, height);
        fwrite(out, 1, expected_length, file);
        fclose(file);
        printf("wrote %s\n", out_path);
    }
    if (wrong == 0) {
        printf("PASS: all %zu bytes equal the CPU's\n", expected_length);
        return 0;
    }
    printf("FAIL: %zu of %zu values differ from the CPU's\n", wrong, (size_t)n * scalar_count);
    return 1;
}
