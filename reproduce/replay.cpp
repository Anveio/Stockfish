/* SPDX-License-Identifier: GPL-3.0-or-later */
#include "versions.h"
#include <algorithm>
#include <chrono>
#include <vector>
#include <random>
using namespace Stockfish;
using namespace Stockfish::Eval::NNUE;
using L     = PSQFeatureSet::IndexList;
using Board = std::array<Piece, SQUARE_NB>;
extern "C" __attribute__((noinline)) Bitboard sf_before(const Board& a, const Board& b) {
    return before::get_changed_pieces(a, b);
}
extern "C" __attribute__((noinline)) Bitboard sf_after(const Board& a, const Board& b) {
    return after::get_changed_pieces(a, b);
}
template<bool candidate>
__attribute__((noinline)) static void lists(const Input& p, L& rm, L& add) {
    if constexpr (candidate)
        after::append_changed_psq_indices(Color(p.side), Square(p.king), p.a, p.aa, p.b, p.bb, rm,
                                          add);
    else
        before::append_changed_psq_indices(Color(p.side), Square(p.king), p.a, p.aa, p.b, p.bb, rm,
                                           add);
}
template<bool candidate, bool withLists>
__attribute__((noinline)) static uint64_t batch(const std::vector<Input>& all) {
    uint64_t result = 0;
    for (const auto& p : all)
    {
        if constexpr (withLists)
        {
            L rm, add;
            lists<candidate>(p, rm, add);
            asm volatile("" : : "r"(&rm), "r"(&add) : "memory");
            result += rm.size() * 37 + add.size();
        }
        else
            result += candidate ? sf_after(p.a, p.b) : sf_before(p.a, p.b);
    }
    return result;
}
static volatile uint64_t sink = 0;
template<bool w>
static void timeit(const std::vector<Input>& all) {
    std::mt19937 rng(5407);
    int          reps = std::max(1, int(1000000 / all.size()));
    for (int k = -5; k < 50; ++k)
    {
        double t[2]{};
        bool   a = rng() & 1;
        for (bool i : {a, !a})
        {
            auto f     = i ? batch<true, w> : batch<false, w>;
            auto start = std::chrono::steady_clock::now();
            for (int j = 0; j < reps; j++)
                sink += f(all);
            auto end = std::chrono::steady_clock::now();
            t[i] =
              std::chrono::duration<double, std::nano>(end - start).count() / (reps * all.size());
        }
        if (k >= 0)
            printf("%s %d %.6f %.6f %.6f\n", w ? "lists" : "mask", k, t[0], t[1], t[0] / t[1]);
    }
}
int main() {
    FILE* in = fopen("positions.bin", "rb");
    if (!in)
        return 1;
    Input              p;
    std::vector<Input> all;
    while (fread(&p, sizeof(p), 1, in))
        all.push_back(p);
    if (ferror(in) || all.empty() || ftell(in) != long(sizeof(p) * all.size()))
        return 2;
    fclose(in);
    for (auto& x : all)
    {
        uint64_t correct = 0;
        for (int i = 0; i < 64; i++)
            correct |= uint64_t(x.a[i] != x.b[i]) << i;
        if (correct != sf_before(x.a, x.b) || correct != sf_after(x.a, x.b))
            return 3;
        L ar, aa, br, ba;
        lists<false>(x, ar, aa);
        lists<true>(x, br, ba);
        if (!std::equal(ar.begin(), ar.end(), br.begin(), br.end())
            || !std::equal(aa.begin(), aa.end(), ba.begin(), ba.end()))
            return 4;
    }
    printf("%zu trace records, scalar mask and both feature lists match\n", all.size());
    timeit<false>(all);
    timeit<true>(all);
}
