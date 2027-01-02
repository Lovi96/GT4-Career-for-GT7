// Makes the mod's own pictures from GT7's, on the player's PC (gt4gt7/pictures.py runs it):
//  - the used car dealer's photos of the cars with a racing livery: the livery's own picture, cut out by its alpha, put on
//    the empty yard of one of GT7's three used car photo backgrounds
//  - the icons of the AI cars' own paints (gt4gt7/ai_paints.py), from GT7's icons of the same car in two of its paints
//
//     gt4pictures <job file>     (all paths in it are relative to the current folder; words are separated by spaces)
//
//   ground <region> <recipe> <photo> ...       empties a background: region 0 Japan, 1 Europe, 2 America
//   car <picture> <number> <out.jpg>           puts a car on it
//   base <r g b> <picture>                   a car in a white paint
//   bare <x> <y> ...                         an outline on it that has no paint inside: windows, wheels, lights
//   painted <x> <y> ...                      one that does after all, in front of those
//   paint <out.png> (<at> <r> <g> <b>) x n     that car in a new paint: its colour, or for a paint that changes with the
//                                              angle, its colours from the edges (0) to the parts facing you (1)
//
// All colours are linear, 0 to 1.
//
// A recipe says which part of which photo (all with a car in the middle) to put where: a grid of 76 x 50 nodes, 16
// pixels apart, 8 bytes each: photo, i16 dx, i16 dy, i8 r, g, b to add.
#include "bc7.h"
#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <functional>
#include <iterator>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_JPEG
#define STBI_NO_STDIO
#include "stb_image.h"
#define STB_IMAGE_WRITE_IMPLEMENTATION
#include "stb_image_write.h"

using std::max, std::min, std::string, std::vector;

constexpr int W = 1200, H = 776;  // GT7's used car photos

struct Picture {  // float channels one after the other
    int w = 0, h = 0, n = 0;
    vector<float> v;
    Picture() = default;
    Picture(int w, int h, int n) : w(w), h(h), n(n), v(size_t(w) * h * n) {}
    float *row(int c, int y) { return &v[(size_t(c) * h + y) * w]; }
    const float *row(int c, int y) const { return &v[(size_t(c) * h + y) * w]; }
};

[[noreturn]] static void fail(const string &why)
{
    std::fprintf(stderr, "%s\n", why.c_str());
    std::exit(1);
}

static vector<uint8_t> read(const string &path)
{
    std::ifstream f(path, std::ios::binary);
    if (!f)
        fail("can't read " + path);
    return {std::istreambuf_iterator<char>(f), {}};
}

static Picture photo(const string &path)
{
    auto d = read(path);
    int w, h, n;
    uint8_t *p = stbi_load_from_memory(d.data(), int(d.size()), &w, &h, &n, 3);
    if (!p || w != W || h != H)
        fail("not a used car photo: " + path);
    Picture out(W, H, 3);
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++)
            for (int c = 0; c < 3; c++)
                out.row(c, y)[x] = p[(size_t(y) * W + x) * 3 + c];
    stbi_image_free(p);
    return out;
}

// GT7's own picture format: a header with "3SXT" in it (the PS4's texture words at +112), 256 bytes further the pixels:
// BC7, blocks in Morton order in squares of 8 x 8. Red, green, blue, alpha.
static Picture gt7_picture(const string &path)
{
    auto d = read(path);
    static const char magic[] = {'3', 'S', 'X', 'T'};
    auto at = std::search(d.begin(), d.end(), magic, magic + 4) - d.begin();
    if (size_t(at) + 256 > d.size())
        fail("not a car picture: " + path);
    uint32_t word[2];
    std::memcpy(word, &d[at + 116], 8);
    const int w = int(word[1] & 0x3fff) + 1, h = int(word[1] >> 14 & 0x3fff) + 1;
    const int bw = (w + 31) / 32 * 8, bh = (h + 31) / 32 * 8;  // rows and columns of blocks, filled up to whole squares
    if ((word[0] >> 20 & 63) != 41 || size_t(at) + 256 + size_t(bw) * bh * 16 > d.size())  // 41: BC7
        fail("not a car picture: " + path);
    Picture out(w, h, 4);
    for (int by = 0; by < bh; by++)
        for (int bx = 0; bx < bw; bx++) {
            int m = 0;
            for (int i = 0; i < 3; i++)
                m |= (bx >> i & 1) << 2 * i | (by >> i & 1) << (2 * i + 1);
            uint32_t px[16];
            decode_bc7(&d[at + 256 + size_t((by / 8 * (bw / 8) + bx / 8) * 64 + m) * 16], px);
            for (int i = 0; i < 16; i++)
                if (int y = by * 4 + i / 4, x = bx * 4 + i % 4; y < h && x < w)
                    for (int c = 0; c < 4; c++)
                        out.row(c, y)[x] = float(px[i] >> 8 * c & 255);
        }
    return out;
}

static void all_cores(int n, const std::function<void(int)> &job)
{
    std::atomic<int> next{0};
    vector<std::thread> t;
    for (int k = min<int>(n, int(max(1u, min(16u, std::thread::hardware_concurrency())))); k-- > 0;)
        t.emplace_back([&] { for (int i; (i = next++) < n;) job(i); });
    for (auto &x : t)
        x.join();
}

static Picture blur(const Picture &p, float sx, float sy)
{
    auto kernel = [](float s) {
        int r = max(1, int(std::lround(s * 3)));
        vector<float> k(2 * r + 1);
        float sum = 0;
        for (int i = -r; i <= r; i++)
            sum += k[i + r] = std::exp(-0.5f * float(i * i) / (s * s));
        for (float &x : k)
            x /= sum;
        return k;
    };
    auto kx = kernel(sx), ky = kernel(sy);
    int rx = int(kx.size() / 2), ry = int(ky.size() / 2);
    auto mirror = [](int i, int n) { i = i < 0 ? -i : i; return i >= n ? max(0, 2 * n - 2 - i) : i; };
    Picture a(p.w, p.h, p.n), b(p.w, p.h, p.n);
    vector<float> line(p.w + 2 * rx);
    for (int c = 0; c < p.n; c++) {
        for (int y = 0; y < p.h; y++) {
            const float *s = p.row(c, y);
            float *o = a.row(c, y);
            for (int x = -rx; x < p.w + rx; x++)
                line[x + rx] = s[mirror(x, p.w)];
            for (int i = 0; i <= 2 * rx; i++)
                for (int x = 0; x < p.w; x++)
                    o[x] += kx[i] * line[x + i];
        }
        for (int y = 0; y < p.h; y++) {
            float *o = b.row(c, y);
            for (int i = 0; i <= 2 * ry; i++) {
                const float *s = a.row(c, mirror(y + i - ry, p.h));
                for (int x = 0; x < p.w; x++)
                    o[x] += ky[i] * s[x];
            }
        }
    }
    return b;
}

static Picture empty_yard(const string &recipe, const vector<Picture> &photos)
{
    constexpr int S = 16, N = 32;
    auto d = read(recipe);
    if (d.size() != size_t((W / S + 2 - (W % S == 0)) * ((H + S - 1) / S + 1) * 8))
        fail("bad recipe " + recipe);
    Picture out(W, H, 3), weight(W, H, 1);
    const uint8_t *q = d.data();
    for (int gy = 0; gy <= (H + S - 1) / S; gy++)
        for (int gx = 0; gx <= W / S; gx++, q += 8) {
            if (q[0] >= photos.size())
                fail("bad recipe " + recipe);
            const Picture &from = photos[q[0]];
            int dx = int16_t(q[1] | q[2] << 8), dy = int16_t(q[3] | q[4] << 8), x0 = (gx - 1) * S, y0 = (gy - 1) * S;
            for (int y = max(0, y0); y < min(H, y0 + N); y++)
                for (int x = max(0, x0); x < min(W, x0 + N); x++) {
                    if (y + dy < 0 || y + dy >= H || x + dx < 0 || x + dx >= W)
                        fail("bad recipe " + recipe);
                    float f = (1 - std::abs(float(x - x0) + 0.5f - S) / S) * (1 - std::abs(float(y - y0) + 0.5f - S) / S);
                    weight.row(0, y)[x] += f;
                    for (int c = 0; c < 3; c++)
                        out.row(c, y)[x] += f * (from.row(c, y + dy)[x + dx] + int8_t(q[5 + c]));
                }
        }
    for (int c = 0; c < 3; c++)
        for (int y = 0; y < H; y++)
            for (int x = 0; x < W; x++)
                out.row(c, y)[x] = std::clamp(out.row(c, y)[x] / weight.row(0, y)[x], 0.f, 255.f);
    return out;
}

struct Region { float light[3], exposure, ground[3]; bool sun; };
constexpr Region REGIONS[] = {  // red, green, blue: the car's tone, and the ground's light on its lower body
    {{1.00f, 1.000f, 1.00f}, 1.10f, {100, 85, 70}, false},
    {{1.02f, 0.985f, 0.95f}, 1.00f, {110, 92, 75}, true},
    {{0.97f, 1.000f, 1.04f}, 1.10f, {112, 118, 120}, false},
};

static bool put_car(const Region &r, const Picture &yard, const string &in, int number, const string &path)
{
    constexpr float SCALE = 1.65f, X0 = 600, BASE = 598;
    Picture t = gt7_picture(in);
    // where the car is: its middle goes to X0, its wheels to BASE
    vector<int> col(t.w), row(t.h);
    for (int y = 0; y < t.h; y++)
        for (int x = 0; x < t.w; x++) {
            float a = t.row(3, y)[x] /= 255;
            for (int c = 0; c < 3; c++)
                t.row(c, y)[x] *= a;
            if (a > 0.9f)
                col[x]++, row[y]++;
        }
    int x1 = 0, x2 = t.w - 1, y2 = t.h - 1;
    while (x1 < t.w - 1 && col[x1] <= 3) x1++;
    while (x2 > 0 && col[x2] <= 3) x2--;
    while (y2 > 0 && row[y2] <= 8) y2--;
    if (x2 <= x1)
        return false;
    float left = X0 - SCALE * float(x1 + x2) / 2, top = BASE - SCALE * float(y2);
    Picture car(W, H, 4);
    auto cubic = [](float f, float *k) {
        constexpr float A = -0.75f;
        k[0] = ((A * (f + 1) - 5 * A) * (f + 1) + 8 * A) * (f + 1) - 4 * A;
        k[1] = ((A + 2) * f - (A + 3)) * f * f + 1;
        k[2] = ((A + 2) * (1 - f) - (A + 3)) * (1 - f) * (1 - f) + 1;
        k[3] = 1 - k[0] - k[1] - k[2];
    };
    for (int y = 0; y < H; y++) {
        float v = (float(y) - top) / SCALE, kx[4], ky[4];
        int iy = int(std::floor(v));
        cubic(v - float(iy), ky);
        for (int x = 0; x < W; x++) {
            float u = (float(x) - left) / SCALE;
            int ix = int(std::floor(u));
            if (ix < -2 || ix > t.w || iy < -2 || iy > t.h)
                continue;
            cubic(u - float(ix), kx);
            for (int j = 0; j < 4; j++)
                if (int sy = iy - 1 + j; sy >= 0 && sy < t.h)
                    for (int i = 0; i < 4; i++)
                        if (int sx = ix - 1 + i; sx >= 0 && sx < t.w)
                            for (int c = 0; c < 4; c++)
                                car.row(c, y)[x] += ky[j] * kx[i] * t.row(c, sy)[sx];
        }
    }
    // a touch of sharpening after the enlargement
    Picture soft = blur(car, 1.6f, 1.6f), body(W, H, 1);
    for (int y = 0; y < H; y++)
        for (int x = 0; x < W; x++) {
            for (int c = 0; c < 3; c++) {
                float &p = car.row(c, y)[x];
                p = std::clamp(p * 1.5f - 0.5f * soft.row(c, y)[x], 0.f, 255.f);
            }
            float &a = car.row(3, y)[x];
            a = std::clamp(a, 0.f, 1.f);
            body.row(0, y)[x] = a > 0.6f;
        }
    // shadows: the outline squashed onto the ground, pushed sideways with its height
    Picture dark(W, H, 1);
    auto shadow = [&](float k, float skew, float down, float strength, float sx, float sy) {
        Picture s(W, H, 1);
        for (int y = 0; y < H; y++) {
            float v = (float(y) - down - BASE) / k + BASE;
            int iy = int(std::lround(v));
            if (iy < 0 || iy >= H)
                continue;
            for (int x = 0; x < W; x++)
                if (int ix = int(std::lround(float(x) - skew * (v - BASE))); ix >= 0 && ix < W)
                    s.row(0, y)[x] = body.row(0, iy)[ix];
        }
        s = blur(s, sx, sy);
        for (size_t i = 0; i < s.v.size(); i++)
            dark.v[i] = max(dark.v[i], strength * s.v[i]);
    };
    shadow(0.16f, 0, -4, 0.78f, 9, 5);
    shadow(0.24f, 0, 10, 0.45f, 38, 13);
    if (r.sun)
        shadow(0.33f, 0.75f, 4, 0.5f, 12, 6);
    vector<uint8_t> out(size_t(W) * H * 3);
    uint32_t seed = 2463534242u ^ uint32_t(number) * 2654435761u;
    auto noise = [&] {  // sum of four even ones, spread 1.6
        float s = 0;
        for (int i = 0; i < 4; i++) {
            seed ^= seed << 13, seed ^= seed >> 17, seed ^= seed << 5;
            s += float(seed >> 8) / float(1 << 24) - 0.5f;
        }
        return s * 2.77f;
    };
    constexpr float SHADE[3] = {1.0f, 0.98f, 0.94f};
    for (int y = 0; y < H; y++) {
        float low = std::clamp((float(y) - 430) / 170, 0.f, 1.f) * 0.05f;
        for (int x = 0; x < W; x++) {
            float a = car.row(3, y)[x], grain = noise() * a;
            for (int c = 0; c < 3; c++) {
                float p = car.row(c, y)[x] * r.light[c] * r.exposure;
                if (p > 225)
                    p = 255 * (1 - (1 - 225 / 255.f) * std::exp(-(p - 225) / 30));
                p += a * r.ground[c] * low;
                p += yard.row(c, y)[x] * (1 - dark.row(0, y)[x] * SHADE[c]) * (1 - a) + grain;
                out[(size_t(y) * W + x) * 3 + c] = uint8_t(std::clamp(p + 0.5f, 0.f, 255.f));
            }
        }
    }
    return stbi_write_jpg(path.c_str(), W, H, 3, out.data(), 84) != 0;
}

static float linear(float c)
{
    c /= 255;
    return c <= 0.04045f ? c / 12.92f : std::pow((c + 0.055f) / 1.055f, 2.4f);
}

static float srgb(float c)
{
    c = std::clamp(c, 0.f, 1.f);
    return 255 * (c <= 0.0031308f ? c * 12.92f : 1.055f * std::pow(c, 1 / 2.4f) - 0.055f);
}

// What a pixel shows is (the light on the paint) x (the paint's colour) + the rest: reflections, glass, tyres. On white
// paint the picture is that light.
struct Base {
    Picture rest, light, face;  // face: 0 at the edges to 1 where the paint faces you
};

struct Outline { bool painted; vector<float> xy; };

static Base take_paint_off(const float *white, const string &path, const vector<Outline> &outlines)
{
    constexpr int N = 4;       // samples a pixel, each way
    Base b{gt7_picture(path), {}, {}};
    const int w = b.rest.w, h = b.rest.h;
    b.light = Picture(w, h, 3);
    b.face = Picture(w, h, 1);
    vector<float> painted;
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            int bare = 0;
            for (int i = 0; i < N * N; i++) {
                float px = float(x) + (float(i % N) + 0.5f) / N, py = float(y) + (float(i / N) + 0.5f) / N;
                bool off = false;
                for (const Outline &o : outlines) {
                    bool in = false;
                    for (size_t k = 0, n = o.xy.size() / 2, j = n - 1; k < n; j = k++) {
                        float x1 = o.xy[2 * k], y1 = o.xy[2 * k + 1], x2 = o.xy[2 * j], y2 = o.xy[2 * j + 1];
                        if ((y1 > py) != (y2 > py) && px < (x2 - x1) * (py - y1) / (y2 - y1) + x1)
                            in = !in;
                    }
                    if (in)
                        off = !o.painted;
                }
                bare += off;
            }
            float k = 10, most = 0;
            for (int c = 0; c < 3; c++) {
                float &v = b.rest.row(c, y)[x];
                v = linear(v);
                k = min(k, v / white[c]);
                most = max(most, v / white[c]);
            }
            k = min(1.f, k);
            // what is bright and grey inside an outline is the paint at its edge
            float off = float(bare) / (N * N) * std::clamp((0.52f - k + 2 * (most - k)) / 0.15f, 0.f, 1.f);
            float gloss = 0.02f * k * k * k * k;  // white hides its reflections, other colours show them
            float depth = std::pow(k, 0.4f);      // and it is lit up by its surroundings more than they are
            for (int c = 0; c < 3; c++) {
                float &v = b.rest.row(c, y)[x];
                b.light.row(c, y)[x] = (1 - off) * depth * v / white[c];
                v = off * v + (1 - off) * gloss;
            }
            k *= 1 - off;
            b.face.row(0, y)[x] = k;
            if (k > 0.2f)
                painted.push_back(k);
        }
    if (painted.empty())
        fail("no paint found");
    auto top = painted.begin() + std::ptrdiff_t(double(painted.size() - 1) * 0.97);
    std::nth_element(painted.begin(), top, painted.end());
    for (size_t i = 0; i < b.face.v.size(); i++)
        b.face.v[i] = min(1.f, b.face.v[i] / *top);
    return b;
}

struct Colour { float at, c[3]; };

static bool paint_car(const Base &b, const vector<Colour> &colours, const string &path)
{
    const int w = b.rest.w, h = b.rest.h;
    vector<uint8_t> out(size_t(w) * h * 4);
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            float at = 0.30f + 0.68f * b.face.row(0, y)[x];
            size_t i = 0;  // between colours i and i + 1
            while (i + 2 < colours.size() && colours[i + 1].at < at)
                i++;
            const Colour &p = colours[i], &q = colours[min(i + 1, colours.size() - 1)];
            float f = q.at > p.at ? std::clamp((at - p.at) / (q.at - p.at), 0.f, 1.f) : 0;
            uint8_t *o = &out[(size_t(y) * w + x) * 4];
            for (int c = 0; c < 3; c++)
                o[c] = uint8_t(srgb(b.rest.row(c, y)[x] + b.light.row(c, y)[x] * (p.c[c] + f * (q.c[c] - p.c[c]))) + 0.5f);
            o[3] = uint8_t(b.rest.row(3, y)[x]);
        }
    return stbi_write_png(path.c_str(), w, h, 4, out.data(), w * 4) != 0;
}

struct Shell { float white[3]; string picture; vector<Outline> outlines; };

struct Paint { int base; string out; vector<Colour> colours; };

struct Car { int region; string in; int number; string out; };

int main(int argc, char **argv)
{
    if (argc != 2)
        fail("gt4pictures <job file>");
    std::ifstream job(argv[1]);
    vector<Picture> yards;
    vector<int> regions;
    vector<Car> cars;
    vector<Shell> bases;
    vector<Paint> paints;
    for (string line; std::getline(job, line);) {
        std::istringstream s(line);
        string what;
        s >> what;
        if (what == "ground") {
            int region;
            string recipe;
            vector<Picture> photos;
            s >> region >> recipe;
            if (region < 0 || region > 2)
                fail("bad region");
            for (string p; s >> p;)
                photos.push_back(photo(p));
            yards.push_back(empty_yard(recipe, photos));
            regions.push_back(region);
        } else if (what == "car") {
            Car c{int(yards.size()) - 1, {}, 0, {}};
            s >> c.in >> c.number >> c.out;
            if (yards.empty())
                fail("no ground yet");
            cars.push_back(c);
        } else if (what == "base") {
            Shell b;
            s >> b.white[0] >> b.white[1] >> b.white[2] >> b.picture;
            bases.push_back(b);
        } else if (what == "bare" || what == "painted") {
            Outline o{what == "painted", {}};
            for (float v; s >> v;)
                o.xy.push_back(v);
            if (bases.empty() || o.xy.size() < 6 || o.xy.size() % 2)
                fail("bad outline");
            bases.back().outlines.push_back(o);
        } else if (what == "paint") {
            Paint p{int(bases.size()) - 1, {}, {}};
            s >> p.out;
            for (Colour c; s >> c.at >> c.c[0] >> c.c[1] >> c.c[2];)
                p.colours.push_back(c);
            if (bases.empty() || p.colours.empty())
                fail("nothing to paint");
            paints.push_back(p);
        }
    }
    std::atomic<int> made{0};
    all_cores(int(cars.size()), [&](int i) {
        const Car &c = cars[i];
        made += put_car(REGIONS[regions[c.region]], yards[c.region], c.in, c.number, c.out);
    });
    vector<Base> stripped(bases.size());
    all_cores(int(bases.size()), [&](int i) { stripped[i] = take_paint_off(bases[i].white, bases[i].picture, bases[i].outlines); });
    all_cores(int(paints.size()), [&](int i) { made += paint_car(stripped[paints[i].base], paints[i].colours, paints[i].out); });
    std::printf("%d\n", int(made));
    return made == int(cars.size() + paints.size()) ? 0 : 1;
}
