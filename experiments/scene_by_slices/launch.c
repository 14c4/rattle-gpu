/* Stands in for the GPU launch. Nothing here may read the scene: C doesn't know its layout. */
#include <stddef.h>
#include <stdint.h>

void launch_scene(uint32_t width, const uint32_t *things, size_t things_len, uint64_t *out, size_t out_len) {
    (void)things; (void)things_len;
    for (size_t i = 0; i < out_len; i++) out[i] = width;
}
