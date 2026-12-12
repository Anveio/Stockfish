# AArch64 changed-square comparison

These are reproduction files for [the one-commit Stockfish change](https://github.com/Anveio/Stockfish/commit/225144024cda4c4abfcaeb331da1e77f2f4d7f59). They are kept off the pull request branch. All measurements here use the same network, `nn-6abd563d6cfa.nnue`. No claim about playing strength follows from a replay.

## Recorded results

Run `python3 summary.py` from this directory to summarize the raw samples.

| Test | Pairs | Result |
|---|---:|---:|
| Engine, batch A | 50 | −0.087% ± 0.289% |
| Engine, batch B | 50 | +0.038% ± 0.353% |
| Engine, combined | 100 | −0.022% ± 0.229% |
| Mask replay | 100 | 1.1763× median paired time ratio |
| Feature-list replay | 100 | 1.0883× median paired time ratio |

The two engine batches are consistent with no change. The local gains in replay are too small a share of search time to establish an engine improvement here. No Fishtest run was submitted.

## Build and check the search

Use the Arm64 version of macOS with Xcode command-line tools, Python 3.8 or later, and a clone of this branch with its history. The scripts use a fresh temporary directory. The normal Stockfish build downloads the default network if missing. The two revisions are pinned in `prepare.sh`.

```sh
# From the root of this checkout
scripts="$PWD/reproduce"
repo="$PWD"
work=$(mktemp -d)
cd "$work"
sh "$scripts/prepare.sh" "$repo"
```

Both builds use `make -j4 profile-build ARCH=apple-silicon COMP=clang`. On Apple M3 Max, macOS 27.2.1, Apple Clang 21.0.0, both returned 2,429,098 nodes. Removing time and NPS produced identical output, including all 51 best moves and 639 search updates.

## Measure the whole engine

Use [Stockfish's bench_parallel.sh](https://official-stockfish.github.io/docs/stockfish-wiki/Advanced-topics.html) in the same temporary directory. Run the following twice, using separate output logs.

```sh
bash bench_parallel.sh ./base/src/stockfish ./test/src/stockfish 13 50
```

Each batch has a warmup followed by 50 paired runs of `bench 16 1 13 default depth`, alternating launch order. Locally the final log cleanup was disabled to check node counts. Raw NPS pairs are in `engine.csv`. The two engines ran concurrently on a workstation with other applications open. Timing noise and scheduling limit the precision. The reported margin is 1.96 times the paired standard error in NPS divided by the baseline mean, expressed as a percentage.

## Check and replay the inputs

```sh
sh "$scripts/reproduce.sh"
```

The capture uses a separate, instrumented copy of the baseline accumulator. The trace must reproduce the normalized benchmark output. Only the original uninstrumented binaries are used for whole-engine timing.

The harness extracts both versions of `get_changed_pieces` and `append_changed_psq_indices` from source. It checks the two masks against a scalar loop, then compares all removed and added indices in order. It times the mask and the list builder separately on the same recorded inputs. Each sample replays 462,959 calls twice. Each of two runs captured the same trace byte for byte. Each run has five warmup pairs and 50 timed pairs per test in pseudorandom order (seed 5407). See `replay.txt` for the sample index, baseline ns/call, candidate ns/call and paired time ratio. Ratios above 1 favor the candidate. The replay omits accumulator updates and the rest of search. Memory layout and inlining differ from the engine.

The final check decodes the two standalone wrappers in the replay binary. It tracks each output bit back to its own square and rejects additions with possible carries. This small checker only understands the instruction forms emitted by this toolchain. A different compiler may emit unsupported instructions. It does not verify the compiler, object layout or whole executable.

The accumulator translation unit also compiled for Android API 29 with NDK 27.1, Clang 18.0.2, targeting AArch64 and ARMv7 NEON. Both ARMv7 objects matched byte for byte. No Android timing was collected.

Released under GPL-3.0-or-later. See [Copying.txt](../Copying.txt).
