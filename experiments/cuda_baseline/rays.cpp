// Compares how a tree of `cuda_best` answers with trying every thing, on the CPU, ray by ray, for the rays that a picture's own paths send.
//
//   rays TRAVERSAL CONVERTED.dump SCENE.dump STEP        takes every STEP-th pixel, and each 17th of its paths. host.cpp has the names
//
// Both use the same test of a ray and a thing, so the time at which a ray meets something has to be the same to the bit. Which thing it is may
// differ if it meets two at that time. Exits 1 if a time differs, or whether a shadow ray meets anything.
#include "best.h"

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
using namespace best;

static Dump copied(const char *path) {
    Dump dump = read_dump(path);
    for (int i = 0; i < dump.region_count; i++) dump.regions[i].copy = (uint64_t)aligned_alloc(64, (dump.regions[i].length + 63) / 64 * 64);
    point_to_copies(&dump);
    for (int i = 0; i < dump.region_count; i++) memcpy((void *)dump.regions[i].copy, dump.regions[i].bytes, dump.regions[i].length);
    return dump;
}

struct Counts {
    std::atomic<uint64_t> rays{0}, shadows{0}, met{0}, ties{0}, times{0}, others{0}, shadows_wrong{0};
};

// The rays of the paths, as `pixel` makes them. The path goes on from what the loop finds.
template <Traversal traversal> static void follow(const Input &in, const std::vector<Prim> &prims, uint32_t at, Counts &counts) {
    auto loop = [&](Ray &ray) {
        bool found = false;
        for (uint32_t i = 0; i < prims.size(); i++) {
            float t;
            if (ray.t > 0.0f && meet_prim(prims.data(), i, ray, ray.t, t)) found = true, ray.t = t, ray.thing = i;
        }
        return found;
    };
    const uint16_t *noise = in.noise[at % in.noise_length];
    float x = (float)(at % in.width), y = (float)(at / in.width);
    for (uint32_t face = at % 17; face < THROWS; face += 17) {
        Throw dice(in.turns, face);
        Ray ray, sun;
        ray.aim(in.corner + in.right * (x + dice.roll(0, part(noise, 0))) + in.down * (y + dice.roll(1, part(noise, 1))));
        ray.start(in.eye);
        sun.aim(in.sun_center + dice.sphere(2, sphere_shift(noise, 2)) * in.sun_radius);
        for (int bounce = 0; bounce < BOUNCES; bounce++) {
            Ray by_tree = ray;
            bool one = walk<traversal, false>(in, by_tree), other = loop(ray);
            counts.rays++;
            counts.met += other;
            if (one != other || memcmp(&by_tree.t, &ray.t, 4)) counts.times++;
            else if (one && by_tree.thing != ray.thing) {
                // Another thing at the same time?
                Ray again = by_tree;
                float t = -1.0f;
                if (meet_prim(prims.data(), by_tree.thing, again, FAR_AWAY, t) && t == ray.t) counts.ties++;
                else counts.others++;
            }
            if (!other || !(ray.t > 0.0f)) break;
            const Paint &paint = in.paints[ray.thing];
            V3 normal, point = land(paint.low_round, paint.high_gloss, ray, normal);
            bool matte = paint.high_gloss.w < dice.roll(6 + 3 * bounce, part(noise, 6 + 3 * bounce));
            if (matte && 0.0f < dot(sun.toward, normal)) {
                sun.start(point);
                Ray shadow = sun;
                counts.shadows++;
                if (walk<traversal, true>(in, shadow) != loop(sun)) counts.shadows_wrong++;
            }
            if (bounce + 1 == BOUNCES) break;
            ray.aim(matte ? normal + dice.sphere(4 + 3 * bounce, sphere_shift(noise, 4 + 3 * bounce)) : ray.toward - normal * (2.0f * dot(ray.toward, normal)));
            ray.start(point);
        }
    }
}

int main(int argc, char **argv) {
    if (argc != 5 || atoi(argv[4]) < 1) return fprintf(stderr, "usage: rays TRAVERSAL CONVERTED.dump SCENE.dump STEP\n"), 2;
    std::string kind = argv[1];
    Dump dump = copied(argv[2]), scene = read_dump(argv[3]);
    const Input &in = *(const Input *)dump.regions[0].copy;
    std::vector<Prim> prims;
    for (int i = 0; i < scene.region_count; i++)
        if (strcmp(scene.regions[i].name, "solids") == 0)
            for (size_t k = 0; k < scene.regions[i].length / sizeof(Solid); k++) {
                Solid it;
                memcpy(&it, scene.regions[i].bytes + k * sizeof(Solid), sizeof it);
                prims.push_back({{it.bounds.low.x, it.bounds.low.y, it.bounds.low.z, it.is_ball ? 1.0f : 0.0f}, {it.bounds.high.x, it.bounds.high.y, it.bounds.high.z, 0.0f}});
            }
    auto one = kind == "cubql2"         ? follow<CUBQL2>
               : kind == "cubql2_lean"  ? follow<CUBQL2_LEAN>
               : kind == "cubql2_early" ? follow<CUBQL2_EARLY>
               : kind == "cubql4"       ? follow<CUBQL4>
               : kind == "cubql4_lean"  ? follow<CUBQL4_LEAN>
               : kind == "cubql4_early" ? follow<CUBQL4_EARLY>
               : kind == "wide4"        ? follow<WIDE4>
                                        : nullptr;
    if (!one) return fprintf(stderr, "rays: no traversal %s\n", kind.c_str()), 2;
    Counts counts;
    std::atomic<uint32_t> next{0};
    uint32_t count = in.width * in.height, step = atoi(argv[4]);
    std::vector<std::thread> threads;
    for (unsigned i = 0; i < std::thread::hardware_concurrency(); i++)
        threads.emplace_back([&] {
            for (uint32_t at; (at = next.fetch_add(step)) < count;) one(in, prims, at, counts);
        });
    for (auto &it : threads) it.join();
    printf("%llu rays, %llu met something: %llu at another time, %llu another thing at that time, %llu another thing that isn't there. %llu shadow rays: %llu wrong\n",
           (unsigned long long)counts.rays, (unsigned long long)counts.met, (unsigned long long)counts.times, (unsigned long long)counts.ties,
           (unsigned long long)counts.others, (unsigned long long)counts.shadows, (unsigned long long)counts.shadows_wrong);
    return counts.times || counts.others || counts.shadows_wrong;
}
