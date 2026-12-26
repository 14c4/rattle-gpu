/*
 * Reads a scene's dump: the text that experiments/bvh_speed/dump.rs and launcher/gpu_run.c describe. A region is a name, the address that it had,
 * its length and its bytes in hex. The first is what the kernel's first argument points to, and `pointers` says where in it the addresses are.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct {
    char name[32];
    uint64_t address;
    size_t length;
    unsigned char *bytes;
    uint64_t copy; /* where it is now: set by whoever copies it */
} Region;

typedef struct {
    unsigned width, height;
    int region_count, pointer_count;
    Region regions[16];
    size_t pointers[16];
} Dump;

static void bad_dump(const char *why) {
    fprintf(stderr, "the dump is damaged: %s\n", why);
    exit(2);
}

static int hex_digit(int c) { return c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1; }

static Dump read_dump(const char *path) {
    Dump dump;
    memset(&dump, 0, sizeof dump);
    FILE *file = fopen(path, "r");
    if (!file) {
        perror(path);
        exit(2);
    }
    char word[32];
    while (fscanf(file, "%31s", word) == 1) {
        if (strcmp(word, "size") == 0) {
            if (fscanf(file, "%u %u", &dump.width, &dump.height) != 2) bad_dump("size");
        } else if (strcmp(word, "pointers") == 0) {
            if (fscanf(file, "%d", &dump.pointer_count) != 1 || dump.pointer_count < 0 || dump.pointer_count > 16) bad_dump("pointers");
            for (int i = 0; i < dump.pointer_count; i++)
                if (fscanf(file, "%zu", &dump.pointers[i]) != 1) bad_dump("a pointer");
        } else {
            if (dump.region_count == 16) bad_dump("too many regions");
            Region *it = &dump.regions[dump.region_count++];
            unsigned long long address;
            snprintf(it->name, sizeof it->name, "%s", word);
            if (fscanf(file, "%llx %zu", &address, &it->length) != 2 || !it->length) bad_dump(word);
            it->address = address;
            it->bytes = (unsigned char *)malloc(it->length);
            fgetc(file); /* the newline */
            for (size_t i = 0; i < it->length; i++) {
                int high = hex_digit(fgetc(file)), low = hex_digit(fgetc(file));
                if (high < 0 || low < 0) bad_dump(word);
                it->bytes[i] = (unsigned char)(high * 16 + low);
            }
        }
    }
    fclose(file);
    if (!dump.region_count || !dump.width || !dump.height) bad_dump("no scene");
    return dump;
}

/* Rewrites the pointers in the first region's bytes, once each region's `copy` is known. */
static void point_to_copies(Dump *dump) {
    for (int p = 0; p < dump->pointer_count; p++) {
        uint64_t word = 0;
        int found = 0;
        if (dump->pointers[p] + 8 > dump->regions[0].length) bad_dump("a pointer's place");
        memcpy(&word, dump->regions[0].bytes + dump->pointers[p], 8);
        for (int i = 1; i < dump->region_count && !found; i++) {
            Region *it = &dump->regions[i];
            if (word < it->address || word >= it->address + it->length) continue;
            word = it->copy + (word - it->address);
            memcpy(dump->regions[0].bytes + dump->pointers[p], &word, 8);
            found = 1;
        }
        if (!found) bad_dump("a pointer leads to no region");
    }
}
