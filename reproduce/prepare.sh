#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
# Run in a new, empty directory with the Stockfish checkout as the only argument.
set -eu
repo=$(cd "$1" && pwd)
base=feb944e2d7a5549e46a7fa741422e2729b4be706
test=225144024cda4c4abfcaeb331da1e77f2f4d7f59
for side in base test; do
    revision=$base
    if [ "$side" = test ]; then revision=$test; fi
    mkdir "$side"
    git -C "$repo" archive "$revision" src scripts > "$side.tar"
    tar -xf "$side.tar" -C "$side"
    rm "$side.tar"
    if [ -f "$repo/src/nn-6abd563d6cfa.nnue" ]; then
        cp "$repo/src/nn-6abd563d6cfa.nnue" "$side/src/"
    fi
    (cd "$side/src" && make -j4 profile-build ARCH=apple-silicon COMP=clang)
    "$side/src/stockfish" bench > "$side.bench" 2> "$side.sig"
    sed -E 's/ nps [0-9]+//g; s/ time [0-9]+//g' "$side.bench" > "$side.fixed"
    grep 'Nodes searched' "$side.sig"
done
cmp base.fixed test.fixed
