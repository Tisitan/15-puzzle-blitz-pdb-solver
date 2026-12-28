"""Exact distances for batches of solvable 4 by 4 sliding puzzles."""

import gc
import os
from itertools import combinations, permutations


GROUPS = ((1, 2, 3, 4, 6), (5, 9, 10, 13, 14), (7, 8, 11, 12, 15))
FLIP = tuple((p % 4) * 4 + p // 4 for p in range(16))
ADJ = tuple(tuple(q for q in (p - 4, p - 1, p + 1, p + 4)
                  if 0 <= q < 16 and abs(q % 4 - p % 4) <= 1)
            for p in range(16))
EDGE = {pair: i for i, pair in enumerate((p, q) for p in range(16) for q in ADJ[p])}
SMALL_LIMIT = 24


def manhattan(p, q):
    return abs(p // 4 - q // 4) + abs(p % 4 - q % 4)


def small_solution(board):
    """Try inexpensive Manhattan contours before constructing any tables."""
    distance = sum(manhattan(i, t - 1) for i, t in enumerate(board) if t)
    if distance > SMALL_LIMIT:
        return None
    path = []

    def visit(z, prev, left, h):
        if not h:
            return True
        for p in ADJ[z]:
            if p == prev:
                continue
            tile = board[p]
            new = h + manhattan(z, tile - 1) - manhattan(p, tile - 1)
            if new < left:
                board[z] = tile
                if visit(p, z, left - 1, new):
                    path.append(p)
                    return True
                board[p] = tile
        return False

    blank = board.index(0)
    for bound in range(distance, SMALL_LIMIT + 1, 2):
        if visit(blank, 16, bound, distance):
            return path[::-1]
    board[blank] = 0
    return None


def geometry():
    # A vertex is an unordered set of occupied squares plus the connected
    # component of the blank. Within a component the blank moves for free.
    cells = {}
    sides = ([], [])
    moves = {}
    n = 0
    for a, b, c, d, e in combinations([1 << p for p in range(16)], 5):
        mask = a | b | c | d | e
        moves[mask] = [None] * 48
        ids = cells[mask] = [-1] * 16
        free = 65535 ^ mask
        while free:
            area = free & -free
            while True:
                around = ((area & 0x7777) << 1 | (area & 0xeeee) >> 1 |
                          area << 4 | area >> 4)
                expanded = area | (around & free)
                if expanded == area:
                    break
                area = expanded
            free ^= area
            while area:
                bit = area & -area
                ids[bit.bit_length() - 1] = n
                area ^= bit
            sides[(mask & 0x5a5a).bit_count() % 2].append(n)
            n += 1

    # Each slide removes one element from the sorted list of squares
    # and reinserts it at its new rank. The same shuffle works for all
    # 120 assignments of labels to those squares.
    ranks = {perm: i for i, perm in enumerate(permutations(range(5)))}
    shuffles = {}
    for i in range(5):
        for j in range(5):
            indices = list(range(5))
            indices.insert(j, indices.pop(i))
            shuffles[i, j] = tuple(ranks[tuple(order[k] for k in indices)]
                                   for order in ranks)
    # bytes.translate requires 256 entries. Our 120 permutation slots
    # occupy the last 120 bytes of each big-endian lookup table.
    offsets = {key: bytes(i + 136 for i in order) for key, order in shuffles.items()}
    direct = [[] for _ in range(n)]
    shifted = [[] for _ in range(n)]
    # Construct each undirected slide once, in both directions.
    forward = [[(q, EDGE[p, q], EDGE[q, p]) for q in ADJ[p] if q > p]
               for p in range(16)]
    for mask, ids in cells.items():
        row = moves[mask]
        rest = mask
        for i in range(5):
            bit = rest & -rest
            rest ^= bit
            p = bit.bit_length() - 1
            for q, edge, reverse in forward[p]:
                a = ids[q]
                if a < 0:
                    continue
                new = mask ^ bit ^ (1 << q)
                j = (new & ((1 << q) - 1)).bit_count()
                b = cells[new][p]
                order, back = shuffles[i, j], shuffles[j, i]
                row[edge] = moves[new], order, b
                moves[new][reverse] = row, back, a
                if i == j:
                    direct[a].append(b)
                    direct[b].append(a)
                else:
                    shifted[a].append((b, offsets[i, j]))
                    shifted[b].append((a, offsets[j, i]))
    return cells, moves, ranks, sides, direct, shifted


def distances(cells, sides, direct, shifted):
    """Simultaneous breadth-first searches, one bit per goal per byte."""
    n = len(direct)
    reached = [0] * n
    lookup = [None] * n
    # The first two goals use the low bit of each nibble. A third
    # reachability flag uses bit one and is accumulated separately.
    flags = (1, 16, 2)
    both = int.from_bytes(bytes([flags[0] | flags[1]]) * 120)
    single = int.from_bytes(bytes([flags[2]]) * 120)
    full = both | single
    last = [0] * n
    pairs, thirds = [0] * n, [0] * n
    unpack = int.from_bytes
    starts = []
    for group in GROUPS:
        mask = sum(1 << (t - 1) for t in group)
        starts.append(((mask & 0x5a5a).bit_count() % 2, cells[mask][15]))

    # Each slide changes the checkerboard parity of the set. Start a
    # search on round zero or one so all searches update the same side.
    depth, remaining = 0, n
    while remaining:
        if depth < 2:
            for k, (start, goal) in enumerate(starts):
                if depth == start:
                    reached[goal] |= flags[k] << (8 * 119)
                    lookup[goal] = reached[goal].to_bytes(256)
        for a in sides[depth % 2]:
            bits = reached[a]
            if bits == full:
                continue
            for b in direct[a]:
                bits |= reached[b]
            for b, order in shifted[a]:
                labels = lookup[b]
                if labels:
                    bits |= unpack(order.translate(labels))
            if not bits:
                continue
            if bits != reached[a]:
                reached[a] = bits
                lookup[a] = bits.to_bytes(256)
                if bits == full:
                    last[a] = depth
                    remaining -= 1
            pairs[a] += bits & both
            thirds[a] += bits & single
        depth += 1

    # Each vertex was processed at most ceil(depth/2) times. Recover
    # the first reachable depth from the final depth and visit count.
    if depth > 30:
        raise ArithmeticError("pattern counter overflow")
    decoders = []
    for shift, (start, _) in zip((0, 4, 1), starts):
        decoders.append([bytes(max(0, d + 2 - start - 2 * ((x >> shift) & 15))
                               for x in range(256)) for d in range(depth)])
    low, high, single = decoders
    first, second, third = [], [], []
    for a, d in enumerate(last):
        data = pairs[a].to_bytes(120)
        first.append(data.translate(low[d]))
        second.append(data.translate(high[d]))
        third.append(thirds[a].to_bytes(120).translate(single[d]))
    return first, second, third


def prepare():
    # The graph stays live for the entire batch.
    enabled = gc.isenabled()
    gc.disable()
    try:
        cells, moves, ranks, sides, direct, shifted = geometry()
        tables = distances(cells, sides, direct, shifted)
    finally:
        if enabled:
            gc.enable()
    groups = [None] * 16
    for i, group in enumerate(GROUPS):
        for t in group:
            groups[t] = i
    choices = []
    for z in range(16):
        row = []
        for p in ADJ[z]:
            updates = [None]
            for t in range(1, 16):
                i, j = groups[t], groups[FLIP[t - 1] + 1]
                updates.append((i, EDGE[p, z], tables[i],
                                j + 3, EDGE[FLIP[p], FLIP[z]], tables[j]))
            row.append((p, updates))
        choices.append([tuple(e for e in row if e[0] != prev) for prev in range(17)])
    return cells, moves, ranks, tables, choices


def solve(board, cells, moves, ranks, tables, choices):
    """Keep a pattern's outgoing slides, permutation rank and distance."""
    blank = board.index(0)
    records = []
    bounds = []
    for reflected in (False, True):
        total = 0
        z = FLIP[blank] if reflected else blank
        for i, group in enumerate(GROUPS):
            positions = [(FLIP[board.index(FLIP[t - 1] + 1)]
                          if reflected else board.index(t)) for t in group]
            mask = sum(1 << p for p in positions)
            rank = ranks[tuple(sorted(range(5), key=positions.__getitem__))]
            cost = tables[i][cells[mask][z]][rank]
            records.append((moves[mask], rank, cost))
            total += cost
        bounds.append(total)

    path = []
    priority = {}
    deepest = 0

    def visit(z, edges, left, direct, mirror, prefix):
        nonlocal deepest
        if not direct:
            return True
        if left < deepest:
            deepest = left
        if prefix:
            edges = priority.get(prefix, edges)
            best, preferred = left, None
        child = 0
        left -= 1
        for edge_info in edges:
            p, updates = edge_info
            tile = board[p]
            i, edge, db, j, flip, other = updates[tile]
            first = records[i]
            row, rank, cost = first
            new, order, vertex = row[edge]
            x = order[rank]
            u = db[vertex][x]
            h = direct - cost + u
            if h > left:
                continue
            second = records[j]
            row2, rank2, cost2 = second
            new2, order2, vertex2 = row2[flip]
            y = order2[rank2]
            v = other[vertex2][y]
            k = mirror - cost2 + v
            if k > left:
                continue
            # All other groups saw only a reversible free blank move.
            records[i] = new, x, u
            records[j] = new2, y, v
            board[z] = tile
            if prefix:
                saved = deepest
                deepest = left + 1
                if left > boundary:
                    child = 16 * prefix + p
            if visit(p, choices[p][z], left, h, k, child):
                path.append(p)
                return True
            if prefix:
                if deepest < best:
                    best, preferred = deepest, edge_info
                if saved < deepest:
                    deepest = saved
            board[p] = tile
            records[i], records[j] = first, second
        if prefix and preferred and preferred is not edges[0]:
            priority[prefix] = (preferred,) + tuple(e for e in edges if e is not preferred)
        return False

    # Prioritize shallow branches that advanced far on the previous
    # contour. This only changes order, never the set of legal moves.
    bound = max(bounds)
    while True:
        boundary = bound - 6
        deepest = bound
        if visit(blank, choices[blank][16], bound, *bounds, 1):
            return path[::-1]
        # Every slide flips Manhattan parity. Both pattern sums share
        # that parity, as does every solution.
        bound += 2


def main():
    source = os.getenv('MAKEFUN_INPUT_DIR', '/input')
    dest = os.getenv('MAKEFUN_OUTPUT_DIR', '/output')
    name = next(n for n in os.listdir(source) if n.endswith('.in'))
    with open(os.path.join(source, name), 'rb') as stream:
        data = list(map(int, stream.read().split()))
    args = None
    answers = []
    for i in range(1, len(data), 16):
        board = data[i:i+16]
        path = small_solution(board) if args is None else None
        if path is None:
            if args is None:
                args = prepare()
            path = solve(board, *args)
        answers.append(str(len(path)))
    with open(os.path.join(dest, name[:-3] + '.out'), 'w', encoding='utf-8') as stream:
        stream.write('\n'.join(answers) + '\n')


if __name__ == '__main__':
    main()
