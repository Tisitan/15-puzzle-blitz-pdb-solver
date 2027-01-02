# Exact 15-puzzle distances

[![make.fun](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)
[![Rank](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0/Tisitan/15-puzzle-blitz-pdb-solver/rank.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)
[![Reward](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0/Tisitan/15-puzzle-blitz-pdb-solver/reward.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)

Run `python3.13 -P -s main.py` with the standard library for [make.fun](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0). The program reads
the only `.in` file in `MAKEFUN_INPUT_DIR` (default `/input`) and writes the
matching `.out` in `MAKEFUN_OUTPUT_DIR` (default `/output`). Each line gives
one minimum move count in input order. The contest guarantees solvable boards.

## Architecture

- `main.py`: minimal cold-start entrypoint handling `posix` I/O and fast
  Manhattan IDA* up to 20 moves so short batches finish without parsing or
  inflating the pattern engine.
- `solver.py`: lazily loaded dual-mirror 5-5-5 additive PDB IDA* engine with
  pre-added Manhattan step rows (built via `bytes.translate` and signed
  `memoryview.cast('b')`), stack-resident walrus expressions, deferred depth
  decrement (`< left`), and CPython 3.13 slot-0..15 local pinning and parameter
  ordering for superinstruction fusion.
- `patterns.txt`: base64-encoded RFC 1951 raw deflate stream containing the
  three 2²⁰-byte Hilbert-indexed 5-tile codebook tables, three 16×256-byte
  blank-excess tables, and the minimized 777-state length-8 canonical blank-walk
  DFA.

## Search

IDA* tries increasing move budgets. A slide changes Manhattan distance by
one, and all the pattern corrections are even. The solver can therefore
raise the budget by two after each failed search. Every solvable board with
`h <= 2` (and hence Manhattan distance `<= 2`) has exact optimal length `h`,
so the first contour reaching `h <= 2` proves the minimum length.

In each iteration the solver tracks the lowest-heuristic principal-variation
path (`h < _deepest`) from the prior contour so it explores that path first
on the next contour.

The move automaton eliminates immediate reversals and all non-canonical
blank walks up to length 8 under a fixed total order on board positions,
minimized to 777 states with outgoing transitions ordered goal-directed
(descending cell index toward the goal corner). Because every equivalence
class of same-length blank walks producing the same tile permutation retains
its lexicographically smallest representative, every shortest solution remains
reachable and exact optimality is strictly preserved.

## Pattern tables

The three tile groups are (1, 3, 7, 6, 2), (4, 15, 11, 12, 8) and
(13, 5, 9, 10, 14). A group pays one for sliding one of its tiles and
zero otherwise. With its five tiles fixed, the blank can move freely
within a connected component of the remaining squares. A reverse
breadth-first search from the goal on these components gives the minimum
charge for each arrangement of the five tiles and blank.

Each slide pays exactly one group. The sum of the minimum charges is
therefore a lower bound, even if the groups would need different paths
to achieve those minima. Transposing positions and goal labels gives a
second lower bound. The search checks both (choosing the tighter root
orientation first). Only the moved tile's group in each orientation can
change, since a free move is reversible.

### Storage

`patterns.txt` (`465,668` bytes) is a single line of base64-encoded raw
deflate (RFC 1951) data tuned for fast inflation: one unified dynamic
Huffman block (9-bit literal/length and 6-bit distance tables, 100% primary
table hits in `inflate_fast`) covering the three codebook tables, followed
by one uncompressed `BTYPE=00` stored (`memcpy`) tail block holding the
blank-excess rows and the 2-byte-aligned minimized length-8 DFA.

To pack the tables, subtract each group's Manhattan distance from its
minimum charges and merge rows that agree on all valid blank positions.
Rare rows outside the 256-entry codebook use a constant even correction
no greater than the smallest valid correction in that row, preserving both
admissibility and invariance under free moves. Unused keys with duplicate
tile positions are treated as don't-cares during LZ77 matching.

All 17,297,280 legal group and blank placements were verified against
exact uncompressed 0-1 BFS distances with zero overestimates.
