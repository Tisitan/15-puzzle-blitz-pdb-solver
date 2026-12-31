# Exact 15-puzzle distances

[![make.fun](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)
[![Rank](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0/Tisitan/15-puzzle-blitz-pdb-solver/rank.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)
[![Reward](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0/Tisitan/15-puzzle-blitz-pdb-solver/reward.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)

Run `python3.13 -P -s main.py` with the standard library for [make.fun](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0). The program reads
the only `.in` file in `MAKEFUN_INPUT_DIR` (default `/input`) and writes the
matching `.out` in `MAKEFUN_OUTPUT_DIR` (default `/output`). Each line gives
one minimum move count in input order. The contest guarantees solvable boards.

## Search

IDA* tries increasing move budgets. A slide changes Manhattan distance by
one, and all the pattern corrections are even. The solver can therefore
raise the budget by two after each failed search. A zero bound on the
remaining distance means every tile is home. The first successful budget
gives the minimum length.

The solver first tries Manhattan distance alone through 20 moves. This
lets easy batches finish without loading the pattern tables. Once a board
needs the tables, all remaining boards use them. In each iteration the
solver records which shallow branches reached the greatest depth so it
can try them first next time.

The move lists skip immediate reversals and redundant trips around a
2×2 square. Twelve consecutive slides around that square restore it, so
seven can be replaced by five in the opposite direction. Six slides in
either direction have the same effect. The search keeps the clockwise
choice. To see that these choices always leave a shortest path, take a
shortest blank walk maximizing clockwise signed area, closing it with a
fixed segment. Replacing six counterclockwise slides with six clockwise
ones would increase that area by three unit squares without changing the
endpoint or the puzzle. Thus the maximizing walk already obeys the rule.

## Pattern tables

The three groups are (1, 2, 3, 6, 7), (4, 8, 11, 12, 15) and
(5, 9, 10, 13, 14). A group pays one for sliding one of its tiles and
zero otherwise. With its five tiles fixed, the blank can move freely
within a connected component of the remaining squares. A reverse
breadth-first search from the goal on these components gives the minimum
charge for each arrangement of the five tiles and blank.

Each slide pays exactly one group. The sum of the minimum charges is
therefore a lower bound, even if the groups would need different paths
to achieve those minima. Transposing positions and goal labels gives a
second lower bound. The search checks both. Only the moved tile's group
in each orientation can change, since a free move is reversible.

### Storage

`patterns.txt` is a single line of base64-encoded zlib data. Each group
has a 2²⁰-byte index followed by 256 rows of 16 bytes. Each tile position
occupies four bits of the index key, least significant first in the order
above. The indexed byte selects a row, and the blank position selects a
column. Each value is a nonnegative even correction to Manhattan distance.

To pack the tables, subtract each group's Manhattan distance from its
minimum charges. Merge rows that agree wherever both have a valid blank.
A blank on a group tile is impossible, so those columns can take any
value. For rare rows outside the codebook, use a constant even correction
no greater than the smallest valid correction in that row. This preserves
both admissibility and invariance under free moves. Unused keys with
duplicate tile positions are filled from adjacent entries for compression.

All 17,297,280 legal group and blank placements were checked against the
uncompressed distances. Of these, 1,591 have a reduced lower bound.
The search still proves the exact solution length.
