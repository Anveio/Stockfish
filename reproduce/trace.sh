# SPDX-License-Identifier: GPL-3.0-or-later
set -e
cd base/src
flags='-std=c++17 -arch arm64 -DNDEBUG -O3 -funroll-loops -fno-stack-protector -mdynamic-no-pic -DIS_64BIT -DUSE_POPCNT -DUSE_NEON=8 -march=armv8.2-a+dotprod -DUSE_NEON_DOTPROD -DARCH=apple-silicon -flto=full -Xclang -mllvm -Xclang -inline-threshold=500'
clang++ $flags -Innue -c ../../trace.cpp -o ../../trace.o
clang++ $flags -lpthread -o ../../trace ../../trace.o $(printf '%s\n' *.o | grep -v '^nnue_accumulator.o$')
cd ../..
./trace bench > trace.bench 2>trace.sig
tail -5 trace.sig
ls -lh positions.bin
