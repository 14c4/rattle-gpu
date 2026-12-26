/*
 * launch_sum: the sum of a slice of bytes, by several launches on an NVIDIA GPU (M13). `sum_bytes` goes first, and then `sum_words` on what the launch before left,
 * until one number is left.
 *
 * Gives 0 if `sum` has the result. Else it says why on standard error, and gives CUDA's error, or REFUSED for one of its own, and leaves `sum` as it was.
 *
 * **Trusted.** launch/sums/Promises.antt says what has to be true when this gives 0. Nothing proves that it is: that is what a reader of this file has to see. From it, AnTT has that the
 * result is the sum (launch/sums/Promised.antt).
 *
 * It loads golden/proved/sum_bytes.ptx and sum_words.ptx, or those in the folder that SUM_PTX names, if they are the files it knows. It handles one call at a time: a second call
 * must not start before the first one has returned.
 *
 * What stands between "as in pixel_launch.c" and "to here" is that file's text, which tests/sum_launch/run.py compares.
 *
 * Needs a C compiler and NVIDIA's driver, and no CUDA toolkit:   cc -O2 ... sum_launch.c -ldl -lpthread
 */
#include <dlfcn.h>
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* sha256sum golden/proved/sum_bytes.ptx golden/proved/sum_words.ptx */
#define SUM_BYTES_SHA256 "98c783acca9c1a24d3ec53f571302a268b6fbe593fa32ddf1dfdfa6cbe1a670a"
#define SUM_WORDS_SHA256 "74cde9d750712f2ad7651fe67c281bb624b2a70065bf22e2b1a9dcbf5857dea4"
#define REFUSED 0xffffffffu
#define LONGEST (((uint64_t)1 << 40) - (1 << 15)) /* above this, some chunk has no thread with a number of its own (Rounds.antt, is_the_bound) */
#define CHUNK 256u         /* elements for each result, as in kernels/sums/specs/Lib.antt */
#define LAUNCHES 5         /* enough for LONGEST bytes (Sum.antt, are_few) */
#define BLOCK 128u         /* threads in a block */
#define GPU_STACK 16384u   /* bytes for each thread, as in gpu_run.c */
#define CPU_STACK (16u << 20) /* for the driver, as in pixel_launch.c */

/* ---- The driver, declared here so that no CUDA header is needed: as in pixel_launch.c */

typedef int CUresult;
typedef unsigned long long CUdeviceptr;
enum { STACK_SIZE_LIMIT = 0, ATTACH_GLOBAL = 1, JIT_ERROR_LOG = 5, JIT_ERROR_LOG_BYTES = 6 };

static struct {
    CUresult (*Init)(unsigned);
    CUresult (*DeviceGet)(int *, int);
    CUresult (*DeviceGetName)(char *, int, int);
    CUresult (*CtxCreate)(void **, unsigned, int);
    CUresult (*CtxDestroy)(void *);
    CUresult (*CtxSetLimit)(int, size_t);
    CUresult (*CtxGetLimit)(size_t *, int);
    CUresult (*CtxSynchronize)(void);
    CUresult (*ModuleLoadDataEx)(void **, const void *, unsigned, int *, void **);
    CUresult (*ModuleGetFunction)(void **, void *, const char *);
    CUresult (*MemAllocManaged)(CUdeviceptr *, size_t, unsigned);
    CUresult (*LaunchKernel)(void *, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, unsigned, void *, void **,
                             void **);
} cu;

/* ---- to here */

static uint32_t refuse(const char *why, const char *what) {
    fprintf(stderr, "sum_launch: %s%s\n", why, what);
    return REFUSED;
}

/* ---- as in pixel_launch.c */

static uint32_t load_driver(void) {
    static const struct { void *where; const char *name; } functions[] = {
        {&cu.Init, "cuInit"}, {&cu.DeviceGet, "cuDeviceGet"}, {&cu.DeviceGetName, "cuDeviceGetName"},
        {&cu.CtxCreate, "cuCtxCreate_v2"}, {&cu.CtxDestroy, "cuCtxDestroy_v2"}, {&cu.CtxSetLimit, "cuCtxSetLimit"},
        {&cu.CtxGetLimit, "cuCtxGetLimit"}, {&cu.CtxSynchronize, "cuCtxSynchronize"},
        {&cu.ModuleLoadDataEx, "cuModuleLoadDataEx"}, {&cu.ModuleGetFunction, "cuModuleGetFunction"},
        {&cu.MemAllocManaged, "cuMemAllocManaged"}, {&cu.LaunchKernel, "cuLaunchKernel"}};
    void *library = dlopen("libcuda.so.1", RTLD_NOW);
    if (!library) return refuse("can't open libcuda (is NVIDIA's driver installed?): ", dlerror());
    for (size_t i = 0; i < sizeof functions / sizeof *functions; i++) {
        void *found = dlsym(library, functions[i].name);
        if (!found) return refuse("libcuda has no ", functions[i].name);
        memcpy(functions[i].where, &found, sizeof found);
    }
    return 0;
}

/* ---- to here */

/* Runs a call to the driver, and gives its error to the caller if it fails. */
#define TRY(call)                                                              \
    do {                                                                       \
        CUresult error = cu.call;                                              \
        if (error) {                                                           \
            fprintf(stderr, "sum_launch: cu%s failed: %d\n", #call, error);    \
            return (uint32_t)error;                                            \
        }                                                                      \
    } while (0)

/* ---- The PTX: as in pixel_launch.c */

static uint32_t turn(uint32_t x, int n) { return x >> n | x << (32 - n); }

/* FIPS 180-4. `text` needs room for 72 more bytes after its `size`, and they are 0. */
static void sha256(unsigned char *text, size_t size, char hex[65]) {
    static const uint32_t k[64] = {
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
    uint32_t h[8] = {0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    size_t blocks = (size + 72) / 64;
    text[size] = 0x80;
    for (int i = 0; i < 8; i++) text[blocks * 64 - 1 - i] = (unsigned char)((uint64_t)size * 8 >> 8 * i);
    for (size_t b = 0; b < blocks; b++) {
        uint32_t w[64], s[8];
        for (int i = 0; i < 16; i++) {
            const unsigned char *at = text + b * 64 + i * 4;
            w[i] = (uint32_t)at[0] << 24 | (uint32_t)at[1] << 16 | (uint32_t)at[2] << 8 | at[3];
        }
        for (int i = 16; i < 64; i++)
            w[i] = w[i - 16] + (turn(w[i - 15], 7) ^ turn(w[i - 15], 18) ^ w[i - 15] >> 3) + w[i - 7]
                 + (turn(w[i - 2], 17) ^ turn(w[i - 2], 19) ^ w[i - 2] >> 10);
        memcpy(s, h, sizeof s);
        for (int i = 0; i < 64; i++) {
            uint32_t one = s[7] + (turn(s[4], 6) ^ turn(s[4], 11) ^ turn(s[4], 25)) + ((s[4] & s[5]) ^ (~s[4] & s[6])) + k[i] + w[i];
            uint32_t two = (turn(s[0], 2) ^ turn(s[0], 13) ^ turn(s[0], 22)) + ((s[0] & s[1]) ^ (s[0] & s[2]) ^ (s[1] & s[2]));
            memmove(s + 1, s, 7 * sizeof *s);
            s[4] += one;
            s[0] = one + two;
        }
        for (int i = 0; i < 8; i++) h[i] += s[i];
    }
    for (int i = 0; i < 8; i++) snprintf(hex + i * 8, 9, "%08x", h[i]);
    text[size] = 0; /* the driver wants a string */
}

/* ---- to here */

/* The PTX, if its hash is the recorded one. The driver gets the bytes that were hashed. */
static uint32_t read_ptx(char **ptx, const char *name, const char *recorded) {
    char path[4096];
    const char *folder = getenv("SUM_PTX");
    if (snprintf(path, sizeof path, "%s/%s", folder ? folder : "golden/proved", name) >= (int)sizeof path) return refuse("too long a path to ", name);
    FILE *file = fopen(path, "rb");
    if (!file) return refuse("can't open ", path);
    static const size_t room = 1 << 20;
    unsigned char *text = calloc(room + 72, 1);
    size_t size = text ? fread(text, 1, room, file) : 0;
    int failed = !text || size == room || ferror(file);
    fclose(file);
    char hex[65] = "";
    if (!failed) sha256(text, size, hex);
    if (failed || strcmp(hex, recorded) != 0) {
        free(text);
        return refuse("this isn't the PTX whose SHA-256 is recorded here: ", path);
    }
    *ptx = (char *)text;
    return 0;
}

/* ---- The launches */

struct call {
    const uint8_t *bytes;
    uint64_t length, sum;
    uint32_t status;
    char *bytes_ptx, *words_ptx;
};

/* A slice as Rattle lays it out: what a kernel's context leads to. */
struct slice { uint64_t pointer, length; };
_Static_assert(sizeof(struct slice) == 16, "a slice as Rattle lays it out");

/* Memory that both sides can read, for the program alone. A length of 0 gets a byte, since the driver refuses to give none. It has to lie where the theorem has it: a multiple of 8, and from
 * 4096 up to 4096 below 2^47. */
static uint32_t shared(uint64_t *at, uint64_t size) {
    CUdeviceptr given;
    if (!size) size = 1;
    TRY(MemAllocManaged(&given, size, ATTACH_GLOBAL));
    if (given % 8 || given < 4096 || given > ((uint64_t)1 << 47) - 4096 || size > ((uint64_t)1 << 47) - 4096 - given)
        return refuse("the driver gave memory at an address that the proof doesn't cover", "");
    *at = given;
    return 0;
}

static uint32_t load(void **function, const char *ptx, const char *name) {
    char log[4096] = "";
    int options[] = {JIT_ERROR_LOG, JIT_ERROR_LOG_BYTES};
    void *values[] = {log, (void *)(uintptr_t)sizeof log};
    void *module;
    CUresult loaded = cu.ModuleLoadDataEx(&module, ptx, 2, options, values);
    if (loaded) {
        fprintf(stderr, "sum_launch: cuModuleLoadDataEx failed for %s: %d\n%s\n", name, loaded, log);
        return (uint32_t)loaded;
    }
    TRY(ModuleGetFunction(function, module, name));
    return 0;
}

static uint32_t launch_in_context(struct call *call, const char *device) {
    void *sum_bytes, *sum_words;
    uint32_t error;
    if ((error = load(&sum_bytes, call->bytes_ptx, "sum_bytes")) || (error = load(&sum_words, call->words_ptx, "sum_words"))) return error;
    size_t stack = 0;
    TRY(CtxSetLimit(STACK_SIZE_LIMIT, GPU_STACK));
    TRY(CtxGetLimit(&stack, STACK_SIZE_LIMIT));
    if (stack < GPU_STACK) return refuse("the driver gives each thread too small a stack", "");

    /* All memory, and all that the host writes: the bytes, and for each launch its slice, which is the array of the launch before. No kernel has begun yet. */
    uint64_t input, from, many = call->length, contexts[LAUNCHES], results[LAUNCHES];
    uint32_t counts[LAUNCHES];
    int launches = 0;
    if ((error = shared(&input, call->length))) return error;
    if (call->length) memcpy((void *)(uintptr_t)input, call->bytes, call->length);
    from = input;
    do {
        if (launches == LAUNCHES) return refuse("this takes more launches than are proved to be enough", "");
        uint64_t count = many ? (many + CHUNK - 1) / CHUNK : 1; /* no bytes: one thread sums an empty chunk */
        if ((error = shared(&contexts[launches], sizeof(struct slice))) || (error = shared(&results[launches], count * sizeof(uint64_t)))) return error;
        *(struct slice *)(uintptr_t)contexts[launches] = (struct slice){from, many};
        counts[launches] = (uint32_t)count; /* fits, since the length is at most LONGEST */
        from = results[launches];
        many = count;
        launches++;
    } while (many > 1);

    /* One launch after another. Each has ended before the next one starts, and the host touches none of that memory until the last one has. */
    for (int i = 0; i < launches; i++) {
        void *parameters[] = {&contexts[i], &results[i], &counts[i]};
        TRY(LaunchKernel(i ? sum_words : sum_bytes, (unsigned)(((uint64_t)counts[i] + BLOCK - 1) / BLOCK), 1, 1, BLOCK, 1, 1, 0, NULL, parameters, NULL));
        TRY(CtxSynchronize());
    }
    call->sum = *(const uint64_t *)(uintptr_t)results[launches - 1];
    fprintf(stderr, "sum_launch: %llu bytes in %d launches on %s\n", (unsigned long long)call->length, launches, device);
    return 0;
}

static uint32_t launch(struct call *call) {
    uint32_t error = load_driver();
    if (error) return error;
    int device;
    char name[256];
    void *context;
    TRY(Init(0));
    TRY(DeviceGet(&device, 0));
    TRY(DeviceGetName(name, sizeof name, device));
    TRY(CtxCreate(&context, 0, device));
    error = launch_in_context(call, name);
    /* This frees the modules and the memory too. */
    CUresult destroyed = cu.CtxDestroy(context);
    if (destroyed) fprintf(stderr, "sum_launch: cuCtxDestroy failed: %d\n", destroyed);
    return error ? error : (uint32_t)destroyed;
}

static void *on_its_thread(void *call) {
    ((struct call *)call)->status = launch(call);
    return NULL;
}

uint32_t launch_sum(const uint8_t *bytes, uint64_t length, uint64_t *sum) {
    if (length > LONGEST) return refuse("there are more bytes than the proof covers", "");
    struct call call = {bytes, length, 0, REFUSED, NULL, NULL};
    uint32_t error = read_ptx(&call.bytes_ptx, "sum_bytes.ptx", SUM_BYTES_SHA256);
    if (!error) error = read_ptx(&call.words_ptx, "sum_words.ptx", SUM_WORDS_SHA256);
    if (!error) {
        pthread_attr_t attributes;
        pthread_t thread;
        int failed = pthread_attr_init(&attributes);
        if (!failed) {
            failed = pthread_attr_setstacksize(&attributes, CPU_STACK) || pthread_create(&thread, &attributes, on_its_thread, &call)
                  || pthread_join(thread, NULL);
            pthread_attr_destroy(&attributes);
        }
        error = failed ? refuse("can't run a thread for the driver", "") : call.status;
    }
    free(call.bytes_ptx);
    free(call.words_ptx);
    if (!error) *sum = call.sum;
    return error;
}
