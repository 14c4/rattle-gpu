/*
 * For gpu/test.py. Calls `launch_pixels` for a picture of WIDTH x 1 pixels and a scene of so many things and throws of noise, and prints what it gives.
 * There are no things: a launcher that reads one has gone too far.
 *
 *   sizes THINGS NOISE WIDTH
 */
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

uint32_t launch_pixels(const void *things, size_t things_length, const void *noise, size_t noise_length, const void *view, void *out,
                       size_t out_length);

int main(int count, char **words) {
    if (count != 4) return 2;
    size_t things = strtoull(words[1], NULL, 10), noise = strtoull(words[2], NULL, 10);
    uint16_t width = (uint16_t)atoi(words[3]), height = 1;
    /* `struct raw_view`: five points and the sun's radius, then the two sizes and two colors */
    unsigned char view[42] = {0}, out[3 * 65535];
    memcpy(view + 32, &width, 2);
    memcpy(view + 34, &height, 2);
    printf("%u\n", launch_pixels(NULL, things, NULL, noise, view, out, width));
    return 0;
}
