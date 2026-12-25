/*
 * launch_pixels: runs the ray tracer's pixel kernel on an NVIDIA GPU, once for each pixel. gpu/src/lib.rt imports it, and
 * the contract there is an axiom, which this file has to keep (docs/CLAIMS.md, P4).
 *
 * Gives 0 if every pixel is in `out`. Else it says why on standard error, and gives CUDA's error, or REFUSED for one of its
 * own. It loads the PTX file that PIXEL_PTX names (default: golden/pixel.ptx), if that is the file it knows.
 *
 * It handles one call at a time: a second call must not start before the first one has returned.
 *
 * The kernel reads a Rattle `Scene`, whose layout is the compiler's own choice. `struct scene` and `struct thing` repeat it
 * by hand, and gpu/test.py compares them with Rattle's own bytes.
 *
 * Needs a C compiler and NVIDIA's driver, and no CUDA toolkit:   cc -O2 ... pixel_launch.c -ldl -lpthread
 */
#include <dlfcn.h>
#include <pthread.h>
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* sha256sum golden/pixel.ptx */
#define PIXEL_PTX_SHA256 "d231d37778ee9b63860a9f6e1d26a96326f9ab6b7b5000e09a052438dfabaa38"
#define REFUSED 0xffffffffu
#define LARGEST ((size_t)1 << 31) /* a scene has fewer things than this, and fewer throws of noise */
#define BLOCK 128u         /* threads in a block, as in `threads` of gpu/specs/Given.antt */
#define GPU_STACK 16384u   /* bytes for each thread, as in gpu_run.c */
#define CPU_STACK (16u << 20) /* Rattle promises foreign code only 100 KiB, so the driver gets a thread with this much */

/* ---- What gpu/src/lib.rt passes: its `repr(C)` structs */

struct point { int16_t x, y, z; };
struct color { uint8_t red, green, blue; };
struct raw_thing {
    struct point low, high;
    int16_t radius;
    uint8_t is_ball, gloss;
    struct color color, glow;
};
struct raw_view {
    struct point eye, corner, right, down, sun_center;
    int16_t sun_radius;
    uint16_t width, height;
    struct color sun_color, sky;
};

/* ---- What the kernel reads: a Scene as Rattle lays it out. Each field stands on its own line for gpu/test.py. */

struct vec { uint64_t pointer, capacity, length; };
struct scene {
    struct vec things;
    struct point sun_center;
    int16_t sun_radius;
    struct color sun_color;
    uint8_t gap_1;
    struct color sky;
    uint8_t gap_2;
    struct point eye;
    struct point corner;
    struct point right;
    struct point down;
    uint16_t width;
    uint16_t height;
    uint32_t gap_3;
    struct vec noise;
};
struct thing {
    uint16_t is_block;
    struct point low;  /* a ball's center */
    struct point high; /* of a ball: its radius, and then nothing */
    struct color color;
    uint8_t gloss;
    struct color glow;
    uint8_t gap;
};
_Static_assert(sizeof(struct scene) == 96 && sizeof(struct thing) == 22, "a Scene as Rattle lays it out");

/* ---- The driver, declared here so that no CUDA header is needed */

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

static uint32_t refuse(const char *why, const char *what) {
    fprintf(stderr, "pixel_launch: %s%s\n", why, what);
    return REFUSED;
}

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

/* Runs a call to the driver, and gives its error to the caller if it fails. */
#define TRY(call)                                                              \
    do {                                                                       \
        CUresult error = cu.call;                                              \
        if (error) {                                                           \
            fprintf(stderr, "pixel_launch: cu%s failed: %d\n", #call, error);  \
            return (uint32_t)error;                                            \
        }                                                                      \
    } while (0)

/* ---- The PTX */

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

/* The PTX, if its hash is the recorded one. The driver gets the bytes that were hashed. */
static uint32_t read_ptx(char **ptx) {
    const char *path = getenv("PIXEL_PTX");
    if (!path) path = "golden/pixel.ptx";
    FILE *file = fopen(path, "rb");
    if (!file) return refuse("can't open ", path);
    size_t room = 1 << 20, size = 0, got;
    unsigned char *text = calloc(room + 72, 1);
    while (text && (got = fread(text + size, 1, room - size, file)) > 0) {
        size += got;
        if (size < room) continue;
        unsigned char *larger = calloc(2 * room + 72, 1);
        if (larger) memcpy(larger, text, size);
        free(text);
        text = larger;
        room *= 2;
    }
    int failed = ferror(file);
    fclose(file);
    if (!text) return refuse("no memory for ", path);
    char hex[65];
    sha256(text, size, hex);
    if (failed || strcmp(hex, PIXEL_PTX_SHA256) != 0) {
        free(text);
        return refuse("this isn't the PTX whose SHA-256 is recorded here: ", path);
    }
    *ptx = (char *)text;
    return 0;
}

/* ---- The launch */

struct call {
    const struct raw_thing *things;
    size_t things_length;
    const uint16_t (*noise)[16];
    size_t noise_length;
    const struct raw_view *view;
    struct color *out;
    uint32_t count, status;
    char *ptx;
};

static struct thing thing_of(const struct raw_thing *raw) {
    struct thing thing = {.is_block = !raw->is_ball, .low = raw->low, .high = raw->high,
                          .color = raw->color, .gloss = raw->gloss, .glow = raw->glow};
    if (raw->is_ball) thing.high = (struct point){raw->radius, 0, 0};
    return thing;
}

/* Memory that both sides can read. A length of 0 gets a byte, since the driver refuses to give none. */
static uint32_t shared(void *pointer, size_t size) {
    CUdeviceptr at;
    TRY(MemAllocManaged(&at, size ? size : 1, ATTACH_GLOBAL));
    memcpy(pointer, &at, sizeof at);
    return 0;
}

static uint32_t launch_in_context(const struct call *call, const char *device) {
    char log[4096] = "";
    int options[] = {JIT_ERROR_LOG, JIT_ERROR_LOG_BYTES};
    void *values[] = {log, (void *)(uintptr_t)sizeof log};
    void *module, *function;
    CUresult loaded = cu.ModuleLoadDataEx(&module, call->ptx, 2, options, values);
    if (loaded) {
        fprintf(stderr, "pixel_launch: cuModuleLoadDataEx failed: %d\n%s\n", loaded, log);
        return (uint32_t)loaded;
    }
    TRY(ModuleGetFunction(&function, module, "pixel"));
    size_t stack = 0;
    TRY(CtxSetLimit(STACK_SIZE_LIMIT, GPU_STACK));
    TRY(CtxGetLimit(&stack, STACK_SIZE_LIMIT));
    if (stack < GPU_STACK) return refuse("the driver gives each thread too small a stack", "");

    struct scene *scene;
    struct thing *things;
    void *noise;
    struct color *out;
    uint32_t error;
    if ((error = shared(&scene, sizeof *scene)) || (error = shared(&things, call->things_length * sizeof *things))
        || (error = shared(&noise, call->noise_length * sizeof *call->noise))
        || (error = shared(&out, call->count * sizeof *out)))
        return error;
    const struct raw_view *view = call->view;
    for (size_t i = 0; i < call->things_length; i++) things[i] = thing_of(&call->things[i]);
    if (call->noise_length) memcpy(noise, call->noise, call->noise_length * sizeof *call->noise);
    *scene = (struct scene){
        .things = {(uintptr_t)things, call->things_length, call->things_length},
        .sun_center = view->sun_center, .sun_radius = view->sun_radius, .sun_color = view->sun_color, .sky = view->sky,
        .eye = view->eye, .corner = view->corner, .right = view->right, .down = view->down,
        .width = view->width, .height = view->height,
        .noise = {(uintptr_t)noise, call->noise_length, call->noise_length}};

    uint64_t scene_at = (uintptr_t)scene, out_at = (uintptr_t)out;
    uint32_t count = call->count;
    void *parameters[] = {&scene_at, &out_at, &count};
    TRY(LaunchKernel(function, (count + BLOCK - 1) / BLOCK, 1, 1, BLOCK, 1, 1, 0, NULL, parameters, NULL));
    TRY(CtxSynchronize());
    memcpy(call->out, out, count * sizeof *out);
    fprintf(stderr, "pixel_launch: %u pixels from %s\n", count, device);
    return 0;
}

static uint32_t launch(const struct call *call) {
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
    /* This frees the module and the memory too. */
    CUresult destroyed = cu.CtxDestroy(context);
    if (destroyed) fprintf(stderr, "pixel_launch: cuCtxDestroy failed: %d\n", destroyed);
    return error ? error : (uint32_t)destroyed;
}

static void *on_its_thread(void *call) {
    ((struct call *)call)->status = launch(call);
    return NULL;
}

uint32_t launch_pixels(const struct raw_thing *things, size_t things_length, const uint16_t (*noise)[16],
                       size_t noise_length, const struct raw_view *view, struct color *out, size_t out_length) {
    /* The contract's two `requires`, which a proved caller meets. */
    uint64_t count = (uint64_t)view->width * view->height;
    if (out_length != count || (count + BLOCK - 1) / BLOCK * BLOCK >> 32) return refuse("the picture has a wrong size", "");
    if (count == 0) return 0; /* CUDA refuses a launch of no threads */
    /* The proof about a launch is for scenes of this size (launch/ray_tracer/thread/Promises.antt). */
    if (things_length >= LARGEST || noise_length >= LARGEST) return refuse("the scene has too many things or throws of noise", "");

    struct call call = {things, things_length, noise, noise_length, view, out, (uint32_t)count, REFUSED, NULL};
    uint32_t error = read_ptx(&call.ptx);
    if (error) return error;
    pthread_attr_t attributes;
    pthread_t thread;
    int failed = pthread_attr_init(&attributes);
    if (!failed) {
        failed = pthread_attr_setstacksize(&attributes, CPU_STACK) || pthread_create(&thread, &attributes, on_its_thread, &call)
              || pthread_join(thread, NULL);
        pthread_attr_destroy(&attributes);
    }
    free(call.ptx);
    return failed ? refuse("can't run a thread for the driver", "") : call.status;
}
