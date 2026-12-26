// Turns the scene that Rattle's kernels read into what `cuda_best` reads.
//
//   convert SCENE.dump TREE OUT.dump
//
// TREE is wide4, cubql2 or cubql4. For cuBQL's there are also those that best.h calls LEAN, such as cubql2lean4 with up to 4 things in a leaf, and
// EARLY, cubql2early and cubql4early.
// The tree is the same: this builds it as kernels/bvh_pixel/builder.rs does, two to a node by the surface area heuristic and then four, and stops
// unless the four-wide one has the bytes of the scene's own. cuBQL's binary tree is the one before that last step.
#include "best.h"

#include <algorithm>
#include <cstdio>
#include <cstring>
#include <memory>
#include <string>
#include <vector>

extern "C" {
#include "dump.h"
}

using namespace best;

struct Part {
    Box bounds;
    uint32_t leaf;
    size_t count; // of its things
    std::vector<std::unique_ptr<Part>> parts;
};

static float least(float a, float b) { return a < b ? a : b; }
static float most(float a, float b) { return b < a ? a : b; }
// Upstream's `Boxes::join`.
static Box join(const Box &a, const Box &b) {
    return Box{V3{least(b.low.x, a.low.x), least(b.low.y, a.low.y), least(b.low.z, a.low.z)}, V3{most(b.high.x, a.high.x), most(b.high.y, a.high.y), most(b.high.z, a.high.z)}};
}
static const Box EMPTY = {{2.0f, 2.0f, 2.0f}, {-2.0f, -2.0f, -2.0f}};

static float half_area(const Box &b) {
    V3 size = b.high - b.low;
    return size.x * size.y + size.y * size.z + size.z * size.x;
}

static int64_t middle(const Solid &it, int axis) {
    const float *low = &it.bounds.low.x, *high = &it.bounds.high.x;
    return (int64_t)((low[axis] + high[axis]) * 1048576.0f);
}

static std::unique_ptr<Part> split(const Solid *solids, const std::vector<uint32_t> &items) {
    auto part = std::make_unique<Part>();
    part->bounds = EMPTY;
    part->count = items.size();
    for (uint32_t i : items) part->bounds = join(part->bounds, solids[i].bounds);
    if (items.size() == 1) {
        part->leaf = 4 * items[0] + (solids[items[0]].is_ball ? BALL : BLOCK);
        return part;
    }
    float best = 3.40282347e+38f;
    std::vector<uint32_t> order = items;
    size_t cut = items.size() / 2;
    for (int axis = 0; axis < 3; axis++) {
        std::vector<uint32_t> sorted = items;
        std::sort(sorted.begin(), sorted.end(), [&](uint32_t a, uint32_t b) {
            int64_t x = middle(solids[a], axis), y = middle(solids[b], axis);
            return x != y ? x < y : a < b;
        });
        std::vector<float> right(sorted.size());
        Box hull = EMPTY;
        for (size_t k = 0; k < sorted.size(); k++) {
            size_t at = sorted.size() - 1 - k;
            hull = join(hull, solids[sorted[at]].bounds);
            right[at] = half_area(hull) * (float)(k + 1);
        }
        hull = EMPTY;
        for (size_t at = 1; at < sorted.size(); at++) {
            hull = join(hull, solids[sorted[at - 1]].bounds);
            float cost = half_area(hull) * (float)at + right[at];
            if (cost < best) best = cost, cut = at, order = sorted;
        }
    }
    part->parts.push_back(split(solids, {order.begin(), order.begin() + cut}));
    part->parts.push_back(split(solids, {order.begin() + cut, order.end()}));
    return part;
}

static uint32_t place(std::vector<Node> &nodes, const Part &part) {
    uint32_t start = nodes.size();
    Branch nothing = {{{99.0f, 99.0f, 99.0f}, {99.0f, 99.0f, 99.0f}}, NOTHING};
    nodes.push_back({{nothing, nothing, nothing, nothing}});
    std::vector<const Part *> row;
    if (part.parts.empty()) row.push_back(&part);
    for (auto &it : part.parts) row.push_back(it.get());
    while (row.size() < 4) {
        size_t largest = row.size();
        float area = -1.0f;
        for (size_t k = 0; k < row.size(); k++)
            if (!row[k]->parts.empty() && area < half_area(row[k]->bounds)) largest = k, area = half_area(row[k]->bounds);
        if (largest == row.size()) break;
        const Part *opened = row[largest];
        row.erase(row.begin() + largest);
        for (auto &it : opened->parts) row.push_back(it.get());
    }
    for (size_t lane = 0; lane < row.size(); lane++) {
        uint32_t link = row[lane]->parts.empty() ? row[lane]->leaf : 4 * place(nodes, *row[lane]) + NODE;
        nodes[start].branches[lane] = {row[lane]->bounds, link};
    }
    return start;
}

// How cuBQL's trees name what is in a leaf.
struct Leaves {
    size_t most;                // things in one
    bool early;                 // its offset is twice the thing's number, plus 1 for a ball, in place of a place in `ids`
    std::vector<uint32_t> ids;  // the things, in the order of the leaves

    bool is_leaf(const Part &part) const { return part.count <= most; }
    void gather(const Part &part) {
        if (part.parts.empty()) ids.push_back(part.leaf / 4);
        for (auto &it : part.parts) gather(*it);
    }
    uint64_t add(const Part &part) {
        if (early) return part.leaf / 4 * 2 + (part.leaf % 4 == BALL);
        uint64_t start = ids.size();
        gather(part);
        return start;
    }
};

// Both children of a node lie side by side, as cuBQL wants them.
static void place_binary(std::vector<Binary> &nodes, Leaves &leaves, size_t at, const Part &part) {
    nodes[at].bounds = part.bounds;
    if (leaves.is_leaf(part)) {
        nodes[at].admin.offset = leaves.add(part);
        nodes[at].admin.count = part.count;
        return;
    }
    size_t children = nodes.size();
    nodes[at].admin.offset = children;
    nodes[at].admin.count = 0;
    nodes.resize(children + 2, Binary{});
    place_binary(nodes, leaves, children, *part.parts[0]);
    place_binary(nodes, leaves, children + 1, *part.parts[1]);
}

// Four to a node, by the rule of `place`.
static uint32_t place_four(std::vector<Four> &nodes, Leaves &leaves, const Part &part) {
    uint32_t start = nodes.size();
    nodes.push_back(Four{});
    std::vector<const Part *> row = {part.parts[0].get(), part.parts[1].get()};
    while (row.size() < 4) {
        size_t largest = row.size();
        float area = -1.0f;
        for (size_t k = 0; k < row.size(); k++)
            if (!leaves.is_leaf(*row[k]) && area < half_area(row[k]->bounds)) largest = k, area = half_area(row[k]->bounds);
        if (largest == row.size()) break;
        const Part *opened = row[largest];
        row.erase(row.begin() + largest);
        for (auto &it : opened->parts) row.push_back(it.get());
    }
    for (size_t lane = 0; lane < row.size(); lane++) {
        bool leaf = leaves.is_leaf(*row[lane]);
        uint64_t offset = leaf ? leaves.add(*row[lane]) : place_four(nodes, leaves, *row[lane]);
        Four::Child &child = nodes[start].children[lane];
        child.bounds = row[lane]->bounds;
        child.valid = 1;
        child.offset = offset;
        child.count = leaf ? row[lane]->count : 0;
    }
    return start;
}

// The most entries that a ray can leave on the stack at once.
static int stack_needed(const std::vector<Node> &nodes, uint32_t at) {
    int inner = 0, deepest = 0;
    for (const Branch &it : nodes[at].branches)
        if (it.link % 4 == NODE) inner++, deepest = std::max(deepest, stack_needed(nodes, it.link / 4));
    return inner ? inner - 1 + deepest : 0;
}

template <class T> static const T *data(const Dump &dump, const char *name, size_t *count) {
    for (int i = 0; i < dump.region_count; i++)
        if (strcmp(dump.regions[i].name, name) == 0) return *count = dump.regions[i].length / sizeof(T), (const T *)dump.regions[i].bytes;
    fprintf(stderr, "convert: the scene has no %s\n", name);
    exit(1);
}

static FILE *out;
static uint64_t address = 0x100000;
static std::string regions, pointers;
static int pointer_count;

static void region(const char *name, const void *bytes, size_t length, std::string &to) {
    char head[80];
    snprintf(head, sizeof head, "%s %llx %zu\n", name, (unsigned long long)address, length);
    to += head;
    for (size_t i = 0; i < length; i++) {
        uint8_t byte = ((const uint8_t *)bytes)[i];
        to += "0123456789abcdef"[byte >> 4];
        to += "0123456789abcdef"[byte & 15];
    }
    to += '\n';
    address += (length + 0xffff) / 0x10000 * 0x10000;
}

template <class T> static void add(const char *name, const T *items, size_t count, const T *&pointer, const Input &in) {
    pointer = (const T *)address;
    pointers += " " + std::to_string((const char *)&pointer - (const char *)&in);
    pointer_count++;
    region(name, items, count * sizeof(T), regions);
}

int main(int argc, char **argv) {
    if (argc != 4) return fprintf(stderr, "usage: convert SCENE.dump TREE OUT.dump\n"), 2;
    std::string kind = argv[2];
    Dump dump = read_dump(argv[1]);
    const World &world = *(const World *)dump.regions[0].bytes;
    size_t solid_count, node_count, surface_count, noise_count;
    const Solid *solids = data<Solid>(dump, "solids", &solid_count);
    const Node *own = data<Node>(dump, "nodes", &node_count);
    const Surface *surfaces = data<Surface>(dump, "surfaces", &surface_count);
    const uint16_t(*noise)[16] = data<uint16_t[16]>(dump, "noise", &noise_count);

    std::vector<uint32_t> items;
    for (uint32_t i = 0; i < solid_count; i++)
        if (solids[i].has_points) items.push_back(i);
    // cuBQL doesn't test a root that is a leaf.
    if (items.size() < 5 || surface_count != solid_count) return fprintf(stderr, "convert: too few things\n"), 1;
    auto root = split(solids, items);
    std::vector<Node> nodes;
    place(nodes, *root);
    if (nodes.size() != node_count || memcmp(nodes.data(), own, node_count * sizeof(Node))) return fprintf(stderr, "convert: this isn't the scene's own tree\n"), 1;
    int needed = stack_needed(nodes, 0);
    if (needed > best::STACK) return fprintf(stderr, "convert: a ray could need a stack of %d\n", needed), 1;


    static Input in; // all zero
    Input head = in;
    head.noise_length = noise_count;
    head.width = world.width;
    head.height = world.height;
    head.eye = point(world.eye);
    head.corner = point(world.corner);
    head.right = point(world.right) * (1.0f / (float)world.width);
    head.down = point(world.down) * (1.0f / (float)world.height);
    head.sun_center = point(world.sun_center);
    head.sun_radius = fixed_(world.sun_radius);
    head.sky = color(world.sky);
    head.sunlight = color(world.sun_color);
    address += 0x10000; // the first is the Input

    std::vector<Wide> wide;
    std::vector<Four> four;
    std::vector<Binary> binary;
    std::vector<Prim> prims;
    const bool lean = kind.size() == 11 && kind.substr(6, 4) == "lean" && kind[10] >= '1' && kind[10] <= '4', early = kind.substr(std::min<size_t>(6, kind.size())) == "early";
    const std::string family = kind.substr(0, 6);
    Leaves leaves = {lean ? (size_t)(kind[10] - '0') : 1, early, {}};
    if (kind == "wide4") {
        for (const Node &node : nodes) {
            Wide it;
            for (int lane = 0; lane < 4; lane++) {
                const Branch &branch = node.branches[lane];
                (&it.low_x.x)[lane] = branch.bounds.low.x, (&it.low_y.x)[lane] = branch.bounds.low.y, (&it.low_z.x)[lane] = branch.bounds.low.z;
                (&it.high_x.x)[lane] = branch.bounds.high.x, (&it.high_y.x)[lane] = branch.bounds.high.y, (&it.high_z.x)[lane] = branch.bounds.high.z;
                (&it.link.x)[lane] = branch.link;
            }
            wide.push_back(it);
        }
        add("wide", wide.data(), wide.size(), head.wide, head);
    } else if ((family == "cubql2" || family == "cubql4") && (kind.size() == 6 || lean || early)) {
        if (family == "cubql4") {
            place_four(four, leaves, *root);
            add("four", four.data(), four.size(), head.four, head);
        } else {
            // A pair starts at an even place, so that it fills a line of 64 bytes.
            binary.resize(2, Binary{});
            place_binary(binary, leaves, 0, *root);
            add("binary", binary.data(), binary.size(), head.binary, head);
        }
    } else {
        return fprintf(stderr, "convert: what is %s?\n", argv[2]), 2;
    }
    auto add_prim = [&](uint32_t i) {
        const Box &box = solids[i].bounds;
        float number;
        memcpy(&number, &i, 4);
        prims.push_back({{box.low.x, box.low.y, box.low.z, solids[i].is_ball ? 1.0f : 0.0f}, {box.high.x, box.high.y, box.high.z, number}});
    };
    if (kind.size() == 6) {
        for (uint32_t i = 0; i < solid_count; i++) add_prim(i);
        add("prim_ids", leaves.ids.data(), leaves.ids.size(), head.prim_ids, head);
    }
    if (lean)
        for (uint32_t i : leaves.ids) add_prim(i);
    if (!prims.empty()) add("prims", prims.data(), prims.size(), head.prims, head);
    std::vector<Paint> paints;
    for (uint32_t i = 0; i < surface_count; i++) {
        const Surface &it = surfaces[i];
        paints.push_back({{it.bounds.low.x, it.bounds.low.y, it.bounds.low.z, it.round}, {it.bounds.high.x, it.bounds.high.y, it.bounds.high.z, it.gloss},
                          {it.color.x, it.color.y, it.color.z, 0.0f}, {it.glow.x, it.glow.y, it.glow.z, 0.0f}});
    }
    add("paints", paints.data(), paints.size(), head.paints, head);
    std::vector<F4> turns;
    for (const Turns &it : world.turns) turns.push_back({it.part, it.cos, it.sin, 0.0f});
    add("turns", turns.data(), turns.size(), head.turns, head);
    add("noise", noise, noise_count, head.noise, head);

    address = 0x100000;
    std::string first;
    region("input", &head, sizeof head, first);
    out = fopen(argv[3], "w");
    if (!out) return perror(argv[3]), 1;
    fprintf(out, "size %u %u\n%spointers %d%s\n%s", world.width, world.height, first.c_str(), pointer_count, pointers.c_str(), regions.c_str());
    if (fclose(out)) return perror(argv[3]), 1;
    printf("%zu things, %zu nodes of four, a stack of %d at most\n", solid_count, nodes.size(), needed);
    return 0;
}
