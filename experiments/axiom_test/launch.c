/* Stands in for the GPU launch. A slice is two C parameters: its address and its length. */
#include <stddef.h>
#include <stdint.h>

void launch_double(const uint32_t *input, size_t input_len, uint64_t *out, size_t out_len) {
    for (size_t i = 0; i < input_len && i < out_len; i++) out[i] = (uint64_t)input[i] * 2;
}
