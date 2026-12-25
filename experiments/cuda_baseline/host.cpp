// Runs a kernel of this folder on the CPU: the same source as on a GPU, for each pixel. No GPU, driver or CUDA toolkit.
//
//   host KERNEL SCENE.dump OUT.rgb        KERNEL is cuda_same, cuda_unchecked, or one of cuda_best's: cubql2, cubql4 or wide4, with _regenerate or not
//   host tiles                          checks the order in which cuda_best's threads take the pixels
//
// Reads the dump as bench.c does, writes three bytes for each pixel, and prints how many rays it sent.
static thread_local unsigned long long rays;
#define COUNT_RAY() rays++
#include "best.h"
#include "same.h"

#include <atomic>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <thread>
#include <vector>

extern "C" {
#include "dump.h"
}

using Kernel = Rgb (*)(const void *, uint32_t);

// Whether `tile` gives each pixel once, for pictures of many shapes.
static int check_tiles() {
    for (uint32_t width = 1; width <= 72; width++)
        for (uint32_t height = 1; height <= 21; height++) {
            std::vector<int> seen(width * height);
            for (uint32_t at = 0; at < width * height; at++) {
                uint32_t to = best::tile(at, width, height);
                if (to >= width * height || seen[to]++) return printf("tiles of %u by %u: WRONG at %u\n", width, height, at), 1;
            }
        }
    printf("tiles: each pixel once, for 1,512 shapes of a picture\n");
    return 0;
}

static Kernel find(const std::string &name_) {
    if (name_ == "cuda_same") return [](const void *world, uint32_t at) { return same::pixel<true>(*(const World *)world, at); };
    if (name_ == "cuda_unchecked") return [](const void *world, uint32_t at) { return same::pixel<false>(*(const World *)world, at); };
#define BEST(name, traversal)                                                                                                                        \
    if (name_ == name) return [](const void *in, uint32_t at) { return best::pixel<best::traversal, false>(*(const best::Input *)in, at); };         \
    if (name_ == name "_regenerate") return [](const void *in, uint32_t at) { return best::pixel<best::traversal, true>(*(const best::Input *)in, at); };
    BEST("cubql2", CUBQL2)
    BEST("cubql4", CUBQL4)
    BEST("wide4", WIDE4)
    fprintf(stderr, "host: no kernel %s\n", name_.c_str());
    exit(2);
}

int main(int argc, char **argv) {
    if (argc == 2 && std::string(argv[1]) == "tiles") return check_tiles();
    if (argc != 4) return fprintf(stderr, "usage: host KERNEL SCENE.dump OUT.rgb\n"), 2;
    Kernel kernel = find(argv[1]);
    Dump dump = read_dump(argv[2]);
    for (int i = 0; i < dump.region_count; i++) {
        dump.regions[i].copy = (uint64_t)aligned_alloc(64, (dump.regions[i].length + 63) / 64 * 64);
        memcpy((void *)dump.regions[i].copy, dump.regions[i].bytes, dump.regions[i].length);
    }
    point_to_copies(&dump);
    memcpy((void *)dump.regions[0].copy, dump.regions[0].bytes, dump.regions[0].length);
    const void *world = (const void *)dump.regions[0].copy;
    uint32_t count = dump.width * dump.height, width = dump.width, height = dump.height;
    bool tiled = std::string(argv[1]).rfind("cuda_", 0) != 0;
    std::vector<Rgb> out(count);
    std::atomic<uint32_t> next{0};
    std::atomic<unsigned long long> sent{0};
    std::vector<std::thread> threads;
    for (unsigned i = 0; i < std::thread::hardware_concurrency(); i++)
        threads.emplace_back([&] {
            for (uint32_t start; (start = next.fetch_add(256)) < count;)
                for (uint32_t i = start; i < count && i < start + 256; i++) {
                    uint32_t at = tiled ? best::tile(i, width, height) : i;
                    out[at] = kernel(world, at);
                }
            sent += rays;
        });
    for (auto &it : threads) it.join();
    FILE *file = fopen(argv[3], "wb");
    if (!file || fwrite(out.data(), 3, count, file) != count || fclose(file)) return perror(argv[3]), 1;
    printf("%llu\n", (unsigned long long)sent);
    return 0;
}
