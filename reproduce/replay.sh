# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
clang++ -std=c++17 -O3 -DNDEBUG -DIS_64BIT -DUSE_POPCNT -DUSE_NEON=8 -march=armv8.2-a+dotprod -DUSE_NEON_DOTPROD -DARCH=apple-silicon -ffunction-sections -Wl,-dead_strip -Ibase/src/nnue replay.cpp -o replay
./replay > replay.log
head -1 replay.log
python3 - <<'PY'
import statistics as s
for mode in ['mask','lists']:
 x=[list(map(float,l.split()[2:])) for l in open('replay.log') if l.startswith(mode)]
 print(mode,len(x),[s.median(v) for v in zip(*x)],s.quantiles([a[2] for a in x],n=4),sum(a[2]>1 for a in x))
PY
