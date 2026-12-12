#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
src=$(cd "$(dirname "$0")" && pwd)
cp "$src/trace.py" "$src/replay.cpp" "$src/verify.py" .
python3 trace.py
bash "$src/trace.sh"
sed -E 's/ nps [0-9]+//g; s/ time [0-9]+//g' trace.bench > trace.fixed
cmp base.fixed trace.fixed
bash "$src/replay.sh"
python3 verify.py ./replay
