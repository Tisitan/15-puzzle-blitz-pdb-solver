# Exact 15-puzzle distances

[![make.fun](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)
[![Rank](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0/Tisitan/15-puzzle-blitz-pdb-solver/rank.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)
[![Reward](https://make.fun/badge/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0/Tisitan/15-puzzle-blitz-pdb-solver/reward.svg)](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0)

Run `python3.13 -P -s main.py` with the standard library for [make.fun](https://make.fun/bounty/u-anhtan7d123-15-puzzle-blitz-fastest-exact-shortest-3d794cc0). The program reads
the only `.in` file in `MAKEFUN_INPUT_DIR` (default `/input`) and writes the
matching `.out` in `MAKEFUN_OUTPUT_DIR` (default `/output`). Each line gives
one minimum move count in input order. The contest guarantees solvable boards.

## Search

IDA* searches in increasing order of the total move budget. A slide changes
Manhattan distance by one, so only budgets of the initial distance's parity
can reach the goal. The solver skips immediate reversals and tries promising
shallow branches first based on the preceding iteration. Ordering never
removes a branch. The first successful budget is optimal.

For easy files the solver tries Manhattan bounds through 24 before building
the larger tables. If that search fails, the full search starts from its own
lower bound and continues until it finds a solution.

## Pattern databases

The program computes all tables in memory at runtime. Three groups partition
the numbered tiles. Each group charges one for moving one of its five tiles
and zero for any other slide. With those five tiles fixed, the blank can
roam freely within its connected component. Collapsing each such component
leaves a graph with unit-cost edges.

A reverse breadth-first search computes the minimum charge from every
abstract state. Python integers track all 120 assignments of five tile labels
to occupied squares in parallel. Each slide changes checkerboard parity, so
the search updates alternating halves of the graph. Counting reachable rounds
recovers the first round that reached each assignment.

Each real slide pays exactly one group, so the sum of the three distances is
a lower bound. The solver takes the larger of that sum and the sum obtained
by transposing both board positions and goal labels. Only the group containing
the moved tile needs a new lookup in each orientation.
