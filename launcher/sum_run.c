/*
 * Runs launcher/sum_launch.c, and compares each sum with the CPU's (M13). Nothing here is trusted by a proof.
 *
 *   sum_run              the tests: no bytes, one, chunks that are full, not full or one too long, and up to four launches
 *   sum_run --large      also 2^32 + 1 bytes, for five launches. It needs 4.2 GB of the GPU's memory and as much of the machine's twice
 *   sum_run --file PATH  the sum of a file's bytes
 *
 * Ends with a line for each test, and ALL n PASS. The bytes come from splitmix64, whose seed it prints, so a run can be repeated.
 *
 *   cc -O2 -o build/sum_run launcher/sum_run.c launcher/sum_launch.c -ldl -lpthread
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

uint32_t launch_sum(const uint8_t *bytes, uint64_t length, uint64_t *sum);

static uint64_t state;
static uint64_t next(void) {
    uint64_t z = (state += 0x9e3779b97f4a7c15u);
    z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9u;
    z = (z ^ (z >> 27)) * 0x94d049bb133111ebu;
    return z ^ (z >> 31);
}

/* One byte after the other, with no chunks, so that it shares nothing with the kernels. */
static uint64_t on_the_cpu(const uint8_t *bytes, uint64_t length) {
    uint64_t sum = 0;
    for (uint64_t i = 0; i < length; i++) sum += bytes[i];
    return sum;
}

static int passed, failed;

static void test(const char *what, const uint8_t *bytes, uint64_t length) {
    uint64_t wanted = on_the_cpu(bytes, length), sum = 0xdeadbeef;
    uint32_t error = launch_sum(bytes, length, &sum);
    int fine = !error && sum == wanted;
    if (fine) passed++; else failed++;
    printf("  %-12s %12llu bytes  %s", what, (unsigned long long)length, fine ? "PASS" : "FAIL");
    if (error) printf("  error %u", error);
    printf("  %llu", (unsigned long long)sum);
    if (!fine) printf(", and the CPU has %llu", (unsigned long long)wanted);
    printf("\n");
    fflush(stdout);
}

static int one_file(const char *path) {
    FILE *file = fopen(path, "rb");
    if (!file || fseek(file, 0, SEEK_END)) { fprintf(stderr, "sum_run: can't read %s\n", path); return 2; }
    long length = ftell(file);
    rewind(file);
    uint8_t *bytes = malloc(length > 0 ? (size_t)length : 1);
    if (length < 0 || !bytes || fread(bytes, 1, (size_t)length, file) != (size_t)length) { fprintf(stderr, "sum_run: can't read %s\n", path); return 2; }
    fclose(file);
    test("file", bytes, (uint64_t)length);
    free(bytes);
    return failed != 0;
}

int main(int count, char **words) {
    if (count == 3 && !strcmp(words[1], "--file")) return one_file(words[2]);
    int large = count == 2 && !strcmp(words[1], "--large");
    if (count > 1 && !large) { fprintf(stderr, "usage: sum_run [--large | --file PATH]\n"); return 2; }
    /* 256^2 and 256^3 are where one more launch is needed. */
    static const uint64_t lengths[] = {0, 1, 2, 255, 256, 257, 511, 512, 513, 32767, 32768, 32769, 65535, 65536, 65537, 65792, 16777215, 16777216, 16777217, 20000003};
    const uint64_t most = large ? ((uint64_t)1 << 32) + 1 : 20000003;
    uint8_t *bytes = malloc(most);
    if (!bytes) { fprintf(stderr, "sum_run: no memory\n"); return 2; }
    const char *seed = getenv("SUM_SEED");
    state = seed ? strtoull(seed, NULL, 0) : 13;
    printf("seed %llu\n", (unsigned long long)state);
    for (size_t i = 0; i < sizeof lengths / sizeof *lengths; i++) {
        uint64_t length = lengths[i];
        for (uint64_t j = 0; j < length; j++) bytes[j] = (uint8_t)(next() >> 56);
        test("random", bytes, length);
        memset(bytes, 255, length);
        test("all 255", bytes, length);
        /* Only the last byte counts, so a chunk that is left out or counted twice shows. */
        memset(bytes, 0, length);
        if (length) bytes[length - 1] = 1;
        test("the last", bytes, length);
    }
    for (int i = 0; i < 20; i++) {
        uint64_t length = next() % 300000;
        for (uint64_t j = 0; j < length; j++) bytes[j] = (uint8_t)(next() >> 56);
        test("any length", bytes, length);
    }
    if (large) {
        for (uint64_t j = 0; j < most; j++) bytes[j] = (uint8_t)(j * 167 + (j >> 16));
        test("five launches", bytes, most);
    }
    free(bytes);
    if (failed) printf("%d passed, %d FAILED\n", passed, failed); else printf("ALL %d PASS\n", passed);
    return failed != 0;
}
