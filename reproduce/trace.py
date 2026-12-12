# SPDX-License-Identifier: GPL-3.0-or-later
from pathlib import Path
p=Path('src/nnue/nnue_accumulator.cpp')
base=(Path('base')/p).read_text()
test=(Path('test')/p).read_text()
def get(src):return src[src.index('Bitboard get_changed_pieces('):src.index('void undo_dirty_piece(',src.index('Bitboard get_changed_pieces('))]
prefix=base[:base.index('namespace Stockfish::Eval::NNUE {')]
record="""
#include <cstdio>
#include <cstdint>
namespace Stockfish::Eval::NNUE {
struct Input {
    std::array<Piece,SQUARE_NB> a,b;
    Bitboard aa,bb;
    uint32_t side,king;
};
static_assert(sizeof(Input)==152);
}
"""
point='    const Bitboard changedBB = get_changed_pieces(oldPieces, newPieces);'
assert base.count(point)==1
inject="""
    static FILE *capture = std::fopen("positions.bin","wb");
    Input record{oldPieces,newPieces,oldBB,newBB,uint32_t(perspective),uint32_t(ksq)};
    if (!capture || std::fwrite(&record, sizeof(record),1,capture)!=1) std::abort();
"""
Path('trace.cpp').write_text(prefix+record+base[len(prefix):].replace(point,inject+point))
Path('versions.h').write_text(prefix+record+"""
#include "features/k32h3.cpp"
namespace Stockfish::Eval::NNUE {
using namespace SIMD;
namespace before {
"""+get(base)+"\n}\nnamespace after {\n"+get(test)+"\n}\n}\n")
